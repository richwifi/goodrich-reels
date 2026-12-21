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
    if not args.no_text:
        from . import article
        texts = article.for_topics(res)
        (out / "topic_texts.json").write_text(json.dumps(texts, ensure_ascii=False, indent=1), encoding="utf-8")
    text = topics.summary_text(res, top=8)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    from . import render, script as scriptmod
    cfg = config.load(args.account)
    raw = Path(args.script).read_text(encoding="utf-8")
    sc = json.loads(raw)
    folder = scriptmod.folder_name(sc)
    out = Path(args.out) / folder
    try:
        meta = render.render(sc, cfg, out, use_net=not args.offline)
    except (render.RenderError, scriptmod.ScriptError) as e:
        print(f"❌ 렌더 중단: {e}")
        return 2
    print(f"✅ 렌더 완료: {folder} ({meta['seconds']}초)")
    print("음성:", ", ".join(f"{s['scene']}장={s['voice']}" for s in meta["scenes"]))
    print("사진:", ", ".join(f"{c['scene']}장={c['source']}" for c in meta["images"]))
    Path(args.out, "folder.txt").write_text(folder, encoding="utf-8")
    return 0


def cmd_check_script(args: argparse.Namespace) -> int:
    from . import script as scriptmod
    cfg = config.load(args.account)
    sc = json.loads(Path(args.script).read_text(encoding="utf-8"))
    errs = scriptmod.validate(sc, cfg)
    if errs:
        print("❌ 대본 문제:\n- " + "\n- ".join(errs))
        return 2
    print("✅ 대본 검사 통과")
    print(scriptmod.build_caption(sc, cfg))
    return 0


def cmd_history_add(args: argparse.Namespace) -> int:
    """만든 소재를 기록한다(게시 여부와 상관없이 같은 사안은 다시 만들지 않기 위해)."""
    sc = json.loads(Path(args.script).read_text(encoding="utf-8"))
    hist = _load_history(args.history)
    from . import script as scriptmod
    folder = scriptmod.folder_name(sc)
    hist = [h for h in hist if h.get("folder") != folder]
    src = sc["sources"][0]
    hist.append({"folder": folder, "title": sc["title"], "keywords": sc.get("keywords", ""),
                 "url": src["url"], "pub_date": f"{src['date']}T09:00:00+09:00",
                 "source_titles": [s.get("title", "") for s in sc["sources"]]})
    Path(args.history).write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"기록 추가: {folder} (전체 {len(hist)}건)")
    return 0


def cmd_review_set(args: argparse.Namespace) -> int:
    """회사 심의 통과 후 심의필 번호를 넣는다."""
    import re
    from datetime import date
    from . import render
    cfg = config.load(args.account)
    folder = Path(args.folder)
    if ".." in folder.parts or not (folder / "meta.json").exists():
        print("❌ 폴더가 잘못됐습니다")
        return 2
    num = args.number.strip()
    if not re.match(cfg["compliance"]["review_number_pattern"], num):
        print(f"❌ 심의필 번호 형식이 다릅니다: {num} (예: 리치-준법-2026-0000-0000-광고)")
        return 2
    try:
        d1, d2 = date.fromisoformat(args.start), date.fromisoformat(args.end)
    except ValueError:
        print("❌ 유효기간 날짜는 2026-12-22 처럼 적어 주세요")
        return 2
    if not d1 < d2:
        print("❌ 유효기간 끝 날짜가 시작 날짜보다 앞섭니다")
        return 2
    if date.today() > d2:
        print("❌ 유효기간이 이미 지났습니다")
        return 2
    review = {"number": num, "from": args.start, "to": args.end, "set_on": date.today().isoformat()}
    render.stamp_review(folder, cfg, review)
    print(f"✅ 심의필 번호를 넣었습니다: {num} ({args.start} ~ {args.end})")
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
    c.add_argument("--no-text", action="store_true", help="기사 본문은 가져오지 않음")
    c.set_defaults(func=cmd_collect)
    c = sub.add_parser("render", help="대본으로 영상 만들기")
    c.add_argument("account")
    c.add_argument("--script", required=True)
    c.add_argument("--out", default="out/render")
    c.add_argument("--offline", action="store_true", help="시험용: 네트워크 없이 무음·단색으로")
    c.set_defaults(func=cmd_render)
    c = sub.add_parser("check-script", help="대본 검사와 캡션 미리보기")
    c.add_argument("account")
    c.add_argument("--script", required=True)
    c.set_defaults(func=cmd_check_script)
    c = sub.add_parser("history-add", help="만든 소재 기록")
    c.add_argument("--script", required=True)
    c.add_argument("--history", required=True)
    c.set_defaults(func=cmd_history_add)
    c = sub.add_parser("review-set", help="심의 통과 후 심의필 번호 넣기")
    c.add_argument("account")
    c.add_argument("--folder", required=True)
    c.add_argument("--number", required=True)
    c.add_argument("--start", required=True, help="유효기간 시작 2026-12-22")
    c.add_argument("--end", required=True, help="유효기간 끝 2027-12-21")
    c.set_defaults(func=cmd_review_set)
    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
