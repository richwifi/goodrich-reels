// 정보 카드뉴스: 주제 → 표지·내용·마지막 장 카드(1080x1350) → 음성 릴스(선택)
import { $, toast, store, saveFiles, copyText, dateStamp, roundRect, wrapText, drawCover, loadImage, ensureFonts, lint, forSpeech } from "./common.js";
import { record, extOf } from "./recorder.js";

const CW = 1080, CH = 1350;
const THEMES = [
  { id: "goldblack", name: "골드블랙", bg: "#14110B", panel: "#1E1A12", text: "#FFFFFF", sub: "#F3E3B5", accent: "#D4A537", muted: "#B9B2A2" },
  { id: "cream", name: "크림골드", bg: "#FBF6EA", panel: "#FFFFFF", text: "#1D1A14", sub: "#5A4E35", accent: "#B8892A", muted: "#8A7F6A" },
  { id: "navy", name: "네이비", bg: "#0F1B2D", panel: "#172840", text: "#FFFFFF", sub: "#D9E3F2", accent: "#E8C26A", muted: "#9AA9BF" },
  { id: "mint", name: "민트", bg: "#EEF8F4", panel: "#FFFFFF", text: "#13302A", sub: "#2E5A50", accent: "#1F8A70", muted: "#6B8A82" },
];
const FONTS = [
  { id: "Noto Sans KR", name: "기본 고딕" },
  { id: "Gothic A1", name: "깔끔 고딕" },
  { id: "Gowun Dodum", name: "부드러운" },
  { id: "Black Han Sans", name: "굵은 제목" },
  { id: "Jua", name: "동글동글" },
];

let CFG, USER, TOPICS = [], current = null;
let photos = [];          // 표지부터 차례로 쓰는 사진(Image)
let rendered = [];        // [{canvas, blob}]
let reelBlob = null;
let viewIdx = 0;

const st = {
  theme: () => THEMES.find((t) => t.id === store.get("cardTheme", "goldblack")) || THEMES[0],
  font: () => store.get("cardFont", "Noto Sans KR"),
};

// ── 입력 칸 ──
function cardInputs() {
  return [...document.querySelectorAll("#cCards .cardin")].map((el) => ({
    title: el.querySelector(".t").value.trim(),
    body: el.querySelector(".b").value.trim(),
  }));
}
function renderCardInputs(cards) {
  const box = $("#cCards");
  box.innerHTML = "";
  cards.forEach((c, i) => {
    const el = document.createElement("div");
    el.className = "cardin";
    el.innerHTML = `<div class="hd"><span>내용 카드 ${i + 1}</span><button class="btn ghost small rm">빼기</button></div>
      <label class="lbl">카드 제목</label><input class="input t" maxlength="22">
      <label class="lbl">카드 내용</label><textarea class="input b" rows="3" maxlength="120"></textarea>`;
    el.querySelector(".t").value = c.title || "";
    el.querySelector(".b").value = c.body || "";
    el.querySelector(".rm").onclick = () => {
      const cur = cardInputs();
      if (cur.length <= 2) return toast("내용 카드는 2장 이상이어야 합니다");
      cur.splice(i, 1); renderCardInputs(cur); onEdited();
    };
    el.querySelectorAll("input,textarea").forEach((x) => x.oninput = onEdited);
    box.appendChild(el);
  });
  $("#cAdd").disabled = cards.length >= 6;
}

function lastCardText() {
  const intro = $("#cIntro").value.trim() || "가입보다 정리를 먼저 도와드립니다.\n궁금한 점은 편하게 물어보세요.";
  const contact = $("#cContact").value.trim() || "프로필 링크 또는 DM";
  return { intro, contact };
}

function buildScript() {
  const cards = cardInputs();
  const hook = $("#cHook").value.trim(), title = $("#cTitle").value.replace(/\n/g, " ").trim();
  const paras = [`${hook ? hook + ". " : ""}${title}.`];
  cards.forEach((c) => paras.push(`${c.title}. ${c.body}`));
  paras.push(`${CFG.branch} 설계사 ${USER.name}입니다. 궁금한 점은 프로필 링크나 디엠으로 편하게 물어보세요.`);
  return paras.join("\n\n");
}

