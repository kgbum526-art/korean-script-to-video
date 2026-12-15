"""Build the portrait short from newly generated portrait video and artwork."""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg

from src.common import OUTPUT, ROOT, load_scenes
from src.step4_vertical import FPS, HEIGHT, TRANSITION, WIDTH, subtitle_card


def run(*args: str) -> None:
    subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", *args],
        check=True,
        cwd=ROOT,
    )


def extract_clips(export: Path) -> None:
    if not export.is_file():
        raise FileNotFoundError(export)
    clips = OUTPUT / "clips_vertical"
    clips.mkdir(parents=True, exist_ok=True)
    # The first thirteen Google Vids scenes are ten seconds each. The exported
    # tail contains an empty editing scene, so the final scene uses its clean
    # portrait artwork with a controlled camera move instead.
    scene_length = 140.4 / 14
    for number in range(1, 14):
        target = clips / f"scene_{number}.mp4"
        if target.is_file() and target.stat().st_size > 100_000:
            continue
        run(
            "-ss", f"{(number - 1) * scene_length:.4f}", "-i", str(export),
            "-t", "10", "-an", "-r", str(FPS), "-c:v", "libx264",
            "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            str(target),
        )
        print(f"새 세로 클립 {number}/14 추출", flush=True)

    target = clips / "scene_14.mp4"
    if not target.is_file() or target.stat().st_size < 100_000:
        image = OUTPUT / "images_vertical" / "scene_14.png"
        if not image.is_file():
            raise FileNotFoundError(image)
        run(
            "-loop", "1", "-framerate", str(FPS), "-i", str(image),
            "-vf", (
                "scale=1188:2112,"
                "zoompan=z='min(zoom+0.00028,1.09)':"
                "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d=1:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
            ),
            "-frames:v", "300", "-an", "-c:v", "libx264",
            "-preset", "veryfast", "-crf", "20", str(target),
        )
        print("마지막 세로 장면 카메라 움직임 완료", flush=True)


def render(source_audio_video: Path, output: Path) -> None:
    scenes = load_scenes()
    durations = [float(scene["duration"]) for scene in scenes]
    total = sum(durations)
    clips = OUTPUT / "clips_vertical"
    with tempfile.TemporaryDirectory(prefix="vertical_native_", dir=OUTPUT) as folder:
        temp = Path(folder)
        segments: list[Path] = []
        for index, scene in enumerate(scenes):
            number = int(scene["scene_id"])
            clip = clips / f"scene_{number}.mp4"
            if not clip.is_file():
                raise FileNotFoundError(clip)
            length = durations[index] + (TRANSITION if index < len(scenes) - 1 else 0)
            caption = temp / f"caption_{number}.png"
            subtitle_card(caption, scene)
            segment = temp / f"segment_{number}.mp4"
            run(
                "-i", str(clip), "-loop", "1", "-framerate", str(FPS),
                "-t", f"{length:.3f}", "-i", str(caption),
                "-filter_complex", (
                    f"[0:v]fps={FPS},scale={WIDTH}:{HEIGHT}:"
                    "force_original_aspect_ratio=increase,"
                    f"crop={WIDTH}:{HEIGHT},trim=duration={length:.3f},"
                    "setpts=PTS-STARTPTS,setsar=1[base];"
                    "[1:v]format=rgba[caption];"
                    "[base][caption]overlay=0:0:shortest=1,format=yuv420p[v]"
                ),
                "-map", "[v]", "-an", "-t", f"{length:.3f}",
                "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "18", "-pix_fmt", "yuv420p", str(segment),
            )
            segments.append(segment)
            print(f"자막 합성 {number}/{len(scenes)} 완료", flush=True)

        inputs = []
        for segment in segments:
            inputs += ["-i", str(segment)]
        inputs += ["-i", str(source_audio_video)]
        filters = [
            f"[{i}:v]fps={FPS},settb=AVTB,setpts=PTS-STARTPTS[v{i}]"
            for i in range(len(segments))
        ]
        current = "v0"
        elapsed = 0.0
        for i in range(1, len(segments)):
            elapsed += durations[i - 1]
            label = f"xf{i}"
            filters.append(
                f"[{current}][v{i}]xfade=transition=fade:"
                f"duration={TRANSITION}:offset={elapsed:.3f}[{label}]"
            )
            current = label
        run(
            *inputs, "-filter_complex", ";".join(filters),
            "-map", f"[{current}]", "-map", f"{len(segments)}:a:0",
            "-t", f"{total:.3f}", "-r", str(FPS),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
            "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart",
            str(output),
        )
    print(f"완료: {output}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--export", type=Path, required=True)
    parser.add_argument("--source", type=Path, default=OUTPUT / "final.mp4")
    parser.add_argument("--output", type=Path, default=OUTPUT / "final_9x16_regenerated.mp4")
    args = parser.parse_args()
    extract_clips(args.export)
    render(args.source, args.output)
