"""금지 표현 검수. 하나라도 걸리면 렌더를 멈춘다."""
from __future__ import annotations

import re

LABELS = {
    "income_promise": "소득·정착지원금 금액 장담",
    "sales_push": "가입·해지·승환 권유",
    "scarcity_marketing": "절판 마케팅",
    "defamation": "특정 회사·개인 비방",
    "contact_in_comments": "댓글로 연락처 받기",
}


def check(texts: dict[str, str], cfg: dict) -> list[str]:
    """texts: {"어디": "문장"} → 걸린 내용 목록."""
    hits = []
    for cat, pats in cfg["lint_rules"].items():
        for p in pats:
            rx = re.compile(p)
            for where, t in texts.items():
                m = rx.search(t or "")
                if m:
                    hits.append(f"[{LABELS.get(cat, cat)}] {where}: '{m.group(0)}'")
    return hits
