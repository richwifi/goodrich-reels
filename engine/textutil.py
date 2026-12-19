"""한국어 기사 제목·요약을 비교하기 위한 간단한 낱말 처리."""
from __future__ import annotations

import difflib
import html
import re

_TAG_RE = re.compile(r"<[^>]+>")
_WORD_RE = re.compile(r"[0-9A-Za-z가-힣%]+")

# 긴 것부터 떼어 낸다
_JOSA = sorted(
    """으로부터 에서부터 이라도 에게서 까지는 에서는 으로는 이라는 라는 이었다 였다 했다 한다 된다
    된 하는 에서 에게 으로 부터 까지 보다 처럼 마저 조차 이나 이며 이고 하고 과의 와의
    은 는 이 가 을 를 의 에 로 와 과 도 만 나 며 고""".split(),
    key=len, reverse=True,
)

# 업계 기사 어디에나 나오는 낱말: '흔치 않은 낱말' 비교에서 뺀다
COMMON = set("""
보험 보험사 보험업계 업계 설계사 보험설계사 법인보험대리점 대리점 GA 금융 회사 시장 고객 소비자
관련 대한 위해 통해 따라 이번 올해 내년 지난해 최근 오늘 기자 뉴스 사진 단독 종합 속보
있다 없다 것 등 및 또 더 수 중 전 후 개 명 건 년 월 일 위 원 억 만 천 조
상품 판매 영업 계약 가입 제도 방안 추진 예정 발표 확대 강화 개선 도입 시행 운영 지원 기준 규정
금융당국 당국 정부 업체 기업 대형 중소형 주요 전체 일부 상황 문제 우려 필요 가능
""".split())


def clean(text: str) -> str:
    """<b> 태그와 &quot; 같은 기호를 정리한다."""
    return re.sub(r"\s+", " ", html.unescape(_TAG_RE.sub("", text or ""))).strip()


def _strip_josa(w: str) -> str:
    if re.fullmatch(r"[0-9A-Za-z%]+", w):
        return w
    for j in _JOSA:
        if len(w) > len(j) + 1 and w.endswith(j):
            return w[: -len(j)]
    return w


def normalize_abbr(text: str, abbr: dict[str, str]) -> str:
    """줄임말을 하나로 통일한다(금소법 → 금융소비자보호법 등)."""
    for short in sorted(abbr, key=len, reverse=True):
        full = abbr[short]
        if short == full:
            continue
        text = re.sub(rf"(?<![가-힣A-Za-z]){re.escape(short)}", full, text)
    return text


def tokens(text: str, abbr: dict[str, str] | None = None) -> set[str]:
    text = clean(text)
    if abbr:
        text = normalize_abbr(text, abbr)
    out = set()
    for w in _WORD_RE.findall(text):
        w = _strip_josa(w)
        if len(w) >= 2 or re.fullmatch(r"\d+", w):
            out.add(w)
    return out


def rare_tokens(text: str, abbr: dict[str, str] | None = None) -> set[str]:
    return {t for t in tokens(text, abbr) if t not in COMMON and not re.fullmatch(r"\d{1,2}", t)}


def title_similarity(a: str, b: str) -> float:
    na = re.sub(r"[^0-9A-Za-z가-힣]", "", clean(a))
    nb = re.sub(r"[^0-9A-Za-z가-힣]", "", clean(b))
    if not na or not nb:
        return 0.0
    return difflib.SequenceMatcher(None, na, nb).ratio()
