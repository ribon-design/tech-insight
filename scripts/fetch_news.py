import argparse
import hashlib
import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from dotenv import load_dotenv

load_dotenv()

FEEDS = [
    ("Azure・クラウド", "Azure Blog", "https://azure.microsoft.com/en-us/blog/feed/"),
    ("生成AI・LLM", "Google AI Blog", "https://blog.google/technology/ai/rss/"),
    ("生成AI・LLM", "OpenAI News", "https://openai.com/news/rss.xml"),
    ("API・MCP", "Anthropic News", "https://raw.githubusercontent.com/Olshansk/rss-feeds/main/feeds/feed_anthropic_news.xml"),    ("その他", "AWS What's New", "https://aws.amazon.com/about-aws/whats-new/recent/feed/"),
    ("セキュリティ", "The Hacker News", "https://feeds.feedburner.com/TheHackersNews"),
]
MAX_PER_FEED = 8
MAX_TOTAL = 35


def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(value)).strip()


def fetch(url):
    request = urllib.request.Request(
        url, headers={"User-Agent": "TechInsightPersonalNews/1.0"}
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def child_text(element, names):
    for name in names:
        child = element.find(name)
        if child is None:
            child = element.find("{*}" + name)
        if child is not None:
            if name == "link":
                href = child.get("href")
                if href:
                    return href
            if child.text:
                return child.text
    return ""


def parse_feed(category, source, feed_url):
    try:
        root = ET.fromstring(fetch(feed_url))
        items = root.findall(".//item")
        if not items:
            items = root.findall(".//{*}entry")

        results = []
        for item in items[:MAX_PER_FEED]:
            title = clean(child_text(item, ["title"]))
            link = child_text(item, ["link"])
            description = clean(child_text(item, ["description", "summary", "content"]))
            published_raw = child_text(item, ["pubDate", "published", "updated"])
            try:
                published_dt = parsedate_to_datetime(published_raw)

                if published_dt.tzinfo is None:
                    published = published_dt.replace(
                        tzinfo=timezone.utc
                    ).isoformat()
                else:
                    published = published_dt.isoformat()

            except (TypeError, ValueError):
                published = published_raw
            parsed_url = urllib.parse.urlparse(link)
            if title and parsed_url.scheme == "https" and parsed_url.netloc:
                results.append({
                    "category": category,
                    "source": source,
                    "title": title,
                    "url": link,
                    "description": description[:900],
                    "published": published,
                })
        print(f"RSS OK: {source} ({len(results)}件)")
        return results
    except Exception as error:
        # Never print request headers or environment variables here.
        print(f"RSS ERROR: {source} ({type(error).__name__}: {error})")
        return []


def unique(items):
    seen = set()
    result = []
    for item in items:
        key = hashlib.sha256(
            (item["title"].lower() + item["url"]).encode("utf-8")
        ).hexdigest()
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def gemini_analyze(items):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured. Use --dry-run to test RSS only.")

    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    if not re.fullmatch(r"[A-Za-z0-9._-]+", model):
        raise RuntimeError("GEMINI_MODEL contains unsupported characters")

    # API key is sent in a header, never in the URL or query string.
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        + urllib.parse.quote(model, safe="")
        + ":generateContent"
    )
    compact = [
        {key: item[key] for key in ("category", "source", "title", "url", "description", "published")}
        for item in items
    ]
    prompt = """あなたは経験豊富なシステムエンジニア向けの技術ニュース編集者です。
以下のRSS情報だけを根拠に日本語で分析してください。本文を読めていない場合、RSS説明から分からないことを断定しないでください。
宣伝や重複を避け、技術的な価値とSE実務への関連性を基準に5〜10件選び、重要度「高・中・低」を付けてください。
出力はJSONのみ。形式:
{"news":[{"title":"元記事のタイトル","url":"元記事URL","source":"媒体名","published":"日付","category":"生成AI・LLM/Azure・クラウド/API・MCP/設計・アーキテクチャ/セキュリティ/その他のいずれか","priority":"高/中/低","summary":"2〜3文の要約","technical":"技術的な背景・仕組み。情報不足ならその旨を書く","impact":"SEの設計・開発・運用への影響","outlook":"今後確認すべき点"}],"learning":{"title":"今日の学習テーマ","reason":"選定理由","task":"10〜20分でできる学習課題"}}
必ず入力されたURLをそのまま使用し、存在しない事実・機能・発表を作らないこと。5件未満しか有用な記事がなければ無理に水増ししないこと。
RSSデータ:
""" + json.dumps(compact, ensure_ascii=False)

    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
    }
    request = urllib.request.Request(
        endpoint,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )

    retryable_errors = {429, 500, 502, 503, 504}

    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                result = json.loads(response.read())
            break

        except urllib.error.HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")

            if error.code not in retryable_errors or attempt == 3:
                print(f"Gemini API Error HTTP {error.code}")
                print(f"Error detail: {detail}")
                raise RuntimeError(
                    f"Gemini API returned HTTP {error.code}"
                ) from None

            wait_seconds = 30 * (2 ** attempt)

            print(
                f"Gemini API HTTP {error.code}. "
                f"Retry {attempt + 1}/3 after {wait_seconds} seconds."
            )
            time.sleep(wait_seconds)
    try:
        response_text = result["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(response_text)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        raise RuntimeError("Gemini response was not in the expected JSON format") from None


def main():
    parser = argparse.ArgumentParser(description="Collect RSS technology news and analyze it with Gemini.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and count RSS items only; do not call Gemini or write news.json.",
    )
    args = parser.parse_args()

    raw = []
    for category, source, feed_url in FEEDS:
        raw.extend(parse_feed(category, source, feed_url))
    raw = unique(raw)[:MAX_TOTAL]
    print(f"Total unique RSS items: {len(raw)}")

    if not raw:
        raise RuntimeError("No RSS items collected; check feed URLs or network connection.")

    if args.dry_run:
        print("DRY RUN completed. Gemini was not called and data/news.json was not changed.")
        for item in raw[:5]:
            print(f"- [{item['source']}] {item['title']}")
        return

    try:
        result = gemini_analyze(raw)

    except RuntimeError as error:
        print(f"Gemini analysis failed: {error}")
        print("Keeping existing data/news.json. Skipping news generation.")

        if not os.path.exists("data/news.json"):
            raise RuntimeError(
                "Gemini failed and no existing data/news.json is available."
            ) from None

        return

    valid_items = {item["url"]: item for item in raw}
    news = [item for item in result.get("news", []) if item.get("url") in valid_items][:10]
    JST = timezone(timedelta(hours=9))
    generated_at = datetime.now(timezone.utc).astimezone(JST)
    output = {
        "generated_at": generated_at.strftime("%Y-%m-%d %H:%M %Z"),
        "categories": ["生成AI・LLM", "Azure・クラウド", "API・MCP", "設計・アーキテクチャ", "セキュリティ"],
        "news": news,
        "learning": result.get("learning", {}),
    }
    os.makedirs("data", exist_ok=True)
    with open("data/news.json", "w", encoding="utf-8") as output_file:
        json.dump(output, output_file, ensure_ascii=False, indent=2)
    print(f"Generated {len(news)} news items in data/news.json")


if __name__ == "__main__":
    main()
