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


def elevenlabs(text: str, out: Path, cfg: dict) -> None:
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    voice = os.environ.get("ELEVENLABS_VOICE_ID", "").strip()
    if not key or not voice:
        raise TTSError("ELEVENLABS_API_KEY / ELEVENLABS_VOICE_ID Secrets 가 없습니다")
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
