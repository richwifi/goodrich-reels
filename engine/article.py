"""기사 본문 가져오기(사실 메모 작성용). GitHub Actions 에서 실행된다."""
from __future__ import annotations

import re

import requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
SELECTORS = ["#dic_area", "#newsct_article", "#articleBodyContents", "#article-view-content-div",
             "#articleBody", "#article_body", "#newsEndContents", ".article_body", ".article-body",
             ".news_body", "#news_body_area", "[itemprop=articleBody]", "article"]


def fetch_text(url: str, max_chars: int = 6000) -> dict:
    try:
        r = requests.get(url, headers=UA, timeout=20)
        if r.encoding is None or r.encoding.lower() in ("iso-8859-1", "ascii"):
            r.encoding = r.apparent_encoding
        soup = BeautifulSoup(r.text, "html.parser")
    except Exception as e:  # noqa: BLE001
        return {"url": url, "ok": False, "error": str(e)[:200]}
    for t in soup(["script", "style", "noscript", "iframe", "figure", "figcaption"]):
        t.decompose()
    meta_date = ""
    for key in ("article:published_time", "og:regDate", "pubdate"):
        m = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
        if m and m.get("content"):
            meta_date = m["content"]
            break
    body = None
    for sel in SELECTORS:
        el = soup.select_one(sel)
        if el and len(el.get_text(strip=True)) > 200:
            body = el
            break
    if body is not None:
        text = body.get_text("\n", strip=True)
    else:
        ps = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
        text = "\n".join(p for p in ps if len(p) >= 30)
    text = re.sub(r"\n{2,}", "\n", text)
    title = (soup.find("meta", attrs={"property": "og:title"}) or {}).get("content", "") if soup.find("meta", attrs={"property": "og:title"}) else ""
    return {"url": url, "ok": len(text) > 150, "title": title, "published": meta_date, "text": text[:max_chars]}


def for_topics(review: dict, top: int = 6, per_topic: int = 3) -> list[dict]:
    out = []
    for i, t in enumerate(review.get("passed", [])[:top], 1):
        arts = []
        for a in t["articles"][:per_topic]:
            url = a.get("naver_link") if "n.news.naver.com" in a.get("naver_link", "") else a["url"]
            got = fetch_text(url)
            got.update({"domain": a["domain"], "pub_date": a["pub_date"], "list_title": a["title"]})
            arts.append(got)
        out.append({"rank": i, "title": t["title"], "score": t["score"], "articles": arts})
    return out