function buildCaption() {
  const t = current || {};
  const title = $("#cTitle").value.replace(/\n/g, " ").trim();
  const cards = cardInputs();
  return [
    title,
    "",
    t.caption || "",
    "",
    ...cards.map((c) => `✔ ${c.title}`),
    "",
    `${CFG.branch} 설계사 ${USER.name}`,
    "궁금한 점은 프로필 링크 또는 DM으로 물어보세요.",
    `※ ${CFG.card_disclaimer}`,
    "",
    [...(t.hashtags || ["#보험정보"]), "#보험설계사", "#굿리치"].join(" "),
  ].join("\n").replace(/\n{3,}/g, "\n\n").trim();
}

function onEdited() {
  rendered = []; $("#cOut").innerHTML = ""; $("#cBig").hidden = true; $("#cReelBox").hidden = true;
  updateLint(); updateSave();
}

function allTexts() {
  const t = [["훅", $("#cHook").value], ["표지 제목", $("#cTitle").value], ["표지 설명", $("#cSub").value],
    ["내 소개", $("#cIntro").value], ["연락 방법", $("#cContact").value]];
  cardInputs().forEach((c, i) => { t.push([`카드${i + 1} 제목`, c.title]); t.push([`카드${i + 1} 내용`, c.body]); });
  return t;
}

function updateLint() {
  const { block, warn } = lint(allTexts());
  const box = $("#cLint");
  if (!block.length && !warn.length) { box.classList.add("hidden"); $("#cMake").disabled = false; return { block, warn }; }
  box.classList.remove("hidden");
  box.innerHTML = (block.length ? `<div class="b"><b>고쳐야 만들 수 있습니다</b><br>${block.join("<br>")}</div>` : "") +
    (warn.length ? `<div class="w"><b>숫자 확인</b> — 보험료·환급률·금액을 장담하는 표현이 아닌지 확인하세요<br>${warn.join("<br>")}</div>` : "");
  $("#cMake").disabled = block.length > 0;
  return { block, warn };
}

function fill(topic) {
  current = topic;
  document.querySelectorAll(".topic").forEach((b) => b.classList.toggle("on", b.dataset.id === topic.id));
  $("#cHook").value = topic.hook || "";
  $("#cTitle").value = topic.cover_title || topic.title;
  $("#cSub").value = topic.cover_sub || "";
  renderCardInputs(topic.cards);
  $("#cCaption").value = "";
  onEdited();
  toast("주제를 채웠습니다. 고칠 곳만 고치세요");
}

function renderTopics(q = "") {
  const box = $("#cTopics");
  const qq = q.trim();
  const list = TOPICS.filter((t) => !qq || t.title.includes(qq) || (t.tags || []).some((g) => g.includes(qq) || qq.includes(g)));
  box.innerHTML = list.length ? "" : `<p class="small muted">찾는 주제가 없습니다. 아래 칸에 직접 써서 만들 수 있습니다.</p>`;
  list.forEach((t) => {
    const b = document.createElement("button");
    b.className = "topic" + (current?.id === t.id ? " on" : "");
    b.dataset.id = t.id;
    b.textContent = t.title;
    b.onclick = () => fill(t);
    box.appendChild(b);
  });
}

// ── 카드 그리기 ──
function footer(ctx, th, font, page, total) {
  ctx.fillStyle = th.muted; ctx.font = `500 28px '${font}'`;
  ctx.fillText(`${CFG.branch} · ${USER.name}`, 80, CH - 70);
  const p = `${page} / ${total}`;
  ctx.fillText(p, CW - 80 - ctx.measureText(p).width, CH - 70);
}

function photoArea(ctx, img, th, h) {
  drawCover(ctx, img, 0, 0, CW, h, 1, 0.35);
  const g = ctx.createLinearGradient(0, h * 0.45, 0, h);
  g.addColorStop(0, th.bg + "00"); g.addColorStop(1, th.bg);
  ctx.fillStyle = g; ctx.fillRect(0, 0, CW, h);
}

