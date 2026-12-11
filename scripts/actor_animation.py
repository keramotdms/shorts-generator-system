#!/usr/bin/env python3
"""Frame-animated character loops for the scene compositor.

A single still PNG per character was the reason every scene looked frozen. This
module draws a short, deterministic loop for one character look (expression,
outfit, motion), rasterises the frames as one contact strip per six frames so
the browser cost is paid six times less often, and encodes the cropped frames
as a PNG-in-MOV clip with an alpha channel. The compositor loops that clip and
overlays it, so the figure breathes, gestures, turns and walks instead of
standing still.

No random numbers: every frame is a function of its index. No lip sync: motion
is limited on purpose (guideline 7).

Run:
    python scripts/actor_animation.py --cast projects/video-008/04-character/cast.json \
        --character narrator --outfit dhaka --expression worried --motion sad
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ref_fullbody as fb  # noqa: E402
import skill_lib as lib  # noqa: E402
import svg_scene_builder as b  # noqa: E402

CACHE = ROOT / ".tmp" / "scene-compositor" / "actor-loops"
FPS = 12
FRAMES = 24
SHEET_COLS = 6
TAU = math.tau


# ------------------------------------------------------------------ motion
def _wave(t: float, cycles: float = 1.0, phase: float = 0.0) -> float:
    return math.sin(TAU * (cycles * t + phase))


def _bump(t: float, center: float, width: float) -> float:
    return max(0.0, 1.0 - abs(t - center) / width)


def _smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _arm(base, elbow, wrist, dx: float = 0.0, dy: float = 0.0):
    return (
        (base[0] + elbow[0] + dx, base[1] + elbow[1] + dy),
        (base[0] + wrist[0] + dx, base[1] + wrist[1] + dy),
    )


def _shoulders(char_id: str, outfit: str | None):
    c = fb.look(char_id, outfit)
    off = fb.SHOULDER_OFFSET[str(c.get("sex") or "m")]
    return (540 - off, 690), (540 + off, 690)


def _base(t: float) -> dict[str, Any]:
    return {"blink": _bump(t, 0.64, 0.055)}


def m_idle(t: float, sl, sr) -> dict[str, Any]:
    return {
        "bob": 3.0 * (1 - math.cos(TAU * t)) / 2,
        "head": (0.0, 0.0, 1.2 * _wave(t, phase=0.15)),
        "blink": _bump(t, 0.66, 0.055),
    }


def m_sad(t: float, sl, sr) -> dict[str, Any]:
    return {
        "bob": -3.5 + 1.6 * (1 - math.cos(TAU * 0.5 * t)) / 2,
        "head": (0.0, 5.0 + 1.2 * _wave(t, 0.5), 2.0 + 1.2 * _wave(t, 0.5)),
        "arm_l": _arm(sl, (-4, 192), (-8, 298)),
        "arm_r": _arm(sr, (4, 192), (8, 298)),
        "blink": max(_bump(t, 0.42, 0.07), _bump(t, 0.88, 0.06)),
    }


def m_angry(t: float, sl, sr) -> dict[str, Any]:
    shake = _wave(t, cycles=5.0)
    return {
        "bob": 0.5,
        "figure": (1.6 * shake, 0.0),
        "head": (0.0, 2.0, -1.0 + 1.4 * shake),
        "arm_l": _arm(sl, (-18, 178), (-28, 272)),
        "arm_r": _arm(sr, (22, 178), (18, 272)),
        "blink": _bump(t, 0.8, 0.05),
    }


def m_thinking(t: float, sl, sr) -> dict[str, Any]:
    return {
        "bob": 1.0 + 1.2 * _wave(t, 0.5),
        "head": (0.0, 0.0, 4.0 + 2.4 * _wave(t, 0.5, 0.1)),
        "arm_l": _arm(sl, (-16, 194), (-10, 302)),
        "arm_r": _arm(sr, (86, 128), (-46, -2)),
        "blink": _bump(t, 0.55, 0.06),
    }


def m_happy(t: float, sl, sr) -> dict[str, Any]:
    hop = max(0.0, _wave(t, cycles=2.0))
    s = _wave(t)
    return {
        "bob": 3.0 + 3.0 * hop,
        "head": (0.0, -1.0, 3.0 * s),
        "arm_l": _arm(sl, (-20, 120), (44, 40), dx=-6 * s),
        "arm_r": _arm(sr, (20, 120), (-44, 40), dx=6 * s),
        "blink": _bump(t, 0.5, 0.05),
    }


def m_surprised(t: float, sl, sr) -> dict[str, Any]:
    p = max(0.0, 1.0 - t / 0.18) if t < 0.18 else max(0.0, 1.0 - (t - 0.18) / 0.25)
    return {
        "bob": 2.0 + 3.0 * p,
        "figure": (0.0, -10.0 * p),
        "head": (0.0, -3.0 * p, 0.0),
        "arm_l": _arm(sl, (-42, 120), (66, 60), dx=-10 * p),
        "arm_r": _arm(sr, (42, 120), (-66, 60), dx=10 * p),
        "blink": max(_bump(t, 0.02, 0.05), _bump(t, 0.62, 0.05)),
    }


def m_greeting(t: float, sl, sr) -> dict[str, Any]:
    s = _wave(t, cycles=2.0)
    return {
        "bob": 1.6 + 1.2 * _wave(t, 0.5),
        "head": (0.0, 0.0, 2.0 * s),
        "arm_r": _arm(sr, (62, 96), (98, -96), dx=8 * s, dy=6 * s),
        "arm_l": _arm(sl, (-16, 194), (-10, 302)),
        "blink": _bump(t, 0.72, 0.05),
    }


def m_explain(t: float, sl, sr) -> dict[str, Any]:
    s = _wave(t, cycles=1.5)
    return {
        "bob": 1.2 + 0.8 * _wave(t, 0.5),
        "head": (0.0, 1.4 * s, 1.2 * s),
        "jaw": 0.25 + 0.75 * abs(_wave(t, cycles=3.0)),
        "arm_r": _arm(sr, (88, 110), (158, 0), dy=-6 * s),
        "arm_l": _arm(sl, (-16, 194), (-10, 302)),
        "blink": _bump(t, 0.32, 0.05),
    }


def m_cup(t: float, sl, sr) -> dict[str, Any]:
    lift = 3.0 + 2.0 * _wave(t, 0.5)
    return {
        "bob": 1.0 + 0.8 * _wave(t, 0.5),
        "head": (0.0, 1.0, 1.0 * _wave(t, 0.5)),
        "arm_l": _arm(sl, (-20, 168), (94, 206), dy=-lift),
        "arm_r": _arm(sr, (20, 168), (-94, 206), dy=-lift),
        "prop": "cup",
        "blink": _bump(t, 0.58, 0.06),
    }


def m_offer(t: float, sl, sr) -> dict[str, Any]:
    lift = 2.0 * _wave(t, 0.5)
    return {
        "bob": 1.0,
        "head": (0.0, 0.0, 2.0),
        "arm_l": _arm(sl, (-38, 170), (-12, 250)),
        "arm_r": _arm(sr, (58, 150), (176, 118), dy=-lift),
        "prop": "cup",
        "blink": _bump(t, 0.5, 0.06),
    }


def m_file(t: float, sl, sr) -> dict[str, Any]:
    return {
        "bob": 0.8 + 0.6 * _wave(t, 0.5),
        "head": (0.0, 4.0, 2.0),
        "arm_l": _arm(sl, (-28, 156), (70, 138)),
        "arm_r": _arm(sr, (28, 156), (-70, 138)),
        "prop": "file",
        "blink": max(_bump(t, 0.36, 0.06), _bump(t, 0.82, 0.05)),
    }


def m_phone(t: float, sl, sr) -> dict[str, Any]:
    return {
        "bob": 1.2,
        "head": (0.0, 0.0, -2.0 + 1.5 * _wave(t, 0.5)),
        "arm_l": _arm(sl, (-18, 188), (-12, 292)),
        "arm_r": _arm(sr, (66, 150), (52, 8)),
        "prop": "phone",
        "blink": _bump(t, 0.6, 0.05),
    }


def m_umbrella(t: float, sl, sr) -> dict[str, Any]:
    sway = 1.4 * _wave(t, 0.5)
    return {
        "bob": 0.8,
        "head": (0.0, 1.0, 1.5 * sway),
        "arm_l": _arm(sl, (-16, 192), (-10, 298)),
        "arm_r": _arm(sr, (52, 170), (-12, 110), dx=sway),
        "prop": "umbrella",
        "blink": _bump(t, 0.68, 0.05),
    }


def m_watch(t: float, sl, sr) -> dict[str, Any]:
    return {
        "bob": 0.8,
        "head": (0.0, 4.0, 1.0),
        "arm_l": _arm(sl, (-16, 192), (-10, 298)),
        "arm_r": _arm(sr, (52, 150), (118, 118)),
        "prop": "watch",
        "blink": _bump(t, 0.6, 0.05),
    }


def m_walk(t: float, sl, sr) -> dict[str, Any]:
    s = _wave(t, cycles=2.0)
    return {
        "bob": 4.0 + 4.0 * abs(_wave(t, cycles=2.0)),
        "head": (0.0, 1.0, 1.4 * s),
        "figure": (1.2 * s, 0.0),
        "arm_l": _arm(sl, (-14, 190), (-16, 296), dx=-18 * s),
        "arm_r": _arm(sr, (14, 190), (16, 296), dx=18 * s),
        "blink": _bump(t, 0.74, 0.05),
    }


def m_reach(t: float, sl, sr) -> dict[str, Any]:
    return {
        "bob": 1.0,
        "head": (0.0, -1.0, 2.0),
        "arm_l": _arm(sl, (-16, 192), (-10, 298)),
        "arm_r": _arm(sr, (80, 120), (208, 40)),
        "blink": _bump(t, 0.64, 0.05),
    }


def m_comfort(t: float, sl, sr) -> dict[str, Any]:
    return {
        "bob": 1.0,
        "head": (0.0, 2.0, 5.0),
        "arm_l": _arm(sl, (-32, 160), (46, 190)),
        "arm_r": _arm(sr, (32, 160), (-46, 190)),
        "blink": _bump(t, 0.55, 0.05),
    }


MOTIONS: dict[str, Any] = {
    "idle": m_idle,
    "sad": m_sad,
    "angry": m_angry,
    "thinking": m_thinking,
    "happy": m_happy,
    "surprised": m_surprised,
    "greeting": m_greeting,
    "explain": m_explain,
    "cup": m_cup,
    "offer": m_offer,
    "file": m_file,
    "phone": m_phone,
    "umbrella": m_umbrella,
    "watch": m_watch,
    "walk": m_walk,
    "reach": m_reach,
    "comfort": m_comfort,
}


# ------------------------------------------------------------------ render
def _stamp(char_id: str, outfit: str, expression: str, motion: str) -> str:
    look = fb.look(char_id, outfit)
    payload = json.dumps(
        {"look": look, "expression": expression, "motion": motion,
         "fps": FPS, "frames": FRAMES},
        sort_keys=True, default=str,
    )
    source = (ROOT / "scripts" / "actor_animation.py").stat().st_mtime_ns
    fullbody = (ROOT / "scripts" / "ref_fullbody.py").stat().st_mtime_ns
    return hashlib.sha1(f"{payload}|{source}|{fullbody}".encode("utf-8")).hexdigest()


def _bbox(png: Path) -> dict[str, int]:
    ffmpeg = lib.require_ffmpeg()
    result = subprocess.run(
        [str(ffmpeg), "-hide_banner", "-v", "info", "-i", str(png),
         "-vf", "alphaextract,bbox", "-f", "null", "-"],
        capture_output=True, text=True, check=False,
    )
    import re

    match = re.search(r"x1:(\d+)\s+x2:(\d+)\s+y1:(\d+)\s+y2:(\d+)", result.stderr)
    if not match:
        raise lib.SkillError(f"Could not measure {lib.relative(png)}: {result.stderr[-200:]}")
    values = [int(value) for value in match.groups()]
    return dict(zip(("x1", "x2", "y1", "y2"), values))


def _screenshot(html_path: Path, png_path: Path, width: int, height: int) -> None:
    edge = b.edge_executable()
    if edge is None:
        raise lib.SkillError("No SVG-to-PNG converter found")
    profile = ROOT / ".tmp" / "actor-animation-profile"
    shutil.rmtree(profile, ignore_errors=True)
    command = [
        str(edge), "--headless=new", "--disable-gpu", "--hide-scrollbars",
        "--no-first-run", "--disable-extensions", "--force-device-scale-factor=1",
        "--default-background-color=00000000", "--virtual-time-budget=4000",
        f"--user-data-dir={profile}",
        f"--screenshot={png_path.resolve()}",
        f"--window-size={width},{height}",
        html_path.resolve().as_uri(),
    ]
    result = subprocess.run(command, capture_output=True, text=True, timeout=240)
    if result.returncode != 0 or not png_path.is_file():
        raise lib.SkillError(
            f"Frame strip screenshot failed: {(result.stderr or result.stdout)[-300:]}"
        )
    if b.png_size(png_path) != (width, height):
        raise lib.SkillError(
            f"Frame strip is {b.png_size(png_path)}, expected {(width, height)}"
        )


def _crop_sheet(sheet: Path, out_dir: Path, first: int, count: int) -> list[Path]:
    ffmpeg = lib.require_ffmpeg()
    outputs = []
    for column in range(count):
        target = out_dir / f"f{first + column:03d}.png"
        subprocess.run(
            [str(ffmpeg), "-y", "-hide_banner", "-loglevel", "error",
             "-i", str(sheet), "-vf", f"crop=1080:1920:{column * 1080}:0",
             "-frames:v", "1", str(target)],
            check=True,
        )
        outputs.append(target)
    return outputs


def _render_frames(char_id: str, outfit: str, expression: str, motion: str,
                   out_dir: Path) -> list[Path]:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    sl, sr = _shoulders(char_id, outfit)
    maker = MOTIONS[motion]
    anims = [maker(i / FRAMES, sl, sr) for i in range(FRAMES)]
    svgs = []
    for index, anim in enumerate(anims):
        svg = b.write_svg(
            out_dir / f"f{index:03d}.svg",
            fb.frame_svg(char_id, expression, "idle", anim, outfit, shadow=True),
        )
        svgs.append(svg)
    frames: list[Path] = []
    for start in range(0, len(svgs), SHEET_COLS):
        chunk = svgs[start:start + SHEET_COLS]
        html = out_dir / f"sheet-{start:03d}.html"
        body = "".join(
            f'<img src="{svg.name}" style="position:absolute;left:{i * 1080}px;'
            f'top:0;width:1080px;height:1920px">'
            for i, svg in enumerate(chunk)
        )
        html.write_text(
            '<html><body style="margin:0;background:transparent;overflow:hidden">'
            f"{body}</body></html>",
            encoding="utf-8",
        )
        sheet = out_dir / f"sheet-{start:03d}.png"
        _screenshot(html, sheet, 1080 * len(chunk), 1920)
        frames += _crop_sheet(sheet, out_dir, start, len(chunk))
    return frames


def render_loop(char_id: str, outfit: str, expression: str, motion: str,
                *, force: bool = False) -> dict[str, Any]:
    """Render (once) one alpha loop and return its cache metadata."""
    if motion not in MOTIONS:
        raise lib.SkillError(f"Unknown motion '{motion}'. Known: {sorted(MOTIONS)}")
    stamp = _stamp(char_id, outfit, expression, motion)
    folder = CACHE / f"{char_id}-{outfit}-{expression}-{motion}"
    meta_path = folder / "meta.json"
    clip = folder / "loop.mov"
    if not force and clip.is_file() and meta_path.is_file():
        meta = lib.read_json(meta_path, required=False)
        if isinstance(meta, dict) and meta.get("stamp") == stamp:
            return meta

    work = folder / "frames"
    frames = _render_frames(char_id, outfit, expression, motion, work)
    boxes = [_bbox(frames[0])]
    if len(frames) > 6:
        boxes.append(_bbox(frames[6]))
    if len(frames) > 12:
        boxes.append(_bbox(frames[12]))
    pad_x, pad_y = 150, 40
    x1 = max(0, min(box["x1"] for box in boxes) - pad_x)
    x2 = min(1080, max(box["x2"] for box in boxes) + pad_x)
    y1 = max(0, min(box["y1"] for box in boxes) - pad_y)
    y2 = min(1920, max(box["y2"] for box in boxes) + pad_y)
    width, height = x2 - x1, y2 - y1

    ffmpeg = lib.require_ffmpeg()
    cropped = work / "crop"
    cropped.mkdir(exist_ok=True)
    for index in range(len(frames)):
        subprocess.run(
            [str(ffmpeg), "-y", "-hide_banner", "-loglevel", "error",
             "-i", str(frames[index]), "-vf", f"crop={width}:{height}:{x1}:{y1}",
             "-frames:v", "1", str(cropped / f"f{index:03d}.png")],
            check=True,
        )
    clip.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [str(ffmpeg), "-y", "-hide_banner", "-loglevel", "error",
         "-framerate", str(FPS), "-i", str(cropped / "f%03d.png"),
         "-c:v", "png", "-pix_fmt", "rgba", "-movflags", "+faststart", str(clip)],
        check=True,
    )
    meta = {
        "character": char_id,
        "outfit": outfit,
        "expression": expression,
        "motion": motion,
        "fps": FPS,
        "frames": FRAMES,
        "crop": {"x": x1, "y": y1, "width": width, "height": height},
        "source_frame": {"width": 1080, "height": 1920},
        "stamp": stamp,
        "path": lib.relative(clip),
    }
    lib.write_json(meta_path, meta)
    print(f"LOOP {lib.relative(clip)} {char_id}/{outfit}/{expression}/{motion}")
    return meta


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render a character animation loop")
    parser.add_argument("--cast", required=True)
    parser.add_argument("--character", required=True)
    parser.add_argument("--outfit", default="")
    parser.add_argument("--expression", default="neutral")
    parser.add_argument("--motion", default="idle")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    fb.register_cast(Path(args.cast))
    outfit = args.outfit or sorted(fb.OUTFITS[args.character])[0]
    loop = render_loop(args.character, outfit, args.expression, args.motion,
                       force=args.force)
    print(json.dumps(loop, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
