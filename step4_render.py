from __future__ import annotations

import json
import shutil
import subprocess
import sys
import wave
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from src.common import INPUT, OUTPUT, ROOT, load_scenes

REMOTION = ROOT / "src" / "remotion"
PUBLIC = REMOTION / "public" / "generated"


def subtitle_card(path: Path, subtitle: str) -> None:
    """Render a fixed Korean subtitle card as a transparent 1080p overlay."""
    font_candidates = (
        Path("/System/Library/Fonts/AppleSDGothicNeo.ttc"),
        Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
        Path("/Library/Fonts/Arial Unicode.ttf"),
    )
    font_path = next((candidate for candidate in font_candidates if candidate.is_file()), None)
    font = ImageFont.truetype(str(font_path), 50) if font_path else ImageFont.load_default()
    overlay = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.rounded_rectangle(
        (145, 888, 1775, 1035), radius=20,
        fill=(8, 10, 14, 182), outline=(255, 255, 255, 38), width=2,
    )
    draw.multiline_text(
        (960, 961), subtitle, font=font, fill=(255, 255, 255, 255),
        spacing=8, align="center", anchor="mm",
        stroke_width=1, stroke_fill=(0, 0, 0, 190),
    )
    overlay.save(path)


def render_with_ffmpeg(scenes: list[dict], final: Path, bgm: Path) -> None:
    """Render a Ken Burns fallback when Remotion's Chromium cannot start."""
    try:
        import imageio_ffmpeg
    except ImportError as exc:
        raise RuntimeError("FFmpeg 폴백에 imageio-ffmpeg가 필요합니다. setup.command를 다시 실행하세요.") from exc

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    final.parent.mkdir(parents=True, exist_ok=True)
    transition_seconds = 0.25
    total_seconds = float(sum(float(scene["duration"]) for scene in scenes))

    with tempfile.TemporaryDirectory(prefix="video_render_", dir=OUTPUT) as temporary:
        temp = Path(temporary)
        segments: list[Path] = []
        durations = [float(scene["duration"]) for scene in scenes]

        for index, scene in enumerate(scenes):
            scene_id = scene["scene_id"]
            duration = durations[index] + (transition_seconds if index < len(scenes) - 1 else 0)
            duration_arg = f"{duration:.3f}"
            image_path = OUTPUT / "images" / f"scene_{scene_id}.png"
            clip_path = OUTPUT / "clips" / f"scene_{scene_id}.mp4"
            subtitle_path = temp / f"subtitle_{scene_id}.png"
            subtitle_card(subtitle_path, str(scene.get("subtitle", "")))
            segment_path = temp / f"segment_{scene_id}.mp4"
            segments.append(segment_path)

            if clip_path.is_file():
                visual_input = ["-stream_loop", "-1", "-i", str(clip_path)]
                base_filter = (
                    f"[0:v]fps=30,scale=1920:1080:force_original_aspect_ratio=increase,"
                    f"crop=1920:1080,trim=duration={duration_arg},setpts=PTS-STARTPTS,setsar=1[base];"
                )
            elif image_path.is_file():
                visual_input = ["-loop", "1", "-framerate", "30", "-t", duration_arg, "-i", str(image_path)]
                base_filter = (
                    "[0:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
                    "zoompan=z='min(zoom+0.00055,1.06)':d=1:s=1920x1080:fps=30,"
                    f"trim=duration={duration_arg},setpts=PTS-STARTPTS,setsar=1[base];"
                )
            else:
                # Keep the pipeline renderable if an image provider was unavailable.
                placeholder = Image.new("RGB", (1920, 1080), (14, 17, 23))
                placeholder.save(temp / f"placeholder_{scene_id}.png")
                visual_input = ["-loop", "1", "-framerate", "30", "-t", duration_arg,
                                "-i", str(temp / f"placeholder_{scene_id}.png")]
                base_filter = (
                    "[0:v]scale=1920:1080,zoompan=z='min(zoom+0.0003,1.04)':d=1:"
                    f"s=1920x1080:fps=30,trim=duration={duration_arg},setpts=PTS-STARTPTS,setsar=1[base];"
                )

            command = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", *visual_input,
                       "-loop", "1", "-framerate", "30", "-t", duration_arg, "-i", str(subtitle_path)]
            graph = (
                base_filter
                + "[1:v]format=rgba[caption];"
                + "[base][caption]overlay=0:0:shortest=1,format=yuv420p[v]"
            )
            command += ["-filter_complex", graph, "-map", "[v]", "-an", "-t", duration_arg,
                        "-r", "30", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                        "-pix_fmt", "yuv420p", str(segment_path)]
            subprocess.run(command, check=True, cwd=ROOT)

        command = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
        for segment in segments:
            command += ["-i", str(segment)]

        audio_indices: list[int] = []
        for scene in scenes:
            audio_path = OUTPUT / "audio" / f"scene_{scene['scene_id']}.mp3"
            if not audio_path.is_file():
                silence_path = temp / f"silence_{scene['scene_id']}.wav"
                with wave.open(str(silence_path), "wb") as wav:
                    wav.setnchannels(1)
                    wav.setsampwidth(2)
                    wav.setframerate(44100)
                    wav.writeframes(b"\x00\x00" * int(float(scene["duration"]) * 44100))
                audio_path = silence_path
            audio_indices.append(len(segments) + len(audio_indices))
            command += ["-i", str(audio_path)]

        narration_path = OUTPUT / "audio" / "narration.mp3"
        narration_index: int | None = None
        if narration_path.is_file():
            narration_index = len(segments) + len(audio_indices)
            command += ["-i", str(narration_path)]

        bgm_index: int | None = None
        if bgm.is_file():
            bgm_index = len(segments) + len(audio_indices) + (1 if narration_index is not None else 0)
            command += ["-stream_loop", "-1", "-i", str(bgm)]

        graph_parts: list[str] = []
        visual_inputs = []
        for index in range(len(segments)):
            graph_parts.append(f"[{index}:v]fps=30,settb=AVTB,setpts=PTS-STARTPTS[v{index}]")
            visual_inputs.append(f"[v{index}]")

        current_label = "v0"
        elapsed = 0.0
        for index in range(1, len(segments)):
            elapsed += durations[index - 1]
            output_label = f"xf{index}"
            graph_parts.append(
                f"[{current_label}][v{index}]xfade=transition=fade:duration={transition_seconds}:"
                f"offset={elapsed:.3f}[{output_label}]"
            )
            current_label = output_label

        if narration_index is not None:
            graph_parts.append(
                f"[{narration_index}:a]aresample=44100,atrim=duration={total_seconds:.3f},"
                f"asetpts=PTS-STARTPTS,apad=pad_dur={total_seconds:.3f},"
                f"atrim=duration={total_seconds:.3f}[narr]"
            )
        else:
            audio_labels = []
            for index, (scene, input_index) in enumerate(zip(scenes, audio_indices)):
                duration_arg = f"{float(scene['duration']):.3f}"
                label = f"a{index}"
                graph_parts.append(
                    f"[{input_index}:a]aresample=44100,atrim=duration={duration_arg},"
                    f"asetpts=PTS-STARTPTS,apad=pad_dur={duration_arg},atrim=duration={duration_arg}[{label}]"
                )
                audio_labels.append(f"[{label}]")
            graph_parts.append(f"{''.join(audio_labels)}concat=n={len(audio_labels)}:v=0:a=1[narr]")

        if bgm_index is not None:
            graph_parts.append(
                f"[{bgm_index}:a]aresample=44100,atrim=duration={total_seconds:.3f},"
                "asetpts=PTS-STARTPTS,volume=0.15[bgm]"
            )
            graph_parts.append("[narr][bgm]amix=inputs=2:duration=longest:dropout_transition=0,alimiter=limit=0.95[aout]")
            audio_output = "[aout]"
        else:
            audio_output = "[narr]"

        command += ["-filter_complex", ";".join(graph_parts), "-map", f"[{current_label}]", "-map", audio_output,
                    "-t", f"{total_seconds:.3f}", "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", str(final)]
        subprocess.run(command, check=True, cwd=ROOT)
        print(f"FFmpeg 폴백 렌더 완료: {final}")


