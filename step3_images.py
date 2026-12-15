from __future__ import annotations

import os

from google import genai
from google.genai import types

from src.common import INPUT, OUTPUT, load_scenes


def generate() -> None:
    out = OUTPUT / "images"
    out.mkdir(parents=True, exist_ok=True)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        print("GEMINI_API_KEY가 비어 있습니다. 직접 준비한 output/images 파일은 유지합니다.")
        return
    client = genai.Client(api_key=key)
    model = os.getenv("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image")
    character = INPUT / "character.png"
    for scene in load_scenes():
        target = out / f"scene_{scene['scene_id']}.png"
        if target.exists() and target.stat().st_size:
            print(f"건너뜀(기존 이미지): {target.name}")
            continue
        prompt = scene["image_prompt"] + "\nCreate one high-quality 16:9 landscape image, cinematic detail, no text or watermark."
        contents = [prompt]
        if character.is_file():
            contents.insert(0, types.Part.from_bytes(data=character.read_bytes(), mime_type="image/png"))
            contents.append("Use the attached image as the character and art-style reference, preserving its appearance.")
        try:
            response = client.models.generate_content(model=model, contents=contents,
                config=types.GenerateContentConfig(response_modalities=["IMAGE", "TEXT"],
                    image_config=types.ImageConfig(aspect_ratio="16:9", image_size="2K")))
            image_saved = False
            for part in response.parts:
                if getattr(part, "inline_data", None) is not None:
                    part.as_image().save(target)
                    image_saved = True
                    break
            if not image_saved:
                raise RuntimeError("응답에 이미지 데이터가 없습니다")
            print(f"생성: {target.name}")
        except Exception as exc:
            print(f"이미지 생성 실패(Scene {scene['scene_id']}), 수동 이미지 또는 렌더 대체 화면 사용: {exc}")


if __name__ == "__main__":
    generate()
