// 배경음악을 그 자리에서 만들어 낸다(자작곡이라 저작권 걱정 없음).
const SR = 44100;
const NOTE = (m) => 440 * Math.pow(2, (m - 69) / 12);

const STYLES = {
  // 화음은 근음 MIDI 번호와 구성음(반음 간격)
  calm:   { bpm: 76,  prog: [[60, [0, 4, 7, 11]], [55, [0, 4, 7, 9]], [57, [0, 3, 7, 10]], [53, [0, 4, 7, 11]]], pad: "sine",     lead: "triangle", drums: false, swing: 0,    arp: [0, 2, 1, 3], gain: 0.9 },
  jazz:   { bpm: 98,  prog: [[62, [0, 3, 7, 10]], [55, [0, 4, 7, 10]], [60, [0, 4, 7, 11]], [57, [0, 3, 7, 10]]], pad: "triangle", lead: "sine",     drums: "brush", swing: 0.18, arp: [0, 1, 2, 3, 2, 1], gain: 0.85 },
  upbeat: { bpm: 118, prog: [[60, [0, 4, 7]], [67, [0, 4, 7]], [69, [0, 3, 7]], [65, [0, 4, 7]]],             pad: "sawtooth", lead: "square",   drums: "pop",   swing: 0,    arp: [0, 1, 2, 1], gain: 0.55 },
  cute:   { bpm: 110, prog: [[65, [0, 4, 7]], [67, [0, 4, 7]], [64, [0, 3, 7]], [69, [0, 3, 7]]],             pad: "triangle", lead: "square",   drums: "tap",   swing: 0.08, arp: [0, 2, 1, 2], gain: 0.5 },
};

function tone(ctx, out, { f, t, d, type = "sine", g = 0.2, a = 0.01, r = 0.2, detune = 0 }) {
  const o = ctx.createOscillator();
  const v = ctx.createGain();
  o.type = type; o.frequency.value = f; o.detune.value = detune;
  v.gain.setValueAtTime(0, t);
  v.gain.linearRampToValueAtTime(g, t + a);
  v.gain.setValueAtTime(g, Math.max(t + a, t + d - r));
  v.gain.linearRampToValueAtTime(0, t + d);
  o.connect(v); v.connect(out);
  o.start(t); o.stop(t + d + 0.05);
}

function noiseBuf(ctx) {
  const b = ctx.createBuffer(1, SR, SR);
  const d = b.getChannelData(0);
  for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  return b;
}

function hit(ctx, out, nb, t, { type, g }) {
  if (type === "kick") {
    const o = ctx.createOscillator(), v = ctx.createGain();
    o.frequency.setValueAtTime(140, t); o.frequency.exponentialRampToValueAtTime(45, t + 0.18);
    v.gain.setValueAtTime(g, t); v.gain.exponentialRampToValueAtTime(0.001, t + 0.25);
    o.connect(v); v.connect(out); o.start(t); o.stop(t + 0.3);
    return;
  }
  const s = ctx.createBufferSource(); s.buffer = nb;
  const f = ctx.createBiquadFilter();
  const v = ctx.createGain();
  if (type === "hat") { f.type = "highpass"; f.frequency.value = 7000; }
  else if (type === "brush") { f.type = "bandpass"; f.frequency.value = 5000; f.Q.value = 0.6; }
  else { f.type = "bandpass"; f.frequency.value = 1800; f.Q.value = 0.8; }
  const len = type === "hat" ? 0.05 : type === "brush" ? 0.12 : 0.16;
  v.gain.setValueAtTime(g, t); v.gain.exponentialRampToValueAtTime(0.001, t + len);
  s.connect(f); f.connect(v); v.connect(out); s.start(t, Math.random() * 0.5); s.stop(t + len + 0.02);
}

