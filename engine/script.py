"""대본 검사와 캡션 만들기.

대본(JSON) 형식:
{
  "account": "gold", "date": "2026-12-19", "slug": "수수료분급제",
  "title": "표지 제목",
  "announce": {"date": "2026-12-17", "agency": "금융위원회", "title": "원출처 자료명(보도자료 제목)"},
  "facts": ["근거 기사에서 확인한 사실 한 줄", ...],          # 사실 메모
  "sources": [{"publisher": "연합뉴스", "title": "...", "url": "...", "date": "2026-12-17"}],
  "scenes": [                                                   # 표지 1 + 본문 4 (모집 안내는 자동)
    {"kind": "cover", "headline": "...", "sub": "...", "narration": "...", "image_query": "..."},
    {"kind": "body", "label": "무엇이 바뀌었나", "headline": "...", "lines": ["..."], "narration": "...", "image_query": "..."},
    ...
  ],
  "caption_points": ["핵심 1", "핵심 2", "핵심 3"],
  "keywords": "같은 사안 판정용 핵심 낱말"
}
"""
from __future__ import annotations

import re
from datetime import date

from . import lint
from .config import safe_name
from .korean_num import for_display

BODY_LABELS = ["무엇이 바뀌었나", "적용 대상·시행일", "현장 영향", "지금 확인할 것"]
_UNITS = {"조": 10**12, "억": 10**8, "천만": 10**7, "백만": 10**6, "만": 10**4, "천": 10**3}
_VAL_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(조|억|천만|백만|만|천)?")


class ScriptError(ValueError):
    pass


def number_values(text: str) -> set[float]:
    """문장 속 숫자를 값으로 바꾼다. '1억 7,660만' 은 하나의 값으로 합친다."""
    vals: set[float] = set()
    text = text or ""
    total, last_end = None, -10
    for m in _VAL_RE.finditer(text):
        n = float(m.group(1).replace(",", ""))
        unit = m.group(2)
        v = n * _UNITS[unit] if unit else n
        vals.add(v)
        if unit and total is not None and m.start() - last_end <= 2:
            total += v
            vals.add(total)
        else:
            total = v if unit else None
        last_end = m.end()
        vals.add(n)
    return vals


def _scene_texts(s: dict) -> list[str]:
    return [s.get("headline", ""), s.get("sub", ""), s.get("narration", ""), *s.get("lines", [])]


def all_texts(sc: dict) -> dict[str, str]:
    out = {"제목": sc.get("title", "")}
    for i, s in enumerate(sc.get("scenes", []), 1):
        for j, t in enumerate(_scene_texts(s)):
            if t:
                out[f"{i}장-{j}"] = t
    for i, p in enumerate(sc.get("caption_points", []), 1):
        out[f"캡션{i}"] = p
    return out


def recruit_scene(cfg: dict) -> dict:
    rc = cfg["recruit"]
    narration = (f"{cfg['branch']['name']}이 함께할 설계사를 찾습니다. 신입 환영, 현직도 지원할 수 있습니다. "
                 f"{', '.join(rc['support'])}을 지원합니다. 프로필 링크나 디엠으로 지원하세요.")
    return {"kind": "recruit", "headline": rc["headline"], "lines": rc["lines"],
            "narration": narration, "image_query": ""}


NOTICE_FIELDS = {"sales_type": "영업 형태", "address": "지점 주소", "phone": "대표번호", "recruiter": "채용담당자"}


def compliance_errors(cfg: dict) -> list[str]:
    co = cfg.get("compliance") or {}
    return [f"지점 설정에 채용광고 필수안내용 '{label}' 이 비어 있습니다" for k, label in NOTICE_FIELDS.items()
            if not str(co.get(k, "")).strip()]


def review_line(cfg: dict, review: dict | None) -> str:
    co = cfg["compliance"]
    if not review:
        return co["review_placeholder"]
    return f"{review['number']} ({review['from']} ~ {review['to']})"


def notice_lines(cfg: dict, review: dict | None = None) -> list[str]:
    """채용광고 필수안내문구(굿리치 채용광고 제작가이드)."""
    co = cfg["compliance"]
    return [
        f"보험대리점 {co['agency_name']} (등록번호: {co['agency_reg_no']})",
        f"본 채용공고의 형태는 {co['employment_type']}이며, 영업 형태는 {co['sales_type']}에 해당합니다.",
        f"수수료는 {co['commission_rule']}",
        f"{co['address']} 대표번호: {co['phone']} 채용담당자 {co['recruiter']}",
        review_line(cfg, review),
    ]