function drawCoverCard(ctx, th, font, total) {
  ctx.fillStyle = th.bg; ctx.fillRect(0, 0, CW, CH);
  const img = photos[0];
  let top = 380;
  if (img) { photoArea(ctx, img, th, 760); top = 560; }
  const hook = $("#cHook").value.trim();
  if (hook) {
    ctx.font = `900 52px '${font}'`;
    const w = ctx.measureText(hook).width;
    ctx.fillStyle = th.accent; roundRect(ctx, 80, top - 70, w + 56, 88, 20); ctx.fill();
    ctx.fillStyle = th.bg === "#FBF6EA" || th.bg === "#EEF8F4" ? "#FFFFFF" : th.bg;
    ctx.fillText(hook, 108, top - 8);
    top += 70;
  }
  ctx.fillStyle = th.text; ctx.font = `900 96px '${font}'`;
  const lines = wrapText(ctx, $("#cTitle").value.trim(), CW - 160).slice(0, 4);
  lines.forEach((l, i) => ctx.fillText(l, 80, top + 90 + i * 118));
  let y = top + 90 + lines.length * 118;
  const sub = $("#cSub").value.trim();
  if (sub) {
    ctx.fillStyle = th.sub; ctx.font = `500 44px '${font}'`;
    wrapText(ctx, sub, CW - 160).slice(0, 2).forEach((l, i) => ctx.fillText(l, 80, y + 10 + i * 60));
  }
  ctx.fillStyle = th.accent; ctx.font = `900 26px '${font}'`; ctx.fillText(CFG.brand_line, 80, 100);
  footer(ctx, th, font, 1, total);
}

function drawContentCard(ctx, th, font, c, i, total) {
  ctx.fillStyle = th.bg; ctx.fillRect(0, 0, CW, CH);
  const img = photos[i + 1];
  let top = 200;
  if (img) { photoArea(ctx, img, th, 600); top = 560; }
  ctx.fillStyle = th.accent; ctx.font = `900 120px '${font}'`;
  ctx.fillText(String(i + 1).padStart(2, "0"), 80, top);
  ctx.fillStyle = th.text; ctx.font = `900 72px '${font}'`;
  const tl = wrapText(ctx, c.title, CW - 160).slice(0, 2);
  tl.forEach((l, k) => ctx.fillText(l, 80, top + 110 + k * 90));
  let y = top + 110 + tl.length * 90 + 30;
  ctx.fillStyle = th.accent; ctx.fillRect(80, y - 20, 90, 8);
  ctx.fillStyle = th.sub; ctx.font = `500 46px '${font}'`;
  const bl = wrapText(ctx, c.body, CW - 160);
  const maxLines = Math.floor((CH - 160 - y) / 68);
  bl.slice(0, maxLines).forEach((l, k) => ctx.fillText(l, 80, y + 50 + k * 68));
  footer(ctx, th, font, i + 2, total);
  return bl.length > maxLines;
}

function drawLastCard(ctx, th, font, total) {
  ctx.fillStyle = th.bg; ctx.fillRect(0, 0, CW, CH);
  const { intro, contact } = lastCardText();
  ctx.fillStyle = th.accent; ctx.font = `900 30px '${font}'`; ctx.fillText(CFG.brand_line, 80, 260);
  ctx.fillStyle = th.text; ctx.font = `900 76px '${font}'`; ctx.fillText(CFG.branch, 80, 360);
  ctx.font = `700 60px '${font}'`; ctx.fillText(`설계사 ${USER.name}`, 80, 460);
  ctx.fillStyle = th.accent; ctx.fillRect(80, 510, 90, 8);
  ctx.fillStyle = th.sub; ctx.font = `500 44px '${font}'`;
  const il = intro.split("\n").slice(0, 3).flatMap((l) => wrapText(ctx, l, CW - 160)).slice(0, 5);
  il.forEach((l, i) => ctx.fillText(l, 80, 600 + i * 64));
  let y = 600 + il.length * 64 + 50;
  ctx.font = `700 40px '${font}'`;
  const cw = ctx.measureText(contact).width;
  ctx.fillStyle = th.accent; roundRect(ctx, 80, y, cw + 64, 84, 42); ctx.fill();
  ctx.fillStyle = th.bg === "#FBF6EA" || th.bg === "#EEF8F4" ? "#FFFFFF" : th.bg; ctx.fillText(contact, 112, y + 56);
  ctx.fillStyle = th.muted; ctx.font = `500 26px '${font}'`;
  wrapText(ctx, "※ " + CFG.card_disclaimer, CW - 160).forEach((l, i) => ctx.fillText(l, 80, CH - 200 + i * 36));
  ctx.fillText(`${CFG.instagram} · ${CFG.region}`, 80, CH - 120);
  footer(ctx, th, font, total, total);
}

