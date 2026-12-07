# Tech Insight — 無料運用スターター

GitHub Pages + GitHub Actions + RSS + Gemini API で、毎朝技術ニュースを収集・要約する個人向けWebアプリです。

## 公開範囲とセキュリティ

- GitHub FreeでGitHub Pagesを使う場合、通常はPublicリポジトリが必要です。リポジトリとPagesサイトはインターネット上に公開されます。URLを知っている人だけに制限するアクセス制御はありません。
- ニュースデータ以外の個人情報・機密情報・学習履歴は公開リポジトリや `data/news.json` に置かないでください。
- Gemini APIキーはGitHub Actions Secretsの `GEMINI_API_KEY` に登録します。ソースコード、JavaScript、URL、コミット、ログに書かないでください。
- Gemini APIキーはHTTPヘッダー `x-goog-api-key` で送信します。URLのクエリ文字列には含めません。
- Gemini無料枠のデータ取扱い条件を確認し、機密情報・個人情報を送信しないでください。

## 1. ローカルでRSS取得をテスト

Python 3.12以上を推奨します。プロジェクトのルートで仮想環境を有効にしてから実行してください。

```powershell
py -3.12 --version
.\.venv\Scripts\Activate.ps1
python scripts/fetch_news.py --dry-run
```

`--dry-run` はRSSを取得して件数と記事タイトルを表示するだけです。Gemini APIを呼び出さず、`data/news.json` も書き換えません。ネットワーク接続が必要です。

## 2. GitHubに配置

1. GitHubで `tech-insight` というPublicリポジトリを作成
2. `.gitignore` が含まれていることを確認
3. `git status` で `.venv/`、`.env`、`__pycache__/` が表示されないことを確認
4. 問題なければファイルを `main` ブランチにコミットしてpush

## 3. Gemini APIキーを登録

1. Google AI StudioでGemini APIキーを発行
2. GitHubリポジトリの Settings → Secrets and variables → Actions → New repository secret
3. Name: `GEMINI_API_KEY` / Secret: 発行したキー

必要なら Variables に `GEMINI_MODEL` を設定できます。未設定時は `gemini-2.5-flash` を使用します。利用可能モデル・無料枠・データ取扱い条件はGoogle AI Studioで確認してください。

## 4. GitHub Pagesを有効化

Settings → Pages → Build and deployment → Source を `GitHub Actions` に設定します。

## 5. 初回実行

Actions → `Daily Tech News` → Run workflow。正常終了後、Settings → Pages に表示されるURLで閲覧できます。

## 6. 自動実行

毎日 22:00 UTC（日本時間 07:00）に実行します。GitHub Actionsのcronは混雑等で遅延する場合があります。

## 7. iPhoneに追加

Safariで公開URLを開く → 共有 → ホーム画面に追加。

## 無料運用上の注意

- Gemini API無料枠はモデル・地域・利用状況で変わり、上限超過や仕様変更があり得ます。
- このワークフローは無料枠を超えた場合に有料へ自動切替しません。Google AI Studio側の課金設定も確認してください。
- RSSの配信元やURLは変更されることがあります。取得失敗時はActionsログを確認してください。
- ニュース原文を転載せず、タイトル・リンク・短い説明を扱います。各記事の利用条件を守ってください。

## 構成

- `index.html`, `app.js`, `styles.css`: スマホ対応画面
- `scripts/fetch_news.py`: RSS収集・重複除去・Gemini分析
- `.github/workflows/daily-news.yml`: 毎朝の自動実行とPagesデプロイ
- `data/news.json`: 生成されたニュースデータ