def render() -> None:
    scenes = load_scenes()
    PUBLIC.mkdir(parents=True, exist_ok=True)
    for folder in ("images", "clips", "audio"):
        src = OUTPUT / folder
        dst = PUBLIC / folder
        dst.mkdir(parents=True, exist_ok=True)
        for file in src.glob("*"):
            if file.is_file():
                shutil.copy2(file, dst / file.name)
    bgm = INPUT / "bgm.mp3"
    if bgm.is_file():
        shutil.copy2(bgm, PUBLIC / "bgm.mp3")
    for scene in scenes:
        scene["has_clip"] = (OUTPUT / "clips" / f"scene_{scene['scene_id']}.mp4").is_file()
        scene["has_image"] = (OUTPUT / "images" / f"scene_{scene['scene_id']}.png").is_file()
    narration = OUTPUT / "audio" / "narration.mp3"
    data = {"fps": 30, "width": 1920, "height": 1080, "scenes": scenes,
            "has_bgm": bgm.is_file(), "has_narration": narration.is_file()}
    (REMOTION / "src" / "data.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    final = OUTPUT / "final.mp4"
    npx = REMOTION / "node_modules" / ".bin" / "remotion"
    if not npx.exists():
        npx = Path(shutil.which("npx") or "")
    if not npx.exists():
        raise RuntimeError("Remotion을 찾을 수 없습니다. setup.command를 먼저 더블클릭하세요.")
    command = [str(npx), "render", "src/index.ts", "Main", str(final), "--codec", "h264", "--crf", "18", "--pixel-format", "yuv420p"]
    try:
        subprocess.run(command, cwd=REMOTION, check=True)
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f"Remotion 렌더에 실패했습니다({exc}). FFmpeg 폴백을 시작합니다.", file=sys.stderr)
        render_with_ffmpeg(scenes, final, bgm)
    print(f"완료: {final} (1920x1080, 30fps)")


if __name__ == "__main__":
    render()
