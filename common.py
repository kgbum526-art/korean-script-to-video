from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "input"
OUTPUT = ROOT / "output"
load_dotenv(ROOT / ".env")


def read_script() -> str:
    path = INPUT / "script.txt"
    if not path.exists():
        raise FileNotFoundError(f"대본 파일을 찾을 수 없습니다: {path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("input/script.txt가 비어 있습니다.")
    return text


def duration_for(text: str) -> int:
    count = len(re.sub(r"\s", "", text))
    return max(4, min(6, round(count * 0.15)))


def compact(text: str) -> str:
    return re.sub(r"\s+", "", text)


def split_fallback(text: str) -> list[str]:
    # Keeps the supplied narration verbatim while splitting around natural pauses.
    chunks = re.findall(r"[^.!?。！？\n]+[.!?。！？]?|\n+", text)
    output: list[str] = []
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk:
            continue
        while len(compact(chunk)) > 38:
            cut = min(38, len(chunk))
            for marker in (",", "，", ";", " 그리고 ", " 하지만 ", " 그렇다면 "):
                candidate = chunk.rfind(marker, 15, cut + 1)
                if candidate > 0:
                    cut = candidate + (len(marker) if marker in (",", "，", ";") else 0)
                    break
            else:
                cut = 34
            output.append(chunk[:cut].strip())
            chunk = chunk[cut:].strip()
        if chunk:
            output.append(chunk)
    return output or [text.strip()]


def load_scenes() -> list[dict[str, Any]]:
    path = OUTPUT / "scenes.json"
    if not path.exists():
        raise FileNotFoundError("output/scenes.json이 없습니다. 먼저 1단계를 실행하세요.")
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["scenes"]


def dump_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
