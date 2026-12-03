#!/usr/bin/env python3
"""Sample animated scene for projects/video-004 (reference-style, no installs).

One flat 2D room scene: background + elder-01 rig + speech bubble.
Frames rendered via Edge (15 unique fps), encoded to 30 fps.

Run: python projects/video-004/sample_scene.py
"""
from __future__ import annotations

import base64
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJ = ROOT / "projects" / "video-004"
FRAMES = ROOT / ".tmp" / "sample-scene" / "frames"
OUT = PROJ / "08-final-test" / "sample-scene.mp4"
FONT = ROOT / "assets" / "fonts" / "noto-sans-bengali" / "NotoSansBengali-Variable.ttf"
RIG = ROOT / "assets" / "characters" / "elder-01" / "rig.json"

W, H = 1920, 1080
FPS_IN, FPS_OUT = 15, 30
DURATION = 6.0

# palette
WALL, WALL_DK = "#E7D7BC", "#D9C4A3"
FLOOR, FLOOR_DK = "#A9713C", "#8A5A2B"
WOOD, WOOD_DK = "#7A4A22", "#5E3718"
GLASS, NIGHT = "#22304F", "#16203A"
INK = "#141B2D"
AMBER, GOLD, BRICK, SLATE = "#F59E0B", "#C9963F", "#742C2A", "#4A6FA5"

sys.path.insert(0, str(ROOT / "scripts"))
import character_studio as cs  # noqa: E402

FFMPEG = shutil.which("ffmpeg")


def run(args: list[str]) -> None:
    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=ROOT)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr[-4000:] + "\n")
        raise SystemExit(f"FAIL: {' '.join(args[:6])}...")


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text_el(x: int, y: int, size: int, fill: str, content: str,
            weight: int = 700) -> str:
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}">{esc(content)}</text>')


def font_style() -> str:
    b64 = base64.b64encode(FONT.read_bytes()).decode("ascii")
    return (
        "<style>\n"
        "@font-face {\n"
        "  font-family: 'Bn';\n"
        f"  src: url(data:font/ttf;base64,{b64}) format('truetype');\n"
        "  font-weight: 100 900;\n"
        "}\n"
        "text { font-family: 'Bn', sans-serif; }\n"
        "</style>"
    )


# ---------------------------------------------------------------- background
def background() -> str:
    parts = [
        # wall + floor
        f'<rect width="{W}" height="760" fill="{WALL}"/>',
        f'<rect y="700" width="{W}" height="60" fill="{WALL_DK}"/>',
        f'<rect y="760" width="{W}" height="{H - 760}" fill="{FLOOR}"/>',
        f'<rect y="760" width="{W}" height="18" fill="{FLOOR_DK}"/>',
        # window with night skyline
        f'<rect x="140" y="130" width="380" height="340" fill="{WOOD}"/>',
        f'<rect x="156" y="146" width="348" height="308" fill="{GLASS}"/>',
        f'<rect x="156" y="366" width="348" height="88" fill="{NIGHT}"/>',
        '<rect x="200" y="330" width="52" height="124" fill="#0F1730"/>',
        '<rect x="266" y="300" width="44" height="154" fill="#0F1730"/>',
        '<rect x="324" y="346" width="60" height="108" fill="#0F1730"/>',
        '<rect x="398" y="316" width="48" height="138" fill="#0F1730"/>',
        '<circle cx="450" cy="200" r="26" fill="#F2E3B3"/>',
        '<circle cx="205" cy="196" r="4" fill="#F2E3B3"/>',
        '<circle cx="300" cy="230" r="3" fill="#F2E3B3"/>',
        f'<rect x="326" y="146" width="8" height="308" fill="{WOOD}"/>',
        f'<rect x="156" y="294" width="348" height="8" fill="{WOOD}"/>',
        # picture frame
        f'<rect x="700" y="170" width="180" height="230" fill="{WOOD_DK}"/>',
        f'<rect x="716" y="186" width="148" height="198" fill="{BRICK}"/>',
        f'<rect x="740" y="240" width="100" height="90" fill="{GOLD}"/>',
        # rug
        f'<ellipse cx="960" cy="990" rx="560" ry="76" fill="{GOLD}" opacity="0.35"/>',
        # desk
        f'<rect x="40" y="700" width="580" height="30" fill="{WOOD}"/>',
        f'<rect x="60" y="730" width="34" height="270" fill="{WOOD_DK}"/>',
        f'<rect x="566" y="730" width="34" height="270" fill="{WOOD_DK}"/>',
        # books on desk
        f'<rect x="110" y="664" width="150" height="36" fill="{SLATE}"/>',
        f'<rect x="122" y="630" width="150" height="34" fill="{BRICK}"/>',
        f'<rect x="134" y="600" width="150" height="30" fill="{GOLD}"/>',
        # lamp
        f'<rect x="516" y="676" width="60" height="24" fill="{WOOD_DK}"/>',
        f'<rect x="540" y="600" width="10" height="76" fill="{WOOD_DK}"/>',
        f'<path d="M505 600 L595 600 L575 552 L525 552 Z" fill="{AMBER}"/>',
        # wall shelf with books (right of window, behind character)
        f'<rect x="940" y="330" width="360" height="22" fill="{WOOD}"/>',
        f'<rect x="960" y="256" width="30" height="74" fill="{BRICK}"/>',
        f'<rect x="996" y="268" width="26" height="62" fill="{SLATE}"/>',
        f'<rect x="1028" y="248" width="34" height="82" fill="{GOLD}"/>',
        f'<rect x="1068" y="272" width="24" height="58" fill="{AMBER}"/>',
    ]
    return "\n".join(parts)


