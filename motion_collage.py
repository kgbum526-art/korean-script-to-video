"""Make subtle, layered motion clips from the project's collage stills.

These clips are a local fallback for scenes without an image-to-video result.
They use a moving camera and an independently drifting foreground paper layer.
The existing narration and subtitles are added later by step4_render.py.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import imageio_ffmpeg
from PIL import Image

from src.common import OUTPUT, ROOT


FPS = 30
WIDTH = 1920
HEIGHT = 1080

# Camera routes alternate so every scene does not have the same push-in.
ROUTES = (
    (1.04, 1.10, 0.18, 0.72, 0.30, 0.56),
    (1.10, 1.04, 0.76, 0.20, 0.52, 0.28),
    (1.06, 1.10, 0.38, 0.60, 0.74, 0.22),
    (1.09, 1.05, 0.58, 0.42, 0.18, 0.76),
)


def paper_foreground(source: Path, destination: Path) -> None:
    """Lift the lower paper surface into a separate translucent depth plane."""
    image = Image.open(source).convert("RGBA")
    width, height = image.size
    top = int(height * 0.75)
    solid = int(height * 0.89)
    alpha = Image.new("L", (width, height))
    # Smooth fade avoids an artificial horizontal seam on irregular paper edges.
    gradient = [0] * top + [round(255 * ((y - top) / (solid - top)) ** 2)
                            for y in range(top, solid)] + [255] * (height - solid)
    alpha.putdata([gradient[y] for y in range(height) for _ in range(width)])
    image.putalpha(alpha)
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination)


def make_clip(scene: dict, *, replace: bool = False) -> Path:
    scene_id = int(scene["scene_id"])
    source = OUTPUT / "images" / f"scene_{scene_id}.png"
    destination = OUTPUT / "clips" / f"scene_{scene_id}.mp4"
    if destination.exists() and not replace:
        return destination
    if not source.exists():
        raise FileNotFoundError(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    foreground = OUTPUT / "motion_layers" / f"scene_{scene_id}_paper.png"
    paper_foreground(source, foreground)

    duration = float(scene["duration"]) + 0.30
    frames = max(1, round(duration * FPS) - 1)
    z0, z1, x0, x1, y0, y1 = ROUTES[(scene_id - 1) % len(ROUTES)]
    # A cosine ease gives the camera a slow start and finish.
    ease = f"(1-cos(PI*on/{frames}))/2"
    zoom = f"{z0:.3f}+({z1-z0:.3f})*{ease}"
    x = f"(iw-iw/zoom)*({x0:.3f}+({x1-x0:.3f})*{ease})"
    y = f"(ih-ih/zoom)*({y0:.3f}+({y1-y0:.3f})*{ease})"
    graph = (
        f"[0:v]zoompan=z='{zoom}':x='{x}':y='{y}':d=1:"
        f"s={WIDTH}x{HEIGHT}:fps={FPS},format=rgba[back];"
        f"[1:v]scale={WIDTH}:{HEIGHT},format=rgba[paper];"
        f"[back][paper]overlay=x='7*sin(2*PI*t/{duration:.3f})':"
        f"y='4*sin(2*PI*t/{duration:.3f}+1.57)':eval=frame:shortest=1,"
        "format=yuv420p[v]"
    )
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    command = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-framerate", str(FPS), "-i", str(source),
        "-loop", "1", "-framerate", str(FPS), "-i", str(foreground),
        "-filter_complex", graph, "-map", "[v]", "-an",
        "-t", f"{duration:.3f}", "-r", str(FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-pix_fmt", "yuv420p", str(destination),
    ]
    subprocess.run(command, check=True, cwd=ROOT)
    return destination


def main() -> None:
    scenes = json.loads((OUTPUT / "scenes.json").read_text(encoding="utf-8"))["scenes"]
    for scene in scenes:
        clip = make_clip(scene)
        print(clip, flush=True)


if __name__ == "__main__":
    main()
