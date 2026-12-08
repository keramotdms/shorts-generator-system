#!/usr/bin/env python3
"""Prove scripts/make_captioned_video.py renders and refuses honestly.

Renders a 2.5 s captioned MP4 with a colour background, then checks the shape,
the duration and the mp4_final gate. Also checks the two honest failures:
a BOM in the SRT, and audio that fits neither the shorts nor the long profile.

Run with the other repository tests. Nothing is installed.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = ROOT / ".tmp" / "test-captioned-video"
SCRIPT = ROOT / "scripts" / "make_captioned_video.py"

sys.path.insert(0, str(ROOT / "scripts"))

import skill_lib as lib  # noqa: E402

SRT = """1
00:00:00,200 --> 00:00:01,100
প্রথম ক্যাপশন লাইন

2
00:00:01,300 --> 00:00:02,400
দ্বিতীয় ক্যাপশন লাইন
"""


def make_audio(path: Path, seconds: float) -> None:
    ffmpeg = lib.ffmpeg_executable()
    subprocess.run(
        [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"sine=frequency=220:duration={seconds}:sample_rate=44100",
            "-c:a", "libmp3lame", "-q:a", "7", str(path),
        ],
        check=True,
    )


def make_silence(path: Path, seconds: float) -> None:
    ffmpeg = lib.ffmpeg_executable()
    subprocess.run(
        [
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", str(seconds),
            "-c:a", "libmp3lame", "-q:a", "9", str(path),
        ],
        check=True,
    )


def probe(path: Path) -> dict[str, str]:
    ffprobe = lib.ffprobe_executable()
    result = subprocess.run(
        [
            ffprobe, "-v", "error",
            "-show_entries", "stream=codec_type,width,height",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1", str(path),
        ],
        capture_output=True, text=True, check=True,
    )
    facts: dict[str, str] = {}
    for line in result.stdout.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            facts[key] = value
    return facts


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, cwd=ROOT, check=False,
    )


def main() -> int:
    errors: list[str] = []
    if TMP.exists():
        shutil.rmtree(TMP, ignore_errors=True)
    TMP.mkdir(parents=True)

    audio = TMP / "voice.mp3"
    srt = TMP / "captions.srt"
    out = TMP / "out.mp4"
    make_audio(audio, 2.5)
    srt.write_text(SRT, encoding="utf-8", newline="\n")

    good = run("--voice", str(audio), "--srt", str(srt),
               "--background", "color:0x1e2a38", "--out", str(out))
    if good.returncode != 0:
        errors.append(f"render failed: {good.stderr.strip()[-300:]}")
    elif not out.is_file():
        errors.append("render reported success but wrote no file")
    else:
        facts = probe(out)
        if facts.get("width") != "1080" or facts.get("height") != "1920":
            errors.append(f"shorts shape is {facts.get('width')}x{facts.get('height')}, expected 1080x1920")
        duration = float(facts.get("duration", "0"))
        if not 2.2 <= duration <= 2.8:
            errors.append(f"duration is {duration}, expected about 2.5 s")
        if "mp4_final" not in good.stdout:
            errors.append("the render did not run the mp4_final gate")

    bom_srt = TMP / "bom.srt"
    bom_srt.write_bytes(b"\xef\xbb\xbf" + SRT.encode("utf-8"))
    bom = run("--voice", str(audio), "--srt", str(bom_srt), "--out", str(TMP / "bom.mp4"))
    if bom.returncode == 0:
        errors.append("a UTF-8 BOM in the SRT was accepted")
    elif not (TMP / "bom.mp4").exists():
        pass
    else:
        errors.append("a BOM SRT still produced an output file")

    edge = TMP / "voice200.mp3"
    make_silence(edge, 200)
    between = run("--voice", str(edge), "--srt", str(srt), "--out", str(TMP / "between.mp4"))
    if between.returncode == 0:
        errors.append("200 s audio was accepted although it fits neither profile")
    elif "too long for a short" not in between.stderr:
        errors.append(f"200 s audio failed without the shape message: {between.stderr.strip()[-200:]}")

    if errors:
        print(f"FAIL captioned-video: {len(errors)} problem(s)")
        for error in errors:
            print(" - " + error)
        return 1
    print("PASS captioned-video: rendered 1080x1920 with Bengali captions, gate passed, "
          "BOM and 200 s audio refused")
    return 0


if __name__ == "__main__":
    sys.exit(main())
