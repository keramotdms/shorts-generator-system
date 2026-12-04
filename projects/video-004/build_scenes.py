#!/usr/bin/env python3
"""Multi-shot scene renderer for projects/video-004 (reference style, no installs).

Each script scene is split into 2-6 second sub-shots that cycle through:
  solo     - one character speaking, bubble on the left
  duo      - two characters facing each other, bubble on top, speaker alternates
  closeup  - enlarged head, emotional brow, bubble on the left
  insert   - motion-graphic keyword card from highlight_words + eyebrow

Characters slide in from the frame edge; speakers mouth/talk, listeners react.

Run:
  python projects/video-004/build_scenes.py 1-10
  python projects/video-004/build_scenes.py 11-20,26
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROJ_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJ_DIR))
import build_video as bv  # SPEC eyebrow labels
import sample_scene as ss  # font_style, text_el, colors, render_png

ROOT = Path(__file__).resolve().parents[2]
PROJ = ROOT / "projects" / "video-004"
SCRIPT = PROJ / "02-script" / "latest_script.json"
CLIPS = PROJ / "06-video"
OUT = PROJ / "08-final-test"
RIGS = ROOT / "assets" / "characters"
TMP = ROOT / ".tmp" / "video-004"

W, H = ss.W, ss.H
FPS_IN, FPS_OUT = 15, 30
WORKERS = 4

TEEN_SCENES = {4, 5, 6, 7}
WOMAN_SCENES = {29, 31}
OFFICE_SCENES = {2, 8, 9, 10, 11, 12, 13, 14, 15, 16, 26, 27, 32}
STREET_SCENES = {17, 18, 19, 20, 21, 22, 23, 24, 25, 28, 30}

# placement
CHAR_SCALE = 0.446
CHAR_TY = 1010 - 1920 * CHAR_SCALE
SOLO_X, LEFT_X, RIGHT_X = 1400, 560, 1500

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


def ease_out(p: float) -> float:
    return 1 - (1 - min(1.0, max(0.0, p))) ** 2


def text_el(x: int, y: int, size: int, fill: str, content: str,
            weight: int = 700, spacing: int = 0) -> str:
    ls = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}"{ls}>{ss.esc(content)}</text>')


# ---------------------------------------------------------------- backgrounds
def bg_room() -> str:
    return ss.background()


def bg_office() -> str:
    p = [
        f'<rect width="{W}" height="760" fill="#E3E7EC"/>',
        f'<rect y="760" width="{W}" height="{H - 760}" fill="#5A6472"/>',
        f'<rect y="752" width="{W}" height="14" fill="#3E4756"/>',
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
        f'<rect x="1560" y="150" width="300" height="200" fill="{ss.WOOD_DK}"/>',
        f'<rect x="1576" y="166" width="268" height="168" fill="{ss.SLATE}"/>',
        f'<rect x="1620" y="220" width="180" height="14" fill="{ss.AMBER}"/>',
        '<rect x="1620" y="256" width="140" height="14" fill="#E3E7EC"/>',
        '<rect x="1620" y="292" width="160" height="14" fill="#E3E7EC"/>',
        f'<rect x="40" y="720" width="600" height="30" fill="{ss.WOOD}"/>',
        f'<rect x="60" y="750" width="34" height="250" fill="{ss.WOOD_DK}"/>',
        f'<rect x="586" y="750" width="34" height="250" fill="{ss.WOOD_DK}"/>',
        '<rect x="110" y="676" width="170" height="44" fill="#EFEFEF"/>',
        '<rect x="126" y="648" width="170" height="30" fill="#E3E7EC"/>',
        f'<rect x="360" y="666" width="120" height="54" fill="{ss.SLATE}"/>',
        f'<rect x="380" y="636" width="80" height="30" fill="{ss.AMBER}"/>',
        f'<ellipse cx="960" cy="1000" rx="540" ry="70" fill="#4A5464" opacity="0.6"/>',
    ]
    return "\n".join(p)


def bg_street() -> str:
    p = [
        f'<rect width="{W}" height="700" fill="#E9D9BE"/>',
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
        f'<rect x="230" y="300" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="284" y="300" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="230" y="370" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="284" y="370" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="620" y="340" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="674" y="340" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="970" y="350" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect x="1024" y="350" width="34" height="44" fill="{ss.GLASS}"/>',
        f'<rect y="700" width="{W}" height="70" fill="#C9BFAE"/>',
        f'<rect y="764" width="{W}" height="8" fill="#A99C88"/>',
        f'<rect y="770" width="{W}" height="{H - 770}" fill="#6E6A66"/>',
        f'<rect y="860" width="{W}" height="10" fill="#E7D7BC" opacity="0.75"/>',
        f'<rect y="980" width="{W}" height="10" fill="#E7D7BC" opacity="0.75"/>',
        f'<rect x="1150" y="330" height="440" width="16" fill="#4A4744"/>',
        f'<rect x="1112" y="316" width="92" height="24" fill="#4A4744"/>',
        f'<ellipse cx="1158" cy="316" rx="26" ry="16" fill="{ss.AMBER}"/>',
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


SECONDARY = {"elder-01": "teen-01", "teen-01": "elder-01", "woman-01": "elder-01"}


def secondary_for(scene: int) -> str:
    return SECONDARY[character_for(scene)]


# ---------------------------------------------------------------- shot plan
def wrap_text(text: str, limit: int, max_lines: int) -> list[str]:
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
    if lines and len(" ".join(lines)) < len(text):
        lines[-1] = lines[-1].rstrip("।") + "…"
    return lines or [text[:limit]]


def split_words(text: str, parts: int) -> list[str]:
    words = text.split()
    base, extra = divmod(len(words), parts)
    out, start = [], 0
    for i in range(parts):
        size = base + (1 if i < extra else 0)
        out.append(" ".join(words[start:start + size]))
        start += size
    return out


def plan_shots(scene: dict) -> list[dict]:
    n_scene = scene["scene_number"]
    dur = int(scene["duration_sec"])
    count = max(1, min(4, round(dur / 5)))
    types = ["solo", "duo", "closeup", "insert"]
    rot = 0 if n_scene % 2 == 1 else 1
    seq = [types[(rot + i) % 4] for i in range(count)]
    chunks = split_words(scene["narration"], count)
    base, extra = divmod(dur, count)
    shots = []
    for i, kind in enumerate(seq):
        seconds = base + (1 if i < extra else 0)
        limit = 24 if kind == "solo" else 22
        lines = wrap_text(chunks[i], limit, 4)
        shots.append({"kind": kind, "sec": seconds, "lines": lines,
                      "speaker_main": i % 2 == 0})
    return shots


# ---------------------------------------------------------------- svg pieces
def char_markup(rig: dict, state: dict, x: float, t: float,
                from_left: bool) -> str:
    """Character placed at x, sliding in from the frame edge over 0.7 s."""
    p = ease_out(t / 0.7)
    off = (1 - p) * (760 if from_left else -760)
    breath = 6 * math.sin(2 * math.pi * t / 3.0)
    tx = x - 540 * CHAR_SCALE + off
    return (f'<g transform="translate({tx:.1f} {CHAR_TY + breath:.1f}) '
            f'scale({CHAR_SCALE})">{ss.cs.body_markup(rig, state)}</g>')


def bubble_solo(lines: list[str]) -> str:
    body = [
        '<rect x="120" y="190" width="900" height="350" rx="40" '
        f'fill="#FFFFFF" stroke="{ss.INK}" stroke-width="7"/>',
        f'<path d="M900 528 L1040 528 L{ss.TAIL[0]} {ss.TAIL[1]} Z" fill="#FFFFFF" '
        f'stroke="{ss.INK}" stroke-width="7" stroke-linejoin="round"/>',
        f'<path d="M902 524 L1038 524 L{ss.TAIL[0]} {ss.TAIL[1] - 4} Z" fill="#FFFFFF"/>',
    ]
    first = 365 - (len(lines) - 1) * 32
    for i, line in enumerate(lines):
        body.append(text_el(175, first + i * 64, 50, ss.INK, line))
    return "\n".join(body)


def bubble_duo(lines: list[str], speaker_right: bool) -> str:
    body = [
        '<rect x="630" y="40" width="800" height="310" rx="36" '
        f'fill="#FFFFFF" stroke="{ss.INK}" stroke-width="7"/>',
    ]
    if speaker_right:
        body.append('<path d="M1320 344 L1420 344 L1480 404 Z" fill="#FFFFFF" '
                    f'stroke="{ss.INK}" stroke-width="7" stroke-linejoin="round"/>')
        body.append('<path d="M1324 340 L1416 340 L1476 396 Z" fill="#FFFFFF"/>')
    else:
        body.append('<path d="M740 344 L840 344 L680 404 Z" fill="#FFFFFF" '
                    f'stroke="{ss.INK}" stroke-width="7" stroke-linejoin="round"/>')
        body.append('<path d="M744 340 L836 340 L688 396 Z" fill="#FFFFFF"/>')
    first = 190 - (len(lines) - 1) * 26
    for i, line in enumerate(lines):
        body.append(text_el(680, first + i * 52, 44, ss.INK, line))
    return "\n".join(body)


def talk_state(t: float, brow: str, speaking: bool) -> dict:
    visemes = ["rest", "a", "e", "o", "u", "m", "a", "e"]
    if speaking:
        viseme = "rest" if t < 0.4 else visemes[int((t - 0.4) / 0.18) % len(visemes)]
    else:
        viseme = "rest"
    return {"yaw": 0, "tilt": 0, "gaze": "C",
            "blink": 1.0 if (t % 4.2) >= 3.9 else 0.0,
            "brow": brow, "viseme": viseme, "gesture": "rest"}


def gesture_for(t: float) -> str:
    if t < 0.6:
        return "rest"
    return ["point", "palms-open", "hand-on-chest"][int((t - 0.6) // 2.2) % 3]


# ---------------------------------------------------------------- shot svg
def shot_svg(t: float, shot: dict, scene_no: int, bg_markup: str,
             rigs: dict[str, dict], eyebrow: str, keyword: str) -> str:
    z = 1 + 0.006 * t
    kind = shot["kind"]
    parts: list[str] = []

    if kind in ("solo", "duo", "closeup"):
        main_id = character_for(scene_no)
        sec_id = secondary_for(scene_no)

    if kind == "solo":
        state = talk_state(t, "raised" if t < 1.2 else "neutral", True)
        state["yaw"] = [0, 20, 0, -20][int(t / 1.5) % 4]
        state["gesture"] = gesture_for(t)
        parts.append(char_markup(rigs[main_id], state, SOLO_X, t, from_left=False))
        parts.append(bubble_solo(shot["lines"]))

    elif kind == "duo":
        speaker_right = shot["speaker_main"]
        # speaker on the right of the frame, listener on the left
        right_id, left_id = (main_id, sec_id) if speaker_right else (sec_id, main_id)
        right_state = talk_state(t, "raised", True)
        right_state["yaw"] = -20
        right_state["gesture"] = gesture_for(t)
        left_state = talk_state(t, "soft", False)
        left_state["yaw"] = 20
        left_state["brow"] = "soft" if int(t // 3) % 2 == 0 else "worried"
        left_state["gesture"] = "hand-on-chest" if int(t // 4) % 2 else "rest"
        parts.append(char_markup(rigs[left_id], left_state, LEFT_X, t, from_left=True))
        parts.append(char_markup(rigs[right_id], right_state, RIGHT_X, t,
                                 from_left=False))
        parts.append(bubble_duo(shot["lines"], speaker_right))

    elif kind == "closeup":
        state = talk_state(t, "worried" if scene_no >= 21 else "raised", True)
        state["yaw"] = [0, -20, 0, 20][int(t / 1.8) % 4]
        state["gesture"] = "rest"
        p = ease_out(t / 0.7)
        scale = 2.0 - 0.18 * (1 - p)
        rise = 90 * (1 - p)
        breath = 6 * math.sin(2 * math.pi * t / 3.0)
        body = ss.cs.body_markup(rigs[main_id], state)
        parts.append(
            f'<g transform="translate(1420 {470 + rise + breath:.1f}) '
            f'scale({scale:.3f}) translate(-540 -456)">{body}</g>')
        parts.append(bubble_solo(shot["lines"]))

    else:  # insert - motion graphic
        pop = ease_out(t / 0.45)
        grow = ease_out(t / 0.6)
        slide = (1 - ease_out(t / 0.5)) * 140
        anchor_x, anchor_y = 150, 560
        parts.append(
            f'<g transform="translate({anchor_x} {anchor_y}) scale({0.6 + 0.4 * pop:.3f}) '
            f'translate({-anchor_x} {-anchor_y})">'
            + text_el(anchor_x, anchor_y, 150, ss.INK, keyword) + "</g>")
        parts.append(text_el(150, 300, 36, ss.AMBER, eyebrow, spacing=4))
        parts.append(f'<rect x="150" y="620" width="{260 * grow:.0f}" height="8" '
                     f'fill="{ss.AMBER}"/>')
        first = 740 - (len(shot["lines"]) - 1) * 34
        for i, line in enumerate(shot["lines"]):
            parts.append(text_el(150, first + i * 68, 46, "#4B5563", line,
                                    weight=500))
        parts.append(f'<g transform="translate({slide:.0f} 0)">'
                     f'<rect x="1660" y="180" width="110" height="110" fill="{ss.AMBER}"/>'
                     f'<rect x="1660" y="330" width="110" height="60" fill="{ss.SLATE}"/>'
                     f"</g>")

    return ss.cs.builder.wrap_svg(
        ss.font_style() + "\n"
        + f'<g transform="translate({W / 2} {H / 2}) scale({z:.4f}) '
          f'translate({-W / 2} {-H / 2})">'
        + bg_markup + "".join(parts) + ss.vignette() + "</g>",
        W, H,
    )


# ---------------------------------------------------------------- rendering
def render_shot(scene_no: int, shot_idx: int, shot: dict, scene: dict) -> Path:
    n = scene["scene_number"]
    rigs = {name: json.loads((RIGS / name / "rig.json").read_text(encoding="utf-8"))
            for name in {character_for(n), secondary_for(n)}}
    bg_markup = BACKGROUNDS[template_for(n)]()
    eyebrow = bv.SPEC[n]["eyebrow"]
    keyword = (scene.get("highlight_words") or ["মূল কথা"])[0]

    frames = shot["sec"] * FPS_IN
    frame_dir = TMP / "frames" / f"{n:02d}" / f"shot{shot_idx}"
    frame_dir.mkdir(parents=True, exist_ok=True)
    paths = [frame_dir / f"frame-{i:03d}.png" for i in range(frames)]
    missing = [i for i, p in enumerate(paths) if not p.is_file()]

    def one(i: int) -> None:
        ss.cs.render_png(shot_svg(i / FPS_IN, shot, n, bg_markup, rigs,
                                  eyebrow, keyword), paths[i], W, H)

    if missing:
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            list(pool.map(one, missing))

    clip = TMP / "shots" / f"{n:02d}-{shot_idx}.mp4"
    clip.parent.mkdir(parents=True, exist_ok=True)
    run([FFMPEG, "-y", "-loglevel", "error",
         "-framerate", str(FPS_IN), "-i", str(frame_dir / "frame-%03d.png"),
         "-vf", f"fps={FPS_OUT},format=yuv420p",
         "-c:v", "libx264", "-preset", "fast", "-crf", "20",
         "-movflags", "+faststart", str(clip)])
    return clip


def render_scene(scene: dict) -> Path:
    n = scene["scene_number"]
    shots = plan_shots(scene)
    clips = [render_shot(n, i, shot, scene) for i, shot in enumerate(shots)]

    concat = TMP / "shots" / f"{n:02d}.txt"
    concat.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips),
                      encoding="utf-8")
    CLIPS.mkdir(parents=True, exist_ok=True)
    clip = CLIPS / f"clip-{n:02d}.mp4"
    run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(concat), "-c", "copy", str(clip)])

    got = probe_duration(clip)
    target = float(scene["duration_sec"])
    kinds = "+".join(s["kind"] for s in shots)
    print(f"SCENE {n:02d} {kinds} dur={got:.3f}s target={target}s", flush=True)
    if abs(got - target) > 0.05:
        raise SystemExit(f"FAIL scene {n}: duration {got} != {target}")

    mid = shots[len(shots) // 2]
    mid_dir = TMP / "frames" / f"{n:02d}" / f"shot{len(shots) // 2}"
    return mid_dir / f"frame-{mid['sec'] * FPS_IN // 2:03d}.png"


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

    sheet_dir = TMP / "mids"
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
