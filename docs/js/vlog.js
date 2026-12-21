// 하루 브이로그: 사진·영상 → 시간순 자막 릴스
import { $, toast, store, saveFiles, copyText, dateStamp, roundRect, wrapText, drawCover, loadImage, lint } from "./common.js";
import { makeMusic, fitFileMusic } from "./music.js";
import { record, extOf } from "./recorder.js";

const W = 720, H = 1280;
const SCENE = 4, TITLE = 2.6, OUTRO = 3.2, FADE = 0.3;

let CFG, USER, items = [], outBlob = null, previewAudio = null;

function fmtTime(d) {
  if (!d) return "";
  const h = d.getHours(), m = String(d.getMinutes()).padStart(2, "0");
  return `${h < 12 ? "오전" : "오후"} ${((h + 11) % 12) + 1}:${m}`;
}
function fmtDate(d) {
  const w = "일월화수목금토"[d.getDay()];
  return `${d.getMonth() + 1}월 ${d.getDate()}일 (${w})`;
}

async function readTime(file) {
  if (file.type.startsWith("image/") && window.exifr) {
    try {
      const x = await window.exifr.parse(file);
      const d = x?.DateTimeOriginal || x?.CreateDate;
      if (d instanceof Date && !isNaN(d)) return d;
    } catch { /* 무시 */ }
  }
  return new Date(file.lastModified || Date.now());
}

async function loadMedia(file) {
  const url = URL.createObjectURL(file);
  if (file.type.startsWith("video/")) {
    const v = document.createElement("video");
    v.src = url; v.muted = true; v.playsInline = true; v.preload = "auto"; v.crossOrigin = "anonymous";
    await new Promise((res, rej) => { v.onloadeddata = res; v.onerror = () => rej(new Error("영상을 읽지 못했습니다")); });
    return { kind: "video", el: v, url };
  }
  const im = await loadImage(url);
  return { kind: "image", el: im, url };
}

function renderList() {
  const box = $("#vList");
  box.innerHTML = "";
  items.forEach((it, i) => {
    const row = document.createElement("div");
    row.className = "vitem";
    const th = it.kind === "video" ? `<video class="th" src="${it.url}" muted playsinline></video>` : `<img class="th" src="${it.url}" alt="">`;
    row.innerHTML = `${th}
      <div class="meta">
        <div class="time">${fmtTime(it.time)}${it.kind === "video" ? " · 영상" : ""}</div>
        <div class="chips">${CFG.activities.map((a) => `<button class="chip${it.caption === a ? " on" : ""}" data-a="${a}">${a}</button>`).join("")}</div>
        <input class="input cap" maxlength="24" placeholder="자막 직접 쓰기 (비우면 시각만)" value="${(it.caption || "").replace(/"/g, "&quot;")}">
        <div class="ctl"><button class="btn ghost up">↑</button><button class="btn ghost down">↓</button><button class="btn ghost del">빼기</button></div>
      </div>`;
    row.querySelectorAll(".chip").forEach((c) => c.onclick = () => { it.caption = c.dataset.a; renderList(); });
    row.querySelector(".cap").oninput = (e) => { it.caption = e.target.value; };
    row.querySelector(".up").onclick = () => { if (i > 0) { [items[i - 1], items[i]] = [items[i], items[i - 1]]; renderList(); } };
    row.querySelector(".down").onclick = () => { if (i < items.length - 1) { [items[i + 1], items[i]] = [items[i], items[i + 1]]; renderList(); } };
    row.querySelector(".del").onclick = () => { items.splice(i, 1); renderList(); };
    box.appendChild(row);
  });
  $("#vStep2").hidden = items.length === 0;
}

async function onFiles(files) {
  const added = [];
  let bad = 0;
  for (const f of files) {
    try {
      const m = await loadMedia(f);
      added.push({ file: f, ...m, time: await readTime(f), caption: "" });
    } catch { bad++; }
  }
  if (bad) toast(`${bad}개는 읽지 못했습니다 (아이폰 HEIC는 사파리에서 열어 주세요)`);
  items = items.concat(added).sort((a, b) => a.time - b.time);
  if (items.length > 20) { items = items.slice(0, 20); toast("한 번에 20장까지만 씁니다"); }
  renderList();
}

function bgmChoice() { return document.querySelector('input[name="bgm"]:checked').value; }

async function getMusic(seconds) {
  const c = bgmChoice();
  if (c === "none") return null;
  if (c === "file") {
    const f = $("#bgmFile").files[0];
    if (!f) { toast("음악 파일을 골라 주세요"); throw new Error("no file"); }
    const ac = new AudioContext();
    try { return await fitFileMusic(f, seconds, ac); } finally { ac.close(); }
  }
  return makeMusic(c, seconds);
}

