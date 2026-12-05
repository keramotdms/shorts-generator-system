#!/usr/bin/env python3
"""Direct build script for projects/video-004 (16:9 long-form; no installs).

Steps: stills -> clips -> mux
Run:   python projects/video-004/build_video.py <stills|clips|mux|all>
"""
from __future__ import annotations

import base64
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJ = ROOT / "projects" / "video-004"
SCRIPT = PROJ / "02-script" / "latest_script.json"
STILLS = PROJ / "05-scene" / "stills"
SVG_DIR = PROJ / "05-scene" / "svg"
CLIPS = PROJ / "06-video"
VOICE = PROJ / "03-voice"
OUT = PROJ / "08-final-test"
FONT = ROOT / "assets" / "fonts" / "noto-sans-bengali" / "NotoSansBengali-Variable.ttf"

W, H, FPS = 1920, 1080, 30
BG, ACCENT, INK, MUTE, DIM = "#141B2D", "#F59E0B", "#FFFFFF", "#9CA3AF", "#6B7280"
PANEL = "#E9DFD2"

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")

sys.path.insert(0, str(ROOT / "scripts"))
import character_studio as cs  # noqa: E402


# ----------------------------------------------------------------- helpers
def run(args: list[str]) -> None:
    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=ROOT)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr[-4000:] + "\n")
        raise SystemExit(f"FAIL: {' '.join(args[:5])}...")


def ffprobe_duration(path: Path) -> float:
    proc = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                           "-of", "default=nw=1:nk=1", str(path)],
                          capture_output=True, text=True)
    return float(proc.stdout.strip())


_FONT_B64: str | None = None


def font_b64() -> str:
    global _FONT_B64
    if _FONT_B64 is None:
        _FONT_B64 = base64.b64encode(FONT.read_bytes()).decode("ascii")
    return _FONT_B64


_IMG_CACHE: dict[str, str] = {}


def img_b64(character: str) -> str:
    if character not in _IMG_CACHE:
        path = ROOT / "assets" / "characters" / character / "preview.png"
        _IMG_CACHE[character] = base64.b64encode(path.read_bytes()).decode("ascii")
    return _IMG_CACHE[character]


def load_scenes() -> list[dict]:
    data = json.loads(SCRIPT.read_text(encoding="utf-8"))
    return data["scenes"]


def esc(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def text_el(x: int, y: int, size: int, fill: str, content: str,
            weight: int = 700, spacing: int = 0) -> str:
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}"{ls}>{esc(content)}</text>')