async function makeCards() {
  const { block } = updateLint();
  if (block.length) return toast("빨간 표시를 먼저 고쳐 주세요");
  const cards = cardInputs().filter((c) => c.title || c.body);
  if (!$("#cTitle").value.trim()) return toast("표지 제목을 넣어 주세요");
  if (cards.length < 2) return toast("내용 카드를 2장 이상 채워 주세요");
  store.set("cardIntro", $("#cIntro").value); store.set("cardContact", $("#cContact").value);
  const th = st.theme(), font = st.font();
  await ensureFonts([font, "Noto Sans KR"]);
  const total = cards.length + 2;
  rendered = [];
  let overflow = false;
  for (let p = 0; p < total; p++) {
    const cv = document.createElement("canvas"); cv.width = CW; cv.height = CH;
    const ctx = cv.getContext("2d");
    if (p === 0) drawCoverCard(ctx, th, font, total);
    else if (p === total - 1) drawLastCard(ctx, th, font, total);
    else overflow = drawContentCard(ctx, th, font, cards[p - 1], p - 1, total) || overflow;
    const blob = await new Promise((r) => cv.toBlob(r, "image/png"));
    rendered.push({ canvas: cv, blob, url: URL.createObjectURL(blob) });
  }
  $("#cOut").innerHTML = "";
  rendered.forEach((r, i) => {
    const im = document.createElement("img"); im.src = r.url; im.alt = `${i + 1}장`;
    im.onclick = () => openViewer(i);
    $("#cOut").appendChild(im);
  });
  $("#cBig").hidden = false;
  $("#cReelBox").hidden = false;
  $("#cScript").value = buildScript();
  $("#cCaption").value = buildCaption();
  updateSave();
  toast(overflow ? "글이 길어 잘린 카드가 있습니다. 내용을 줄여 주세요" : `카드 ${total}장을 만들었습니다`);
}

// ── 크게 보기 ──
function openViewer(i) {
  viewIdx = i;
  $("#viewer").classList.remove("hidden");
  showView();
}
function showView() {
  $("#viewerImg").src = rendered[viewIdx].url;
  $("#vwNum").textContent = `${viewIdx + 1} / ${rendered.length}`;
}

// ── 게시 전 확인 ──
function renderChecks() {
  const box = $("#cChecks");
  box.innerHTML = CFG.card_checks.map((c, i) => `<label class="chk"><input type="checkbox" data-c="${i}"><span>${c}</span></label>`).join("");
  box.querySelectorAll("input").forEach((x) => x.onchange = updateSave);
}
function checksOk() { return $("#cChecks").querySelectorAll("input:not(:checked)").length === 0; }
function updateSave() {
  $("#cSave").disabled = !(rendered.length && checksOk());
  $("#cReelSave").disabled = !(reelBlob && checksOk());
}

// ── 음성 릴스 ──
function voiceId() {
  const v = document.querySelector('input[name="voice"]:checked').value;
  if (v === "custom") return $("#vVoiceId").value.trim();
  return CFG.voices[v];
}

async function tts(text, key, voice) {
  const r = await fetch(`https://api.elevenlabs.io/v1/text-to-speech/${encodeURIComponent(voice)}?output_format=mp3_44100_128`, {
    method: "POST",
    headers: { "xi-api-key": key, "Content-Type": "application/json", Accept: "audio/mpeg" },
    body: JSON.stringify({ text, model_id: CFG.eleven_model, voice_settings: { stability: 0.5, similarity_boost: 0.75, speed: CFG.eleven_speed } }),
  });
  if (!r.ok) {
    let msg = `HTTP ${r.status}`;
    try { const j = await r.json(); msg = j.detail?.message || j.detail?.status || msg; } catch { /* 무시 */ }
    throw new Error("일레븐랩스 오류: " + msg);
  }
  return r.arrayBuffer();
}

