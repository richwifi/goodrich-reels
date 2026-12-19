#!/usr/bin/env bash
# 사용법: save_to_branch.sh <보낼 폴더> <content-out 안의 대상 경로> <커밋 메시지>
# 결과물을 main 이 아닌 content-out 브랜치에만 올린다.
set -euo pipefail
SRC="$1"; DEST="$2"; MSG="$3"
case "$DEST" in
  *..*|/*|*\\*) echo "허용되지 않는 경로: $DEST"; exit 1;;
esac
G="git -c core.quotepath=false"
BR=content-out
WT="$(mktemp -d)"
ROOT="$(pwd)"
cleanup() { cd "$ROOT"; git worktree remove --force "$WT" >/dev/null 2>&1 || true; git worktree prune; }
trap cleanup EXIT
$G config user.name  "reels-bot"
$G config user.email "reels-bot@users.noreply.github.com"
if git ls-remote --exit-code --heads origin "$BR" >/dev/null 2>&1; then
  $G fetch -q --depth=1 origin "$BR"
  $G worktree add -q "$WT" "origin/$BR"
  (cd "$WT" && $G checkout -q -B "$BR")
else
  $G worktree add -q --detach "$WT"
  (cd "$WT" && $G checkout -q --orphan "$BR" && $G rm -rq . >/dev/null 2>&1 || true)
  (cd "$WT" && find . -mindepth 1 -maxdepth 1 ! -name .git -exec rm -rf {} +)
  echo "# 릴스 결과물 브랜치 (main 에 합치지 않음)" > "$WT/README.md"
fi
mkdir -p "$WT/$DEST"
cp -R "$SRC"/. "$WT/$DEST"/
cd "$WT"
$G add -A
if $G diff --cached --quiet; then echo "바뀐 내용 없음"; exit 0; fi
$G commit -q -m "$MSG"
for i in 1 2 3 4; do
  if $G push -q origin "$BR"; then echo "content-out/$DEST 저장 완료"; exit 0; fi
  sleep $((i*3)); $G pull -q --rebase origin "$BR" || true
done
echo "저장 실패"; exit 1