# ----------------------------------------------------------------- specs
# kind: "portrait" (cream panel + character) or "card" (text only)
# char: assets/characters/<char>/preview.png
SPEC: dict[int, dict] = {
    1:  dict(kind="portrait", char="elder-01", eyebrow="THE POWER BROKER · ক্ষমতার দাম",
             title=["ভোট ছাড়াই", "গোটা শহরের মালিক"],
             sub=["রবার্ট মোজেস · ১৮৮৮–১৯৮১", "Robert A. Caro"]),
    2:  dict(kind="card", eyebrow="আজ যা শিখবে",
             title=["৩টা জিনিস"],
             sub=["১ · ক্ষমতা কীভাবে আসে", "২ · দাম কে দেয়", "৩ · তুমি কী শিখবে"]),
    3:  dict(kind="portrait", char="creator-01", eyebrow="শেষে একটা প্রশ্ন",
             title=["তোমার জন্য", "একটা প্রশ্ন আছে"],
             sub=["ভিডিও শেষ হওয়ার আগে", "সেটা ভাববে"]),
    4:  dict(kind="portrait", char="elder-01", eyebrow="পার্ট ১",
             title=["একজন আদর্শবাদী", "কীভাবে ক্ষমতায় ওঠেন"],
             sub=["১৮৮৮ · নিউ হ্যাভেন", "ধনী, শিক্ষিত পরিবার"]),
    5:  dict(kind="card", eyebrow="পড়াশোনা",
             title=["ইয়েল → অক্সফোর্ড", "→ কলাম্বিয়া"],
             sub=["রাষ্ট্রবিজ্ঞানে পিএইচডি", "মাত্র ত্রিশ বয়সে"]),
    6:  dict(kind="portrait", char="creator-01", eyebrow="শুরুটা ছিল সাধারণ",
             title=["সরকারকে সৎ ও", "দক্ষ করা"],
             sub=["মিউনিসিপাল রিসার্চ ব্যুরো", "কোনো ক্ষমতার পদ ছিল না"]),
    7:  dict(kind="card", eyebrow="১৯১৯",
             title=["যে পরিকল্পনা", "গভর্নর পড়েছিলেন"],
             sub=["আল স্মিথ · রাজ্য সরকার সংস্কার", "মোজেসের আসল গল্প এখান থেকে"]),
    8:  dict(kind="portrait", char="elder-01", eyebrow="১৯২৪ · টার্নিং পয়েন্ট",
             title=["পার্ক পরিষদের", "চেয়ারম্যান"],
             sub=["ক্ষমতাও আছে, টাকাও আছে", "আর কেউ জিজ্ঞেস করে না কেন"]),
    9:  dict(kind="card", eyebrow="পার্ক ও পার্কওয়ে",
             title=["শহরকে প্রকৃতির", "সঙ্গে যোগ করা"],
             sub=["প্রথম কাজগুলো জনপ্রিয় হয়", "ভালোবাসাই পরে অস্ত্র হয়"]),
    10: dict(kind="card", eyebrow="পার্ট ২",
             title=["ক্ষমতা লুকানোর", "চারটা কৌশল"],
             sub=["এখানেই আসল শিক্ষা"]),
    11: dict(kind="portrait", char="mentor-01", eyebrow="কৌশল ১",
             title=["এক নাম নয় —", "অনেক পদ"],
             sub=["চেয়ারম্যান · প্রধান · কমিশনার", "প্রতিটার নিজস্ব বোর্ড ও নিয়ম"]),
    12: dict(kind="card", eyebrow="কৌশল ১",
             title=["জটিল সিস্টেমই", "হলো প্রতিরক্ষা"],
             sub=["কেউ বুঝত পারত না একই হাতে", "ধরাটাই অসম্ভব হয়ে যায়"]),
    13: dict(kind="card", eyebrow="কৌশল ২ · টাকা",
             title=["সরকারি বাজেট নয় —", "নিজস্ব আয়"],
             sub=["আলাদা কর্তৃপক্ষ, নিজস্ব হিসাব", "টাকাটার হিসাবও তাঁর হাতে"]),
    14: dict(kind="card", eyebrow="কৌশল ৩ · ঋণ",
             title=["যাঁকে কাজ দিলেন", "সে-ই ঋণী"],
             sub=["ঠিকাদার · কর্মচারী · রাজনীতিক", "ক্ষমতার নীরব মুদ্রা"]),
    15: dict(kind="portrait", char="elder-01", eyebrow="কৌশল ৪",
             title=["কেউ প্রশ্ন করত না", "কারণ কেউ বুঝত না"],
             sub=["যাকে দায়ী করা যায় না", "তাকে হারানোও যায় না"]),
    16: dict(kind="card", eyebrow="ফল",
             title=["দ্রুত কাজ", "কোনো জবাবদিহি নেই"],
             sub=["সেতু হতো পরিকল্পনার আগেই", "এই দুটো যখন মেশে — বিপদ"]),
    17: dict(kind="card", eyebrow="পার্ট ৩",
             title=["যা বানালেন"],
             sub=["সেতু · পার্কওয়ে · ব্রিজ", "মাস্টার বিল্ডার"]),
    18: dict(kind="portrait", char="elder-01", eyebrow="ট্রিবোরো ব্রিজ",
             title=["শক্তির সবচেয়ে", "বড় উৎস"],
             sub=["গোটা অঞ্চল জুড়ে পার্কওয়ের জাল", "শহর এক মুহূর্তে বড় হলো"]),
    19: dict(kind="card", eyebrow="কেন এত দ্রুত",
             title=["এক মানুষ সিদ্ধান্ত", "নিলে থামত না"],
             sub=["কমিটি বসত না, আবার বসত না", "ভালো কাজেও, খারাপ কাজেও"]),
    20: dict(kind="card", eyebrow="প্রশংসা",
             title=["সবাই বললেন", "দক্ষ"],
             sub=["সংবাদপত্র · রাজনীতিক · মানুষ", "যা দেখা যায়, তার দাম বোঝা যায়"]),
    21: dict(kind="portrait", char="creator-01", eyebrow="মোড়",
             title=["যা দেখা যায় না", "তার দাম বোঝা যায় না"],
             sub=["অদৃশ্য দামটাই", "তাঁর পতন এনেছিল"]),
    22: dict(kind="card", eyebrow="পার্ট ৪",
             title=["দাম কে দিল"],
             sub=["হাজারো ঘর · পুরো পাড়া", "যারা সেখানে বাস করত"]),
    23: dict(kind="card", eyebrow="হাইওয়ের দাম",
             title=["হাজারো ঘর উবে", "গেছে"],
             sub=["প্রধানত গরিব ও সংখ্যালঘু পরিবার", "কেউ জিজ্ঞেস করেনি — যেতে চাও?"]),
    24: dict(kind="card", eyebrow="ভুলটা কোথায়",
             title=["শহর মানে রাস্তা নয় —", "শহর মানে মানুষ"],
             sub=["পাড়ার বন্ধুত্ব · ছোট ব্যবসা", "সংস্কৃতি — সবকিছু থেমে যায়"]),
    25: dict(kind="card", eyebrow="হিসাব শুরু",
             title=["মিডিয়া · গবেষক", "· সমালোচক"],
             sub=["কে কোন বাড়ি হারাল", "ক্ষমতার আড়াল থেকে যায় না"]),
    26: dict(kind="card", eyebrow="পার্ট ৫",
             title=["কীভাবে একজন", "অপরাজেয় মানুষ হারলেন"],
             sub=["১৯৬০-এর দশক · রাজনীতি বদলাচ্ছে"]),
    27: dict(kind="card", eyebrow="নতুন প্রজন্ম",
             title=["যারা জনগণের কথা", "শুনতে প্রস্তুত"],
             sub=["মেয়র জন ভি. লিন্ডসে", "মোজেসের স্বরাজ আর মানানো হয় না"]),
    28: dict(kind="card", eyebrow="সংঘাতের জায়গা",
             title=["লোয়ার ম্যানহাটন", "এক্সপ্রেসওয়ে"],
             sub=["পুরোনো, ঐতিহ্যবাহী এলাকার ভেতর", "দিয়ে একটা বিশাল হাইওয়ে"]),
    29: dict(kind="portrait", char="woman-01", eyebrow="জেন জেকবস",
             title=["কোনো পদ নেই", "শুধু জেদ আর লেখা"],
             sub=["সাংবাদিক ও লেখক", "প্রতিবাদ আর থামতে পারেনি"]),
    30: dict(kind="portrait", char="elder-01", eyebrow="পরাজয়",
             title=["রাস্তাটা কখনো", "বানানো হয়নি"],
             sub=["চল্লিশ বছরের প্রথম হার", "কোনো ক্ষমতা ছিল না তার হাতে"]),
    31: dict(kind="portrait", char="woman-01", eyebrow="কারণ",
             title=["মানুষের কথা", "শুনতেন না"],
             sub=["নিজেকে সবার ওপরে ভাবা", "নিজের ভুল দেখতেই পারেনা"]),
    32: dict(kind="card", eyebrow="সংক্ষেপে",
             title=["দক্ষতা ছিল,", "জবাবদিহি ছিল না"],
             sub=["চুপ করানো মানুষ জমা হলো", "শেষে সেটাই হলো পতন"]),
    33: dict(kind="portrait", char="mentor-01", eyebrow="শিক্ষা ১",
             title=["ক্ষমতা বাড়লে", "জবাবদিহি কমলে পতন"],
             sub=["চাকরিতেও, ব্যবসাতেও", "পরিবারেও সমান"]),
    34: dict(kind="card", eyebrow="শিক্ষা ২",
             title=["সবকিছু একা ধরলে", "কাজ থেমে যায়"],
             sub=["তুমি নিজেকেই হুমকি দিচ্ছো", "একদিন সব থেমে যাবে"]),
    35: dict(kind="card", eyebrow="শিক্ষা ৩",
             title=["চুপ করানো মানুষ", "হলো বোমা"],
             sub=["মোজেস হারেননি জেন জেকবসের হাতে", "নিজের চুপ করানো মানুষদের হাতে"]),
    36: dict(kind="portrait", char="creator-01", eyebrow="তোমার প্রশ্ন",
             title=["তুমি কোন কাজটা", "একা ধরে রেখেছো?"],
             sub=["ছেড়ে দিলে কিছুই বিগড়বে না", "কমেন্টে লিখো"]),
    37: dict(kind="card", eyebrow="বই",
             title=["The Power Broker"],
             sub=["Robert A. Caro", "তথ্যনির্ভর বিশ্লেষণ"]),
    38: dict(kind="card", eyebrow="দায়িত্ব",
             title=["তথ্যভিত্তিক বিশ্লেষণ"],
             sub=["বই থেকে কোনো লেখা বা ছবি", "ব্যবহার করা হয়নি"]),
}


