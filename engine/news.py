"""NAVER API HUB 검색(뉴스·이미지) 호출.

공식 가이드: https://api.ncloud-docs.com/docs/naver-api-hub-overview
- 주소: https://naverapihub.apigw.ntruss.com/search/v1/news , /search/v1/image
- 헤더: X-NCP-APIGW-API-KEY-ID(Client ID), X-NCP-APIGW-API-KEY(Client Secret)
- 검색 API 하루 호출 한도 25,000회
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import requests

from .textutil import clean

BASE = "https://naverapihub.apigw.ntruss.com"
KST = timezone(timedelta(hours=9))


class NaverError(RuntimeError):
    pass


def _keys() -> tuple[str, str]:
    cid = os.environ.get("NAVER_CLIENT_ID", "").strip()
    sec = os.environ.get("NAVER_CLIENT_SECRET", "").strip()
    if not cid or not sec:
        raise NaverError("NAVER_CLIENT_ID / NAVER_CLIENT_SECRET Secrets 가 없습니다")
    return cid, sec


def _get(path: str, params: dict, session: requests.Session | None = None) -> dict:
    cid, sec = _keys()
    s = session or requests
    headers = {"X-NCP-APIGW-API-KEY-ID": cid, "X-NCP-APIGW-API-KEY": sec}
    for attempt in range(3):
        r = s.get(BASE + path, params=params, headers=headers, timeout=20)
        if r.status_code == 200:
            return r.json()
        if r.status_code in (429, 500, 502, 503) and attempt < 2:
            time.sleep(2 * (attempt + 1))
            continue
        msg = r.text[:300].replace(cid, "***").replace(sec, "***")
        raise NaverError(f"네이버 검색 오류 HTTP {r.status_code}: {msg}")
    raise NaverError("네이버 검색 재시도 실패")


def parse_pubdate(s: str) -> datetime | None:
    try:
        d = parsedate_to_datetime(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=KST)
        return d.astimezone(KST)
    except (TypeError, ValueError):
        return None


def search_news(query: str, display: int = 100, start: int = 1, session=None) -> list[dict]:
    data = _get("/search/v1/news", {"query": query, "display": display, "start": start,
                                     "sort": "date", "format": "json"}, session)
    out = []
    for it in data.get("items", []):
        d = parse_pubdate(it.get("pubDate", ""))
        url = it.get("originallink") or it.get("link") or ""
        out.append({
            "title": clean(it.get("title", "")),
            "description": clean(it.get("description", "")),
            "url": url,
            "naver_link": it.get("link", ""),
            "domain": urlparse(url).netloc.lower().removeprefix("www."),
            "pub_date": d.isoformat() if d else "",
            "query": query,
        })
    return out


def collect(cfg: dict, now: datetime | None = None, session=None) -> list[dict]:
    """설정의 검색어마다 최신 뉴스를 모아 기사 주소 기준으로 중복을 없앤다."""
    now = now or datetime.now(KST)
    cutoff = now - timedelta(days=int(cfg["news"]["lookback_days"]))
    seen: dict[str, dict] = {}
    for q in cfg["news"]["search_keywords"]:
        for art in search_news(q, session=session):
            if not art["url"] or not art["pub_date"]:
                continue
            if datetime.fromisoformat(art["pub_date"]) < cutoff:
                continue
            key = art["url"].split("?")[0].rstrip("/") if "idxno" not in art["url"] else art["url"]
            if key in seen:
                seen[key].setdefault("queries", [seen[key]["query"]]).append(q)
                continue
            seen[key] = art
        time.sleep(0.15)
    return sorted(seen.values(), key=lambda a: a["pub_date"], reverse=True)


def search_images(query: str, display: int = 30, session=None) -> list[dict]:
    data = _get("/search/v1/image", {"query": query, "display": display, "sort": "sim",
                                      "filter": "large", "format": "json"}, session)
    return [{"title": clean(i.get("title", "")), "link": i.get("link", ""),
             "thumbnail": i.get("thumbnail", ""),
             "width": int(i.get("sizewidth") or 0), "height": int(i.get("sizeheight") or 0)}
            for i in data.get("items", [])]
