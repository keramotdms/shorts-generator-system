#!/usr/bin/env python3
"""One labelled cast sheet with every reference-style character, full body.

Each character is rendered by ref_fullbody.py (head art from ref_character.py
plus the age-appropriate outfit), cropped to the figure, and placed in a 5x2
grid whose labels are Bangla (Noto Sans Bengali embedded as a font data-URI so
the conjuncts shape correctly in Edge).

Run:  python scripts/ref_cast_sheet.py
Out:  assets/characters/cast/cast-sheet.png  (2380x1400)
"""
from __future__ import annotations

import base64
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import ref_fullbody as fb  # noqa: E402
import skill_lib as lib  # noqa: E402
import svg_scene_builder as b  # noqa: E402

FONT = ROOT / "assets/fonts/noto-sans-bengali/NotoSansBengali-Variable.ttf"
TMP = ROOT / ".tmp" / "cast-sheet"
OUT = ROOT / "assets/characters/cast/cast-sheet.png"

W, H = 2380, 1400
COLS, ROWS = 6, 2
CELL_W, CELL_H = 372, 600
IMG_W, IMG_H = 352, 396
CROP_Y, CROP_H = 346, 1214
MARGIN = 34
GAP = 16
TITLE_H = 128

# id, Bangla role, age, Bangla outfit line, expression
CAST: list[tuple[str, str, str, str, str]] = [
    ("ref-elder", "বয়স্ক পুরুষ", "৬৮ বছর",
     "দাড়ি, চশমা, সাদা পাঞ্জাবি", "smile"),
    ("ref-elder-woman", "বয়স্কা নারী", "৬২ বছর",
     "কমলা শাড়ি, চশমা, খোঁপা, চুড়ি", "smile"),
    ("ref-father", "বাবা", "৪৮ বছর",
     "গোঁফ, খাকি শার্ট, ঘড়ি", "neutral"),
    ("ref-mother", "মা", "৪২ বছর",
     "টেরাকোটা শাড়ি, খোঁপা, চুড়ি", "smile"),
    ("ref-brother", "ভাই", "১৯ বছর",
     "সবুজ টি-শার্ট, ঘড়ি, জুতা", "smile"),
    ("ref-elder-brother", "বড় ভাই", "৩০ বছর",
     "সবুজ শার্ট, প্যান্ট, স্যান্ডেল", "smile"),
    ("ref-sister", "বোন", "২১ বছর",
     "বেগুনি কোর্তা, ওড়না, বেণী", "smile"),
    ("ref-boss", "বস", "৪৪ বছর",
     "নেভি স্যুট, লাল টাই, চশমা", "neutral"),
    ("ref-friend", "বন্ধু", "২৫ বছর",
     "কমলা টি-শার্ট, ঘড়ি", "smile"),
    ("ref-woman", "মহিলা", "২৪ বছর",
     "সবুজ শাড়ি, বেণী, চুড়ি", "smile"),
    ("ref-young", "তরুণ পুরুষ", "২৫ বছর",
     "নীল শার্ট, ঘড়ি, জুতা", "neutral"),
]

FFMPEG = lib.ffmpeg_executable()


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def font_style() -> str:
    b64 = base64.b64encode(FONT.read_bytes()).decode("ascii")
    return (
        "<style>\n@font-face {\n  font-family: 'Bn';\n"
        f"  src: url(data:font/ttf;base64,{b64}) format('truetype');\n"
        "  font-weight: 100 900;\n}\n"
        "text { font-family: 'Bn', sans-serif; }\n</style>"
    )


