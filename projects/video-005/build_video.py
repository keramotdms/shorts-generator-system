#!/usr/bin/env python3
"""Cut, caption and mux projects/video-005 (reference-style 9:16 Short).

Steps: clips -> captions -> mux -> contact
Run:   python projects/video-005/build_video.py <clips|captions|mux|all>

Timing comes from 03-voice/voice-map.json, the picture set from
05-scene/still-map.json (compose.py), the caption text from
03-voice/captions.json.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJ = ROOT / "projects" / "video-005"
SCRIPT = PROJ / "02-script" / "latest_script.json"
STILLS = PROJ / "05-scene" / "stills"
STILL_MAP = PROJ / "05-scene" / "still-map.json"
VOICE = PROJ / "03-voice"
CLIPS = PROJ / "06-video"
OUT = PROJ / "08-final-test"
FONT = ROOT / "assets" / "fonts" / "noto-sans-bengali" / "NotoSansBengali-Variable.ttf"

W, H, FPS = 1080, 1920, 30

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")

# caption geometry: the pill sits at y 1360-1560 of a 1920px frame
CAPTION_SIZE = 64
CAPTION_MARGIN_V = 405          # text bottom sits at y=1515, inside the pill
CAPTION_MARGIN_X = 80


def run(args: list[str]) -> None:
    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=ROOT)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr[-4000:] + "\n")
        raise SystemExit(f"FAIL: {' '.join(args[:6])}...")


def ffprobe_duration(path: Path) -> float:
    out = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)],
                         capture_output=True, text=True)
    return float(out.stdout.strip())


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ clips
def plan_cuts() -> list[tuple[str, int]]:
    """(still file, frames) with boundaries cut on the cumulative scene time, so
    per-still rounding can never move a caption off its scene."""
    plan = load_json(STILL_MAP)
    cuts: list[tuple[str, int]] = []
    previous = 0
    cum = 0.0
    for row in plan:
        cum += float(row["duration_sec"])
        boundary = round(cum * FPS)
        scene_frames = max(len(row["stills"]), boundary - previous)
        previous = boundary
        per_scene = len(row["stills"])
        each = scene_frames // per_scene
        counts = [each] * per_scene
        for i in range(scene_frames - each * per_scene):
            counts[i] += 1
        for still, frames in zip(row["stills"], counts):
            cuts.append((still, max(1, frames)))
    return cuts


def clip_one(index: int, still: str, frames: int) -> Path:
    dst = CLIPS / f"clip-{index:02d}.mp4"
    dur = frames / FPS
    zoom = 1 + 0.004 * dur                      # slow push-in, centred
    vf = (
        f"scale={int(W * 1.5)}:{int(H * 1.5)}:flags=lanczos,"
        f"zoompan=z='1+({zoom}-1)*on/{frames}':x='iw/2-(iw/zoom/2)':"
        f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},"
        f"format=yuv420p"
    )
    run([FFMPEG, "-y", "-loglevel", "error", "-loop", "1",
         "-i", str(STILLS / still), "-vf", vf, "-frames:v", str(frames),
         "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-r", str(FPS),
         str(dst)])
    print(f"CLIP {dst.name}  {still} {frames}f {dur:.2f}s")
    return dst


def clips() -> list[Path]:
    CLIPS.mkdir(parents=True, exist_ok=True)
    cuts = plan_cuts()
    return [clip_one(i + 1, still, frames) for i, (still, frames) in enumerate(cuts)]


# -------------------------------------------------------------- captions
def ass_time(seconds: float) -> str:
    seconds = max(seconds, 0.0)
    return (f"{int(seconds // 3600)}:{int(seconds % 3600 // 60):02d}:"
            f"{seconds % 60:05.2f}")


def escape_line(text: str) -> str:
    return text.replace("{", "(").replace("}", ")").replace("\n", " ")


def marked_line(row: dict) -> str:
    line = escape_line(str(row["text"]))
    marks = row.get("highlight") or []
    if isinstance(marks, bool):
        marks = []
    for phrase in marks:
        phrase = escape_line(str(phrase))
        if phrase and phrase in line:
            return (line.replace(phrase, r"{\c&H00FFFF&}" + phrase
                                 + r"{\c&H00FFFFFF&}", 1))
    return line


def captions() -> Path | None:
    src = VOICE / "captions.json"
    if not src.is_file():
        print("CAPTIONS skipped - 03-voice/captions.json missing")
        return None
    rows = load_json(src)["captions"]
    CLIPS.mkdir(parents=True, exist_ok=True)
    dst = CLIPS / "captions.ass"
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {W}",
        f"PlayResY: {H}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "YCbCr Matrix: TV.709",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding",
        # the rounded pill is already painted into the still: outline only, no box
        f"Style: Cap,Noto Sans Bengali,{CAPTION_SIZE},&H00FFFFFF,&H000000FF,"
        f"&H00101010,&H00000000,1,0,0,0,100,100,0,0,1,4,3,2,"
        f"{CAPTION_MARGIN_X},{CAPTION_MARGIN_X},{CAPTION_MARGIN_V},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
        "Effect, Text",
    ]
    # the reference never shows an empty pill: each event runs until the next
    # one starts (the last until the end of the video), with no overlaps
    plan = load_json(STILL_MAP)
    total = sum(float(row["duration_sec"]) for row in plan)
    marked = 0
    previous_end = 0.0
    for i, row in enumerate(rows):
        start = max(float(row["start"]), previous_end)
        if i + 1 < len(rows):
            end = max(float(rows[i + 1]["start"]), start + 0.2)
        else:
            end = max(float(row["end"]), total, start + 0.2)
        previous_end = end
        text = marked_line(row)
        if r"\c&H00FFFF&" in text:
            marked += 1
        lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Cap,,0,0,0,,{text}")
    dst.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"CAPTIONS {len(rows)} events -> {dst.name} ({marked} highlighted)")
    return dst


# ------------------------------------------------------------------- mux
def mux() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    plan = load_json(STILL_MAP)
    total = sum(float(row["duration_sec"]) for row in plan)
    concat_list = CLIPS / "concat.txt"
    files = sorted(CLIPS.glob("clip-*.mp4"))
    concat_list.write_text(
        "".join(f"file '{f.name}'\n" for f in files), encoding="utf-8")
    joined = CLIPS / "joined.mp4"
    run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(concat_list), "-c", "copy", str(joined)])

    ass = CLIPS / "captions.ass"
    audio = VOICE / "voiceover.mp3"
    final = OUT / "final-video.mp4"
    font_dir = ROOT / ".tmp" / "video-005" / "fonts"
    font_dir.mkdir(parents=True, exist_ok=True)
    staged = font_dir / FONT.name
    if not staged.is_file() or staged.stat().st_size != FONT.stat().st_size:
        shutil.copy2(FONT, staged)

    args = [FFMPEG, "-y", "-loglevel", "error", "-i", str(joined)]
    if audio.is_file():
        args += ["-i", str(audio)]
    else:
        args += ["-f", "lavfi", "-t", f"{total}", "-i", "anullsrc=r=48000:cl=stereo"]
    args += ["-map", "0:v", "-map", "1:a"]
    if ass.is_file():
        rel = ass.relative_to(ROOT).as_posix()
        font_rel = font_dir.relative_to(ROOT).as_posix()
        args += ["-vf", f"subtitles=filename={rel}:fontsdir={font_rel}",
                 "-c:v", "libx264", "-preset", "fast", "-crf", "21", "-r", str(FPS)]
    else:
        args += ["-c:v", "copy"]
    if audio.is_file():                    # exactly one loudnorm, on the final mix
        args += ["-af", "loudnorm=I=-14:TP=-2:LRA=11"]
    args += ["-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
             "-movflags", "+faststart", "-shortest", str(final)]
    run(args)

    actual = ffprobe_duration(final)
    if abs(actual - total) > 1.0:
        raise SystemExit(f"FAIL: final {actual:.2f}s != expected {total:.2f}s")
    run([FFMPEG, "-y", "-loglevel", "error", "-i", str(final),
         "-vf", "fps=12/" + f"{actual},scale=270:480,tile=4x3", "-frames:v", "1",
         str(OUT / "contact.png")])
    run([FFMPEG, "-y", "-loglevel", "error", "-ss", "3", "-i", str(final),
         "-frames:v", "1", "-update", "1", str(OUT / "caption-frame.png")])
    print(f"OUTPUT {final.relative_to(ROOT)}  {actual:.1f}s (target {total:.1f}s)")
    print(f"OUTPUT {(OUT / 'contact.png').relative_to(ROOT)}")
    return final


def main() -> None:
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("clips", "all"):
        clips()
    if which in ("captions", "all"):
        captions()
    if which in ("mux", "all"):
        mux()


if __name__ == "__main__":
    main()
