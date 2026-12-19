"""명령 실행 입구: python -m engine <명령> ..."""
from __future__ import annotations

import argparse
import sys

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


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="engine")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check-config", help="지점 설정 파일 검사")
    c.add_argument("account")
    c.set_defaults(func=cmd_check_config)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
