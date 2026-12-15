from __future__ import annotations

import asyncio
import hashlib
import os
from pathlib import Path

import requests
import edge_tts

from src.common import OUTPUT, load_scenes
from src.korean_numbers import spell_korean_numbers


async def edge_speak(text: str, target: Path) -> None:
    communicate = edge_tts.Communicate(text, "ko-KR-InJoonNeural", rate="+7%")
    await communicate.save(str(target))


def eleven_speak(text: str, target: Path, key: str, voice: str) -> None:
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128"
    response = requests.post(url, headers={"xi-api-key": key, "Content-Type": "application/json"},
                             json={"text": text, "model_id": "eleven_multilingual_v2", "language_code": "ko"}, timeout=90)
    response.raise_for_status()
    target.write_bytes(response.content)


def find_korean_voice(key: str) -> str:
    """Choose an account voice tagged for Korean; listing voices does not generate billable audio."""
    response = requests.get(
        "https://api.elevenlabs.io/v2/voices",
        headers={"xi-api-key": key},
        params={"language": "ko", "page_size": 100, "include_total_count": "false"},
        timeout=30,
    )
    response.raise_for_status()
    voices = response.json().get("voices", [])
    return str(voices[0].get("voice_id", "")) if voices else ""


def generate() -> None:
    out = OUTPUT / "audio"
    out.mkdir(parents=True, exist_ok=True)
    force = os.getenv("FORCE_REGENERATE_AUDIO", "").strip() == "1"
    key = os.getenv("ELEVENLABS_API_KEY", "").strip()
    voice = os.getenv("ELEVENLABS_VOICE_ID", "").strip()
    if key and not voice:
        try:
            voice = find_korean_voice(key)
            if voice:
                print("ElevenLabs 계정의 한국어 음성을 자동 선택했습니다.")
            else:
                print("ElevenLabs 계정에서 한국어 음성을 찾지 못해 Edge TTS를 사용합니다.")
        except Exception as exc:
            print(f"ElevenLabs 음성 목록 조회 실패, Edge TTS 사용: {exc}")
    for scene in load_scenes():
        target = out / f"scene_{scene['scene_id']}.mp3"
        narration = spell_korean_numbers(str(scene["narration"]).strip())
        manifest = target.with_suffix(".txt")
        signature = hashlib.sha256((narration + "|ko-KR-InJoonNeural|+7%").encode("utf-8")).hexdigest()
        if (not force and target.exists() and target.stat().st_size and manifest.exists()
                and manifest.read_text(encoding="utf-8").strip() == signature):
            print(f"건너뜀(기존 오디오): {target.name}")
            continue
        if key and voice:
            try:
                eleven_speak(narration, target, key, voice)
            except Exception as exc:
                print(f"ElevenLabs 실패, Edge TTS 폴백({target.name}): {exc}")
                asyncio.run(edge_speak(narration, target))
        else:
            asyncio.run(edge_speak(narration, target))
        manifest.write_text(signature + "\n", encoding="utf-8")
        print(f"생성: {target.name}")


if __name__ == "__main__":
    generate()
