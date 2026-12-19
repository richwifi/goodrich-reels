"""음성 만들기: ElevenLabs(다국어 모델, 빠르기 1.2) → 실패하면 edge-tts(ko-KR-SunHiNeural, +20%)."""
from __future__ import annotations

import asyncio
import os
import subprocess
from pathlib import Path

import requests

from .korean_num import for_speech

EL_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice}"


class TTSError(RuntimeError):
    pass


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


API = "https://api.elevenlabs.io"
_VOICE_CACHE: dict[str, str] = {}


def resolve_voice(key: str, cfg: dict, log=print) -> str:
    """목소리 ID 정하기: Secrets → 계정에 이미 추가한 '굿리치 내레이션' → 목소리 라이브러리에서 한국어 목소리 자동 추가 → 기본 목소리."""
    v = os.environ.get("ELEVENLABS_VOICE_ID", "").strip()
    if v:
        return v
    if "id" in _VOICE_CACHE:
        return _VOICE_CACHE["id"]
    ap = cfg["voice"].get("auto_pick", {})
    name = ap.get("name", "굿리치 내레이션")
    h = {"xi-api-key": key}
    chosen = ""
    try:
        r = requests.get(f"{API}/v2/voices", params={"search": name, "page_size": 20}, headers=h, timeout=30)
        if r.status_code == 200:
            for vo in r.json().get("voices", []):
                if vo.get("name") == name:
                    chosen = vo["voice_id"]
                    log(f"  목소리: 계정에 있는 '{name}' 사용")
                    break
        else:
            log(f"  목소리 목록 조회 불가 HTTP {r.status_code}")
        if not chosen:
            r = requests.get(f"{API}/v1/shared-voices", headers=h, timeout=30,
                             params={"language": ap.get("language", "ko"), "gender": ap.get("gender", "female"),
                                     "page_size": 50, "sort": "usage_character_count_1y"})
            if r.status_code == 200:
                cands = r.json().get("voices", [])
                pref = ap.get("prefer_use_cases", [])
                cands.sort(key=lambda x: (pref.index(x.get("use_case")) if x.get("use_case") in pref else 99,
                                          -int(x.get("usage_character_count_1y") or 0)))
                for c in cands[:5]:
                    a = requests.post(f"{API}/v1/voices/add/{c['public_owner_id']}/{c['voice_id']}",
                                      headers=h, json={"new_name": name}, timeout=30)
                    if a.status_code == 200:
                        chosen = a.json().get("voice_id", "")
                        log(f"  목소리: 라이브러리의 한국어 목소리 '{c.get('name')}'({c.get('use_case')})를 '{name}'으로 추가")
                        break
                    log(f"  목소리 추가 실패 HTTP {a.status_code}: {a.text[:160].replace(key, '***')}")
            else:
                log(f"  목소리 라이브러리 조회 불가 HTTP {r.status_code}")
    except requests.RequestException as e:
        log(f"  목소리 찾기 오류: {e}")
    if not chosen:
        chosen = ap.get("default_voice_id", "21m00Tcm4TlvDq8ikWAM")
        log("  목소리: 기본 목소리 사용")
    _VOICE_CACHE["id"] = chosen
    return chosen


def elevenlabs(text: str, out: Path, cfg: dict) -> None:
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key:
        raise TTSError("ELEVENLABS_API_KEY Secret 이 없습니다")
    voice = resolve_voice(key, cfg)
    v = cfg["voice"]
    body = {
        "text": text,
        "model_id": v.get("elevenlabs_model", "eleven_multilingual_v2"),
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "use_speaker_boost": True,
                           "speed": float(v.get("speed", 1.2))},
    }
    r = requests.post(EL_URL.format(voice=voice), params={"output_format": "mp3_44100_128"},
                      headers={"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"},
                      json=body, timeout=120)
    if r.status_code != 200:
        raise TTSError(f"ElevenLabs HTTP {r.status_code}: {r.text[:200].replace(key, '***')}")
    out.write_bytes(r.content)


def edge(text: str, out: Path, cfg: dict) -> None:
    import edge_tts  # 설치 필요: requirements.txt
    fb = cfg["voice"]["fallback"]

    async def run():
        await edge_tts.Communicate(text, fb.get("voice", "ko-KR-SunHiNeural"), rate=fb.get("rate", "+20%")).save(str(out))

    asyncio.run(run())


def synth(text: str, out: Path, cfg: dict, log=print) -> dict:
    """한 장면의 내레이션을 음성 파일로. 어떤 엔진을 썼는지 돌려준다."""
    spoken = for_speech(text)
    errors = []
    for name, fn in (("elevenlabs", elevenlabs), ("edge-tts", edge)):
        try:
            fn(spoken, out, cfg)
            if out.exists() and out.stat().st_size > 1000:
                return {"engine": name, "spoken_text": spoken, "seconds": round(duration(out), 2)}
            errors.append(f"{name}: 빈 파일")
        except Exception as e:  # noqa: BLE001
            errors.append(f"{name}: {e}")
            log(f"  음성 {name} 실패 → 다음 방법 시도 ({str(e)[:120]})")
    raise TTSError("음성 만들기 실패: " + " / ".join(errors))
