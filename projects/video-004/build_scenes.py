#!/usr/bin/env python3
"""Reference-style scene renderer for projects/video-004 (no installs).

Renders animated frames per scene (room/office/street background + updated rig
character + Bangla speech bubble), encodes 30 fps clips, and builds a batch sheet.

Run:
  python projects/video-004/build_scenes.py 1-10
  python projects/video-004/build_scenes.py 11-20,26
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJ_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJ_DIR))
import sample_scene as ss  # font_style, text_el, colors, render_png helpers

ROOT = Path(__file__).resolve().parents[2]
PROJ = ROOT / "projects" / "video-004"
SCRIPT = PROJ / "02-script" / "latest_script.json"
CLIPS = PROJ / "06-video"
OUT = PROJ / "08-final-test"
RIGS = ROOT / "assets" / "characters"

W, H = ss.W, ss.H
FPS_IN, FPS_OUT = 15, 30
WORKERS = 4

# character per scene: default elder-01 (narrator/Moses)
TEEN_SCENES = {4, 5, 6, 7}
WOMAN_SCENES = {29, 31}
# background template per scene
OFFICE_SCENES = {2, 8, 9, 10, 11, 12, 13, 14, 15, 16, 26, 27, 32}
STREET_SCENES = {17, 18, 19, 20, 21, 22, 23, 24, 25, 28, 30}

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def run(args: list[str]) -> None:
    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=ROOT)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr[-4000:] + "\n")
        raise SystemExit(f"FAIL: {' '.join(args[:6])}...")


def probe_duration(path: Path) -> float:
    proc = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                           "-of", "default=nw=1:nk=1", str(path)],
                          capture_output=True, text=True)
    return float(proc.stdout.strip())


# ---------------------------------------------------------------- backgrounds
def bg_room() -> str:
    return ss.background()


def bg_office() -> str:
    p = [
        f'<rect width="{W}" height="760" fill="#E3E7EC"/>',
        f'<rect y="760" width="{W}" height="{H - 760}" fill="#5A6472"/>',
        f'<rect y="752" width="{W}" height="14" fill="#3E4756"/>',
        # window band across the top (visible above the bubble)
        '<rect x="60" y="40" width="1080" height="260" fill="#2E4468"/>',
        '<rect x="90" y="70" width="1020" height="200" fill="#9FC3E8"/>',
        '<rect x="90" y="200" width="1020" height="70" fill="#BFD6EE"/>',
        '<rect x="150" y="140" width="70" height="130" fill="#5B7BA6"/>',
        '<rect x="240" y="110" width="60" height="160" fill="#4E6E97"/>',
        '<rect x="320" y="160" width="80" height="110" fill="#5B7BA6"/>',
        '<rect x="430" y="120" width="56" height="150" fill="#41608A"/>',
        '<rect x="510" y="150" width="74" height="120" fill="#5B7BA6"/>',
        '<rect x="620" y="100" width="64" height="170" fill="#4E6E97"/>',
        '<rect x="720" y="150" width="86" height="120" fill="#5B7BA6"/>',
        '<rect x="840" y="120" width="60" height="150" fill="#41608A"/>',
        '<rect x="930" y="170" width="80" height="100" fill="#5B7BA6"/>',
        '<rect x="1030" y="130" width="60" height="140" fill="#4E6E97"/>',
        '<rect x="596" y="40" width="10" height="260" fill="#2E4468"/>',
        '<rect x="60" y="164" width="1080" height="10" fill="#2E4468"/>',
        # wall decor right of the window
        f'<rect x="1560" y="150" width="300" height="200" fill="{ss.WOOD_DK}"/>',
        f'<rect x="1576" y="166" width="268" height="168" fill="{ss.SLATE}"/>',
        f'<rect x="1620" y="220" width="180" height="14" fill="{ss.AMBER}"/>',
        f'<rect x="1620" y="256" width="140" height="14" fill="#E3E7EC"/>',
        f'<rect x="1620" y="292" width="160" height="14" fill="#E3E7EC"/>',
        # desk front-left (below the bubble)
        f'<rect x="40" y="720" width="600" height="30" fill="{ss.WOOD}"/>',
        f'<rect x="60" y="750" width="34" height="250" fill="{ss.WOOD_DK}"/>',
        f'<rect x="586" y="750" width="34" height="250" fill="{ss.WOOD_DK}"/>',
        f'<rect x="110" y="676" width="170" height="44" fill="#EFEFEF"/>',
        f'<rect x="126" y="648" width="170" height="30" fill="#E3E7EC"/>',
        f'<rect x="360" y="666" width="120" height="54" fill="{ss.SLATE}"/>',
        f'<rect x="380" y="636" width="80" height="30" fill="{ss.AMBER}"/>',
        f'<ellipse cx="960" cy="1000" rx="540" ry="70" fill="#4A5464" opacity="0.6"/>',
    ]
    return "\n".join(p)


def bg_street() -> str:
    p = [
        f'<rect width="{W}" height="700" fill="#E9D9BE"/>',
        # skyline
        '<rect x="0" y="330" width="180" height="370" fill="#B08968"/>',
        '<rect x="200" y="250" width="150" height="450" fill="#9C7856"/>',
        '<rect x="370" y="360" width="200" height="340" fill="#B08968"/>',
        '<rect x="590" y="290" width="130" height="410" fill="#8E6B4C"/>',
        '<rect x="740" y="380" width="180" height="320" fill="#B08968"/>',
        '<rect x="940" y="300" width="150" height="400" fill="#9C7856"/>',
        '<rect x="1110" y="360" width="120" height="340" fill="#B08968"/>',
        '<rect x="1500" y="270" width="160" height="430" fill="#9C7856"/>',
        '<rect x="1680" y="350" width="240" height="350" fill="#B08968"/>',
        '<circle cx="1420" cy="150" r="70" fill="#F2E3B3"/>',
        # windows on the near buildings
        f'<rect x="230" y="300" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="284" y="300" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="230" y="370" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="284" y="370" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="620" y="340" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="674" y="340" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="970" y="350" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="1024" y="350" width="34" height="44" fill="{ss.GLASS}"/>',
        # sidewalk + road
        f'<rect y="700" width="{W}" height="70" fill="#C9BFAE"/>',
        f'<rect y="764" width="{W}" height="8" fill="#A99C88"/>',
        f'<rect y="770" width="{W}" height="{H - 770}" fill="#6E6A66"/>',
        f'<rect y="860" width="{W}" height="10" fill="#E7D7BC" opacity="0.75"/>',
        f'<rect y="980" width="{W}" height="10" fill="#E7D7BC" opacity="0.75"/>',
        # lamp post between bubble and character
        f'<rect x="1150" y="330" height="440" width="16" fill="#4A4744"/>',
        f'<rect x="1112" y="316" width="92" height="24" fill="#4A4744"/>',
        f'<ellipse cx="1158" cy="316" rx="26" ry="16" fill="{ss.AMBER}"/>',
        # planter
        f'<rect x="1660" y="640" width="150" height="70" fill="#8A5A2B"/>',
        f'<ellipse cx="1735" cy="620" rx="80" ry="46" fill="#6E8B4A"/>',
        f'<ellipse cx="960" cy="1010" rx="560" ry="64" fill="#5C5854" opacity="0.6"/>',
    ]
    return "\n".join(p)


BACKGROUNDS = {"room": bg_room, "office": bg_office, "street": bg_street}


def template_for(scene: int) -> str:
    if scene in OFFICE_SCENES:
        return "office"
    if scene in STREET_SCENES:
        return "street"
    return "room"


def character_for(scene: int) -> str:
    if scene in WOMAN_SCENES:
        return "woman-01"
    if scene in TEEN_SCENES:
        return "teen-01"
    return "elder-01"


# ---------------------------------------------------------------- bubble text
def wrap_lines(text: str, limit: int = 24, max_lines: int = 3) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for word in words:
        candidate = f"{cur} {word}".strip()
        if len(candidate) <= limit:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            cur = word
            if len(lines) == max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur)
    if len(lines) == max_lines and len(" ".join(lines)) < len(text):
        lines[-1] = lines[-1].rstrip("।") + "…"
    return lines or [text[:limit]]


def bubble_text(narration: str) -> list[str]:
    first = narration.split("।")[0].strip()
    if not first:
        first = narration
    return wrap_lines(first)


def bubble_markup(lines: list[str], k: float) -> str:
    if k <= 0:
        return ""
    ax, ay = ss.TAIL
    body = [
        '<rect x="120" y="190" width="900" height="350" rx="40" '
        f'fill="#FFFFFF" stroke="{ss.INK}" stroke-width="7"/>',
        f'<path d="M900 528 L1040 528 L{ax} {ay} Z" fill="#FFFFFF" '
        f'stroke="{ss.INK}" stroke-width="7" stroke-linejoin="round"/>',
        f'<path d="M902 524 L1038 524 L{ax} {ay - 4} Z" fill="#FFFFFF"/>',
    ]
    top = 300 - (len(lines) - 3) * 38
    for i, line in enumerate(lines):
        body.append(ss.text_el(175, top + i * 76, 54, ss.INK, line))
    inner = "\n".join(body)
    return (f'<g transform="translate({ax} {ay}) scale({k:.4f}) '
            f'translate({-ax} {-ay})">{inner}</g>')


# ---------------------------------------------------------------- scene svg
def scene_svg(t: float, rig: dict, bg_markup: str, lines: list[str]) -> str:
    z = 1 + 0.006 * t
    breath = 6 * math.sin(2 * math.pi * t / 3.0)
    blink = 1.0 if (t % 4.2) >= 3.9 else 0.0
    yaw = [0, 20, 0, -20][int(t / 1.5) % 4]
    visemes = ["rest", "a", "e", "o", "u", "m", "a", "e"]
    viseme = "rest" if t < 0.4 else visemes[int((t - 0.4) / 0.18) % len(visemes)]
    gesture = ("rest" if t < 0.6
               else ("point" if int((t - 0.6) // 2.4) % 2 == 0 else "palms-open"))
    brow = "raised" if t < 1.2 else "neutral"

    state = ss.cs.default_state()
    state.update({"yaw": yaw, "blink": blink, "brow": brow,
                  "viseme": viseme, "gesture": gesture})

    scale = 0.446
    tx, ty = 1400 - 540 * scale, 1010 - 1920 * scale
    character = (
        f'<g transform="translate({tx:.1f} {ty + breath:.1f}) scale({scale})">'
        f"{ss.cs.body_markup(rig, state)}</g>"
    )
    pop = min(1.0, t / 0.35)
    pop_eased = 1 - (1 - pop) ** 2

    return ss.cs.builder.wrap_svg(
        ss.font_style() + "\n"
        + f'<g transform="translate({W / 2} {H / 2}) scale({z:.4f}) '
          f'translate({-W / 2} {-H / 2})">'
        + bg_markup + character + bubble_markup(lines, pop_eased) + ss.vignette() + "</g>",
        W, H,
    )


# ---------------------------------------------------------------- rendering
def render_scene(scene: dict) -> Path:
    n = scene["scene_number"]
    dur = float(scene["duration_sec"])
    frames = round(dur * FPS_IN)
    rig = json.loads((RIGS / character_for(n) / "rig.json").read_text(encoding="utf-8"))
    bg_markup = BACKGROUNDS[template_for(n)]()
    lines = bubble_text(scene["narration"])

    frame_dir = ROOT / ".tmp" / "video-004" / "frames" / f"{n:02d}"
    frame_dir.mkdir(parents=True, exist_ok=True)
    paths = [frame_dir / f"frame-{i:03d}.png" for i in range(frames)]
    missing = [i for i, p in enumerate(paths) if not p.is_file()]

    def one(i: int) -> None:
        ss.cs.render_png(scene_svg(i / FPS_IN, rig, bg_markup, lines),
                         paths[i], W, H)

    if missing:
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            list(pool.map(one, missing))

    mid = frame_dir / f"frame-{frames // 2:03d}.png"
    CLIPS.mkdir(parents=True, exist_ok=True)
    clip = CLIPS / f"clip-{n:02d}.mp4"
    run([FFMPEG, "-y", "-loglevel", "error",
         "-framerate", str(FPS_IN), "-i", str(frame_dir / "frame-%03d.png"),
         "-vf", f"fps={FPS_OUT},format=yuv420p",
         "-c:v", "libx264", "-preset", "fast", "-crf", "20",
         "-movflags", "+faststart", str(clip)])
    got = probe_duration(clip)
    print(f"SCENE {n:02d} {template_for(n)}/{character_for(n)} "
          f"frames={frames} dur={got:.3f}s target={dur}s", flush=True)
    if abs(got - dur) > 0.05:
        raise SystemExit(f"FAIL scene {n}: duration {got} != {dur}")
    return mid


def parse_selection(spec: str) -> list[int]:
    numbers: list[int] = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            numbers.extend(range(int(a), int(b) + 1))
        elif part:
            numbers.append(int(part))
    return sorted(set(numbers))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("scenes", help='e.g. "1-10" or "11-20,26"')
    args = parser.parse_args()
    wanted = parse_selection(args.scenes)

    data = json.loads(SCRIPT.read_text(encoding="utf-8"))
    scenes = [s for s in data["scenes"] if s["scene_number"] in wanted]
    if len(scenes) != len(wanted):
        raise SystemExit(f"FAIL: asked {wanted}, found "
                         f"{[s['scene_number'] for s in scenes]}")

    OUT.mkdir(parents=True, exist_ok=True)
    mids: list[Path] = []
    for scene in scenes:
        mids.append(render_scene(scene))

    sheet_dir = ROOT / ".tmp" / "video-004" / "mids"
    sheet_dir.mkdir(parents=True, exist_ok=True)
    for i, mid in enumerate(mids, start=1):
        shutil.copyfile(mid, sheet_dir / f"mid-{i:02d}.png")
    sheet = OUT / f"batch-{wanted[0]:02d}-{wanted[-1]:02d}.png"
    run([FFMPEG, "-y", "-loglevel", "error",
         "-f", "image2", "-start_number", "1", "-i", str(sheet_dir / "mid-%02d.png"),
         "-vf", f"scale=480:270,tile=5x{math.ceil(len(mids) / 5)}",
         "-frames:v", "1", str(sheet)])

    total = sum(float(s["duration_sec"]) for s in scenes)
    clipped = sum(probe_duration(CLIPS / f"clip-{s['scene_number']:02d}.mp4")
                  for s in scenes)
    print(f"BATCH {wanted} clips={len(scenes)} "
          f"script={total:.1f}s encoded={clipped:.1f}s")
    print(f"OUTPUT {sheet.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
