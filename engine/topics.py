"""주제 검수: 점수 매기기, 탈락 거르기, 같은 사안 묶기, 이미 만든 소재 빼기."""
from __future__ import annotations

import re
from datetime import datetime

from .config import DAYS
from .textutil import clean, normalize_abbr, rare_tokens, title_similarity


def _text(a: dict) -> str:
    return f"{a.get('title', '')} {a.get('description', '')}"


def has(word: str, text: str) -> bool:
    """영문 낱말(GA 등)은 앞뒤가 영문이 아닐 때만 맞는 것으로 본다."""
    if re.fullmatch(r"[A-Za-z]+", word):
        return re.search(rf"(?<![A-Za-z]){re.escape(word)}(?![A-Za-z])", text) is not None
    return word in text


def _own_text(a: dict, abbr: dict) -> str:
    return normalize_abbr(_text(a), abbr)


def _days_old(a: dict, now: datetime) -> float:
    return (now - datetime.fromisoformat(a["pub_date"])).total_seconds() / 86400


def same_issue(a: dict, b: dict, abbr: dict, window_days: int = 21) -> str | None:
    """두 기사(또는 기사와 만든 소재)가 같은 사안이면 그 이유를 돌려준다."""
    ua, ub = a.get("url", ""), b.get("url", "")
    if ua and ua == ub:
        return "같은 기사 주소"
    da, db = a.get("pub_date"), b.get("pub_date")
    gap = None
    if da and db:
        gap = abs((datetime.fromisoformat(da) - datetime.fromisoformat(db)).total_seconds()) / 86400
    if gap is not None and gap > window_days:
        return None
    if title_similarity(a.get("title", ""), b.get("title", "")) >= 0.6:
        return "제목이 매우 비슷함"
    ta = rare_tokens(a.get("title", "") + " " + a.get("keywords", ""), abbr)
    tb = rare_tokens(b.get("title", "") + " " + b.get("keywords", ""), abbr)
    common = ta & tb
    if len(common) >= 3:
        return f"흔치 않은 낱말 {len(common)}개 겹침({', '.join(sorted(common)[:5])})"
    if gap is not None and gap <= 1 and len(common) >= 2:
        return "같은 발표의 후속 보도"
    return None


def _loose_same(a: dict, b: dict, abbr: dict) -> bool:
    """화제성 계산용: 3일 안에 제목의 흔치 않은 낱말 2개 이상 겹치면 같은 묶음."""
    gap = abs((datetime.fromisoformat(a["pub_date"]) - datetime.fromisoformat(b["pub_date"])).total_seconds()) / 86400
    return gap <= 3 and len(rare_tokens(a["title"], abbr) & rare_tokens(b["title"], abbr)) >= 2


def cluster(arts: list[dict], abbr: dict) -> list[list[dict]]:
    groups: list[list[dict]] = []
    for a in arts:
        for g in groups:
            if same_issue(a, g[0], abbr, window_days=3) or _loose_same(a, g[0], abbr):
                g.append(a)
                break
        else:
            groups.append([a])
    return groups


def _reject_reason(a: dict, cfg: dict) -> str | None:
    title = a.get("title", "")
    for w in cfg["audience"]["excluded_topics"]:
        if w in title:
            return f"소비자용 주제({w})"
    for w in cfg["topic_review"]["reject_keywords"]:
        if has(w, title):
            return f"제외 주제({w})"
    abbr = cfg["topic_review"]["abbreviations"]
    t_norm = normalize_abbr(title, abbr)
    full = _own_text(a, abbr)
    anchors = [normalize_abbr(k, abbr) for k in cfg["topic_review"]["planner_anchors"]]
    in_title = any(has(k, t_norm) for k in anchors)
    in_desc = any(has(k, full) for k in anchors) and "보험" in t_norm
    if not (in_title or in_desc):
        return "설계사와 관련 없음"
    if not in_title:
        for w in cfg["topic_review"].get("insurer_finance_words", []):
            if has(w, title):
                return f"보험사 재무·경영 기사({w})"
    if title.startswith("[") and any(k in title[:12] for k in ("브리핑", "모음", "오늘의", "주간")):
        return "브리핑 모음"
    return None