async function makeReel() {
  if (!rendered.length) return toast("카드뉴스를 먼저 만들어 주세요");
  const key = store.get("elKey", "");
  if (!key) return toast("운영자 음성 설정에서 일레븐랩스 API 키를 먼저 저장해 주세요");
  const voice = voiceId();
  if (!voice) return toast("음성 ID를 넣어 주세요");
  const paras = $("#cScript").value.split(/\n\s*\n/).map((s) => s.trim()).filter(Boolean);
  if (paras.length !== rendered.length) return toast(`대본 문단(${paras.length})과 카드 장수(${rendered.length})가 같아야 합니다`);
  const { block } = lint(paras.map((p, i) => [`대본${i + 1}`, p]));
  if (block.length) return toast("대본에 쓰면 안 되는 표현이 있습니다: " + block[0]);

  const btn = $("#cReelMake"), prog = $("#cProg"), bar = prog.firstElementChild;
  btn.disabled = true; prog.classList.remove("hidden");
  try {
    const ac = new AudioContext();
    const bufs = [];
    for (let i = 0; i < paras.length; i++) {
      btn.textContent = `음성 만드는 중… ${i + 1}/${paras.length}`;
      bar.style.width = Math.round((i / paras.length) * 30) + "%";
      const raw = await tts(forSpeech(paras[i]), key, voice);
      bufs.push(await ac.decodeAudioData(raw));
    }
    await ac.close();
    const GAP = 0.4;
    const plan = [];
    let t = 0;
    bufs.forEach((b, i) => { plan.push({ i, start: t, end: t + b.duration + GAP }); t += b.duration + GAP; });
    const total = t + 0.3;
    const W = 1080, H = 1920;
    const cv = document.createElement("canvas"); cv.width = W; cv.height = H;
    const ctx = cv.getContext("2d");
    const th = st.theme(), font = st.font();
    btn.textContent = "영상 만드는 중… 화면을 켜 두세요";
    reelBlob = await record({
      canvas: cv, duration: total,
      audio: plan.map((p) => ({ buffer: bufs[p.i], at: p.start })),
      onProgress: (p) => { bar.style.width = Math.round(30 + p * 70) + "%"; },
      draw: (tt) => {
        const s = plan.find((p) => tt >= p.start && tt < p.end) || plan[plan.length - 1];
        ctx.fillStyle = th.bg; ctx.fillRect(0, 0, W, H);
        ctx.fillStyle = th.accent; ctx.font = `900 34px '${font}'`; ctx.fillText(CFG.brand_line, 80, 200);
        ctx.fillStyle = th.text; ctx.font = `700 40px '${font}'`; ctx.fillText(`${CFG.branch} · ${USER.name}`, 80, 256);
        const k = Math.min(1, (tt - s.start) / 0.35);
        ctx.globalAlpha = k;
        ctx.drawImage(rendered[s.i].canvas, 0, 300, CW, CH);
        ctx.globalAlpha = 1;
        // 진행 막대
        ctx.fillStyle = th.muted + "55"; ctx.fillRect(80, 1720, W - 160, 8);
        ctx.fillStyle = th.accent; ctx.fillRect(80, 1720, (W - 160) * Math.min(1, tt / total), 8);
      },
    });
    const v = $("#cReelOut");
    v.src = URL.createObjectURL(reelBlob); v.hidden = false;
    $("#cReelSave").hidden = false;
    updateSave();
    toast(`릴스 완성! ${Math.round(total)}초`);
  } catch (e) {
    console.error(e);
    toast(e.message || "영상 제작에 실패했습니다", 5000);
  } finally {
    btn.disabled = false; btn.textContent = "릴스 영상 만들기";
    setTimeout(() => prog.classList.add("hidden"), 800);
  }
}

