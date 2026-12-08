#!/usr/bin/env python3
"""Render a captioned MP4 from a voiceover audio file and an SRT file.

Stdlib + ffmpeg only. Nothing is installed by this script.

Input:  one audio file (mp3/wav/m4a), one SRT file (UTF-8, no BOM) and a
        background (a colour, a still image or a looping video clip).
Output: one MP4 that satisfies the `mp4_final` profile for the project's
        video type: 1080x1920 at most 130 s (shorts) or 1920x1080 at least
        300 s (long). The result is checked with format_validator.py before
        the script reports success.

Usage:
    python scripts/make_captioned_video.py \
        --voice projects/video-007/03-voice/voiceover.mp3 \
        --srt   projects/video-007/03-voice/captions.srt \
        --background color:0x1e2a38

    python scripts/make_captioned_video.py --voice v.mp3 --srt v.srt \
        --background assets/scenes/bg.png --out .tmp/out.mp4
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import skill_lib as lib  # noqa: E402

SHORTS = {"width": 1080, "height": 1920, "max_sec": 130}
LONG = {"width": 1920, "height": 1080, "min_sec": 300}
FONTS_DIR = lib.ROOT / "assets" / "fonts"
TMP_DIR = lib.ROOT / ".tmp" / "caption-burn"
STYLE = (
    "FontName={font},FontSize={size},PrimaryColour=&H00FFFFFF,"
    "OutlineColour=&H00000000,BorderStyle=1,Outline={outline},Shadow=0,"
    "Alignment=2,MarginV={margin_v},MarginL={margin_l},MarginR={margin_r}"
)


def fail(message: str) -> "NoReturn":  # type: ignore[name-defined]
    print(f"FAIL make_captioned_video: {message}", file=sys.stderr)
    raise SystemExit(1)


def probe_duration(path: Path) -> float:
    """Duration in seconds, via ffprobe."""
    ffprobe = lib.ffprobe_executable()
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        fail(f"ffprobe could not read {path}: {result.stderr.strip()}")
    try:
        return float(result.stdout.strip())
    except ValueError:
        fail(f"ffprobe returned no duration for {path}")


def check_srt(path: Path) -> None:
    """UTF-8, no BOM, and a valid cue/timestamp shape."""
    raw = path.read_bytes()
    if raw[:3] == b"\xef\xbb\xbf":
        fail(f"{path} starts with a UTF-8 BOM; re-save it as plain UTF-8")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        fail(f"{path} is not valid UTF-8: {exc}")
    cues = [line for line in text.splitlines() if "-->" in line]
    if not cues:
        fail(f"{path} has no SRT cue timestamps (' --> ')")
    for line in cues:
        left, _, right = line.partition("-->")
        for stamp in (left.strip(), right.strip()):
            if len(stamp) < 8 or stamp[2] != ":" or stamp[5] != ":":
                fail(f"{path} has a malformed timestamp: {line.strip()}")


def pick_mode(requested: str, seconds: float) -> dict[str, int]:
    """Shorts or long profile, with an honest failure outside both."""
    if requested == "shorts":
        if seconds > SHORTS["max_sec"]:
            fail(
                f"audio is {seconds:.1f}s; shorts allows at most "
                f"{SHORTS['max_sec']}s (use --mode long for 5 minutes or more)"
            )
        return SHORTS
    if requested == "long":
        if seconds < LONG["min_sec"]:
            fail(
                f"audio is {seconds:.1f}s; long-form needs at least "
                f"{LONG['min_sec']}s (use --mode shorts)"
            )
        return LONG
    if seconds <= SHORTS["max_sec"]:
        return SHORTS
    if seconds >= LONG["min_sec"]:
        return LONG
    fail(
        f"audio is {seconds:.1f}s: too long for a short (max "
        f"{SHORTS['max_sec']}s) and too short for long-form (min {LONG['min_sec']}s)"
    )


def stage_srt(srt: Path) -> str:
    """Copy the SRT to a filter-safe relative path (no drive colon, no spaces)."""
    digest = hashlib.sha1(str(srt.resolve()).encode("utf-8")).hexdigest()[:10]
    target = TMP_DIR / f"captions-{digest}.srt"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(srt, target)
    return target.relative_to(lib.ROOT).as_posix()


def background_input(spec: str) -> list[str]:
    """ffmpeg input arguments for a colour, a still image or a video clip."""
    if spec.startswith("color:"):
        colour = spec.split(":", 1)[1]
        return ["-f", "lavfi", "-i", f"color=c={colour}:s=2x2:r=30"]
    path = Path(spec)
    if not path.is_file():
        fail(f"background not found: {spec}")
    suffix = path.suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        return ["-loop", "1", "-framerate", "30", "-i", str(path)]
    if suffix in {".mp4", ".mov", ".mkv", ".webm"}:
        return ["-stream_loop", "-1", "-i", str(path)]
    fail(f"unsupported background type: {suffix}")


def build_filter(srt_rel: str, width: int, height: int, font: str) -> str:
    """Scale/crop the background, then burn the subtitles with a Bangla font."""
    # libass works in 288-unit PlayResY, so the on-screen size scales with height.
    size = max(8, round(height * 0.00675))
    margin_v = max(16, round(height * 0.0177))
    margin_lr = max(20, round(width * 0.055))
    style = STYLE.format(
        font=font,
        size=size,
        outline=max(1.5, round(size * 0.2, 1)),
        margin_v=margin_v,
        margin_l=margin_lr,
        margin_r=margin_lr,
    )
    subtitle_arg = f"subtitles={srt_rel}:fontsdir=assets/fonts:force_style='{style}'"
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},setsar=1,fps=30,{subtitle_arg}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render a captioned MP4 from a voiceover and an SRT file.",
        epilog=(
            "The output is validated against the mp4_final profile, so a wrong "
            "shape or duration fails instead of shipping."
        ),
    )
    parser.add_argument("--voice", required=True, help="voiceover audio file")
    parser.add_argument("--srt", required=True, help="subtitle file (UTF-8, no BOM)")
    parser.add_argument(
        "--background",
        default="color:0x1e2a38",
        help="color:0xRRGGBB, an image, or a looping video clip",
    )
    parser.add_argument("--out", help="output MP4 (default: <project>/08-final-test/final-video.mp4)")
    parser.add_argument(
        "--mode",
        choices=["auto", "shorts", "long"],
        default="auto",
        help="target shape; auto picks from the audio duration",
    )
    parser.add_argument("--font", default="Hind Siliguri", help="font family name")
    parser.add_argument("--crf", default="18", help="x264 quality (lower is better)")
    parser.add_argument("--preset", default="medium", help="x264 preset")
    args = parser.parse_args(argv)

    voice = Path(args.voice)
    srt = Path(args.srt)
    if not voice.is_file():
        fail(f"voiceover not found: {voice}")
    if not srt.is_file():
        fail(f"subtitle file not found: {srt}")
    if not FONTS_DIR.is_dir() or not any(FONTS_DIR.rglob("*.ttf")):
        fail(f"no .ttf font in {FONTS_DIR}; captions would render as empty boxes")

    check_srt(srt)
    seconds = probe_duration(voice)
    shape = pick_mode(args.mode, seconds)
    width, height = shape["width"], shape["height"]

    if args.out:
        out = Path(args.out)
    else:
        project = lib.project_name()
        out = lib.stage(8, "final-video.mp4")
        print(f"project={project} (set PROJECT env to change the target folder)")
    out.parent.mkdir(parents=True, exist_ok=True)

    srt_rel = stage_srt(srt)
    ffmpeg = lib.ffmpeg_executable()
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        *background_input(args.background),
        "-i",
        str(voice.resolve()),
        "-t",
        f"{seconds:.3f}",
        "-vf",
        build_filter(srt_rel, width, height, args.font),
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        str(args.crf),
        "-preset",
        str(args.preset),
        "-r",
        "30",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-movflags",
        "+faststart",
        "-shortest",
        str(out.resolve()),
    ]
    print(
        f"render {width}x{height} {seconds:.1f}s "
        f"({Path(args.background).name if not args.background.startswith('color:') else args.background})"
    )
    result = subprocess.run(command, cwd=lib.ROOT, check=False)
    if result.returncode != 0:
        fail(f"ffmpeg failed with exit code {result.returncode}")

    validator = Path(__file__).resolve().parent / "format_validator.py"
    check = subprocess.run(
        [sys.executable, str(validator), str(out), "mp4_final"], cwd=lib.ROOT, check=False
    )
    if check.returncode != 0:
        fail(f"{out} does not satisfy the mp4_final profile")

    print(f"OK {out} ({out.stat().st_size / 1_048_576:.2f} MB, {seconds:.1f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