def render_png(svg_path: Path, png_path: Path, width: int, height: int) -> None:
    edge = b.edge_executable()
    if edge is None:
        raise SystemExit("FAIL: no Edge executable for SVG->PNG")
    TMP.mkdir(parents=True, exist_ok=True)
    profile = Path(tempfile.mkdtemp(prefix="cast-sheet-", dir=str(TMP)))
    try:
        result = subprocess.run([
            str(edge), "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--no-first-run", "--disable-extensions",
            "--force-device-scale-factor=1", f"--user-data-dir={profile}",
            f"--screenshot={png_path.resolve()}",
            f"--window-size={width},{height}",
            svg_path.resolve().as_uri(),
        ], capture_output=True, text=True, timeout=180)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if result.returncode != 0 or not png_path.is_file():
        raise SystemExit(f"FAIL: {result.stderr.strip()[-300:]}")
    if b.png_size(png_path) != (width, height):
        raise SystemExit(f"FAIL: unexpected size {b.png_size(png_path)}")


def cell_image(char_id: str, expression: str) -> str:
    """Full-body PNG cropped to the figure and embedded as a data URI."""
    full = TMP / f"full-{char_id}.png"
    svg = TMP / f"full-{char_id}.svg"
    b.write_svg(svg, fb.frame_svg(char_id, expression, "idle"))
    b.svg_to_png(svg, full)
    cell = TMP / f"cell-{char_id}.png"
    proc = subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(full),
                           "-vf", f"crop=1080:{CROP_H}:0:{CROP_Y},"
                                  f"scale={IMG_W}:{IMG_H}:flags=lanczos",
                           str(cell)], capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(proc.stderr[-400:])
    return base64.b64encode(cell.read_bytes()).decode("ascii")


def build_svg() -> str:
    parts = [f'<rect width="{W}" height="{H}" fill="#F7F2E7"/>',
             f'<rect x="0" y="0" width="{W}" height="{TITLE_H}" fill="#2F3A4A"/>',
             f'<text x="{MARGIN}" y="60" font-size="44" font-weight="700" '
             f'fill="#FFFFFF">ক্যারেক্টার কাস্ট শিট</text>',
             f'<text x="{MARGIN}" y="102" font-size="26" fill="#C9D2E0">'
             f'১১ জন · বয়স অনুযায়ী পোশাক · একই 2D reference style</text>']
    for index, (char_id, role, age, outfit, expres) in enumerate(CAST):
        col, row = index % COLS, index // COLS
        x = MARGIN + col * (CELL_W + GAP)
        y = TITLE_H + 24 + row * (CELL_H + GAP)
        data = cell_image(char_id, expres)
        parts.append(
            f'<g id="cell-{char_id}">'
            f'<rect x="{x}" y="{y}" width="{CELL_W}" height="{CELL_H}" rx="22" '
            f'fill="#FFFFFF" stroke="#D8D0C2" stroke-width="3"/>'
            f'<image x="{x + 10}" y="{y + 8}" width="{IMG_W}" height="{IMG_H}" '
            f'href="data:image/png;base64,{data}"/>'
            f'<rect x="{x}" y="{y + IMG_H + 14}" width="{CELL_W}" height="3" '
            f'fill="#E4DACA"/>'
            f'<text x="{x + CELL_W / 2}" y="{y + IMG_H + 60}" font-size="34" '
            f'font-weight="700" fill="#2F3A4A" text-anchor="middle">'
            f'{esc(role)}</text>'
            f'<text x="{x + CELL_W / 2}" y="{y + IMG_H + 96}" font-size="24" '
            f'fill="#8E2A2E" text-anchor="middle">{esc(age)}</text>'
            f'<text x="{x + CELL_W / 2}" y="{y + IMG_H + 132}" font-size="20" '
            f'fill="#6B6459" text-anchor="middle">{esc(outfit)}</text>'
            f'<text x="{x + CELL_W / 2}" y="{y + IMG_H + 166}" font-size="17" '
            f'fill="#9A9386" text-anchor="middle">{char_id}</text>'
            '</g>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
            f'viewBox="0 0 {W} {H}">{font_style()}'
            + "".join(parts) + "</svg>")


def main() -> int:
    TMP.mkdir(parents=True, exist_ok=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    svg_path = TMP / "cast-sheet.svg"
    b.write_svg(svg_path, build_svg())
    render_png(svg_path, OUT, W, H)
    print(f"OUTPUT {OUT.relative_to(ROOT)} {b.png_size(OUT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
