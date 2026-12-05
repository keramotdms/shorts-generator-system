#!/usr/bin/env python3
"""Scene composer for projects/video-005 (reference-style 9:16 Short).

Layers one 1080x1920 SVG: warm blurred interior plate with bokeh -> a chest-up
character from the existing character.json set -> chapter tag, watermark and a
sample caption pill.  Rasterized with the installed Edge (no new packages).

Run: python projects/video-005/compose.py [test|all]
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
PROJ = ROOT / "projects" / "video-005"
OUT = PROJ / "05-scene" / "stills"
FONT = ROOT / "assets" / "fonts" / "noto-sans-bengali" / "NotoSansBengali-Variable.ttf"
CHANNEL = ROOT / "config" / "channel.json"

sys.path.insert(0, str(ROOT / "scripts"))
import svg_scene_builder as b  # noqa: E402
import ref_character as rc  # noqa: E402

W, H = b.WIDTH, b.HEIGHT

# Reference look: chest-up framing (head in the top third, body filling the width).
CHAR_SCALE = 1.62
CHAR_TX = -335
CHAR_TY = -340

# The caption pill sits where the reference puts it: ~72-78% of frame height.
PILL_Y = 1360
PILL_H = 200
CAPTION_SIZE = 54
CAPTION_LINE_CHARS = 22


def channel_name() -> str:
    data = json.loads(CHANNEL.read_text(encoding="utf-8")) if CHANNEL.is_file() else {}
    return str(data.get("name") or data.get("title") or "Channel")


def font_style() -> str:
    data = base64.b64encode(FONT.read_bytes()).decode("ascii")
    return (
        "<style>\n"
        "@font-face { font-family: 'Bn'; "
        f"src: url(data:font/ttf;base64,{data}) format('truetype');"
        "\n  font-weight: 100 900;\n}\n"
        "text { font-family: 'Bn', sans-serif; }\n"
        "</style>"
    )


# ------------------------------------------------------------------ plate
def plate(warmth: float = 1.0) -> str:
    """A warm, blurred interior with bokeh - the reference's standing set."""
    circles = []
    for i, (cx, cy, r, op) in enumerate([
        (150, 300, 70, 0.30), (300, 190, 42, 0.22), (860, 250, 90, 0.26),
        (990, 470, 55, 0.20), (110, 640, 60, 0.18), (940, 760, 74, 0.22),
        (240, 980, 48, 0.14), (880, 1140, 66, 0.16), (520, 140, 36, 0.18),
        (700, 430, 30, 0.14),
    ]):
        circles.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#FFE0B2" '
            f'opacity="{op * warmth:.2f}"/>'
        )
    return f"""
  <g id="plate">
    <rect width="{W}" height="{H}" fill="url(#room)"/>
    <g filter="url(#soft)">
      <rect x="40" y="140" width="420" height="720" rx="24" fill="#6E1A1E" opacity="0.75"/>
      <rect x="640" y="90" width="420" height="900" rx="24" fill="#5A1116" opacity="0.8"/>
      <rect x="700" y="150" width="300" height="180" rx="14" fill="#C2410C" opacity="0.45"/>
      <rect x="90" y="900" width="360" height="420" rx="20" fill="#4A0F14" opacity="0.8"/>
      <rect x="120" y="940" width="300" height="40" rx="14" fill="#F59E0B" opacity="0.35"/>
      <ellipse cx="240" cy="520" rx="260" ry="320" fill="#F97316" opacity="0.28"/>
      <ellipse cx="900" cy="1180" rx="300" ry="260" fill="#7C2D12" opacity="0.5"/>
    </g>
    <g filter="url(--blur8)">{''.join(circles)}</g>
    <rect width="{W}" height="{H}" fill="url(#vig)"/>
    <rect width="{W}" height="{H}" fill="url(#grain)"/>
  </g>"""


DEFS = """
  <defs>
    <linearGradient id="room" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#5B1219"/>
      <stop offset="0.55" stop-color="#7A1B21"/>
      <stop offset="1" stop-color="#2A0A0E"/>
    </linearGradient>
    <radialGradient id="vig" cx="0.5" cy="0.45" r="0.75">
      <stop offset="0.55" stop-color="#000000" stop-opacity="0"/>
      <stop offset="1" stop-color="#000000" stop-opacity="0.62"/>
    </radialGradient>
    <filter id="soft" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="34"/>
    </filter>
    <filter id="blur8" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="18"/>
    </filter>
    <linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#1E070A" stop-opacity="0"/>
      <stop offset="0.45" stop-color="#1E070A" stop-opacity="0.88"/>
      <stop offset="1" stop-color="#1E070A" stop-opacity="0.98"/>
    </linearGradient>
    <filter id="shadow" x="-30%" y="-30%" width="160%" height="160%">
      <feDropShadow dx="0" dy="26" stdDeviation="34" flood-color="#1A0508"
                    flood-opacity="0.55"/>
    </filter>
    <filter id="noise">
      <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2"/>
      <feColorMatrix type="saturate" values="0"/>
    </filter>
  </defs>"""


