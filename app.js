const $ = (s) => document.querySelector(s);
let allNews = [];
const esc = (v="") => String(v).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
function formatPublishedDate(value) {
  if (!value) return "";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return date.toLocaleString("ja-JP", {
    timeZone: "Asia/Tokyo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false
  });
}
function render(items){
  $("#count").textContent = `${items.length}件のニュース`;
  $("#news").innerHTML = items.length ? items.map((n,i)=>`
    <article class="card">
      <div class="card-head"><span class="tag">${esc(n.category||"その他")}</span><span class="priority ${n.priority==="高"?"high":n.priority==="中"?"medium":"low"}">重要度：${esc(n.priority||"中")}</span></div>
      <h3>${String(i+1).padStart(2,"0")}. ${esc(n.title)}</h3>
      <div class="source">${esc(n.source||"")} · ${esc(formatPublishedDate(n.published))}</div>
      <p class="summary">${esc(n.summary||n.description||"")}</p>
      <div class="details">
        <h4>技術解説</h4><p>${esc(n.technical||"詳細情報は配信元を確認してください。")}</p>
        <h4>SEとして押さえるポイント</h4><p>${esc(n.impact||"")}</p>
        <h4>今後の注目点</h4><p>${esc(n.outlook||"")}</p>
      </div>
      ${n.url?`<a class="article-link" href="${esc(n.url)}" target="_blank" rel="noopener noreferrer">配信元の記事を読む ↗</a>`:""}
    </article>`).join("") : `<div class="empty">このカテゴリのニュースはありません。</div>`;
}
async function init(){
  try{
    const res=await fetch(`data/news.json?v=${Date.now()}`);
    if(!res.ok) throw new Error("news.json not found");
    const data=await res.json();
    allNews=data.news||[];
    $("#updated").textContent=`最終更新：${data.generated_at||"不明"}`;
    $("#chips").innerHTML=(data.categories||[]).map(x=>`<span class="chip">${esc(x)}</span>`).join("");
    if(data.learning){
      $("#learning").classList.remove("hidden");
      $("#learning").innerHTML=`<h2>✦ 今日の学習テーマ</h2><p><strong>${esc(data.learning.title||"")}</strong></p><p>${esc(data.learning.reason||"")}</p><p>学習のヒント：${esc(data.learning.task||"")}</p>`;
    }
    render(allNews);
  }catch(e){
    $("#news").innerHTML='<div class="empty">まだニュースデータがありません。GitHub Actionsからワークフローを手動実行してください。</div>';
    $("#count").textContent="初回データ待ち";
  }
}
$("#categoryFilter").addEventListener("change",e=>render(e.target.value==="すべて"?allNews:allNews.filter(n=>n.category===e.target.value)));
init();
if("serviceWorker" in navigator) window.addEventListener("load",()=>navigator.serviceWorker.register("sw.js").catch(()=>{}));
