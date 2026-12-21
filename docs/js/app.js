// 시작: 초대코드 확인 → 탭 전환 → 각 기능 준비
import { $, $$, loadJSON, toast, store, checkCode } from "./common.js";
import { initVlog } from "./vlog.js";
import { initCards } from "./cards.js";

let CFG, CODES, TOPICS;

async function enter(user) {
  $("#gate").classList.add("hidden");
  $("#main").classList.remove("hidden");
  $("#whoName").textContent = user.name;
  initVlog(CFG, user);
  await initCards(CFG, user, TOPICS);
}

let ready;
const go = async () => {
  if (!(await ready)) return;
  const u = await checkCode(CODES, $("#codeInput").value);
  if (!u) { $("#codeErr").classList.remove("hidden"); return; }
  store.set("user", u);
  enter(u);
};
$("#codeBtn").onclick = go;
$("#codeInput").onkeydown = (e) => { if (e.key === "Enter") go(); };

async function boot() {
  try {
    [CFG, CODES, TOPICS] = await Promise.all([loadJSON("data/config.json"), loadJSON("data/codes.json"), loadJSON("data/topics.json")]);
  } catch (e) {
    toast("불러오기에 실패했습니다. 새로고침해 주세요");
    return false;
  }
  const saved = store.get("user");
  if (saved && CODES.members[saved.id]) { enter(saved); return false; }
  if (saved) store.del("user"); // 코드가 회수된 경우
  return true;
}

$$(".tab").forEach((b) => b.onclick = () => {
  $$(".tab").forEach((x) => x.classList.toggle("on", x === b));
  $("#tab-vlog").classList.toggle("hidden", b.dataset.tab !== "vlog");
  $("#tab-cards").classList.toggle("hidden", b.dataset.tab !== "cards");
});
$("#logoutBtn").onclick = () => { store.del("user"); location.reload(); };

ready = boot();