# --------------------------------------------------------------- overlays
def tag_box(text: str, second: str | None = None) -> str:
    rows = [f'<rect x="60" y="90" width="330" height="96" rx="16" fill="#F5C518"/>',
            f'<text x="225" y="156" font-size="54" font-weight="800" fill="#1A1A1A" '
            f'text-anchor="middle">{escape(text)}</text>']
    if second:
        rows.append('<rect x="60" y="200" width="330" height="86" rx="16" '
                    'fill="#7F1D1D" opacity="0.95"/>')
        rows.append(f'<text x="225" y="260" font-size="44" font-weight="700" '
                    f'fill="#FDE68A" text-anchor="middle">{escape(second)}</text>')
    return "".join(rows)


def watermark() -> str:
    return (f'<text x="1020" y="70" font-size="34" font-weight="700" fill="#FFFFFF" '
            f'opacity="0.72" text-anchor="end">{escape(channel_name())}</text>')


def soften(markup: str) -> str:
    """The reference draws no black keylines on skin or cloth: drop the thick
    outlines the character markup adds on its big shapes, keep facial strokes."""
    return re.sub(r'\sstroke="#[0-9A-Fa-f]{6}" stroke-width="14"', "", markup)


def wrap_caption(text: str) -> list[str]:
    """2 lines at most, balanced by character count (reference shows 1-2 lines)."""
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) > CAPTION_LINE_CHARS and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    if len(lines) > 2:
        total = sum(len(line) for line in lines)
        target = total / 2
        merged = [" ".join(lines)]
        best, running = [], 0
        for line in lines:
            running += len(line) + 1
            best.append(abs(running - target))
        cut = best.index(min(best))
        merged = [" ".join(lines[:cut + 1]), " ".join(lines[cut + 1:])]
        lines = [line for line in merged if line]
    return lines[:2]


def marked_line(line: str, highlights: list[str]) -> str:
    marked = escape(line)
    for word in highlights:
        word = escape(word)
        if word and word in marked:
            marked = marked.replace(word, f"\x01{word}\x02", 1)
    out = []
    for chunk in marked.split("\x01"):
        if "\x02" in chunk:
            head, tail = chunk.split("\x02", 1)
            out.append(f'<tspan fill="#FACC15">{head}</tspan>')
            if tail:
                out.append(f"<tspan>{tail}</tspan>")
        else:
            out.append(f"<tspan>{chunk}</tspan>")
    return "".join(out)


def sample_pill(text: str, highlights: list[str]) -> str:
    """Dark rounded pill with white text and yellow keywords (reference style)."""
    lines = wrap_caption(text)
    rows = [pill_rect()]
    for i, line in enumerate(lines):
        rows.append(
            f'<text x="540" y="{top_of(lines) + i * 78}" font-size="{CAPTION_SIZE}" '
            f'font-weight="700" fill="#FFFFFF" text-anchor="middle">'
            f'{marked_line(line, highlights)}</text>'
        )
    return "".join(rows)


def pill_rect() -> str:
    return (f'<rect x="60" y="{PILL_Y}" width="960" height="{PILL_H}" rx="40" '
            f'fill="#141414" opacity="0.86"/>')


def top_of(lines: list[str]) -> int:
    return PILL_Y + 76 if len(lines) > 1 else PILL_Y + 128


# ------------------------------------------------------------------ scene
def scene_svg(char_id: str, expression: str, pose: str,
              tag: tuple[str, str | None] | None,
              pill: tuple[str, list[str]] | str | None) -> str:
    if char_id.startswith("ref-"):
        placed = rc.markup(char_id, expression, pose)   # drawn in frame coords
    else:
        character = b.load_character(
            ROOT / "assets" / "characters" / char_id / "character.json")
        placed = (f'<g transform="translate({CHAR_TX},{CHAR_TY}) '
                  f'scale({CHAR_SCALE})">'
                  + soften(b.character_markup(character, expression, pose))
                  + "</g>")
    body = [font_style(), DEFS, plate()]
    if char_id.startswith("ref-"):
        body.append(f"<g>{placed}</g>")        # Edge renders a light halo on feDropShadow
    else:
        body.append(f'<g filter="url(#shadow)">{placed}</g>')
    body.append('<rect x="0" y="1500" width="1080" height="420" fill="url(#fade)"/>')
    if tag:
        body.append(tag_box(tag[0], tag[1]))
    body.append(watermark())
    if pill == "":
        pass                                   # no pill for this still
    elif pill is None:                         # empty pill: text is burned later
        body.append(pill_rect())
    else:
        body.append(sample_pill(pill[0], pill[1]))
    return b.wrap_svg("\n".join(body))


