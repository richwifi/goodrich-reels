"""장면 사진 구하기: 네이버 이미지 검색 → CC0 무료 사진(Openverse) → 단색 배경.
보험사 이름·로고·'광고'가 보이는 결과는 뺀다. 출처는 기록한다."""
from __future__ import annotations

import io
import shutil
import subprocess
import tempfile
from pathlib import Path

import requests
from PIL import Image

from . import news

UA = {"User-Agent": "Mozilla/5.0 (reels-bot)"}
OPENVERSE = "https://api.openverse.org/v1/images/"

# 보험사·금융사 이름(제목에 보이면 로고·광고일 가능성이 높아 뺀다)
INSURERS = ["삼성생명", "삼성화재", "한화생명", "한화손해", "교보", "DB손해", "DB생명", "현대해상", "KB손해", "KB라이프",
            "메리츠", "신한라이프", "흥국", "동양생명", "ABL", "AIA", "메트라이프", "라이나", "NH농협", "농협생명",
            "롯데손해", "미래에셋생명", "푸본", "처브", "하나생명", "하나손해", "iM라이프", "KDB생명", "캐롯",
            "굿리치", "인카금융", "GA코리아", "한국보험금융", "에이플러스", "프라임에셋", "글로벌금융"]


# 언론 보도사진(저작권·회사명 노출), 쇼핑·서식·워터마크 썸네일은 쓰지 않는다
BLOCK_HOSTS = ["imgnews.naver.net", "imgnews.pstatic.net", "mimgnews.pstatic.net", "shop-phinf", "shopping-phinf",
               "yesform", "crowdpic", "shop1.phinf", "shop2.phinf", "plus.unsplash.com", "premium_photo", "thumb", "dreamstime", "shutterstock", "gettyimages", "123rf", "istockphoto",
               "alamy", "adobe", "depositphotos", "clipartkorea", "utoimage", "gettyimagesbank"]
BAD_TITLE_WORDS = ["모집", "채용", "상담", "이벤트", "할인", "서식", "양식", "보고서", "템플릿", "일러스트", "캐릭터", "로고", "스토어", "판매", "쇼핑", "만화",
                   "시위", "집회", "OUT", "규탄", "기자회견"]


def _bad_title(title: str, cfg: dict) -> str | None:
    t = title or ""
    for w in cfg["images"]["exclude_words"] + INSURERS + BAD_TITLE_WORDS:
        if w.lower() in t.lower():
            return w
    return None


def _download(url: str, min_w: int = 900, min_h: int = 800) -> Image.Image | None:
    try:
        r = requests.get(url, headers=UA, timeout=20)
        if r.status_code != 200 or len(r.content) < 20_000:
            return None
        im = Image.open(io.BytesIO(r.content))
        im.load()
        im = im.convert("RGB")
        if im.width < min_w or im.height < min_h:
            return None
        return im
    except Exception:  # noqa: BLE001
        return None


def text_amount(im: Image.Image) -> int:
    """사진 속 글자 수를 대략 센다(tesseract). 글자가 많으면 광고·안내물일 가능성이 높다."""
    if not shutil.which("tesseract"):
        return 0
    with tempfile.NamedTemporaryFile(suffix=".png") as f:
        small = im.copy()
        small.thumbnail((1200, 1200))
        small.save(f.name)
        p = subprocess.run(["tesseract", f.name, "-", "-l", "kor+eng", "--psm", "11", "tsv"],
                           capture_output=True, text=True, timeout=60)
    n = 0
    for line in p.stdout.splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) < 12:
            continue
        try:
            conf = float(cols[10])
        except ValueError:
            continue
        word = cols[11].strip()
        if conf >= 70 and len(word) >= 2 and any(c.isalnum() for c in word):
            n += len(word)
    return n


MAX_TEXT = 3


STATS: dict[str, int] = {}


def _stat(k: str) -> None:
    STATS[k] = STATS.get(k, 0) + 1


def from_naver(query: str, cfg: dict) -> tuple[Image.Image, dict] | None:
    try:
        items = news.search_images(query, display=60)
    except Exception as e:  # noqa: BLE001
        _stat(f"네이버 오류 {str(e)[:60]}")
        return None
    tries = 0
    for it in items:
        if _bad_title(it["title"], cfg):
            _stat("제목 제외")
            continue
        if any(h in it["link"].lower() for h in BLOCK_HOSTS):
            _stat("사이트 제외")
            continue
        if it["height"] and it["height"] < 800:
            _stat("작은 사진")
            continue
        if it["width"] and it["height"] and it["width"] > it["height"] * 2.2:
            _stat("배너 모양")
            continue  # 배너 모양은 광고일 가능성
        tries += 1
        if tries > 15:
            break
        im = _download(it["link"])
        if im is None:
            _stat("내려받기 실패")
            continue
        txt = text_amount(im)
        if txt > MAX_TEXT:
            _stat("글자 많음")
            continue
        return im, {"source": "naver_image", "query": query, "title": it["title"], "url": it["link"], "text_chars": txt}
    return None


def from_cc0(query_en: str) -> tuple[Image.Image, dict] | None:
    if not query_en:
        return None
    try:
        r = requests.get(OPENVERSE, params={"q": query_en, "license": "cc0", "page_size": 20,
                                            "size": "large", "mature": "false"}, headers=UA, timeout=20)
        r.raise_for_status()
        res = r.json().get("results", [])
        _stat(f"CC0 후보 {len(res)}")
        for it in res:
            if _bad_title(it.get("title", ""), {"images": {"exclude_words": ["logo", "ad", "insurance company"]}}):
                continue
            im = _download(it.get("url", ""), min_w=800, min_h=600)
            if im is None:
                _stat("CC0 내려받기 실패")
                continue
            if text_amount(im) <= MAX_TEXT:
                return im, {"source": "openverse_cc0", "query": query_en, "title": it.get("title", ""),
                            "url": it.get("foreign_landing_url") or it.get("url"), "license": "CC0",
                            "creator": it.get("creator", "")}
    except Exception as e:  # noqa: BLE001
        _stat(f"CC0 오류 {str(e)[:60]}")
        return None
    return None


def solid(cfg: dict) -> tuple[Image.Image, dict]:
    im = Image.new("RGB", (1080, 1920), cfg["colors"]["background"])
    return im, {"source": "solid", "color": cfg["colors"]["background"]}


def get(scene: dict, cfg: dict, use_net: bool = True) -> tuple[Image.Image, dict]:
    if scene.get("kind") == "recruit" or not use_net:
        return solid(cfg)
    q = scene.get("image_query", "")
    if q:
        got = from_naver(q, cfg)
        if got:
            return got
    got = from_cc0(scene.get("image_query_en", ""))
    if got:
        return got
    return solid(cfg)
