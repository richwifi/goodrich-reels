// 캔버스 그림 + 소리를 실시간으로 녹화해 영상 파일로 만든다.
export function pickMime() {
  const list = [
    "video/mp4;codecs=avc1.42E01E,mp4a.40.2",
    "video/mp4;codecs=avc1,mp4a.40.2",
    "video/mp4",
    "video/webm;codecs=vp9,opus",
    "video/webm;codecs=vp8,opus",
    "video/webm",
  ];
  for (const m of list) if (window.MediaRecorder && MediaRecorder.isTypeSupported(m)) return m;
  return "";
}

/**
 * @param {object} o
 *  canvas, duration(초), draw(t) 매 프레임 그리기,
 *  audio: [{buffer, at}] 정해진 시각에 틀 소리들, onProgress(0~1)
 */
export async function record({ canvas, duration, draw, audio = [], onProgress = () => {}, fps = 30 }) {
  if (!window.MediaRecorder || !canvas.captureStream) throw new Error("이 브라우저는 영상 녹화를 지원하지 않습니다. 크롬이나 사파리 최신 버전을 써 주세요.");
  const mime = pickMime();
  const ac = new (window.AudioContext || window.webkitAudioContext)();
  await ac.resume();
  const dest = ac.createMediaStreamDestination();
  // 녹화 중 소리가 스피커로도 나오면 헷갈리므로 녹화에만 넣는다
  const vstream = canvas.captureStream(fps);
  const stream = new MediaStream([...vstream.getVideoTracks(), ...dest.stream.getAudioTracks()]);
  const rec = new MediaRecorder(stream, { mimeType: mime || undefined, videoBitsPerSecond: 6_000_000, audioBitsPerSecond: 128_000 });
  const chunks = [];
  rec.ondataavailable = (e) => e.data && e.data.size && chunks.push(e.data);

  let wake = null;
  try { wake = await navigator.wakeLock?.request("screen"); } catch { /* 무시 */ }

  draw(0);
  const done = new Promise((res) => { rec.onstop = res; });
  rec.start(250);
  const t0 = ac.currentTime + 0.05;
  const sources = [];
  for (const a of audio) {
    if (!a.buffer) continue;
    const s = ac.createBufferSource();
    s.buffer = a.buffer;
    const g = ac.createGain(); g.gain.value = a.gain ?? 1;
    s.connect(g); g.connect(dest);
    s.start(t0 + (a.at || 0));
    sources.push(s);
  }

  await new Promise((resolve) => {
    let stopped = false;
    const tick = () => {
      if (stopped) return;
      const t = Math.max(0, ac.currentTime - t0);
      draw(Math.min(t, duration));
      onProgress(Math.min(1, t / duration));
      if (t >= duration) { stopped = true; resolve(); return; }
      if (document.hidden) setTimeout(tick, 1000 / fps); else requestAnimationFrame(tick);
    };
    tick();
  });

  await new Promise((r) => setTimeout(r, 200));
  rec.stop();
  await done;
  sources.forEach((s) => { try { s.stop(); } catch { /* 무시 */ } });
  vstream.getTracks().forEach((t) => t.stop());
  try { await wake?.release(); } catch { /* 무시 */ }
  await ac.close();
  const type = (mime || "video/webm").split(";")[0];
  return new Blob(chunks, { type });
}

export const extOf = (blob) => (blob.type.includes("mp4") ? "mp4" : "webm");
