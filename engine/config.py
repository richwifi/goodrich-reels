"""지점 설정(accounts/<지점id>.json) 읽기와 검사."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACCOUNTS_DIR = ROOT / "accounts"

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
_HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")

REQUIRED = {
    "id": str,
    "branch": dict,
    "audience": dict,
    "tone": dict,
    "colors": dict,
    "weekly_series": dict,
    "news": dict,
    "topic_review": dict,
    "script_rules": dict,
    "lint_rules": dict,
    "voice": dict,
    "images": dict,
    "recruit": dict,
    "publish": dict,
}


class ConfigError(ValueError):
    pass


def safe_name(name: str) -> str:
    """폴더·지점 이름에 / \\ .. 이 들어가지 못하게 막는다."""
    if not name or "/" in name or "\\" in name or ".." in name or name.startswith("."):
        raise ConfigError(f"허용되지 않는 이름입니다: {name!r}")
    if any(ord(c) < 32 for c in name):
        raise ConfigError(f"제어 문자가 들어 있는 이름입니다: {name!r}")
    return name


def validate(cfg: dict) -> list[str]:
    errors: list[str] = []
    for key, typ in REQUIRED.items():
        if key not in cfg:
            errors.append(f"'{key}' 항목이 없습니다")
        elif not isinstance(cfg[key], typ):
            errors.append(f"'{key}' 형식이 잘못됐습니다")
    if errors:
        return errors

    if not _ID_RE.match(cfg["id"]):
        errors.append("id 는 영문 소문자·숫자·-·_ 만 쓸 수 있습니다")

    for k in ("name", "display", "instagram", "region"):
        if not cfg["branch"].get(k):
            errors.append(f"branch.{k} 가 비어 있습니다")

    for k in ("background", "primary", "accent", "text"):
        if not _HEX_RE.match(str(cfg["colors"].get(k, ""))):
            errors.append(f"colors.{k} 는 #RRGGBB 형식이어야 합니다")

    for d in DAYS:
        s = cfg["weekly_series"].get(d)
        if not isinstance(s, dict) or not s.get("name") or not isinstance(s.get("keywords"), list):
            errors.append(f"weekly_series.{d} 에 name 과 keywords 가 필요합니다")

    news = cfg["news"]
    if not news.get("search_keywords"):
        errors.append("news.search_keywords 가 비어 있습니다")
    if not (1 <= int(news.get("lookback_days", 0)) <= 14):
        errors.append("news.lookback_days 는 1~14 사이여야 합니다")

    sr = cfg["script_rules"]
    if sr.get("scenes") != 6:
        errors.append("script_rules.scenes 는 6 이어야 합니다(표지1+본문4+모집1)")
    if int(sr.get("caption_max_chars", 0)) > 2200:
        errors.append("caption_max_chars 는 2200 이하여야 합니다")

    for cat, pats in cfg["lint_rules"].items():
        for p in pats:
            try:
                re.compile(p)
            except re.error as e:
                errors.append(f"lint_rules.{cat} 의 규칙 {p!r} 이 잘못됐습니다: {e}")

    v = cfg["voice"]
    sp = v.get("speed", 1.0)
    if not (0.7 <= float(sp) <= 1.2):
        errors.append("voice.speed 는 0.7~1.2 사이여야 합니다")

    rc = cfg["recruit"]
    if not rc.get("lines") or not rc.get("support"):
        errors.append("recruit.lines 와 recruit.support 가 필요합니다")

    if cfg["publish"].get("mode") not in ("approval", "auto"):
        errors.append("publish.mode 는 approval 또는 auto 여야 합니다")
    return errors


def load(account_id: str) -> dict:
    safe_name(account_id)
    path = ACCOUNTS_DIR / f"{account_id}.json"
    if not path.is_file():
        raise ConfigError(f"설정 파일이 없습니다: accounts/{account_id}.json")
    cfg = json.loads(path.read_text(encoding="utf-8"))
    errs = validate(cfg)
    if cfg.get("id") != account_id:
        errs.append(f"파일 이름({account_id})과 id({cfg.get('id')})가 다릅니다")
    if errs:
        raise ConfigError("설정 오류:\n- " + "\n- ".join(errs))
    return cfg