export async function initCards(cfg, user, topics) {
  CFG = cfg; USER = user; TOPICS = topics.topics || [];
  renderTopics();
  $("#cSearch").oninput = (e) => renderTopics(e.target.value);
  renderCardInputs([{ title: "", body: "" }, { title: "", body: "" }]);
  ["#cHook", "#cTitle", "#cSub", "#cIntro", "#cContact"].forEach((s) => $(s).oninput = onEdited);
  $("#cIntro").value = store.get("cardIntro", "");
  $("#cContact").value = store.get("cardContact", "");
  $("#cAdd").onclick = () => { const c = cardInputs(); if (c.length >= 6) return; c.push({ title: "", body: "" }); renderCardInputs(c); onEdited(); };

  $("#themeRow").innerHTML = THEMES.map((t) => `<button class="swatch" title="${t.name}" data-id="${t.id}" style="background:linear-gradient(135deg,${t.bg} 55%,${t.accent} 55%)"></button>`).join("");
  const markTheme = () => document.querySelectorAll(".swatch").forEach((b) => b.classList.toggle("on", b.dataset.id === st.theme().id));
  document.querySelectorAll(".swatch").forEach((b) => b.onclick = () => { store.set("cardTheme", b.dataset.id); markTheme(); onEdited(); });
  markTheme();
  $("#fontRow").innerHTML = FONTS.map((f) => `<button class="fontbtn" data-id="${f.id}" style="font-family:'${f.id}'">${f.name}</button>`).join("");
  const markFont = () => document.querySelectorAll(".fontbtn").forEach((b) => b.classList.toggle("on", b.dataset.id === st.font()));
  document.querySelectorAll(".fontbtn").forEach((b) => b.onclick = () => { store.set("cardFont", b.dataset.id); markFont(); onEdited(); });
  markFont();

  $("#cPhotos").onchange = async (e) => {
    const fs = [...e.target.files].slice(0, 7);
    photos = [];
    for (const f of fs) { try { photos.push(await loadImage(URL.createObjectURL(f))); } catch { toast("읽지 못한 사진이 있습니다"); } }
    $("#cPhotoList").innerHTML = photos.map((p) => `<img src="${p.src}" alt="">`).join("");
    $("#cPhotoClear").hidden = !photos.length;
    e.target.value = "";
    onEdited();
  };
  $("#cPhotoClear").onclick = () => { photos = []; $("#cPhotoList").innerHTML = ""; $("#cPhotoClear").hidden = true; onEdited(); };

  $("#cMake").onclick = makeCards;
  $("#cBig").onclick = () => openViewer(0);
  $("#vwPrev").onclick = () => { viewIdx = (viewIdx - 1 + rendered.length) % rendered.length; showView(); };
  $("#vwNext").onclick = () => { viewIdx = (viewIdx + 1) % rendered.length; showView(); };
  $("#vwClose").onclick = () => $("#viewer").classList.add("hidden");

  renderChecks();
  $("#cSave").onclick = async () => {
    const files = rendered.map((r, i) => new File([r.blob], `gold_card_${dateStamp()}_${String(i + 1).padStart(2, "0")}.png`, { type: "image/png" }));
    await copyText($("#cCaption").value);
    const r = await saveFiles(files);
    if (r !== "cancel") toast("저장했습니다. 게시 문구는 복사해 두었습니다");
  };
  $("#cCopy").onclick = async () => { await copyText($("#cCaption").value); toast("복사했습니다"); };
  $("#cReset").onclick = () => { current = null; photos = []; $("#cPhotoList").innerHTML = ""; ["#cHook", "#cTitle", "#cSub", "#cCaption", "#cScript"].forEach((s) => $(s).value = ""); renderCardInputs([{ title: "", body: "" }, { title: "", body: "" }]); renderTopics(); onEdited(); window.scrollTo({ top: 0, behavior: "smooth" }); };

  // 음성
  document.querySelectorAll('input[name="voice"]').forEach((r) => r.onchange = () => { $("#vVoiceId").hidden = r.value !== "custom" || !r.checked; });
  const keyState = () => { $("#elState").textContent = store.get("elKey") ? "이 기기에 키가 저장되어 있습니다" : "저장된 키 없음"; };
  keyState();
  $("#elSave").onclick = () => { const k = $("#elKey").value.trim(); if (!k.startsWith("sk_")) return toast("sk_ 로 시작하는 키를 넣어 주세요"); store.set("elKey", k); $("#elKey").value = ""; keyState(); toast("저장했습니다"); };
  $("#elDel").onclick = () => { store.del("elKey"); keyState(); toast("지웠습니다"); };
  $("#cReelMake").onclick = makeReel;
  $("#cReelSave").onclick = async () => {
    if (!reelBlob) return;
    await copyText($("#cCaption").value);
    const r = await saveFiles([new File([reelBlob], `gold_cardreel_${dateStamp()}.${extOf(reelBlob)}`, { type: reelBlob.type })]);
    if (r !== "cancel") toast("저장했습니다. 게시 문구는 복사해 두었습니다");
  };
  updateLint();
}