def vignette() -> str:
    return (
        '<defs><radialGradient id="vig" cx="50%" cy="46%" r="72%">'
        '<stop offset="58%" stop-color="#000000" stop-opacity="0"/>'
        '<stop offset="100%" stop-color="#000000" stop-opacity="0.32"/>'
        "</radialGradient></defs>"
        f'<rect width="{W}" height="{H}" fill="url(#vig)"/>'
    )


# ---------------------------------------------------------------- bubble
BUBBLE_LINES = [
    "১৮৮৮ সালে আমেরিকার",
    "নিউ হ্যাভেন শহরে জন্ম নেয়",
    "রবার্ট মোজেস",
]
TAIL = (1210, 420)          # tail tip, points at the character's head


def bubble(k: float) -> str:
    """Speech bubble scaled by k (pop-in) around its tail tip."""
    if k <= 0:
        return ""
    ax, ay = TAIL
    body = [
        '<rect x="120" y="190" width="900" height="350" rx="40" '
        f'fill="#FFFFFF" stroke="{INK}" stroke-width="7"/>',
        f'<path d="M900 528 L1040 528 L{ax} {ay} Z" fill="#FFFFFF" '
        f'stroke="{INK}" stroke-width="7" stroke-linejoin="round"/>',
        f'<path d="M902 524 L1038 524 L{ax} {ay - 4} Z" fill="#FFFFFF"/>',
    ]
    for i, line in enumerate(BUBBLE_LINES):
        body.append(text_el(175, 300 + i * 76, 54, INK, line))
    inner = "\n".join(body)
    return (f'<g transform="translate({ax} {ay}) scale({k:.4f}) '
            f'translate({-ax} {-ay})">{inner}</g>')


# ---------------------------------------------------------------- scene
def scene_svg(t: float, rig: dict) -> str:
    # camera push-in (0.6% per second, style profile: 0.5-1.0)
    z = 1 + 0.006 * t
    # character micro-motion
    breath = 6 * math.sin(2 * math.pi * t / 3.0)
    blink = 1.0 if (t % 4.2) >= 3.9 else 0.0
    yaw = [0, 20, 0, -20][int(t / 1.5) % 4]
    visemes = ["rest", "a", "e", "o", "u", "m", "a", "e"]
    viseme = "rest" if t < 0.4 else visemes[int((t - 0.4) / 0.18) % len(visemes)]
    gesture = ("rest" if t < 0.6
               else ("point" if int((t - 0.6) // 2.4) % 2 == 0 else "palms-open"))
    brow = "raised" if t < 1.2 else "neutral"

    state = cs.default_state()
    state.update({"yaw": yaw, "blink": blink, "brow": brow,
                  "viseme": viseme, "gesture": gesture})

    # placement: rig canvas is 1080x1920, feet at y=1920, head centre at (540,456)
    scale = 0.446
    tx, ty = 1400 - 540 * scale, 1010 - 1920 * scale
    character = (
        f'<g transform="translate({tx:.1f} {ty + breath:.1f}) scale({scale})">'
        f"{cs.body_markup(rig, state)}</g>"
    )

    pop = min(1.0, t / 0.35)
    pop_eased = 1 - (1 - pop) ** 2

    return cs.builder.wrap_svg(
        font_style() + "\n"
        + f'<g transform="translate({W / 2} {H / 2}) scale({z:.4f}) '
          f'translate({-W / 2} {-H / 2})">'
        + background() + character + bubble(pop_eased) + vignette() + "</g>",
        W, H,
    )


def main() -> None:
    rig = json.loads(RIG.read_text(encoding="utf-8"))
    FRAMES.mkdir(parents=True, exist_ok=True)
    frames = round(DURATION * FPS_IN)
    for i in range(frames):
        t = i / FPS_IN
        png = FRAMES / f"frame-{i:03d}.png"
        cs.render_png(scene_svg(t, rig), png, W, H)
        print(f"FRAME {i:03d} t={t:.2f}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    run([FFMPEG, "-y", "-loglevel", "error",
         "-framerate", str(FPS_IN), "-i", str(FRAMES / "frame-%03d.png"),
         "-vf", f"fps={FPS_OUT},format=yuv420p",
         "-c:v", "libx264", "-preset", "fast", "-crf", "20",
         "-movflags", "+faststart", str(OUT)])

    sheet = OUT.with_name("sample-scene-sheet.png")
    run([FFMPEG, "-y", "-loglevel", "error", "-i", str(OUT),
         "-vf", "fps=2,scale=480:270,tile=4x3", "-frames:v", "1", str(sheet)])
    print(f"OUTPUT {OUT.relative_to(ROOT)}")
    print(f"OUTPUT {sheet.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