# ----------------------------------------------------------------- stills
def font_style() -> str:
    """Bengali @font-face block — without it Edge falls back to sans-serif."""
    return (
        "<style>\n"
        "@font-face {\n"
        "  font-family: 'Bn';\n"
        f"  src: url(data:font/ttf;base64,{font_b64()}) format('truetype');\n"
        "  font-weight: 100 900;\n"
        "}\n"
        "text { font-family: 'Bn', sans-serif; }\n"
        "</style>"
    )


def portrait_svg(spec: dict) -> str:
    panel_w = 620
    img_h = H
    img_w = round(H * 1080 / 1920)
    img_x = W - panel_w + (panel_w - img_w) // 2
    title_size, gap = 76, 100
    y = 400 - (len(spec["title"]) - 2) * gap
    parts = [
        font_style(),
        f'<rect width="{W}" height="{H}" fill="{BG}"/>',
        f'<rect x="{W - panel_w}" y="0" width="{panel_w}" height="{H}" fill="{PANEL}"/>',
        f'<image href="data:image/png;base64,{img_b64(spec["char"])}" '
        f'x="{img_x}" y="0" width="{img_w}" height="{img_h}"/>',
        f'<rect x="0" y="0" width="14" height="{H}" fill="{ACCENT}"/>',
        text_el(110, 150, 34, ACCENT, spec["eyebrow"], spacing=4),
    ]
    for i, line in enumerate(spec["title"]):
        parts.append(text_el(110, y + i * gap, title_size, INK, line))
    dy = y + len(spec["title"]) * gap - 20
    parts.append(f'<rect x="110" y="{dy}" width="180" height="6" fill="{ACCENT}"/>')
    for i, line in enumerate(spec["sub"]):
        parts.append(text_el(110, dy + 110 + i * 66, 44 if i == 0 else 38,
                             MUTE if i == 0 else DIM, line, weight=500))
    return cs.builder.wrap_svg("\n".join(parts), W, H)


