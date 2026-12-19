"""숫자 표기 처리.

- 음성용: 숫자를 한글 읽기로 바꾼다 (1억 7,660만원 → 일억 칠천육백육십만 원).
- 화면·캡션용: 천 단위 쉼표를 넣는다 (17660 → 17,660). 연도(2026년)는 그대로 둔다.
"""
from __future__ import annotations

import re

_DIG = "영일이삼사오육칠팔구"
_SMALL = ["", "십", "백", "천"]
_BIG = ["", "만", "억", "조", "경"]

_NATIVE = {1: "한", 2: "두", 3: "세", 4: "네", 5: "다섯", 6: "여섯", 7: "일곱", 8: "여덟", 9: "아홉",
           10: "열", 20: "스무"}
_NATIVE_TENS = {10: "열", 20: "스물", 30: "서른", 40: "마흔", 50: "쉰", 60: "예순", 70: "일흔", 80: "여든", 90: "아흔"}
# 고유어로 읽는 단위(작은 수일 때)
_NATIVE_COUNTERS = ("곳", "개", "명", "번", "가지", "시간", "살", "군데", "차례", "장", "마리", "개월")


def sino(n: int) -> str:
    """정수를 한자어 읽기로: 17660000 → 천칠백육십육만."""
    if n == 0:
        return "영"
    if n < 0:
        return "마이너스 " + sino(-n)
    out = []
    big = 0
    while n > 0:
        chunk = n % 10000
        if chunk:
            s = ""
            for i in range(3, -1, -1):
                d = (chunk // (10 ** i)) % 10
                if d == 0:
                    continue
                s += ("" if (d == 1 and i > 0) else _DIG[d]) + _SMALL[i]
            # '일만'은 '만'으로 읽는다
            if big == 1 and chunk == 1:
                s = ""
            out.append(s + _BIG[big])
        n //= 10000
        big += 1
    return "".join(reversed(out))


def native(n: int) -> str | None:
    if n <= 0 or n >= 100:
        return None
    if n == 20:
        return "스무"
    tens, ones = (n // 10) * 10, n % 10
    s = _NATIVE_TENS.get(tens, "") if tens else ""
    if ones:
        s += _NATIVE[ones]
    return s


def _decimal(s: str) -> str:
    whole, _, frac = s.partition(".")
    out = sino(int(whole))
    if frac:
        out += " 점 " + "".join(_DIG[int(c)] for c in frac)
    return out


_NUM = r"\d[\d,]*(?:\.\d+)?"


def for_speech(text: str) -> str:
    """음성으로 읽을 문장의 숫자를 한글로 바꾼다."""
    t = text
    for a, b in (("GA", "지에이"), ("FAQ", "자주 묻는 질문"), ("DM", "디엠"), ("CSM", "씨에스엠")):
        t = re.sub(rf"(?<![A-Za-z]){a}(?![A-Za-z])", b, t)

    # 1억 7,660만원 처럼 큰 단위가 이어지는 금액: 숫자+단위 쌍을 각각 읽는다
    def big_unit(m: re.Match) -> str:
        num = m.group(1).replace(",", "")
        unit = m.group(2)
        val = _decimal(num) if "." in num else sino(int(num))
        if unit in ("만", "천만", "백만") and val == "일":
            val = ""
        return val + unit

    t = re.sub(rf"({_NUM})\s*(조|억|천만|백만|만|천)(?=[\s원명건개곳달러억만]|$|[^\w])", big_unit, t)

    # 퍼센트, 퍼센트포인트
    t = re.sub(rf"({_NUM})\s*%p", lambda m: _decimal(m.group(1).replace(",", "")) + " 퍼센트포인트", t)
    t = re.sub(rf"({_NUM})\s*%", lambda m: _decimal(m.group(1).replace(",", "")) + " 퍼센트", t)

    # 고유어 단위: 3곳 → 세 곳
    def counter(m: re.Match) -> str:
        n = int(m.group(1).replace(",", ""))
        nat = native(n)
        return f"{nat} {m.group(2)}" if nat else f"{sino(n)} {m.group(2)}"

    t = re.sub(rf"(\d[\d,]*)\s*({'|'.join(_NATIVE_COUNTERS)})", counter, t)

    # 남은 숫자는 한자어로
    def rest(m: re.Match) -> str:
        s = m.group(0).replace(",", "")
        return _decimal(s)

    t = re.sub(_NUM, rest, t)
    t = re.sub(r"(?<=[만억조천])원", " 원", t)
    return re.sub(r"\s{2,}", " ", t).strip()


def for_display(text: str) -> str:
    """화면·캡션용: 4자리 이상 숫자에 천 단위 쉼표. 연도·날짜·소수는 건드리지 않는다."""
    def comma(m: re.Match) -> str:
        s = m.group(0)
        after = text[m.end(): m.end() + 1]
        before = text[max(0, m.start() - 1): m.start()]
        if after in ("년", ".", "-", "/") or before in (".", "-", "/"):
            return s
        if len(s) == 4 and 1900 <= int(s) <= 2100 and after != "만" and after != "억" and after != "원":
            return s
        return f"{int(s):,}"

    return re.sub(r"(?<![\d,.])\d{4,}(?![\d,])", comma, text)
