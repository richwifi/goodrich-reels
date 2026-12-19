# 굿리치 지점 릴스 엔진

현직·예비 보험설계사를 위한 업계 뉴스 릴스(1080x1920, 6장면, 45~60초)를 만들고,
지점장 승인 후 인스타그램에 올리는 도구입니다.

## 구성
- `accounts/<지점id>.json` — 지점마다 다른 내용은 이 파일 하나에만 둡니다.
- `engine/` — 뉴스 수집 → 주제 검수 → 대본 → 금지 표현 검수 → 사진·음성 렌더 → 인스타 게시.
- `.github/workflows/` — 렌더용·게시용 워크플로(둘 다 수동 실행만).
- 결과물은 `content-out` 브랜치의 `<지점id>/<날짜_주제>/` 폴더에 저장됩니다. main 에는 올리지 않습니다.

## 필요한 Secrets
`IG_USER_ID`, `IG_ACCESS_TOKEN`, `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`,
`NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET`

## 설정 검사
    python -m engine check-config gold
## 시험
    python -m unittest discover -s tests