export async function makeMusic(style, seconds) {
  const st = STYLES[style] || STYLES.calm;
  const ctx = new OfflineAudioContext(2, Math.ceil(SR * (seconds + 0.5)), SR);
  const master = ctx.createGain();
  master.gain.value = st.gain;
  const comp = ctx.createDynamicsCompressor();
  master.connect(comp); comp.connect(ctx.destination);
  const nb = noiseBuf(ctx);

  const beat = 60 / st.bpm;
  const bar = beat * 4;
  const bars = Math.ceil(seconds / bar) + 1;
  for (let b = 0; b < bars; b++) {
    const t0 = b * bar;
    const [root, iv] = st.prog[b % st.prog.length];
    // 화음 깔개
    for (const i of iv) tone(ctx, master, { f: NOTE(root + i - 12), t: t0, d: bar + 0.1, type: st.pad, g: st.pad === "sawtooth" ? 0.018 : 0.05, a: 0.25, r: 0.5, detune: (i % 2 ? 6 : -6) });
    // 베이스
    tone(ctx, master, { f: NOTE(root - 24), t: t0, d: beat * 2 - 0.05, type: "triangle", g: 0.16, a: 0.01, r: 0.15 });
    tone(ctx, master, { f: NOTE(root - 24 + (style === "jazz" ? 7 : 0)), t: t0 + beat * 2, d: beat * 2 - 0.05, type: "triangle", g: 0.14, a: 0.01, r: 0.15 });
    // 아르페지오(멜로디)
    const steps = style === "calm" ? 4 : 8;
    const stepLen = bar / steps;
    for (let s = 0; s < steps; s++) {
      if (style === "calm" && s % 2 === 1 && b % 2 === 0) continue;
      const sw = s % 2 === 1 ? st.swing * stepLen : 0;
      const idx = st.arp[s % st.arp.length] % iv.length;
      const oct = (style === "cute" || style === "upbeat") ? 12 : 0;
      tone(ctx, master, { f: NOTE(root + iv[idx] + oct), t: t0 + s * stepLen + sw, d: stepLen * 0.9, type: st.lead, g: st.lead === "square" ? 0.025 : 0.06, a: 0.005, r: stepLen * 0.6 });
    }
    // 북
    if (st.drums) {
      for (let k = 0; k < 4; k++) {
        const t = t0 + k * beat;
        if (st.drums === "pop") {
          if (k % 2 === 0) hit(ctx, master, nb, t, { type: "kick", g: 0.5 });
          else hit(ctx, master, nb, t, { type: "snare", g: 0.22 });
          hit(ctx, master, nb, t + beat / 2, { type: "hat", g: 0.08 });
        } else if (st.drums === "brush") {
          hit(ctx, master, nb, t, { type: "brush", g: 0.06 });
          hit(ctx, master, nb, t + beat * (0.5 + st.swing), { type: "hat", g: 0.04 });
          if (k === 0) hit(ctx, master, nb, t, { type: "kick", g: 0.25 });
        } else if (st.drums === "tap") {
          hit(ctx, master, nb, t, { type: k % 2 ? "snare" : "kick", g: k % 2 ? 0.08 : 0.3 });
        }
      }
    }
  }
  const buf = await ctx.startRendering();
  // 앞뒤 페이드
  for (let c = 0; c < buf.numberOfChannels; c++) {
    const d = buf.getChannelData(c);
    const fin = Math.floor(SR * 0.6), fout = Math.floor(SR * 1.8);
    const end = Math.min(d.length, Math.floor(SR * seconds));
    for (let i = 0; i < fin && i < d.length; i++) d[i] *= i / fin;
    for (let i = 0; i < fout; i++) { const j = end - fout + i; if (j >= 0 && j < d.length) d[j] *= 1 - i / fout; }
    for (let j = end; j < d.length; j++) d[j] = 0;
  }
  return buf;
}

// 올린 음악 파일을 영상 길이에 맞춰 자르거나 반복
export async function fitFileMusic(file, seconds, ac) {
  const raw = await ac.decodeAudioData(await file.arrayBuffer());
  const len = Math.ceil(raw.sampleRate * seconds);
  const out = ac.createBuffer(raw.numberOfChannels, len, raw.sampleRate);
  for (let c = 0; c < raw.numberOfChannels; c++) {
    const src = raw.getChannelData(c), dst = out.getChannelData(c);
    for (let i = 0; i < len; i++) dst[i] = src[i % src.length] * 0.8;
    const fout = Math.floor(raw.sampleRate * 1.5);
    for (let i = 0; i < fout; i++) { const j = len - fout + i; if (j >= 0) dst[j] *= 1 - i / fout; }
  }
  return out;
}
