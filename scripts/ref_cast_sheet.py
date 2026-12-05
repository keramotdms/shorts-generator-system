#!/usr/bin/env python3
"""One labelled cast sheet with every reference-style character.

Renders each character from ref_character.py, crops the chest-up part, and
composes a 5x2 sheet whose labels are Bangla (Noto Sans Bengali embedded as a
font data-URI, so the conjuncts shape correctly in Edge).

Run:  python scripts/ref_cast_sheet.py
Out:  assets/characters/cast/cast-sheet.png  (2000x1500)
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
import ref_character as rc  # noqa: E402
import svg_scene_builder as b  # noqa: E402

FONT = ROOT / "assets/fonts/noto-sans-bengali/NotoSansBengali-Variable.ttf"
TMP = ROOT / ".tmp" / "cast-sheet"
OUT = ROOT / "assets/characters/cast/cast-sheet.png"

W, H = 2000, 1500
COLS, ROWS = 5, 2
CELL_W, CELL_H = 372, 604
IMG_W, IMG_H = 366, 454
CROP_H = 1340
MARGIN = 34
GAP = 16
TITLE_H = 132

# id, Bangla role, Bangla hint, expression
CAST: list[tuple[str, str, str, str]] = [
    ("ref-elder", "বয়স্ক পুরুষ", "দাড়ি, চশমা, সাদা পাঞ্জাবি", "smile"),
    ("ref-elder-woman", "বয়স্কা নারী", "সাদা শাড়ি, চশমা, খোঁপা", "smile"),
    ("ref-father", "বাবা", "গোঁফ, খাকি শার্ট", "neutral"),
    ("ref-mother", "মা", "টেরাকোটা শাড়ি, খোঁপা", "smile"),
    ("ref-brother", "ভাই", "সবুজ টি-শার্ট", "smile"),
    ("ref-sister", "বোন", "বেগুনি কোর্তা, হলুদ ওড়না", "smile"),
    ("ref-boss", "বস", "নেভি স্যুট, লাল টাই, চশমা", "neutral"),
    ("ref-friend", "বন্ধু", "কমলা টি-শার্ট", "smile"),
    ("ref-woman", "মহিলা", "সবুজ শাড়ি, বেণী, টিপ", "neutral"),
    ("ref-young", "তরুণ পুরুষ", "নীল শার্ট, side-part চুল", "neutral"),
]

FFMPEG = shutil.which("ffmpeg")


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
    """Edge headless screenshot at an arbitrary window size."""
    edge = b.edge_executable()
    if edge is None:
        raise SystemExit("FAIL: no Edge executable for SVG->PNG")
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
    """Character PNG cropped chest-up and embedded as a data URI."""
    full = TMP / f"{char_id}.png"
    svg = TMP / f"{char_id}.svg"
    b.write_svg(svg, rc.frame_svg(char_id, expression, "idle"))
    b.svg_to_png(svg, full)
    cell = TMP / f"{char_id}-cell.png"
    proc = subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-i", str(full),
                           "-vf", f"crop=1080:{CROP_H}:0:0,scale={IMG_W}:{IMG_H}",
                           str(cell)], capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(proc.stderr[-400:])
    return base64.b64encode(cell.read_bytes()).decode("ascii")


def build_svg() -> str:
    parts = [f'<rect width="{W}" height="{H}" fill="#F7F2E7"/>',
             f'<rect x="0" y="0" width="{W}" height="{TITLE_H}" fill="#2F3A4A"/>',
             f'<text x="{MARGIN}" y="62" font-size="44" font-weight="700" '
             f'fill="#FFFFFF">ক্যারেক্টার কাস্ট শিট</text>',
             f'<text x="{MARGIN}" y="104" font-size="26" fill="#C9D2E0">'
             f'১০ জন · reference style 2D · একই আঁকার নিয়ম</text>']
    for index, (char_id, role, hint, expres) in enumerate(CAST):
        col, row = index % COLS, index // COLS
        x = MARGIN + col * (CELL_W + GAP)
        y = TITLE_H + 26 + row * (CELL_H + GAP)
        data = cell_image(char_id, expres)
        top = y + 10 + (IMG_H - IMG_H) // 2
        parts.append(
            f'<g id="cell-{char_id}">'
            f'<rect x="{x}" y="{y}" width="{CELL_W}" height="{CELL_H}" rx="22" '
            f'fill="#FFFFFF" stroke="#D8D0C2" stroke-width="3"/>'
            f'<image x="{x + 3}" y="{top}" width="{IMG_W}" height="{IMG_H}" '
            f'href="data:image/png;base64,{data}"/>'
            f'<rect x="{x}" y="{y + IMG_H + 12}" width="{CELL_W}" height="3" '
            f'fill="#E4DACA"/>'
            f'<text x="{x + CELL_W / 2}" y="{y + IMG_H + 58}" font-size="34" '
            f'font-weight="700" fill="#2F3A4A" text-anchor="middle">'
            f'{esc(role)}</text>'
            f'<text x="{x + CELL_W / 2}" y="{y + IMG_H + 92}" font-size="21" '
            f'fill="#6B6459" text-anchor="middle">{esc(hint)}</text>'
            f'<text x="{x + CELL_W / 2}" y="{y + IMG_H + 122}" font-size="18" '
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