def card_svg(spec: dict) -> str:
    title_size, gap = 88, 116
    y = 430 - (len(spec["title"]) - 2) * gap
    parts = [
        font_style(),
        f'<rect width="{W}" height="{H}" fill="{BG}"/>',
        f'<rect x="0" y="0" width="14" height="{H}" fill="{ACCENT}"/>',
        text_el(150, 280, 36, ACCENT, spec["eyebrow"], spacing=4),
    ]
    for i, line in enumerate(spec["title"]):
        parts.append(text_el(150, y + i * gap, title_size, INK, line))
    dy = y + len(spec["title"]) * gap - 24
    parts.append(f'<rect x="150" y="{dy}" width="220" height="7" fill="{ACCENT}"/>')
    for i, line in enumerate(spec["sub"]):
        parts.append(text_el(150, dy + 120 + i * 74, 46 if i == 0 else 40,
                             MUTE if i == 0 else DIM, line, weight=500))
    return cs.builder.wrap_svg("\n".join(parts), W, H)


def stills() -> list[Path]:
    STILLS.mkdir(parents=True, exist_ok=True)
    SVG_DIR.mkdir(parents=True, exist_ok=True)
    scenes = load_scenes()
    out: list[Path] = []
    for scene in scenes:
        n = scene["scene_number"]
        spec = SPEC[n]
        svg = portrait_svg(spec) if spec["kind"] == "portrait" else card_svg(spec)
        svg_path = SVG_DIR / f"{n:02d}.svg"
        cs.builder.write_svg(svg_path, svg)
        png = STILLS / f"{n:02d}.png"
        cs.render_png(svg, png, W, H)
        out.append(png)
        print(f"STILL {png.relative_to(ROOT)}  {spec['kind']}")
    return out


