#!/usr/bin/env python3
"""Direct build script for projects/video-002 (bypasses skills; no installs).

Steps D (law card), E (clips), F (captions), G (title/end), H (audio), I (output).
Run: python projects/video-002/build_video.py <d|e|f|g|h|i|all>
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJ = ROOT / "projects" / "video-002"
STILLS = PROJ / "05-scene" / "stills"
CLIPS = PROJ / "06-video"
OUT = PROJ / "08-final-test"
FONT_BN = ROOT / "assets" / "fonts" / "noto-sans-bengali" / "NotoSansBengali-Variable.ttf"
FONT_LATIN = ROOT / "assets" / "fonts" / "hind-siliguri" / "HindSiliguri-Bold.ttf"
W, H, FPS = 1080, 1920, 30

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def run(args: list[str]) -> None:
    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=ROOT)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr[-4000:] + "\n")
        raise SystemExit(f"FAIL ffmpeg: {' '.join(args[:4])}...")


def ffprobe_duration(path: Path) -> float:
    proc = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                           "-of", "default=nw=1:nk=1", str(path)],
                          capture_output=True, text=True)
    return float(proc.stdout.strip())


# --------------------------------------------------------------- D. law card
def law_card() -> Path:
    dst = STILLS / "07-law-card.png"
    font = FONT_LATIN.relative_to(ROOT).as_posix()   # relative: no drive colon for -vf
    vf = (
        f"drawtext=fontfile='{font}':text='LAW 1':fontcolor=0xF59E0B:fontsize=170:"
        f"x=(w-text_w)/2:y=640,"
        f"drawtext=fontfile='{font}':text='Never Outshine the Master':fontcolor=white:"
        f"fontsize=64:x=(w-text_w)/2:y=870,"
        f"drawtext=fontfile='{font}':text='The 48 Laws of Power':fontcolor=0x9CA3AF:"
        f"fontsize=38:x=(w-text_w)/2:y=1010"
    )
    run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi",
         "-i", "color=c=0x141B2D:s=1080x1920:d=1", "-vf", vf, "-frames:v", "1", str(dst)])
    print(f"OUTPUT {dst.relative_to(ROOT)}")
    return dst


# ---------------------------------------------------------------- E. clips
# (still, start_sec, dur_sec) - hard cuts, one slow push-in per still.
BEATS: list[tuple[str, float, float]] = [
    ("01-boss.png", 0.0, 3.5),
    ("02-rafi.png", 3.5, 5.0),
    ("03a-boss-board.png", 8.5, 4.5),
    ("03b-rafi-point.png", 13.0, 4.5),
    ("04-boss-frown.png", 17.5, 5.0),
    ("05-colleague-notebook.png", 22.5, 5.5),
    ("06-rafi-thinking.png", 28.0, 5.0),
    ("07-law-card.png", 33.0, 8.0),
    ("08a-rafi.png", 41.0, 3.5),
    ("08b-boss.png", 44.5, 3.5),
    ("09-rafi-smile.png", 48.0, 3.5),
    ("10-endcard.png", 51.5, 4.5),
]
TOTAL = 56.0


def clip_beat(index: int, still: str, dur: float) -> Path:
    """2x upscale first, then zoompan: 0.5%/s push-in, no jitter."""
    dst = CLIPS / f"clip-{index:02d}.mp4"
    frames = round(dur * FPS)
    zoom = 1 + 0.005 * dur / 2          # 0.5% per second, centred
    vf = (
        f"scale={W * 2}:{H * 2}:flags=lanczos,"
        f"zoompan=z='1+({zoom}-1)*on/{frames}':x='iw/2-(iw/zoom/2)':"
        f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},"
        f"format=yuv420p"
    )
    run([FFMPEG, "-y", "-loglevel", "error", "-loop", "1", "-i", str(STILLS / still),
         "-vf", vf, "-frames:v", str(frames), "-c:v", "libx264", "-preset", "medium",
         "-crf", "20", "-r", str(FPS), str(dst)])
    print(f"OUTPUT {dst.relative_to(ROOT)}  {still} {dur}s")
    return dst


def clips() -> list[Path]:
    CLIPS.mkdir(parents=True, exist_ok=True)
    return [clip_beat(i, still, dur) for i, (still, _s, dur) in enumerate(BEATS, 1)]


# ------------------------------------------------------------ F. captions
# 2-5 word chunks per caption, proportional to characters within each line.
def script_lines() -> list[dict]:
    data = json.loads((PROJ / "02-script" / "latest_script.json").read_text(encoding="utf-8"))
    return data["scenes"]


def chunks(words: list[str], lo: int = 2, hi: int = 5) -> list[list[str]]:
    out: list[list[str]] = []
    i = 0
    while i < len(words):
        take = min(hi, len(words) - i)
        if take < lo and out:
            out[-1].extend(words[i:])
            break
        out.append(words[i:i + take])
        i += take
    return out


def caption_events() -> list[dict]:
    events: list[dict] = []
    for scene in script_lines():
        n = scene["scene_number"]
        # scene -> its beat window(s): scenes 3 and 8 span two stills
        window = SCENE_WINDOW[n]
        text = scene["narration"]
        words = text.split()
        parts = chunks(words)
        total_chars = sum(len(" ".join(p)) for p in parts) or 1
        t = window[0]
        span = window[1] - window[0]
        highlights = scene.get("highlight_words", [])
        for part in parts:
            piece = " ".join(part)
            dur = span * len(piece) / total_chars
            marked = piece
            for hw in highlights:
                if hw in marked:
                    marked = marked.replace(hw, f"{{\\c&H00FFFF&}}{hw}{{\\c&HFFFFFF&}}", 1)
            events.append({"text": marked, "start": round(t, 3),
                           "end": round(t + dur, 3), "scene_number": n})
            t += dur
    return events


# scene_number -> (start, end) on the final timeline
SCENE_WINDOW: dict[int, tuple[float, float]] = {}


def build_scene_windows() -> None:
    per_scene: dict[int, list[float]] = {}
    for i, (still, start, dur) in enumerate(BEATS, 1):
        scene = SCENE_OF[i]
        per_scene.setdefault(scene, [start, start + dur])[1] = start + dur
    for k, v in per_scene.items():
        SCENE_WINDOW[k] = (v[0], v[1])


# still index (1-based) -> script scene number
SCENE_OF = {1: 1, 2: 2, 3: 3, 4: 3, 5: 4, 6: 5, 7: 6, 8: 7, 9: 8, 10: 8, 11: 9, 12: 10}


def write_captions() -> Path:
    build_scene_windows()
    events = caption_events()
    total = max(e["end"] for e in events)
    payload = {
        "language": "bn",
        "total_duration_sec": round(total, 3),
        "source": "no voice (edge-tts absent on this PC); timings split by characters",
        "audio_file": "",
        "captions": [
            {"text": e["text"].replace("{\\c&H00FFFF&}", "").replace("{\\c&HFFFFFF&}", ""),
             "start": e["start"], "end": e["end"], "scene_number": e["scene_number"]}
            for e in events
        ],
    }
    cap_path = PROJ / "03-voice" / "captions.json"
    cap_path.parent.mkdir(parents=True, exist_ok=True)
    cap_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")
    line_map = {
        "language": "bn",
        "voice": "none (edge-tts not installed on this PC)",
        "lines": [
            {"line": s["scene_number"], "narration": s["narration"],
             "start": SCENE_WINDOW[s["scene_number"]][0],
             "end": SCENE_WINDOW[s["scene_number"]][1]}
            for s in script_lines()
        ],
        "total_duration_sec": round(total, 3),
    }
    (PROJ / "03-voice" / "line-map.json").write_text(
        json.dumps(line_map, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    ass = ass_text(events)
    ass_path = PROJ / "06-video" / "captions.ass"
    ass_path.write_text(ass, encoding="utf-8")
    print(f"OUTPUT {cap_path.relative_to(ROOT)}")
    print(f"OUTPUT {ass_path.relative_to(ROOT)}")
    print(f"CAPTIONS {len(events)} events, last ends {total}s")
    return ass_path


def ass_time(sec: float) -> str:
    h = int(sec // 3600)
    m = int(sec % 3600 // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def ass_text(events: list[dict]) -> str:
    """White text, yellow highlight words, dark box, safe zone ~76% height."""
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "WrapStyle: 0",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
        "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
        "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Cap,Noto Sans Bengali,58,&H00FFFFFF,&H0000FFFF,&H00101010,&H96101010,"
        "0,0,0,0,100,100,0,0,3,16,0,2,60,60,420,1",
        "Style: Title,Noto Sans Bengali,54,&H00FFFFFF,&H0000FFFF,&H00101010,&H96101010,"
        "0,0,0,0,100,100,0,0,3,16,0,8,60,60,90,1",
        "Style: End,Noto Sans Bengali,40,&H00FFFFFF,&H0000FFFF,&H00101010,&H96101010,"
        "0,0,0,0,100,100,0,0,3,14,0,8,60,60,90,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    # G: title plaque first 2 s, end text last 2 s
    lines.append(f"Dialogue: 1,{ass_time(0)},{ass_time(2)},Title,,0,0,0,,"
                 "বসকে সবার সামনে ভুল ধরিয়ে দিলে কী হয়?")
    lines.append(f"Dialogue: 1,{ass_time(TOTAL - 2)},{ass_time(TOTAL)},End,,0,0,0,,"
                 "এটি একটি কাল্পনিক গল্প। বই থেকে অনুপ্রাণিত।")
    for e in events:
        lines.append(f"Dialogue: 0,{ass_time(e['start'])},{ass_time(e['end'])},Cap,,0,0,0,,"
                     f"{e['text']}")
    return "\n".join(lines) + "\n"


# ------------------------------------------------- G/H combined in mux step
def mux() -> Path:
    """Burn captions, add silent 48 kHz audio, one loudnorm pass."""
    OUT.mkdir(parents=True, exist_ok=True)
    final = OUT / "final-video.mp4"
    concat_list = CLIPS / "concat.txt"
    concat_list.write_text(
        "".join(f"file 'clip-{i:02d}.mp4'\n" for i in range(1, len(BEATS) + 1)),
        encoding="utf-8")
    joined = CLIPS / "joined.mp4"
    run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(concat_list), "-c", "copy", str(joined)])
    ass = (CLIPS / "captions.ass").relative_to(ROOT).as_posix()
    fonts = FONT_BN.parent.relative_to(ROOT).as_posix()
    vf = f"subtitles='{ass}':fontsdir='{fonts}'"
    run([FFMPEG, "-y", "-loglevel", "error", "-i", str(joined),
         "-f", "lavfi", "-t", str(TOTAL), "-i", "anullsrc=r=48000:cl=stereo",
         "-vf", vf, "-map", "0:v", "-map", "1:a",
         "-af", "loudnorm=I=-14:TP=-2:LRA=11",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
         "-r", str(FPS), "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
         "-movflags", "+faststart", "-shortest", str(final)])
    print(f"OUTPUT {final.relative_to(ROOT)}")
    return final


def contact(final: Path) -> Path:
    dst = OUT / "contact.png"
    run([FFMPEG, "-y", "-loglevel", "error", "-i", str(final),
         "-vf", "fps=12/56,scale=270:480,tile=4x3", "-frames:v", "1", str(dst)])
    print(f"OUTPUT {dst.relative_to(ROOT)}")
    return dst


def frame_check(final: Path) -> Path:
    dst = OUT / "caption-frame.png"
    run([FFMPEG, "-y", "-loglevel", "error", "-ss", "1.0", "-i", str(final),
         "-frames:v", "1", str(dst)])
    print(f"OUTPUT {dst.relative_to(ROOT)}")
    return dst


def main() -> None:
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("d", "all"):
        law_card()
    if which in ("e", "all"):
        clips()
    if which in ("f", "all"):
        write_captions()
    if which in ("h", "all"):
        final = mux()
        contact(final)
        frame_check(final)
    print(f"TOTAL {TOTAL}s")


if __name__ == "__main__":
    main()
