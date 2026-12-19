"""명령 실행 입구: python -m engine <명령> ..."""
from __future__ import annotations

import argparse
import sys

import json
from datetime import datetime
from pathlib import Path

from . import config


def cmd_check_config(args: argparse.Namespace) -> int:
    try:
        cfg = config.load(args.account)
    except config.ConfigError as e:
        print(e)
        return 1
    print(f"설정 정상: {cfg['branch']['display']} ({cfg['branch']['instagram']}, {cfg['branch']['region']})")
    print(f"게시 방식: {cfg['publish']['mode']}")
    print(f"모집 폼 주소: {cfg['recruit']['form_url'] or '(아직 없음)'}")
    return 0


def _load_history(path: str | None) -> list[dict]:
    if path and Path(path).is_file():
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return []


def cmd_collect(args: argparse.Namespace) -> int:
    from . import news, topics
    cfg = config.load(args.account)
    now = datetime.now(news.KST)
    arts = news.collect(cfg, now)
    res = topics.review(arts, cfg, _load_history(args.history), now)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "articles.json").write_text(json.dumps(arts, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "review.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    text = topics.summary_text(res, top=8)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="engine")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check-config", help="지점 설정 파일 검사")
    c.add_argument("account")
    c.set_defaults(func=cmd_check_config)
    c = sub.add_parser("collect", help="뉴스 수집과 주제 검수")
    c.add_argument("account")
    c.add_argument("--history", default=None, help="이미 만든 소재 기록(history.json)")
    c.add_argument("--out", default="out/collect")
    c.set_defaults(func=cmd_collect)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