# ----------------------------------------------------------------- clips
def voice_durations() -> dict[int, float] | None:
    """Per-scene real audio duration from build_voice.py, or None before it ran."""
    path = VOICE / "voice-map.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return {int(r["scene_number"]): float(r["duration_sec"])
            for r in data["scenes"]}


def scene_frame_counts() -> list[tuple[int, int]]:
    """(scene_number, frames). Frame boundaries are cut on the *cumulative* audio
    time, so per-clip rounding error can never accumulate into caption drift."""
    scenes = load_scenes()
    voiced = voice_durations()
    counts: list[tuple[int, int]] = []
    previous = 0
    cum = 0.0
    for scene in scenes:
        n = int(scene["scene_number"])
        dur = voiced[n] if voiced and n in voiced else float(scene["duration_sec"])
        cum += dur
        boundary = round(cum * FPS)
        counts.append((n, max(1, boundary - previous)))
        previous = boundary
    return counts


def clip_one(n: int, still: str, frames: int) -> Path:
    dst = CLIPS / f"clip-{n:02d}.mp4"
    dur = frames / FPS
    zoom = 1 + 0.005 * dur / 2          # slow push-in, centred
    vf = (
        f"scale={W * 2}:{H * 2}:flags=lanczos,"
        f"zoompan=z='1+({zoom}-1)*on/{frames}':x='iw/2-(iw/zoom/2)':"
        f"y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},"
        f"format=yuv420p"
    )
    run([FFMPEG, "-y", "-loglevel", "error", "-loop", "1", "-i", str(STILLS / still),
         "-vf", vf, "-frames:v", str(frames), "-c:v", "libx264", "-preset", "fast",
         "-crf", "21", "-r", str(FPS), str(dst)])
    print(f"CLIP {dst.relative_to(ROOT)}  {still} {frames}f {dur:.2f}s")
    return dst


def clips() -> list[Path]:
    CLIPS.mkdir(parents=True, exist_ok=True)
    voiced = voice_durations()
    print(f"CLIPS {'voice-map timings' if voiced else 'script timings (no voice yet)'}")
    out = []
    for n, frames in scene_frame_counts():
        out.append(clip_one(n, f"{n:02d}.png", frames))
    return out


