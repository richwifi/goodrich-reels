"""장면 그림(1080x1920)과 음성을 합쳐 릴스 영상을 만든다."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import images, script as scriptmod, tts
from .korean_num import for_display

W, H = 1080, 1920
MARGIN = 84
FPS = 30
GAP = 0.45            # 장면 사이 쉼(초)
MIN_SEC, MAX_SEC = 45, 60

FONT_CANDIDATES = {
    "bold": ["/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
             "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
             "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
             "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"],
    "regular": ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
                "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
                "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"],
}


class RenderError(RuntimeError):
    pass


def font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    for p in FONT_CANDIDATES[kind]:
        if Path(p).exists():
            idx = 1 if p.endswith("NotoSansCJK-Bold.ttc") or p.endswith("NotoSansCJK-Regular.ttc") else 0
            return ImageFont.truetype(p, size, index=idx)
    raise RenderError("한글 글꼴이 없습니다(fonts-noto-cjk 설치 필요)")


def _hex(c: str, a: int = 255) -> tuple[int, int, int, int]:
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), a


def wrap(draw: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, width: int) -> list[str]:
    """한국어는 낱말 단위로, 너무 긴 낱말은 글자 단위로 줄바꿈."""
    lines: list[str] = []
    for para in text.split("\n"):
        cur = ""
        for word in para.split(" "):
            trial = (cur + " " + word).strip()
            if draw.textlength(trial, font=f) <= width:
                cur = trial
                continue
            if cur:
                lines.append(cur)
            cur = ""
            for ch in word:
                if draw.textlength(cur + ch, font=f) > width and cur:
                    lines.append(cur)
                    cur = ch
                else:
                    cur += ch
        lines.append(cur)
    return [l for l in lines if l is not None]


def background(img: Image.Image, cfg: dict) -> Image.Image:
    """사진을 세로 화면에 꽉 채우고 글자가 잘 보이게 어둡게 한다."""
    s = max(W / img.width, H / img.height)
    im = img.resize((int(img.width * s) + 1, int(img.height * s) + 1), Image.LANCZOS)
    left, top = (im.width - W) // 2, (im.height - H) // 2
    im = im.crop((left, top, left + W, top + H)).convert("RGBA")
    if img.size != (W, H):
        # 사진 속 글자·로고가 읽히지 않고 글자가 잘 보이도록 흐리게
        im = im.filter(ImageFilter.GaussianBlur(9))
    shade = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(shade)
    for y in range(H):
        a = int(140 + 95 * (y / H))  # 위는 조금, 아래는 많이 어둡게
        d.line([(0, y), (W, y)], fill=(10, 8, 4, min(a, 235)))
    return Image.alpha_composite(im, shade).convert("RGB")


def foreground(scene: dict, idx: int, total: int, cfg: dict, sc: dict) -> Image.Image:
    """글자 층(투명 배경)."""
    col = cfg["colors"]
    fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(fg)
    width = W - MARGIN * 2

    # 위쪽: 지점 표기 + 장면 번호
    f_badge = font("bold", 34)
    badge = cfg["branch"]["display"]
    bw = d.textlength(badge, font=f_badge)
    d.rounded_rectangle([MARGIN, 150, MARGIN + bw + 44, 214], radius=32, fill=_hex(col["primary"]))
    d.text((MARGIN + 22, 157), badge, font=f_badge, fill=_hex(col["background"]))
    f_small = font("regular", 32)
    num = f"{idx}/{total}"
    d.text((W - MARGIN - d.textlength(num, font=f_small), 162), num, font=f_small, fill=_hex(col["muted"]))

    kind = scene["kind"]
    y = 0
    if kind == "cover":
        tag = "설계사 필독 · 업계 뉴스"
        f_tag = font("bold", 40)
        f_title = font("bold", 92)
        f_sub = font("regular", 46)
        t_lines = wrap(d, for_display(scene.get("headline") or sc["title"]), f_title, width)
        s_lines = wrap(d, for_display(scene.get("sub", "")), f_sub, width) if scene.get("sub") else []
        block = 60 + len(t_lines) * 118 + 30 + len(s_lines) * 64
        y = max(420, 1000 - block // 2)
        d.text((MARGIN, y), tag, font=f_tag, fill=_hex(col["primary"]))
        y += 76
        d.rectangle([MARGIN, y, MARGIN + 120, y + 8], fill=_hex(col["primary"]))
        y += 40
        for l in t_lines:
            d.text((MARGIN, y), l, font=f_title, fill=_hex(col["text"]))
            y += 118
        y += 24
        for l in s_lines:
            d.text((MARGIN, y), l, font=f_sub, fill=_hex(col["accent"]))
            y += 64
    elif kind == "body":
        f_label = font("bold", 40)
        f_head = font("bold", 70)
        f_line = font("regular", 48)
        label = f"{idx - 1}. {scene.get('label', '')}"
        h_lines = wrap(d, for_display(scene["headline"]), f_head, width)
        body = []
        for l in scene.get("lines", []):
            body.append(wrap(d, for_display(l), f_line, width - 50))
        block = 90 + len(h_lines) * 92 + 40 + sum(len(b) * 66 + 26 for b in body)
        y = max(330, 960 - block // 2)
        lw = d.textlength(label, font=f_label)
        d.rounded_rectangle([MARGIN, y, MARGIN + lw + 40, y + 66], radius=12, fill=_hex(col["primary"], 235))
        d.text((MARGIN + 20, y + 7), label, font=f_label, fill=_hex(col["background"]))
        y += 104
        for l in h_lines:
            d.text((MARGIN, y), l, font=f_head, fill=_hex(col["text"]))
            y += 92
        y += 36
        for b in body:
            d.ellipse([MARGIN + 4, y + 24, MARGIN + 20, y + 40], fill=_hex(col["primary"]))
            for l in b:
                d.text((MARGIN + 50, y), l, font=f_line, fill=_hex(col["accent"]))
                y += 66
            y += 26
    else:  # recruit
        f_head = font("bold", 74)
        f_line = font("regular", 46)
        f_cta = font("bold", 52)
        h_lines = wrap(d, scene["headline"], f_head, width)
        y = 400
        d.text((MARGIN, y), "함께할 설계사 모집", font=font("bold", 42), fill=_hex(col["primary"]))
        y += 90
        for l in h_lines:
            d.text((MARGIN, y), l, font=f_head, fill=_hex(col["text"]))
            y += 96
        y += 40
        for raw in scene["lines"]:
            for i, l in enumerate(wrap(d, raw, f_line, width - 50)):
                if i == 0:
                    c = _hex(col["primary"])
                    d.line([(MARGIN + 4, y + 34), (MARGIN + 16, y + 46), (MARGIN + 36, y + 20)], fill=c, width=7)
                d.text((MARGIN + 50, y), l, font=f_line, fill=_hex(col["accent"]))
                y += 64
            y += 22
        y += 40
        cta = "프로필 링크 · DM 으로 지원"
        cw = d.textlength(cta, font=f_cta)
        d.rounded_rectangle([MARGIN, y, MARGIN + cw + 60, y + 100], radius=50, fill=_hex(col["primary"]))
        d.text((MARGIN + 30, y + 18), cta, font=f_cta, fill=_hex(col["background"]))
        y += 140
        d.text((MARGIN, y), cfg["branch"]["instagram"] + " · " + cfg["branch"]["region"], font=f_small,
               fill=_hex(col["muted"]))

    if y > 1560:
        raise RenderError(f"{idx}장 글자가 너무 많아 화면 아래(인스타 버튼 자리)를 침범합니다. 문장을 줄여 주세요.")

    # 아래: 출처
    if kind != "recruit":
        pubs = []
        for s in sc["sources"]:
            if s["publisher"] not in pubs:
                pubs.append(s["publisher"])
        an = sc["announce"]
        src = f"출처: {', '.join(pubs[:3])} · 발표 {an['date'].replace('-', '.')}"
        d.text((MARGIN, 1590), src, font=font("regular", 30), fill=_hex(col["muted"]))
    return fg


def _run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RenderError("ffmpeg 오류: " + p.stderr[-800:])


def render(sc: dict, cfg: dict, out: Path, use_net: bool = True, log=print) -> dict:
    errs = scriptmod.validate(sc, cfg)
    if errs:
        raise RenderError("대본 검사에서 멈췄습니다:\n- " + "\n- ".join(errs))
    caption = scriptmod.build_caption(sc, cfg)

    out.mkdir(parents=True, exist_ok=True)
    work = out / "_work"
    work.mkdir(exist_ok=True)
    scenes = list(sc["scenes"]) + [scriptmod.recruit_scene(cfg)]
    total = len(scenes)

    # 1) 음성
    audio = []
    for i, s in enumerate(scenes, 1):
        log(f"음성 {i}/{total}")
        if use_net:
            info = tts.synth(s["narration"], work / f"a{i}.mp3", cfg, log=log)
        else:  # 시험용: 글자 수에 맞춘 무음
            sec = max(3.0, len(s["narration"]) / 8.5)
            _run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{sec:.2f}",
                  "-q:a", "9", str(work / f"a{i}.mp3")])
            info = {"engine": "silent-test", "seconds": sec}
        audio.append(info)

    durs = [a["seconds"] + GAP for a in audio]
    length = sum(durs)
    if length > MAX_SEC - 0.5:
        # 조금 길면 음성 속도를 최대 1.2배까지 올려 맞춘다
        speech = sum(a["seconds"] for a in audio)
        factor = speech / (MAX_SEC - 1.0 - GAP * total)
        if factor <= 1.2:
            log(f"음성이 {length:.1f}초라 {factor:.2f}배 빠르게 맞춥니다")
            for i, a in enumerate(audio, 1):
                src, dst = work / f"a{i}.mp3", work / f"a{i}_f.mp3"
                _run(["ffmpeg", "-y", "-i", str(src), "-filter:a", f"atempo={factor:.4f}", "-q:a", "2", str(dst)])
                dst.replace(src)
                a["seconds"] = round(tts.duration(src), 2)
                a["tempo"] = round(factor, 3)
            durs = [a["seconds"] + GAP for a in audio]
            length = sum(durs)
    if length > MAX_SEC:
        raise RenderError(f"영상이 {length:.1f}초로 {MAX_SEC}초를 넘습니다. 내레이션을 줄여 주세요.")
    if length < MIN_SEC:
        extra = (MIN_SEC - length) / total
        if extra > 3.5:
            raise RenderError(f"영상이 {length:.1f}초로 너무 짧습니다. 내레이션을 늘려 주세요.")
        durs = [d + extra for d in durs]
        length = sum(durs)

    # 2) 사진과 글자
    credits = []
    clips = []
    for i, s in enumerate(scenes, 1):
        log(f"장면 {i}/{total} 그림")
        images.STATS.clear()
        img, credit = images.get(s, cfg, use_net=use_net)
        if images.STATS:
            log(f"  사진 고르기: {credit['source']} / " + ", ".join(f"{k} {v}" for k, v in images.STATS.items()))
        credit["scene"] = i
        credits.append(credit)
        bg = background(img, cfg)
        bg.save(work / f"bg{i}.jpg", quality=92)
        fg = foreground(s, i, total, cfg, sc)
        fg.save(work / f"fg{i}.png")
        if i == 1:
            Image.alpha_composite(bg.convert("RGBA"), fg).convert("RGB").save(out / "cover.jpg", quality=92)
        frames = int(round(durs[i - 1] * FPS))
        clip = work / f"c{i}.mp4"
        zoom = f"zoompan=z='min(1+0.0005*on,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps={FPS}"
        _run(["ffmpeg", "-y", "-i", str(work / f"bg{i}.jpg"), "-loop", "1", "-i", str(work / f"fg{i}.png"),
              "-i", str(work / f"a{i}.mp3"),
              "-filter_complex",
              f"[0:v]scale={W * 2}:{H * 2},{zoom},format=yuv420p[bg];[bg][1:v]overlay=0:0:format=auto,"
              f"fade=t=in:st=0:d=0.25,format=yuv420p[v];[2:a]aresample=48000,apad[a]",
              "-map", "[v]", "-map", "[a]", "-t", f"{durs[i - 1]:.3f}", "-r", str(FPS),
              "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
              "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2", str(clip)])
        clips.append(clip)

    # 3) 이어 붙이기
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{c.name}'\n" for c in clips), encoding="utf-8")
    video = out / "video.mp4"
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
          "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-profile:v", "high",
          "-r", str(FPS), "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart", str(video)])
    real = tts.duration(video)

    (out / "caption.txt").write_text(caption + "\n", encoding="utf-8")
    (out / "script.json").write_text(json.dumps(sc, ensure_ascii=False, indent=1), encoding="utf-8")
    meta = {
        "account": cfg["id"], "folder": scriptmod.folder_name(sc), "title": sc["title"],
        "seconds": round(real, 1), "scenes": [{"scene": i + 1, "seconds": round(d, 2), "voice": a["engine"]}
                                              for i, (d, a) in enumerate(zip(durs, audio))],
        "spoken_text": [a.get("spoken_text", "") for a in audio],
        "images": credits, "status": "승인 대기",
    }
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.rmtree(work, ignore_errors=True)
    return meta
