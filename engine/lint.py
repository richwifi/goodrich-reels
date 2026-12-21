"""금지 표현 검수. 하나라도 걸리면 렌더를 멈춘다."""
from __future__ import annotations

import re

LABELS = {
    "income_promise": "소득·정착지원금 금액 장담",
    "sales_push": "가입·해지·승환 권유",
    "scarcity_marketing": "절판 마케팅",
    "defamation": "특정 회사·개인 비방",
    "contact_in_comments": "댓글로 연락처 받기",
    "employment_form": "고용 형태 오인(위촉직만 가능)",
    "sensational": "자극적 표현",
    "assertive": "근거 없는 단정·과장",
    "direct_sales": "다이렉트·온라인 판매 오인",
    "remodeling": "리모델링 보험료 절감 오인",
    "silson_full": "실손 전액 보상 오인",
    "insurer_name": "보험회사명 노출",
}

# 보험회사명 노출 금지(심의 가이드북 Ⅳ-2). 사진 거르기와 같은 목록을 쓴다.
def _insurer_hits(texts: dict[str, str]) -> list[str]:
    from .images import INSURERS
    hits = []
    for where, t in texts.items():
        for name in INSURERS:
            if name != "굿리치" and name in (t or ""):
                hits.append(f"[{LABELS['insurer_name']}] {where}: '{name}'")
    return hits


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
    return hits + _insurer_hits(texts)