def render(name: str, **kwargs) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    svg_path = OUT / f"{name}.svg"
    png_path = OUT / f"{name}.png"
    b.write_svg(svg_path, scene_svg(**kwargs))
    b.svg_to_png(svg_path, png_path)
    print(f"OUTPUT {png_path.relative_to(ROOT)}")
    return png_path


# scene_number -> (character id, expression, pose); story beats, not one default face
PLAN: dict[int, tuple[str, str, str]] = {
    1: ("ref-young", "surprised", "point"),
    2: ("ref-young", "thinking", "think"),
    3: ("ref-young", "worried", "idle"),
    4: ("ref-elder", "neutral", "idle"),
    5: ("ref-young", "smile", "point"),
    6: ("ref-elder", "neutral", "point"),
    7: ("ref-young", "worried", "think"),
    8: ("ref-elder", "neutral", "wave"),
    9: ("ref-young", "smile", "wave"),
    10: ("ref-young", "smile", "idle"),
}
ALT_POSE = {"point": "idle", "idle": "think", "think": "smile", "wave": "idle"}
ALT_EXPR = {"surprised": "neutral", "thinking": "smile", "worried": "neutral",
            "smile": "neutral", "neutral": "smile"}
TAG = ("৪৮ লজ", "নিয়ম ১")
MIN_SECONDS_FOR_A_CUT = 5.5
MIN_SECONDS_FOR_THREE = 9.5


def variant_count(duration: float) -> int:
    if duration >= MIN_SECONDS_FOR_THREE:
        return 3
    if duration >= MIN_SECONDS_FOR_A_CUT:
        return 2
    return 1


def stills_mode() -> Path:
    """One still per cut; the pill is drawn empty, its text is burned later."""
    script = json.loads((PROJ / "02-script" / "latest_script.json").read_text(
        encoding="utf-8"))
    voice_map = json.loads((PROJ / "03-voice" / "voice-map.json").read_text(
        encoding="utf-8"))
    durations = {int(r["scene_number"]): float(r["duration_sec"])
                 for r in voice_map["scenes"]}
    OUT.mkdir(parents=True, exist_ok=True)
    plan = []
    for scene in script["scenes"]:
        n = int(scene["scene_number"])
        char_id, expression, pose = PLAN[n]
        count = variant_count(durations.get(n, float(scene.get("duration_sec", 5))))
        files = []
        for i in range(count):
            letter = "abc"[i]
            cur_expr, cur_pose = expression, pose
            for _ in range(i):
                cur_pose = ALT_POSE.get(cur_pose, "idle")
                cur_expr = ALT_EXPR.get(cur_expr, "neutral")
            name = f"{n:02d}-{letter}"
            render(
                name,
                char_id=char_id,
                expression=cur_expr, pose=cur_pose, tag=TAG, pill=None,
            )
            files.append(f"{name}.png")
        plan.append({"scene_number": n, "stills": files,
                     "duration_sec": durations.get(n), "character": char_id})
        print(f"STILL scene {n:02d}: {len(files)} cut(s), {char_id}")
    path = OUT.parent / "still-map.json"
    path.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")
    print(f"OUTPUT {path.relative_to(ROOT)}")
    return path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", nargs="?", default="test",
                        choices=("test", "stills"))
    args = parser.parse_args()
    if args.mode == "stills":
        stills_mode()
        return 0
    script = json.loads((PROJ / "02-script" / "latest_script.json").read_text(
        encoding="utf-8"))
    scenes = script["scenes"]
    people = [
        ("test-frame", "ref-young", "smile", "point", scenes[0]),
        ("test-frame-b", "ref-elder", "neutral", "idle", scenes[1]),
    ]
    for name, char_id, expression, pose, scene in people:
        render(
            name,
            char_id=char_id,
            expression=expression, pose=pose,
            tag=("৪৮ লজ", "ধারা ১"),
            pill=(str(scene["narration"]), list(scene.get("highlight_words", []))),
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