# -------------------------------------------------------------- captions
def ass_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0.0
    h = int(seconds // 3600)
    m = int(seconds % 3600 // 60)
    s = seconds % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def ass_escape(text: str) -> str:
    return text.replace("{", "(").replace("}", ")").replace("\n", " ")


def build_ass() -> Path | None:
    """Burn-in track from 03-voice/captions.json (2-5 word chunks, yellow marks)."""
    src = VOICE / "captions.json"
    if not src.is_file():
        print("CAPTIONS skipped - 03-voice/captions.json not built yet")
        return None
    data = json.loads(src.read_text(encoding="utf-8"))
    rows = data["captions"]
    dst = CLIPS / "captions.ass"
    CLIPS.mkdir(parents=True, exist_ok=True)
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
        # BorderStyle 4 = libass background box, Outline = box padding (px)
        "Style: Cap,Noto Sans Bengali,56,&H00FFFFFF,&H000000FF,&H00000000,"
        "&H50000000,1,0,0,0,100,100,0,0,4,18,0,2,160,160,210,1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
        "Effect, Text",
    ]
    previous_end = 0.0
    highlighted = 0
    for row in rows:
        start = max(float(row["start"]), previous_end)
        end = max(float(row["end"]), start + 0.2)
        previous_end = end
        text = ass_escape(row["text"])
        marks = row.get("highlight") or []
        if isinstance(marks, bool):        # older run stored a flag, not phrases
            marks = []
        for phrase in marks:
            phrase = ass_escape(phrase)
            if phrase and phrase in text:
                text = text.replace(phrase, r"{\c&H00FFFF&}" + phrase
                                    + r"{\c&H00FFFFFF&}", 1)
                highlighted += 1
                break
        lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Cap,,0,0,0,,"
                     f"{text}")
    dst.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"CAPTIONS {len(rows)} events -> {dst.relative_to(ROOT)} "
          f"({highlighted} highlighted)")
    return dst


# ------------------------------------------------------------------- mux
def mux() -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    scenes = load_scenes()
    voiced = voice_durations()
    total = (sum(voiced.values()) if voiced
             else sum(float(s["duration_sec"]) for s in scenes))
    concat_list = CLIPS / "concat.txt"
    concat_list.write_text(
        "".join(f"file 'clip-{s['scene_number']:02d}.mp4'\n" for s in scenes),
        encoding="utf-8")
    joined = CLIPS / "joined.mp4"
    run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(concat_list), "-c", "copy", str(joined)])

    ass = build_ass()
    audio = VOICE / "voiceover.mp3"
    final = OUT / "final-video.mp4"
    args = [FFMPEG, "-y", "-loglevel", "error", "-i", str(joined)]
    if audio.is_file():
        args += ["-i", str(audio)]
    else:                                  # no voice: keep the mux deliverable
        args += ["-f", "lavfi", "-t", f"{total}", "-i", "anullsrc=r=48000:cl=stereo"]
    args += ["-map", "0:v", "-map", "1:a"]
    filters = []
    if ass is not None:
        # libass loads every file in fontsdir as a font, so stage the TTF alone:
        # the folder also holds OFL.txt, which it would try to parse and log on.
        font_dir = ROOT / ".tmp" / "video-004" / "fonts"
        font_dir.mkdir(parents=True, exist_ok=True)
        staged = font_dir / FONT.name
        if not staged.is_file() or staged.stat().st_size != FONT.stat().st_size:
            shutil.copy2(FONT, staged)
        rel = ass.relative_to(ROOT).as_posix()
        font_rel = font_dir.relative_to(ROOT).as_posix()
        filters.append(f"subtitles=filename={rel}:fontsdir={font_rel}")
    if filters:
        args += ["-vf", ",".join(filters), "-c:v", "libx264", "-preset", "fast",
                 "-crf", "21", "-r", str(FPS)]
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
    contact(final, total)
    print(f"OUTPUT {final.relative_to(ROOT)}  {actual:.1f}s "
          f"(target {total:.1f}s)")
    return final


def contact(final: Path, total: float) -> Path:
    dst = OUT / "contact.png"
    run([FFMPEG, "-y", "-loglevel", "error", "-i", str(final),
         "-vf", f"fps=24/{total},scale=480:270,tile=6x4", "-frames:v", "1", str(dst)])
    print(f"OUTPUT {dst.relative_to(ROOT)}")
    return dst


def main() -> None:
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("stills", "all"):
        stills()
    if which in ("clips", "all"):
        clips()
    if which in ("captions", "all"):
        build_ass()
    if which in ("mux", "all"):
        mux()


if __name__ == "__main__":
    main()
