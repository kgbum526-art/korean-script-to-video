"""Add a brief pencil arrow from the Bible to the selected record in scene 12."""

from __future__ import annotations

import argparse
import math
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw


WIDTH, HEIGHT, FPS = 1080, 1920, 30


def point(t: float) -> tuple[float, float]:
    # Start at the Bible's gold cross and finish on the chosen record sleeve.
    p0, p1, p2, p3 = (850, 750), (285, 790), (245, 1080), (570, 1260)
    u = 1 - t
    return (
        u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0],
        u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1],
    )


def frame(t: float) -> Image.Image:
    image = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    if t < 0.35 or t > 6.35:
        return image
    progress = min(1.0, max(0.0, (t - 0.35) / 1.45))
    opacity = min(1.0, (6.35 - t) / 0.8)
    points = [point(progress * i / max(1, int(100 * progress))) for i in range(max(1, int(100 * progress)) + 1)]
    pts = [(round(x), round(y)) for x, y in points]
    draw = ImageDraw.Draw(image)
    dark = (26, 17, 12, round(220 * opacity))
    ivory = (255, 213, 104, round(250 * opacity))
    if len(pts) > 1:
        draw.line(pts, fill=dark, width=26, joint="curve")
        draw.line(pts, fill=ivory, width=13, joint="curve")
    if progress >= 0.96:
        x, y = point(1)
        x0, y0 = point(0.96)
        angle = math.atan2(y - y0, x - x0)
        for offset in (-0.55, 0.55):
            a = angle + math.pi + offset
            end = (round(x + 55 * math.cos(a)), round(y + 55 * math.sin(a)))
            draw.line([(round(x), round(y)), end], fill=dark, width=26)
            draw.line([(round(x), round(y)), end], fill=ivory, width=13)
    return image


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="discernment_arrow_") as folder:
        for i in range(FPS * 10):
            frame(i / FPS).save(Path(folder) / f"arrow_{i:04d}.png")
        subprocess.run(
            [
                imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(args.source), "-framerate", str(FPS),
                "-i", str(Path(folder) / "arrow_%04d.png"),
                "-filter_complex", "[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[v]",
                "-map", "[v]", "-an", "-t", "10", "-r", str(FPS),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-pix_fmt", "yuv420p", str(args.output),
            ],
            check=True,
        )


if __name__ == "__main__":
    main()