function drawScene(ctx, t, plan) {
  const C = CFG.colors;
  ctx.fillStyle = C.bg; ctx.fillRect(0, 0, W, H);
  let s = plan.find((p) => t >= p.start && t < p.end) || plan[plan.length - 1];
  const lt = t - s.start;
  const dur = s.end - s.start;

  if (s.type === "title") {
    const bgEl = items[0]?.el;
    if (bgEl) { ctx.save(); ctx.filter = "blur(14px) brightness(0.45)"; drawCover(ctx, bgEl, -40, -40, W + 80, H + 80, 1.05); ctx.restore(); }
    ctx.fillStyle = "rgba(10,8,4,0.35)"; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = C.primary; ctx.font = "900 26px 'Noto Sans KR'"; ctx.fillText(fmtDate(items[0]?.time || new Date()), 56, 470);
    ctx.fillRect(56, 492, 80, 6);
    ctx.fillStyle = C.text; ctx.font = "900 64px 'Noto Sans KR'";
    const lines = wrapText(ctx, plan.title || "설계사의 하루", W - 112);
    lines.forEach((l, i) => ctx.fillText(l, 56, 580 + i * 80));
    ctx.fillStyle = C.accent; ctx.font = "500 28px 'Noto Sans KR'";
    ctx.fillText(`${CFG.branch} · ${USER.name}`, 56, 600 + lines.length * 80);
  } else if (s.type === "media") {
    const it = s.item;
    const z = 1 + 0.06 * (lt / dur);
    if (it.kind === "video") {
      const v = it.el;
      if (!s.started) { s.started = true; try { v.currentTime = 0; v.play(); } catch { /* 무시 */ } }
    }
    drawCover(ctx, it.el, 0, 0, W, H, z, 0.45);
    const g = ctx.createLinearGradient(0, H * 0.55, 0, H);
    g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(1, "rgba(0,0,0,0.72)");
    ctx.fillStyle = g; ctx.fillRect(0, H * 0.55, W, H * 0.45);
    // 시각
    const tm = fmtTime(it.time);
    if (tm) {
      ctx.font = "900 30px 'Noto Sans KR'";
      const tw = ctx.measureText(tm).width;
      ctx.fillStyle = "rgba(20,17,11,0.78)"; roundRect(ctx, 40, 120, tw + 40, 56, 28); ctx.fill();
      ctx.fillStyle = C.primary; ctx.fillText(tm, 60, 159);
    }
    // 자막
    if (it.caption) {
      ctx.font = "900 46px 'Noto Sans KR'";
      const lines = wrapText(ctx, it.caption, W - 120);
      const y0 = H - 330 - (lines.length - 1) * 58;
      lines.forEach((l, i) => {
        ctx.lineWidth = 8; ctx.strokeStyle = "rgba(0,0,0,0.55)"; ctx.strokeText(l, 56, y0 + i * 58);
        ctx.fillStyle = "#fff"; ctx.fillText(l, 56, y0 + i * 58);
      });
    }
    ctx.fillStyle = "rgba(255,255,255,0.8)"; ctx.font = "500 22px 'Noto Sans KR'";
    ctx.fillText(`${CFG.branch} · ${USER.name}`, 56, H - 250);
    // 진행 표시
    ctx.fillStyle = "rgba(255,255,255,0.25)"; ctx.fillRect(40, 80, W - 80, 4);
    ctx.fillStyle = C.primary; ctx.fillRect(40, 80, (W - 80) * (s.idx + lt / dur) / plan.mediaCount, 4);
  } else {
    ctx.fillStyle = C.bg; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = C.primary; ctx.font = "900 22px 'Noto Sans KR'"; ctx.fillText(CFG.brand_line, 56, 420);
    ctx.fillStyle = C.text; ctx.font = "900 54px 'Noto Sans KR'"; ctx.fillText(CFG.branch, 56, 500);
    ctx.fillStyle = C.accent; ctx.font = "500 30px 'Noto Sans KR'";
    wrapText(ctx, CFG.slogan, W - 112).forEach((l, i) => ctx.fillText(l, 56, 570 + i * 44));
    ctx.fillStyle = C.text; ctx.font = "700 36px 'Noto Sans KR'"; ctx.fillText(`설계사 ${USER.name}`, 56, 700);
    ctx.fillStyle = C.muted; ctx.font = "500 26px 'Noto Sans KR'"; ctx.fillText(`${CFG.instagram} · ${CFG.region}`, 56, 760);
  }
  // 장면 시작 페이드
  if (lt < FADE) { ctx.fillStyle = `rgba(0,0,0,${1 - lt / FADE})`; ctx.fillRect(0, 0, W, H); }
}

function buildPlan(title) {
  const plan = [];
  let t = 0;
  plan.push({ type: "title", start: t, end: (t += TITLE) });
  items.forEach((it, idx) => plan.push({ type: "media", item: it, idx, start: t, end: (t += SCENE) }));
  plan.push({ type: "outro", start: t, end: (t += OUTRO) });
  plan.title = title;
  plan.mediaCount = items.length;
  plan.total = t;
  return plan;
}

function buildCaption(title) {
  const caps = items.map((it) => it.caption).filter(Boolean);
  const uniq = [...new Set(caps)].slice(0, 5);
  return [
    `${title || "설계사의 하루"} ☀️`,
    "",
    uniq.length ? uniq.map((c) => `· ${c}`).join("\n") : "오늘 하루도 기록해 봤습니다.",
    "",
    `${CFG.branch} 설계사 ${USER.name}`,
    "#설계사일상 #설계사브이로그 #보험설계사 #굿리치 #직장인브이로그",
  ].join("\n");
}

