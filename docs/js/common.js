// 공통 도구: 데이터 읽기, 초대코드, 저장, 그리기, 금지 표현 검사, 숫자 읽기
export const $ = (s) => document.querySelector(s);
export const $$ = (s) => [...document.querySelectorAll(s)];

export async function loadJSON(path) {
  const r = await fetch(path, { cache: "no-store" });
  if (!r.ok) throw new Error(path + " 읽기 실패");
  return r.json();
}

export function toast(msg, ms = 2600) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.remove("hidden");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.add("hidden"), ms);
}

export const store = {
  get(k, d = null) { try { const v = localStorage.getItem("gold." + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { localStorage.setItem("gold." + k, JSON.stringify(v)); },
  del(k) { localStorage.removeItem("gold." + k); },
};

// ── 초대코드 ──
const enc = new TextEncoder();
export const normCode = (c) => (c || "").trim().toUpperCase().replace(/\s+/g, "");
async function sha256(str) { return new Uint8Array(await crypto.subtle.digest("SHA-256", enc.encode(str))); }
const hex = (b) => [...b].map((x) => x.toString(16).padStart(2, "0")).join("");

export async function checkCode(codes, code) {
  const c = normCode(code);
  const id = hex(await sha256("id:" + codes.salt + c));
  const blob = codes.members[id];
  if (!blob) return null;
  const raw = Uint8Array.from(atob(blob), (ch) => ch.charCodeAt(0));
  const key = await crypto.subtle.importKey("raw", await sha256("name:" + codes.salt + c), "AES-GCM", false, ["decrypt"]);
  try {
    const plain = await crypto.subtle.decrypt({ name: "AES-GCM", iv: raw.slice(0, 12) }, key, raw.slice(12));
    return { id, name: new TextDecoder().decode(plain) };
  } catch { return null; }
}

// ── 저장·공유 ──
export async function saveFiles(files) {
  // 휴대폰: 공유 화면(사진에 저장/인스타). 컴퓨터: 내려받기.
  if (navigator.canShare && navigator.canShare({ files })) {
    try { await navigator.share({ files }); return "shared"; }
    catch (e) { if (e.name === "AbortError") return "cancel"; }
  }
  for (const f of files) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(f);
    a.download = f.name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    await new Promise((r) => setTimeout(r, 350));
  }
  return "downloaded";
}

export async function copyText(t) {
  try { await navigator.clipboard.writeText(t); return true; }
  catch {
    const ta = document.createElement("textarea");
    ta.value = t; document.body.appendChild(ta); ta.select();
    const ok = document.execCommand("copy"); ta.remove(); return ok;
  }
}

export function dateStamp(d = new Date()) {
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}_${p(d.getHours())}${p(d.getMinutes())}`;
}

// ── 그리기 ──
export function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

export function wrapText(ctx, text, maxW) {
  const out = [];
  for (const para of String(text || "").split("\n")) {
    let cur = "";
    for (const word of para.split(" ")) {
      const t = cur ? cur + " " + word : word;
      if (ctx.measureText(t).width <= maxW) { cur = t; continue; }
      if (cur) out.push(cur);
      cur = "";
      for (const ch of word) {
        if (ctx.measureText(cur + ch).width > maxW && cur) { out.push(cur); cur = ch; } else cur += ch;
      }
    }
    out.push(cur);
  }
  return out;
}

export function drawCover(ctx, img, x, y, w, h, zoom = 1, focusY = 0.4) {
  const iw = img.videoWidth || img.naturalWidth || img.width;
  const ih = img.videoHeight || img.naturalHeight || img.height;
  if (!iw || !ih) return;
  const s = Math.max(w / iw, h / ih) * zoom;
  const dw = iw * s, dh = ih * s;
  const dx = x + (w - dw) / 2;
  const dy = y + (h - dh) * focusY;
  ctx.drawImage(img, dx, dy, dw, dh);
}

export function loadImage(src) {
  return new Promise((res, rej) => {
    const im = new Image();
    im.onload = () => res(im);
    im.onerror = () => rej(new Error("사진을 읽지 못했습니다"));
    im.src = src;
  });
}

export async function ensureFonts(families) {
  if (!document.fonts) return;
  await Promise.all(families.map((f) => document.fonts.load(`700 40px "${f}"`).catch(() => null)));
}

// ── 금지 표현 검사 ──
const BLOCK = [
  [/가입\s?하세요|가입\s?하시면|지금\s?가입|가입\s?권유|가입을\s?서두르/, "가입 권유"],
  [/해지\s?하세요|갈아\s?타세요|승환\s?하세요|해지\s?후\s?재가입/, "해지·승환 권유"],
  [/지금\s?아니면|마지막\s?기회|곧\s?못\s?(판|팝|가입)|절판\s?(전|임박)|서두르세요|놓치면\s?후회/, "절판 마케팅"],
  [/무조건|100\s?%\s?(보장|지급)|원금\s?보장|확정\s?수익|보장해\s?드립니다|반드시\s?받/, "과장·장담"],
  [/최고의\s?(보험|상품)|최저\s?보험료|업계\s?1위/, "비교·최상급 표현"],
  [/사기꾼|망한\s?회사|믿으면\s?안\s?되는|최악의/, "비방"],
  [/댓글로\s?(연락처|번호|전화)|댓글에\s?(연락처|번호)/, "댓글로 연락처 받기"],
  // 협회 업무광고 심의 가이드북 주요 금지사항
  [/삼성생명|삼성화재|한화생명|한화손해|교보|DB손해|DB생명|현대해상|KB손해|KB라이프|메리츠|신한라이프|흥국|동양생명|ABL|AIA|메트라이프|라이나|농협생명|NH농협|롯데손해|미래에셋생명|푸본|처브|하나생명|하나손해|iM라이프|KDB생명|캐롯/, "보험회사명 노출"],
  [/정규직|계약직/, "고용 형태 오인"],
  [/눈탱이|뒤?통수|씹어\s?먹|한방에|폭탄|줄줄\s?새|대박|미쳤|경악|충격|역대급|!!/, "자극적 표현"],
  [/누구나\s?가입|유일한|최고인|업계\s?최고|이\s?답이다|폭주|무해지[^.\n]{0,10}\d+\s?%\s?저렴/, "근거 없는 단정"],
  [/다이렉트|온라인\s?보험/, "다이렉트 판매 오인"],
  [/리모델링[^.\n]{0,20}(절감|DOWN|줄|아끼|싸)/, "리모델링 절감 오인"],
  [/나온\s?만큼|쓴\s?만큼|전액\s?보상|다\s?돌려/, "실손 전액 보상 오인"],
  [/연합형\s?GA|타사(는|와 달리|처럼)|다른 설계사(는|와 달리)/, "비방"],
];
const WARN = [
  [/\d[\d,.]*\s?(원|만\s?원|천\s?원|억)/, "금액"],
  [/(환급률|수익률|이율|금리)\s?\d|\d[\d.]*\s?%/, "비율·수익 숫자"],
  [/보험료\s?\d|월\s?\d[\d,]*\s?(원|만)/, "보험료 숫자"],
];

export function lint(texts) {
  const block = [], warn = [];
  for (const [where, t] of texts) {
    if (!t) continue;
    for (const [re, label] of BLOCK) { const m = String(t).match(re); if (m) block.push(`${where}: '${m[0]}' (${label})`); }
    for (const [re, label] of WARN) { const m = String(t).match(re); if (m) warn.push(`${where}: '${m[0]}' (${label})`); }
  }
  return { block, warn };
}

// ── 음성용 숫자 읽기 ──
const DIG = "영일이삼사오육칠팔구", SMALL = ["", "십", "백", "천"], BIG = ["", "만", "억", "조"];
export function sino(n) {
  if (n === 0) return "영";
  let out = [], big = 0;
  while (n > 0) {
    const chunk = n % 10000;
    if (chunk) {
      let s = "";
      for (let i = 3; i >= 0; i--) {
        const d = Math.floor(chunk / 10 ** i) % 10;
        if (!d) continue;
        s += (d === 1 && i > 0 ? "" : DIG[d]) + SMALL[i];
      }
      if (big === 1 && chunk === 1) s = "";
      out.push(s + BIG[big]);
    }
    n = Math.floor(n / 10000); big++;
  }
  return out.reverse().join("");
}
const NATIVE = ["", "한", "두", "세", "네", "다섯", "여섯", "일곱", "여덟", "아홉"];
const NTENS = { 10: "열", 20: "스물", 30: "서른", 40: "마흔", 50: "쉰", 60: "예순", 70: "일흔", 80: "여든", 90: "아흔" };
function native(n) {
  if (n <= 0 || n >= 100) return null;
  if (n === 20) return "스무";
  const t = Math.floor(n / 10) * 10, o = n % 10;
  return (t ? NTENS[t] : "") + (o ? NATIVE[o] : "");
}
const dec = (s) => { const [w, f] = s.replace(/,/g, "").split("."); return sino(parseInt(w, 10)) + (f ? " 점 " + [...f].map((c) => DIG[+c]).join("") : ""); };
export function forSpeech(text) {
  let t = String(text || "");
  t = t.replace(/(\d)\s*~\s*(\d)/g, "$1에서 $2");
  t = t.replace(/(\d[\d,]*(?:\.\d+)?)\s*(조|억|천만|백만|만|천)/g, (_, n, u) => { const v = dec(n); return (v === "일" && /만|천/.test(u) ? "" : v) + u; });
  t = t.replace(/(\d[\d,]*(?:\.\d+)?)\s*%/g, (_, n) => dec(n) + " 퍼센트");
  t = t.replace(/(\d[\d,]*)\s*(곳|개|명|번|가지|시간|살|군데|장|개월)/g, (_, n, u) => { const v = parseInt(n.replace(/,/g, ""), 10); return (native(v) || sino(v)) + " " + u; });
  t = t.replace(/\d[\d,]*(?:\.\d+)?/g, (m) => dec(m));
  t = t.replace(/(?<![A-Za-z])GA(?![A-Za-z])/g, "지에이").replace(/(?<![A-Za-z])DM(?![A-Za-z])/g, "디엠");
  return t.replace(/\s{2,}/g, " ").trim();
}

// ── 심의 원고 보관(IndexedDB, 이 기기 안) ──
function idb() {
  return new Promise((res, rej) => {
    const r = indexedDB.open("gold-drafts", 1);
    r.onupgradeneeded = () => r.result.createObjectStore("drafts", { keyPath: "id" });
    r.onsuccess = () => res(r.result);
    r.onerror = () => rej(r.error);
  });
}
async function tx(mode, fn) {
  const db = await idb();
  return new Promise((res, rej) => {
    const t = db.transaction("drafts", mode);
    const out = fn(t.objectStore("drafts"));
    t.oncomplete = () => res(out?.result ?? out);
    t.onerror = () => rej(t.error);
  });
}
export const drafts = {
  put: (d) => tx("readwrite", (s) => { s.put(d); }),
  del: (id) => tx("readwrite", (s) => { s.delete(id); }),
  async all(owner) {
    const req = await tx("readonly", (s) => s.getAll());
    return (req || []).filter((d) => d.owner === owner).sort((a, b) => b.created - a.created);
  },
};

export const REVIEW_RE = /^리치-준법-\d{4}-\d{4}-\d{4}-광고$/;