def score_group(group: list[dict], cfg: dict, now: datetime) -> dict:
    tr = cfg["topic_review"]
    w = tr["weights"]
    abbr = tr["abbreviations"]
    lead = min(group, key=lambda a: _days_old(a, now))
    text = normalize_abbr(_text(lead) + " " + " ".join(a["title"] for a in group[:8]), abbr)
    days = _days_old(lead, now)
    lookback = cfg["news"]["lookback_days"]
    fresh = max(0.0, w["freshness_max"] * (1 - days / lookback))
    high = [k for k in tr["impact_high"] if has(normalize_abbr(k, abbr), text)]
    mid = [k for k in tr["impact_mid"] if has(normalize_abbr(k, abbr), text)]
    anchors = [normalize_abbr(k, abbr) for k in tr.get("planner_anchors", [])]
    title_norm = normalize_abbr(lead["title"], abbr)
    anchor_in_title = any(has(k, title_norm) for k in anchors)
    if high:
        impact = w["impact_max"] if anchor_in_title else w["impact_max"] * 0.6
    elif mid:
        impact = w["impact_max"] / 2
    else:
        impact = 0
    sources = {a["domain"] for a in group}
    buzz = min(w["buzz_max"], 5 * (len(sources) - 1) + (2 if len(group) > 1 else 0))
    day = DAYS[now.weekday()]
    series = cfg["weekly_series"][day]
    s_hit = [k for k in series["keywords"] if has(normalize_abbr(k, abbr), text)]
    bonus = w["series_bonus"] if s_hit else 0
    prio = {p["domain"]: p["weight"] for p in cfg["news"]["source_priority"]}
    group.sort(key=lambda a: (-max((v for d, v in prio.items() if a["domain"].endswith(d)), default=0),
                              _days_old(a, now)))
    return {
        "title": lead["title"],
        "score": round(fresh + impact + buzz + bonus, 1),
        "detail": {"최신성": round(fresh, 1), "영향도": impact, "화제성": buzz, "요일시리즈": bonus},
        "impact_words": high or mid,
        "series": series["name"] if s_hit else "",
        "days_old": round(days, 1),
        "articles": group,
    }


def review(arts: list[dict], cfg: dict, history: list[dict], now: datetime) -> dict:
    """후보 기사들을 검수해 통과 목록과 탈락 사유를 돌려준다."""
    tr = cfg["topic_review"]
    abbr = tr["abbreviations"]
    lookback = cfg["news"]["lookback_days"]
    rejected: list[dict] = []
    keep: list[dict] = []
    for a in arts:
        if _days_old(a, now) > lookback:
            rejected.append({"title": a["title"], "reason": f"{lookback}일 넘음"})
            continue
        r = _reject_reason(a, cfg)
        if r:
            rejected.append({"title": a["title"], "reason": r})
            continue
        keep.append(a)

    passed, failed = [], []
    for g in cluster(keep, abbr):
        dup = None
        for h in history:
            for a in g:
                dup = same_issue(a, h, abbr, window_days=tr["same_issue_window_days"])
                if dup:
                    dup = f"이미 만든 소재와 같은 사안: 「{h.get('title', '')}」 ({dup})"
                    break
            if dup:
                break
        if dup:
            rejected.append({"title": g[0]["title"], "reason": dup})
            continue
        s = score_group(g, cfg, now)
        if not s["impact_words"]:
            rejected.append({"title": s["title"], "reason": "설계사 영향도 없음", "score": s["score"]})
        elif s["score"] < tr["min_score"]:
            failed.append({"title": s["title"], "reason": f"점수 미달 {s['score']}<{tr['min_score']}",
                           "score": s["score"]})
        else:
            passed.append(s)
    passed.sort(key=lambda s: -s["score"])
    return {
        "date": now.date().isoformat(),
        "series_today": cfg["weekly_series"][DAYS[now.weekday()]]["name"],
        "total_articles": len(arts),
        "passed": passed,
        "below_score": sorted(failed, key=lambda x: -x["score"]),
        "rejected": rejected,
    }


def summary_text(res: dict, top: int = 5) -> str:
    lines = [f"[{res['date']}] 오늘 시리즈: {res['series_today']} · 기사 {res['total_articles']}건"]
    if not res["passed"]:
        lines.append("오늘은 소재 없음")
        reasons: dict[str, int] = {}
        for r in res["rejected"] + res["below_score"]:
            k = r["reason"].split("(")[0].split(":")[0]
            reasons[k] = reasons.get(k, 0) + 1
        for k, v in sorted(reasons.items(), key=lambda x: -x[1])[:6]:
            lines.append(f"  - {k}: {v}건")
        return "\n".join(lines)
    for i, s in enumerate(res["passed"][:top], 1):
        lead = s["articles"][0]
        lines.append(f"{i}. ({s['score']}점) {clean(s['title'])}")
        lines.append(f"   {lead['domain']} · {lead['pub_date'][:10]} · 관련 기사 {len(s['articles'])}건 · {s['detail']}")
    return "\n".join(lines)
