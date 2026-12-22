"""本地网页界面：标准库 http.server，零额外依赖，深蓝月夜风。

Local web UI served with the standard library only.
"""

from __future__ import annotations

import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .importers import import_candidates, parse_bytes, parse_text
from .core import (
    MemoryPortError,
    add_memory,
    delete_memory,
    export_markdown,
    import_prompt,
    init_pack,
    list_memories,
    pack_info,
)

PAGE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>MemoryPort · 把你的事打包带走</title>
<style>
  * { box-sizing: border-box; }
  body { margin:0; min-height:100vh; color:#f2eedd; position:relative; overflow-x:hidden;
         background:linear-gradient(180deg,#0d1128 0%,#10142c 45%,#1a2044 100%);
         font-family:system-ui,"PingFang SC","Microsoft YaHei",sans-serif; }
  /* 背景装饰：月牙、星星、涟漪（纯 CSS/SVG，不抢内容） */
  .sky { position:fixed; inset:0; z-index:0; pointer-events:none; overflow:hidden; }
  .moon { position:absolute; top:36px; right:7%; width:86px; height:86px; border-radius:50%;
          box-shadow:22px 10px 0 0 #f0cd78; transform:rotate(-18deg); opacity:.9; }
  .star { position:absolute; border-radius:50%; background:#fff; opacity:.55;
          animation:twinkle 3.2s ease-in-out infinite alternate; }
  @keyframes twinkle { from { opacity:.18; } to { opacity:.75; } }
  .ripples { position:absolute; left:-90px; bottom:-70px; width:560px; height:230px; opacity:.5; }
  .ripples ellipse { fill:none; stroke:#8fb0e8; stroke-width:1.6; }
  .wrap { position:relative; z-index:1; max-width:880px; margin:0 auto; padding:44px 20px 70px; }
  h1 { font-size:36px; margin:0 0 8px; letter-spacing:1px; }
  h1 .gold { color:#f0cd78; }
  .tagline { font-size:19px; line-height:1.6; color:#e6e2cf; margin:0 0 6px; max-width:640px; }
  .privacy { color:#9aa7d0; margin:0 0 24px; font-size:14px; }
  .steps { display:flex; gap:12px; flex-wrap:wrap; margin-bottom:20px; }
  .step { flex:1; min-width:200px; background:rgba(255,255,255,.05);
          border:1px solid rgba(240,205,120,.28); border-radius:16px; padding:16px 18px; }
  .step .num { display:inline-flex; align-items:center; justify-content:center;
               width:28px; height:28px; border-radius:50%; background:#f0cd78;
               color:#23233a; font-weight:700; margin-bottom:8px; }
  .step b { display:block; font-size:17px; margin-bottom:4px; }
  .step span { color:#c9d2f2; font-size:14px; line-height:1.55; }
  .card { background:rgba(255,255,255,.045); border:1px solid rgba(154,167,208,.22);
          border-radius:18px; padding:22px; margin-bottom:18px; backdrop-filter:blur(8px); }
  .card h2 { font-size:20px; margin:0 0 6px; color:#f0cd78; }
  .hint { color:#9aa7d0; font-size:14px; line-height:1.6; margin:0 0 14px; }
  .row { display:flex; gap:10px; flex-wrap:wrap; align-items:center; }
  input, select, textarea { background:rgba(13,17,40,.8); color:#f2eedd;
    border:1px solid rgba(154,167,208,.35); border-radius:12px;
    padding:12px 14px; font-size:16px; font-family:inherit; }
  input:focus, select:focus, textarea:focus { outline:2px solid #f0cd78; }
  .grow { flex:1; min-width:180px; }
  button { font-size:16px; padding:12px 24px; border:0; border-radius:999px;
           background:#f0cd78; color:#23233a; cursor:pointer; font-family:inherit; font-weight:600; }
  button:hover { filter:brightness(1.07); }
  button.secondary { background:transparent; color:#c9d2f2; border:1px solid #4a5680; font-weight:400; }
  button.big { font-size:18px; padding:16px 34px; }
  button.danger { background:transparent; color:#e8a2a2; border:1px solid rgba(232,162,162,.4);
                  padding:5px 14px; font-size:13px; font-weight:400; }
  .chips { display:flex; gap:8px; flex-wrap:wrap; margin:10px 0 4px; }
  .chip { background:rgba(240,205,120,.12); color:#f0cd78; border:1px dashed rgba(240,205,120,.5);
          padding:7px 14px; font-size:14px; font-weight:400; }
  .cats { display:flex; gap:8px; flex-wrap:wrap; margin:6px 0 8px; }
  .catbtn { background:transparent; color:#c9d2f2; border:1px solid #4a5680;
            padding:9px 18px; font-size:15px; font-weight:400; }
  .catbtn.on { background:#f0cd78; color:#23233a; border-color:#f0cd78; font-weight:600; }
  #catHint { color:#9aa7d0; font-size:14px; min-height:20px; margin:0 0 12px; }
  .cat { margin:18px 0 8px; color:#f0cd78; font-size:16px; font-weight:600; }
  .entry { display:flex; gap:10px; align-items:flex-start; padding:11px 14px;
           border-radius:12px; background:rgba(255,255,255,.035); margin-bottom:7px; }
  .entry .text { flex:1; line-height:1.6; font-size:16px; }
  .tags { color:#9aa7d0; font-size:13px; }
  .empty { text-align:center; padding:26px 10px; color:#c9d2f2; }
  .empty .big-emoji { font-size:40px; display:block; margin-bottom:10px; }
  .empty p { font-size:17px; margin:0 0 6px; }
  .empty .small { font-size:14px; color:#9aa7d0; }
  .empty .chips { justify-content:center; margin-top:14px; }
  textarea.out { width:100%; min-height:170px; line-height:1.65; resize:vertical; font-size:15px; }
  #countLine { color:#c9d2f2; font-size:16px; margin:0 0 14px; }
  #countLine b { color:#f0cd78; font-size:20px; }
  details { margin-top:6px; }
  summary { color:#9aa7d0; cursor:pointer; font-size:14px; padding:6px 0; }
  details .row { margin-top:10px; }
  .drop { border:2px dashed rgba(240,205,120,.55); border-radius:16px;
          padding:34px 20px; text-align:center; color:#e6e2cf; cursor:pointer;
          background:rgba(240,205,120,.05); transition:all .2s; }
  .drop:hover, .drop.over { background:rgba(240,205,120,.14); border-color:#f0cd78; }
  .drop .big-emoji { font-size:44px; display:block; margin-bottom:10px; }
  .drop b { font-size:19px; display:block; margin-bottom:6px; }
  .drop span { color:#9aa7d0; font-size:14px; line-height:1.6; }
  .pending { display:flex; gap:12px; align-items:flex-start; padding:12px 14px;
             border-radius:12px; background:rgba(255,255,255,.035); margin-bottom:7px; cursor:pointer; }
  .pending input { width:22px; height:22px; margin-top:2px; accent-color:#f0cd78; flex:none; }
  .pending .text { flex:1; line-height:1.6; font-size:16px; }
  .pending .src { color:#9aa7d0; font-size:13px; }
  #toast { position:fixed; left:50%; bottom:34px; transform:translateX(-50%) translateY(16px);
           background:#f0cd78; color:#23233a; padding:14px 30px; border-radius:999px;
           opacity:0; transition:all .25s; pointer-events:none; font-size:17px; font-weight:600;
           box-shadow:0 8px 30px rgba(0,0,0,.45); z-index:9; max-width:90vw; text-align:center; }
  #toast.show { opacity:1; transform:translateX(-50%) translateY(0); }
</style>
</head>
<body>
<div class="sky" aria-hidden="true">
  <div class="moon"></div>
  <svg class="ripples" viewBox="0 0 560 230">
    <ellipse cx="280" cy="115" rx="60" ry="20" opacity=".65"/>
    <ellipse cx="280" cy="115" rx="120" ry="42" opacity=".5"/>
    <ellipse cx="280" cy="115" rx="185" ry="66" opacity=".38"/>
    <ellipse cx="280" cy="115" rx="250" ry="92" opacity=".26"/>
  </svg>
</div>
<div class="wrap">
  <h1><span class="gold">🌙</span> MemoryPort</h1>
  <p class="tagline">不用重新教新 AI。旧 AI 记住的你的事，直接搬过来，换个 AI 也能接着用。</p>
  <p class="privacy">🔒 你写的东西只存在你自己的电脑上，不会上传到任何地方。</p>

  <div class="steps">
    <div class="step"><span class="num">1</span><b>把旧 AI 的导出文件拖进来</b>
      <span>ChatGPT、Claude 都能导出你的数据，文件拖到下面就行。</span></div>
    <div class="step"><span class="num">2</span><b>勾选要搬走的记忆</b>
      <span>我们自动找出它记住的你的事，你勾选确认，不对的去掉。</span></div>
    <div class="step"><span class="num">3</span><b>一键复制，粘贴给新 AI</b>
      <span>把打包好的话发给新的 AI，它立刻就认识你了。</span></div>
  </div>


  <div class="card">
    <h2>📦 第一步：把旧 AI 记住你的事搬过来</h2>
    <p class="hint">不用一条一条重新写。把旧 AI 导出的文件拖进来，我们自动找出它记住的你的事，你勾选确认就行。</p>
    <div class="drop" id="dropZone">
      <span class="big-emoji">🧲</span>
      <b>把导出文件拖到这里，或者点这里选择文件</b>
      <span>支持 ChatGPT / Claude 的导出压缩包、conversations.json、AGENTS.md、普通文本文件</span>
    </div>
    <input type="file" id="fileInput" hidden>
    <details>
      <summary>导出文件在哪？点开看（30 秒搞定）</summary>
      <p class="hint" style="margin-top:10px">
        <b>ChatGPT：</b>打开设置 → 数据控制 → 导出数据，邮箱会收到下载链接，下载的压缩包直接拖进来。<br>
        <b>Claude：</b>打开设置 → 隐私 → 导出数据，同样把下载的压缩包拖进来。<br>
        <b>Codex：</b>把项目里的 AGENTS.md 或 MEMORY.md 拖进来。<br>
        🔒 文件只在你自己的电脑上处理，不会上传到任何地方。
      </p>
    </details>
    <details>
      <summary>没有导出文件？粘贴一段文字也行</summary>
      <div style="margin-top:10px">
        <textarea id="pasteText" class="out" placeholder="把旧 AI 记住你的事粘贴到这里，一行一条。"></textarea>
        <div class="row" style="margin-top:10px">
          <button class="secondary" id="pasteBtn">从这段文字里找记忆</button>
        </div>
      </div>
    </details>
    <div id="pendingBox" style="display:none; margin-top:18px">
      <h2 style="font-size:18px">✅ 第二步：勾选要搬走的记忆</h2>
      <p class="hint" id="pendingHint"></p>
      <div class="row" style="margin-bottom:12px">
        <button class="secondary" id="selectAll">全选</button>
        <button class="secondary" id="selectNone">全不选</button>
        <button id="confirmImport" class="big">把勾选的搬过来</button>
      </div>
      <div id="pendingList"></div>
    </div>
  </div>

  <details>
    <summary>✏️ 想自己补几条？点开手动添加（可选）</summary>
  <div class="card" style="margin-top:10px">
    <h2>✏️ 手动补几条你的事</h2>
    <p class="hint">想到什么写什么，一句话一条。不用写得正式，就像跟朋友介绍自己一样。</p>
    <div class="row">
      <input id="newContent" class="grow" placeholder="比如：我喜欢用简体中文交流">
    </div>
    <div class="chips" id="exampleChips"></div>
    <p class="hint" style="margin:14px 0 4px">这条属于哪一类？点一个就行：</p>
    <div class="cats" id="catBtns"></div>
    <p id="catHint"></p>
    <div class="row">
      <input id="newTags" class="grow" placeholder="给它贴个小标签，方便以后找（可不填）">
      <button id="addBtn" class="big">记下来</button>
    </div>
  </div>

  </details>

  <div class="card">
    <h2>📖 已经搬过来的记忆</h2>
    <p id="countLine">正在打开…</p>
    <div class="row">
      <input id="search" class="grow" placeholder="🔍 想找哪一条？打个词试试">
    </div>
    <div id="list"></div>
  </div>

  <div class="card">
    <h2>🚀 第三步：一键复制，粘贴给新 AI</h2>
    <p class="hint">先选你要搬去哪个 AI，然后点大按钮。复制好之后，打开那个 AI，把这段话粘贴发送，它就认识你了。</p>
    <div class="row" style="margin-bottom:14px">
      <label for="platform" style="font-size:16px">你要搬去哪个 AI？</label>
      <select id="platform">
        <option value="chatgpt">ChatGPT</option>
        <option value="claude">Claude</option>
        <option value="codex">Codex</option>
        <option value="generic">其他 AI</option>
      </select>
      <button id="copyPrompt" class="big">一键复制，粘贴给新 AI</button>
    </div>
    <textarea id="promptOut" class="out" readonly
      placeholder="点上面的大按钮，这里会出现打包好的话，同时会自动帮你复制好，你直接去粘贴就行。"></textarea>
    <div class="row" style="margin-top:14px">
      <button class="secondary" id="copyExport">复制成普通文本</button>
      <button class="secondary" id="downloadExport">保存成文件留底</button>
    </div>
  </div>

  <details>
    <summary>高级选项（一般用不到，点开看看）</summary>
    <div class="card" style="margin-top:10px">
      <p class="hint">你的记忆默认存在这台电脑的 my-memory 文件夹里，不用管它。如果你以前把记忆存在了别的地方，在下面填那个位置再点打开。</p>
      <div class="row">
        <input id="packPath" class="grow" value="./my-memory">
        <button class="secondary" id="openPack">打开这个位置</button>
      </div>
    </div>
  </details>
</div>
<div id="toast"></div>
<script>
let pack = null, entries = [], category = "preferences";
const $ = id => document.getElementById(id);
const CATS = [
  ["preferences", "我的偏好", "你喜欢什么、不喜欢什么。比如：回复简洁一点、喜欢像素风。"],
  ["profile", "关于我", "你是谁。比如：我叫小明，在上海，养了一只猫。"],
  ["facts", "我的情况", "关于你的事实。比如：时区是北京时间、用 Windows 电脑。"],
  ["projects", "我正在做的事", "你手头在忙的项目和目标，AI 能接着帮你推进。"],
  ["people", "我的人", "你身边重要的人，AI 聊起来不会认错。"],
  ["notes", "随手记", "不知道放哪类的，先放这里，以后也能用。"],
];
const EXAMPLES = [
  ["我喜欢用简体中文交流", "preferences"],
  ["我养了一只猫叫团团", "profile"],
  ["回复我的时候简洁直接一点", "preferences"],
  ["我正在做一个桌面宠物项目", "projects"],
];
function toast(msg){ const t=$("toast"); t.textContent=msg; t.classList.add("show");
  clearTimeout(t._h); t._h=setTimeout(()=>t.classList.remove("show"), 2400); }
// 星星背景
(function stars(){
  const sky = document.querySelector(".sky");
  for (let i=0;i<90;i++){
    const s=document.createElement("div"); s.className="star";
    const size=(Math.random()*2+1).toFixed(1);
    s.style.width=size+"px"; s.style.height=size+"px";
    s.style.left=(Math.random()*100)+"%"; s.style.top=(Math.random()*75)+"%";
    s.style.animationDelay=(Math.random()*3)+"s";
    sky.appendChild(s);
  }
})();
function renderCats(){
  const box=$("catBtns"); box.innerHTML="";
  CATS.forEach(([key,label,hint])=>{
    const b=document.createElement("button"); b.className="catbtn"+(key===category?" on":"");
    b.textContent=label;
    b.onclick=()=>{ category=key; renderCats(); };
    box.appendChild(b);
    if (key===category) $("catHint").textContent=hint;
  });
}
function fillExample(text, cat){
  $("newContent").value=text; category=cat; renderCats();
  $("newContent").focus(); window.scrollTo({top:0,behavior:"smooth"});
  toast("填好了，点「记下来」就行 👇");
}
function renderExamples(boxId){
  const box=$(boxId); box.innerHTML="";
  EXAMPLES.forEach(([text,cat])=>{
    const b=document.createElement("button"); b.className="chip";
    b.textContent="试试：" + text;
    b.onclick=()=>fillExample(text,cat);
    box.appendChild(b);
  });
}
async function api(path, body){
  const r = await fetch(path, body ? {method:"POST",
    headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)} : {});
  const data = await r.json();
  if (!r.ok) throw new Error(data.error || "出错了，再试一次");
  return data;
}
async function openPack(path, announce){
  try {
    const info = await api("/api/open", {path: path || "./my-memory"});
    pack = info.path;
    $("countLine").innerHTML = info.count
      ? "已经搬过来 <b>" + info.count + "</b> 条关于你的事 🎉"
      : "还没搬过，把旧 AI 的导出文件拖进来试试 👆";
    await refreshList();
    if (announce) toast("打开啦 ✅");
  } catch(e){ toast(e.message); }
}
async function refreshList(){
  if (!pack) return;
  const data = await api("/api/list?pack=" + encodeURIComponent(pack));
  entries = data.entries; renderList();
}
function renderList(){
  const q = $("search").value.trim().toLowerCase();
  const shown = entries.filter(e => !q ||
    e.content.toLowerCase().includes(q) ||
    (e.tags||[]).some(t => t.toLowerCase().includes(q)));
  const box = $("list"); box.innerHTML = "";
  if (!entries.length){
    box.innerHTML = '<div class="empty"><span class="big-emoji">🌱</span>' +
      '<p>还没有记忆，写下第一条吧</p>' +
      '<p class="small">不知道写什么？点一个例子，它会自动填到上面的框里：</p>' +
      '<div class="chips" id="emptyChips"></div></div>';
    renderExamples("emptyChips");
    return;
  }
  if (!shown.length){
    box.innerHTML = '<div class="empty"><span class="big-emoji">🔍</span>' +
      '<p>没找到相关的</p><p class="small">换个词试试，或者把搜索框清空看全部。</p></div>';
    return;
  }
  const labelOf = k => (CATS.find(c=>c[0]===k)||[k,k])[1];
  const order = CATS.map(c=>c[0]);
  const groups = {};
  shown.forEach(e => { (groups[e.category] = groups[e.category]||[]).push(e); });
  Object.keys(groups).sort((a,b)=>order.indexOf(a)-order.indexOf(b)).forEach(cat => {
    const h = document.createElement("div"); h.className="cat";
    h.textContent = labelOf(cat); box.appendChild(h);
    groups[cat].forEach(e => {
      const row = document.createElement("div"); row.className="entry";
      const text = document.createElement("div"); text.className="text";
      text.textContent = e.content;
      if (e.tags && e.tags.length){
        const tags = document.createElement("span"); tags.className="tags";
        tags.textContent = "  " + e.tags.map(t=>"#"+t).join(" ");
        text.appendChild(tags);
      }
      const del = document.createElement("button"); del.className="danger";
      del.textContent = "删掉这条";
      del.onclick = async () => {
        await api("/api/delete", {pack, id:e.id});
        toast("删掉啦 🗑️"); await openPack(pack);
      };
      row.appendChild(text); row.appendChild(del); box.appendChild(row);
    });
  });
}
$("openPack").onclick = () => openPack($("packPath").value.trim(), true);
$("search").oninput = renderList;
async function addMemory(){
  const content = $("newContent").value.trim();
  if (!content){ toast("先写一句话再点记下来哦 ✏️"); $("newContent").focus(); return; }
  const tags = $("newTags").value.split(/[,，]/).map(s=>s.trim()).filter(Boolean);
  try {
    const r = await api("/api/add", {pack, content, category, tags});
    toast(r.created ? "记下来啦 ✨" : "这条已经记过了，不用重复写");
    if (r.created){ $("newContent").value=""; $("newTags").value=""; }
    await openPack(pack);
  } catch(e){ toast(e.message); }
}
$("addBtn").onclick = addMemory;
$("newContent").addEventListener("keydown", e => { if (e.key==="Enter") addMemory(); });
async function copyText(text){
  try { await navigator.clipboard.writeText(text); }
  catch(e){
    const ta=document.createElement("textarea"); ta.value=text;
    document.body.appendChild(ta); ta.select();
    document.execCommand("copy"); ta.remove();
  }
}
$("copyPrompt").onclick = async () => {
  if (!entries.length){ toast("先写下几条你的事，再打包带走 🌱"); return; }
  try {
    const r = await api("/api/prompt?pack=" + encodeURIComponent(pack) +
                        "&platform=" + $("platform").value);
    $("promptOut").value = r.prompt;
    await copyText(r.prompt);
    toast("复制好啦 📋 打开新 AI，粘贴发送就行");
  } catch(e){ toast(e.message); }
};
$("copyExport").onclick = async () => {
  if (!entries.length){ toast("先写下几条你的事，再复制 🌱"); return; }
  const r = await api("/api/export?pack=" + encodeURIComponent(pack));
  $("promptOut").value = r.markdown;
  await copyText(r.markdown);
  toast("复制好啦 📋 粘贴给任何 AI 都行");
};
$("downloadExport").onclick = async () => {
  if (!entries.length){ toast("先写下几条你的事，再保存 🌱"); return; }
  const r = await api("/api/export?pack=" + encodeURIComponent(pack));
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([r.markdown], {type:"text/markdown"}));
  a.download = "我的记忆.md"; a.click();
  URL.revokeObjectURL(a.href);
  toast("保存好啦 💾 文件在你的下载文件夹里");
};

let pending = [];
function showPending(items){
  pending = items;
  const box = $("pendingBox"), list = $("pendingList");
  if (!items.length){
    box.style.display = "none";
    toast("没找到明确的记忆 😢 可以手动补几条，或换个导出文件试试");
    return;
  }
  box.style.display = "block";
  $("pendingHint").textContent = "找到 " + items.length +
    " 条。自动找的可能有不准的，你看看，不对的把勾去掉，再点「把勾选的搬过来」。";
  list.innerHTML = "";
  items.forEach((item, i) => {
    const label = document.createElement("label"); label.className = "pending";
    const check = document.createElement("input");
    check.type = "checkbox"; check.checked = true; check.dataset.index = i;
    const text = document.createElement("div"); text.className = "text";
    text.textContent = item.content;
    const src = document.createElement("div"); src.className = "src";
    src.textContent = "来自：" + item.source_label + (item.detail ? " · " + item.detail : "");
    text.appendChild(src);
    label.appendChild(check); label.appendChild(text);
    list.appendChild(label);
  });
  box.scrollIntoView({behavior:"smooth"});
  toast("找到 " + items.length + " 条记忆，勾选确认一下 ✅");
}
async function previewFile(file){
  toast("正在找它记住的你的事… 🔍");
  const buf = await file.arrayBuffer();
  let binary = ""; const bytes = new Uint8Array(buf);
  for (let i=0;i<bytes.length;i+=8192)
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i+8192));
  try {
    const r = await api("/api/import-preview",
      {filename: file.name, data_base64: btoa(binary)});
    showPending(r.candidates);
  } catch(e){ toast(e.message); }
}
const drop = $("dropZone");
drop.onclick = () => $("fileInput").click();
$("fileInput").onchange = e => { if (e.target.files[0]) previewFile(e.target.files[0]); };
["dragenter","dragover"].forEach(ev => drop.addEventListener(ev, e => {
  e.preventDefault(); drop.classList.add("over"); }));
["dragleave","drop"].forEach(ev => drop.addEventListener(ev, e => {
  e.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", e => {
  const file = e.dataTransfer.files[0];
  if (file) previewFile(file);
});
$("pasteBtn").onclick = async () => {
  const text = $("pasteText").value.trim();
  if (!text){ toast("先粘贴一段文字哦 📋"); return; }
  try {
    const r = await api("/api/import-preview", {text});
    showPending(r.candidates);
  } catch(e){ toast(e.message); }
};
$("selectAll").onclick = () =>
  document.querySelectorAll("#pendingList input").forEach(c => c.checked = true);
$("selectNone").onclick = () =>
  document.querySelectorAll("#pendingList input").forEach(c => c.checked = false);
$("confirmImport").onclick = async () => {
  const chosen = [...document.querySelectorAll("#pendingList input:checked")]
    .map(c => pending[Number(c.dataset.index)]);
  if (!chosen.length){ toast("先勾选几条要搬的记忆哦 ✅"); return; }
  try {
    const r = await api("/api/import-confirm", {pack, items: chosen});
    toast("搬过来啦 🎉 新加 " + r.created + " 条" +
          (r.skipped ? "，重复的 " + r.skipped + " 条跳过了" : ""));
    $("pendingBox").style.display = "none"; pending = [];
    await openPack(pack);
  } catch(e){ toast(e.message); }
};
renderCats();
renderExamples("exampleChips");
openPack();
</script>
</body>
</html>
"""


def open_or_init(path: str) -> dict:
    """打开记忆包；不存在或为空目录则自动 init。"""
    pack = Path(path or "./my-memory")
    if not (pack / "manifest.json").is_file():
        init_pack(pack)
    return pack_info(pack)


def make_handler():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, code, body: bytes, content_type: str):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode(),
                       "application/json; charset=utf-8")

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            if not length:
                return {}
            return json.loads(self.rfile.read(length).decode("utf-8"))

        def do_GET(self):
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query)
            try:
                if parsed.path == "/":
                    self._send(200, PAGE.encode(), "text/html; charset=utf-8")
                elif parsed.path == "/api/list":
                    pack = query.get("pack", [""])[0]
                    self._json({"entries": list_memories(pack)})
                elif parsed.path == "/api/export":
                    pack = query.get("pack", [""])[0]
                    self._json({"markdown": export_markdown(pack)})
                elif parsed.path == "/api/prompt":
                    pack = query.get("pack", [""])[0]
                    platform = query.get("platform", ["generic"])[0]
                    self._json({"prompt": import_prompt(pack, platform=platform)})
                else:
                    self._send(404, b"not found", "text/plain")
            except MemoryPortError as exc:
                self._json({"error": str(exc)}, code=400)

        def do_POST(self):
            parsed = urlparse(self.path)
            try:
                body = self._body()
                if parsed.path == "/api/open":
                    self._json(open_or_init(body.get("path", "./my-memory")))
                elif parsed.path == "/api/add":
                    entry, created = add_memory(
                        body["pack"], body.get("content", ""),
                        category=body.get("category", "facts"),
                        tags=body.get("tags") or [],
                    )
                    self._json({"entry": entry, "created": created})
                elif parsed.path == "/api/import-preview":
                    if body.get("text"):
                        candidates = parse_text(body["text"])
                    else:
                        raw = base64.b64decode(body.get("data_base64", ""))
                        candidates = parse_bytes(raw, filename=body.get("filename", ""))
                    self._json({"candidates": candidates})
                elif parsed.path == "/api/import-confirm":
                    created, skipped = import_candidates(
                        body["pack"], body.get("items") or [])
                    self._json({"created": created, "skipped": skipped})
                elif parsed.path == "/api/delete":
                    deleted = delete_memory(body["pack"], body.get("id", ""))
                    self._json({"deleted": deleted})
                else:
                    self._send(404, b"not found", "text/plain")
            except MemoryPortError as exc:
                self._json({"error": str(exc)}, code=400)
            except (KeyError, ValueError) as exc:
                self._json({"error": f"请求参数有误：{exc}"}, code=400)

    return Handler


def serve(host: str = "127.0.0.1", port: int = 8766) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), make_handler())