def validate(sc: dict, cfg: dict) -> list[str]:
    errs: list[str] = []
    for k in ("account", "date", "slug", "title", "facts", "sources", "scenes", "caption_points", "announce"):
        if not sc.get(k):
            errs.append(f"대본에 '{k}' 가 없습니다")
    if errs:
        return errs
    if sc["account"] != cfg["id"]:
        errs.append("대본의 account 가 지점 설정과 다릅니다")
    try:
        date.fromisoformat(sc["date"])
        safe_name(sc["slug"])
    except Exception as e:  # noqa: BLE001
        errs.append(f"날짜 또는 slug 가 잘못됐습니다: {e}")
    scenes = sc["scenes"]
    if len(scenes) != 5:
        errs.append(f"장면은 표지 1 + 본문 4 = 5개여야 합니다(모집 안내는 자동 추가). 지금 {len(scenes)}개")
    else:
        if scenes[0].get("kind") != "cover":
            errs.append("1장은 표지(cover)여야 합니다")
        for i, s in enumerate(scenes[1:], 2):
            if s.get("kind") != "body":
                errs.append(f"{i}장은 본문(body)이어야 합니다")
            if s.get("label") != BODY_LABELS[i - 2]:
                errs.append(f"{i}장 label 은 '{BODY_LABELS[i - 2]}' 이어야 합니다")
        if "준법감시" not in " ".join(_scene_texts(scenes[4])):
            errs.append("5장(지금 확인할 것)에 소속 회사 준법감시 확인 안내가 있어야 합니다")
    for i, s in enumerate(scenes, 1):
        if not s.get("narration"):
            errs.append(f"{i}장에 내레이션이 없습니다")
    if not 3 <= len(sc["caption_points"]) <= 5:
        errs.append("캡션 핵심은 3~5줄이어야 합니다")
    if not sc["announce"].get("title"):
        errs.append("원출처 자료명(announce.title)이 필요합니다. 언론 재인용은 심의 증빙으로 인정되지 않습니다")
    title = sc["title"]
    if title.rstrip().endswith("?"):
        errs.append("질문형 제목은 쓰지 않습니다")
    for s in sc["sources"]:
        if not (s.get("url", "").startswith("http") and s.get("publisher") and s.get("date")):
            errs.append("출처마다 publisher, url, date 가 필요합니다")

    # 출처 없는 숫자 금지: 사실 메모에 없는 숫자는 쓰지 않는다
    fact_vals = number_values(" ".join(sc["facts"]) + " " + sc["announce"].get("date", ""))
    for where, t in all_texts(sc).items():
        for m in _VAL_RE.finditer(t):
            vals = number_values(m.group(0))
            if not vals & fact_vals:
                errs.append(f"사실 메모에 없는 숫자: {where} '{m.group(0).strip()}'")

    hits = lint.check(all_texts(sc), cfg)
    errs += [f"금지 표현 {h}" for h in hits]
    return compliance_errors(cfg) + errs


def build_caption(sc: dict, cfg: dict, review: dict | None = None) -> str:
    rs = cfg["script_rules"]
    rc = cfg["recruit"]
    pubs = []
    for s in sc["sources"]:
        if s["publisher"] not in pubs:
            pubs.append(s["publisher"])
    an = sc["announce"]
    parts = [
        sc["title"],
        "",
        *[f"▪️ {p}" for p in sc["caption_points"]],
        "",
        f"📄 원출처: {an.get('agency', '')} 「{an.get('title', '')}」 ({an['date']})",
        f"📰 보도: {', '.join(pubs)}",
        rs["disclaimer"],
        cfg["compliance"]["opinion_note"],
        "",
        f"📢 {rc['headline']}",
        *[f"✔ {l}" for l in rc["lines"]],
        rc.get("note", ""),
    ]
    # 필수안내문구는 등록번호·전화번호가 바뀌지 않도록 숫자 꾸밈 없이 그대로 붙인다
    tail = ["", "[필수 안내]", *[f"· {l}" for l in notice_lines(cfg, review)], "", " ".join(rs["hashtags"])]
    cap = for_display("\n".join(parts).strip()) + "\n" + "\n".join(tail)
    if len(cap) > rs["caption_max_chars"]:
        raise ScriptError(f"캡션이 {len(cap)}자로 너무 깁니다(최대 {rs['caption_max_chars']}자)")
    caps_hits = lint.check({"캡션": cap}, cfg)
    if caps_hits:
        raise ScriptError("캡션 금지 표현: " + "; ".join(caps_hits))
    return cap


def folder_name(sc: dict) -> str:
    return safe_name(f"{sc['date']}_{sc['slug']}")