function renderChecks() {
  const box = $("#vChecks");
  box.innerHTML = CFG.vlog_checks.map((c, i) => `<label class="chk"><input type="checkbox" data-c="${i}"><span>${c}</span></label>`).join("");
  const upd = () => { $("#vSave").disabled = !outBlob || box.querySelectorAll("input:not(:checked)").length > 0; };
  box.querySelectorAll("input").forEach((x) => x.onchange = upd);
  upd();
}

async function make() {
  if (!items.length) return toast("사진·영상을 먼저 골라 주세요");
  const bad = lint([["제목", $("#vTitle").value], ...items.map((it, i) => [`${i + 1}번 자막`, it.caption])]).block;
  if (bad.length) return toast("쓰면 안 되는 표현이 있습니다: " + bad[0], 5000);
  const btn = $("#vMake");
  btn.disabled = true;
  const prog = $("#vProg");
  prog.classList.remove("hidden");
  const bar = prog.firstElementChild;
  try {
    await document.fonts?.load("900 40px 'Noto Sans KR'");
    const title = $("#vTitle").value.trim() || "설계사의 하루";
    const plan = buildPlan(title);
    btn.textContent = "배경음악 만드는 중…";
    let music = null;
    try { music = await getMusic(plan.total); } catch (e) { if (e.message === "no file") return; throw e; }
    const canvas = document.createElement("canvas");
    canvas.width = W; canvas.height = H;
    const ctx = canvas.getContext("2d");
    items.forEach((it) => { if (it.kind === "video") { it.el.pause(); it.el.currentTime = 0; } });
    plan.forEach((p) => { p.started = false; });
    btn.textContent = "릴스 만드는 중… 화면을 켜 두세요";
    outBlob = await record({
      canvas, duration: plan.total,
      draw: (t) => drawScene(ctx, t, plan),
      audio: music ? [{ buffer: music, at: 0, gain: 0.9 }] : [],
      onProgress: (p) => { bar.style.width = Math.round(p * 100) + "%"; },
    });
    const v = $("#vOut");
    v.src = URL.createObjectURL(outBlob);
    $("#vStep3").hidden = false;
    $("#vCaption").value = buildCaption(title);
    renderChecks();
    v.scrollIntoView({ behavior: "smooth", block: "start" });
    toast(`완성! ${Math.round(plan.total)}초 영상`);
  } catch (e) {
    console.error(e);
    toast("영상 제작에 실패했습니다: " + (e.message || e));
  } finally {
    btn.disabled = false; btn.textContent = "릴스 만들기";
    setTimeout(() => prog.classList.add("hidden"), 800);
  }
}

export function initVlog(cfg, user) {
  CFG = cfg; USER = user;
  $("#vName").value = `${cfg.branch} · ${user.name}`;
  $("#vTitle").value = store.get("vlogTitle", "설계사의 하루");
  $("#vTitle").oninput = (e) => store.set("vlogTitle", e.target.value);
  $("#vFiles").onchange = (e) => { onFiles([...e.target.files]); e.target.value = ""; };
  document.querySelectorAll('input[name="bgm"]').forEach((r) => r.onchange = () => {
    $("#bgmFileWrap").hidden = bgmChoice() !== "file";
  });
  $("#bgmFile").onchange = (e) => { $("#bgmFileName").textContent = e.target.files[0]?.name || ""; };
  $("#bgmPlay").onclick = async () => {
    if (previewAudio) { previewAudio.stop(); previewAudio = null; $("#bgmPlay").textContent = "▶ 미리 듣기"; return; }
    const c = bgmChoice();
    if (c === "none") return toast("음악 없음을 골랐습니다");
    const ac = new AudioContext();
    let buf;
    try {
      buf = c === "file" ? (await (async () => { const f = $("#bgmFile").files[0]; if (!f) throw new Error("음악 파일을 골라 주세요"); return fitFileMusic(f, 12, ac); })()) : await makeMusic(c, 12);
    } catch (e) { toast(e.message); return; }
    const s = ac.createBufferSource(); s.buffer = buf; s.connect(ac.destination); s.start();
    previewAudio = { stop: () => { try { s.stop(); } catch { /* 무시 */ } ac.close(); } };
    s.onended = () => { previewAudio = null; $("#bgmPlay").textContent = "▶ 미리 듣기"; };
    $("#bgmPlay").textContent = "■ 멈추기";
  };
  $("#vMake").onclick = make;
  $("#vSave").onclick = async () => {
    if (!outBlob) return;
    const f = new File([outBlob], `gold_vlog_${dateStamp()}.${extOf(outBlob)}`, { type: outBlob.type });
    await copyText($("#vCaption").value);
    const r = await saveFiles([f]);
    if (r !== "cancel") toast("저장했습니다. 게시 문구는 복사해 두었습니다");
  };
  $("#vCopy").onclick = async () => { await copyText($("#vCaption").value); toast("복사했습니다"); };
}
