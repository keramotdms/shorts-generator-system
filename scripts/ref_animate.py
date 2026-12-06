#!/usr/bin/env python3
"""Deterministic full-body character animation clips (reference style).

Every clip is a short loop drawn by ref_fullbody.markup with per-frame motion
parameters: upper-body breathing, a whole-figure hop, head tilt/nod, absolute
arm gesture overrides, an eyelid blink and a jaw opening. Frames are rasterised
one at a time with Edge and encoded with FFmpeg, so each frame is real artwork -
no cross-fades, no slide-show, no random numbers (rule 5: deterministic output).

Motion is limited on purpose (guideline 7): a hold, micro-motion, and one burst.

Run:  python scripts/ref_animate.py                # every cast member, all clips
      python scripts/ref_animate.py ref-young      # one cast member
Out:  .tmp/anim/<char>/<clip>.mp4                  (local, mp4 is git-ignored)
      .tmp/anim/<char>/showreel.mp4                (all clips back to back)
      assets/characters/anim/<char>-sheet.png      (committed frame sheet)
"""
from __future__ import annotations

import math
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import ref_fullbody as fb  # noqa: E402
import skill_lib as lib  # noqa: E402
import svg_scene_builder as b  # noqa: E402

FFMPEG = lib.ffmpeg_executable()
TMP = ROOT / ".tmp" / "anim"
OUT = ROOT / "assets" / "characters" / "anim"
FPS = 12
FRAMES = 24                      # 2.0 s loop per clip
TAU = math.tau

# figure crop used by the committed sheet (a little headroom for a hop)
SHEET_Y, SHEET_H, SHEET_X, SHEET_W = 330, 1220, 190, 700


# ------------------------------------------------------------------ helpers
def wave(t: float, cycles: float = 1.0, phase: float = 0.0) -> float:
    return math.sin(TAU * (cycles * t + phase))


def bump(t: float, center: float, width: float) -> float:
    """0..1 triangular pulse, used for a single blink."""
    return max(0.0, 1.0 - abs(t - center) / width)


def smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def pop(t: float, up: float = 0.1, down: float = 0.55) -> float:
    """Fast attack, hold, settle. Returns 1 at the top of the pop."""
    if t < up:
        return smooth(t / up)
    if t < down:
        return 1.0
    return 1.0 - smooth((t - down) / max(0.2, 1.0 - down))


def shoulders(char_id: str) -> tuple[tuple[int, int], tuple[int, int]]:
    c = fb.look(char_id)
    off = fb.SHOULDER_OFFSET[str(c.get("sex") or "m")]
    return (540 - off, 690), (540 + off, 690)


def arm(base, elbow, wrist, dx=0.0, dy=0.0):
    """Offset a gesture against its base shoulder."""
    return ((base[0] + elbow[0] + dx, base[1] + elbow[1] + dy),
            (base[0] + wrist[0] + dx, base[1] + wrist[1] + dy))


# ------------------------------------------------------------------ motions
def m_idle(t: float) -> dict:
    s = 1 - math.cos(TAU * t)
    return {"bob": 3.0 * s / 2,
            "head": (0.0, 0.0, 1.2 * wave(t, phase=0.15)),
            "blink": bump(t, 0.66, 0.055)}


def m_happy(t: float) -> dict:
    s = wave(t)
    hop = max(0.0, wave(t, cycles=2.0))
    return {"bob": 3.0 + 3.0 * hop,
            "head": (0.0, -1.0, 3.0 * s),
            "blink": bump(t, 0.5, 0.05)}


def m_sad(t: float) -> dict:
    return {"bob": -3.5 + 1.6 * (1 - math.cos(TAU * 0.5 * t)) / 2,
            "head": (0.0, 5.0 + 1.2 * wave(t, 0.5), 2.0 + 1.2 * wave(t, 0.5)),
            "blink": max(bump(t, 0.42, 0.07), bump(t, 0.88, 0.06))}


def m_angry(t: float) -> dict:
    shake = wave(t, cycles=5.0)
    return {"bob": 0.5,
            "figure": (1.6 * shake, 0.0),
            "head": (0.0, 2.0, -1.0 + 1.4 * shake),
            "blink": bump(t, 0.8, 0.05)}


def m_surprised(t: float) -> dict:
    p = pop(t)
    return {"bob": 2.0 + 3.0 * p,
            "figure": (0.0, -10.0 * p),
            "head": (0.0, -3.0 * p, 0.0),
            "blink": max(bump(t, 0.02, 0.05), bump(t, 0.62, 0.05))}


def m_thinking(t: float) -> dict:
    return {"bob": 1.0 + 1.2 * wave(t, 0.5),
            "head": (0.0, 0.0, 4.0 + 2.4 * wave(t, 0.5, 0.1)),
            "blink": bump(t, 0.55, 0.06)}


def m_greeting(t: float) -> dict:
    s = wave(t, cycles=2.0)
    return {"bob": 1.6 + 1.2 * wave(t, 0.5),
            "head": (0.0, 0.0, 2.0 * s),
            "blink": bump(t, 0.72, 0.05)}


def m_explain(t: float) -> dict:
    s = wave(t, cycles=1.5)
    return {"bob": 1.2 + 0.8 * wave(t, 0.5),
            "head": (0.0, 1.4 * s, 1.2 * s),
            "jaw": 0.25 + 0.75 * abs(wave(t, cycles=3.0)),
            "blink": bump(t, 0.32, 0.05)}


# key, Bangla label, expression, pose, motion, gesture
CLIPS: list[tuple[str, str, str, str, object]] = [
    ("01-idle", "শান্ত · শ্বাস", "neutral", "idle", m_idle),
    ("02-happy", "খুশি", "smile", "idle", m_happy),
    ("03-sad", "দুঃখ", "worried", "idle", m_sad),
    ("04-angry", "রাগ", "angry", "idle", m_angry),
    ("05-surprised", "অবাক", "surprised", "idle", m_surprised),
    ("06-thinking", "ভাবছে", "thinking", "think", m_thinking),
    ("07-greeting", "হাত নাড়া", "smile", "wave", m_greeting),
    ("08-explain", "বুঝাচ্ছে", "neutral", "point", m_explain),
]


def build_anim(char_id: str, key: str, motion) -> list[dict]:
    """Add the character-specific gesture on top of the cheap motion."""
    sl, sr = shoulders(char_id)
    out = []
    for i in range(FRAMES):
        t = i / FRAMES
        a = dict(motion(t))
        if key == "02-happy":
            s = wave(t, cycles=2.0)
            a["arm_l"] = arm(sl, (-14, 188), (-26, 290), dx=-6 * s)
            a["arm_r"] = arm(sr, (14, 188), (26, 290), dx=6 * s)
        elif key == "03-sad":
            a["arm_l"] = arm(sl, (-4, 192), (-8, 298))
            a["arm_r"] = arm(sr, (4, 192), (8, 298))
        elif key == "05-surprised":
            p = pop(t)
            a["arm_l"] = arm(sl, (-28, 160), (-138, 55), dx=-10 * p)
            a["arm_r"] = arm(sr, (28, 160), (138, 55), dx=10 * p)
        elif key == "07-greeting":
            s = wave(t, cycles=2.0)
            a["arm_r"] = arm(sr, (88, 110), (118, -70), dx=8 * s, dy=6 * s)
            a["arm_l"] = arm(sl, (-16, 194), (-10, 302))
        elif key == "08-explain":
            s = wave(t, cycles=1.5)
            a["arm_r"] = arm(sr, (74, 100), (196, -30), dy=-6 * s)
            a["arm_l"] = arm(sl, (-16, 194), (-10, 302))
        out.append(a)
    return out


# ------------------------------------------------------------------ render
def ffmpeg(args: list[str]) -> None:
    proc = subprocess.run([FFMPEG, "-y", "-loglevel", "error", *args],
                          capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit(f"FAIL: ffmpeg {proc.stderr.strip()[-300:]}")


def render_clip(char_id: str, key: str, label: str, expr: str, pose: str,
                motion) -> tuple[Path, list[Path]]:
    frames_dir = TMP / char_id / key
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True, exist_ok=True)
    pngs: list[Path] = []
    for i, anim in enumerate(build_anim(char_id, key, motion)):
        svg = frames_dir / f"f{i:03d}.svg"
        png = frames_dir / f"f{i:03d}.png"
        b.write_svg(svg, fb.frame_svg(char_id, expr, pose, anim))
        b.svg_to_png(svg, png)
        pngs.append(png)
    clip = frames_dir / f"{key}.mp4"
    ffmpeg(["-framerate", str(FPS), "-i", str(frames_dir / "f%03d.png"),
            "-c:v", "libx264", "-preset", "slow", "-crf", "20",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(clip)])
    print(f"CLIP {clip.relative_to(ROOT)}  {label}  {FRAMES} frames")
    return clip, pngs


def contact_sheet(char_id: str, rows: list[tuple[str, list[Path]]]) -> Path:
    """Six evenly spaced frames per clip, with Bangla labels, as one PNG."""
    import base64
    from xml.sax.saxutils import escape

    font = ROOT / "assets/fonts/noto-sans-bengali/NotoSansBengali-Variable.ttf"
    b64 = base64.b64encode(font.read_bytes()).decode("ascii")
    style = ("<style>@font-face{font-family:'Bn';src:url(data:font/ttf;base64,"
             f"{b64}) format('truetype');font-weight:100 900;}}"
             "text{font-family:'Bn',sans-serif;}</style>")
    shots, thumb_w, label_w = 6, 128, 236
    thumb_h = round(thumb_w * SHEET_H / SHEET_W)
    gap, pad, title = 8, 18, 120
    w = pad * 2 + label_w + shots * thumb_w + (shots - 1) * 4
    h = title + pad + len(rows) * (thumb_h + gap)
    parts = [f'<rect width="{w}" height="{h}" fill="#F7F2E7"/>',
             f'<rect width="{w}" height="{title}" fill="#2F3A4A"/>',
             f'<text x="{pad}" y="58" font-size="40" font-weight="700" '
             f'fill="#FFFFFF">ক্যারেক্টার অ্যানিমেশন</text>',
             f'<text x="{pad}" y="98" font-size="22" fill="#C9D2E0">'
             f'{escape(char_id)} · প্রতি ক্লিপে ৬টি ফ্রেম · ১২ fps · ২ সেকেন্ড'
             f'</text>']
    for row, (label, pngs) in enumerate(rows):
        y = title + pad + row * (thumb_h + gap)
        parts.append(f'<text x="{pad}" y="{y + 40}" font-size="24" '
                     f'font-weight="700" fill="#2F3A4A">{escape(label)}</text>')
        for k in range(shots):
            i = round(k * FRAMES / shots)
            crop = TMP / char_id / f"crop-{row}-{k}.png"
            ffmpeg(["-i", str(pngs[i]), "-vf",
                    f"crop={SHEET_W}:{SHEET_H}:{SHEET_X}:{SHEET_Y},"
                    f"scale={thumb_w}:{thumb_h}:flags=lanczos", str(crop)])
            data = base64.b64encode(crop.read_bytes()).decode("ascii")
            x = pad + label_w + k * (thumb_w + 4)
            parts.append(f'<image x="{x}" y="{y}" width="{thumb_w}" '
                         f'height="{thumb_h}" href="data:image/png;base64,'
                         f'{data}"/>')
    svg = TMP / char_id / "sheet.svg"
    out = OUT / f"{char_id}-sheet.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    b.write_svg(svg, f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" '
                     f'height="{h}" viewBox="0 0 {w} {h}">{style}'
                     f'{"".join(parts)}</svg>')
    edge = b.edge_executable()
    profile = TMP / "edge-profile"
    subprocess.run([str(edge), "--headless=new", "--disable-gpu",
                    "--hide-scrollbars", "--no-first-run", "--disable-extensions",
                    "--force-device-scale-factor=1",
                    f"--user-data-dir={profile}", f"--screenshot={out.resolve()}",
                    f"--window-size={w},{h}", svg.resolve().as_uri()],
                   capture_output=True, text=True, timeout=180)
    if b.png_size(out) != (w, h):
        raise SystemExit(f"FAIL: sheet size {b.png_size(out)} != {(w, h)}")
    print(f"SHEET {out.relative_to(ROOT)} {b.png_size(out)}")
    return out


def render_character(char_id: str) -> None:
    if FFMPEG is None:
        raise SystemExit("FAIL: ffmpeg not found on PATH")
    rows = []
    clips = []
    for key, label, expr, pose, motion in CLIPS:
        clip, pngs = render_clip(char_id, key, label, expr, pose, motion)
        clips.append(clip)
        rows.append((f"{key[3:]} · {label}", pngs))
    reels = TMP / char_id / "reels.txt"
    reels.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips),
                     encoding="utf-8")
    reel = TMP / char_id / "showreel.mp4"
    ffmpeg(["-f", "concat", "-safe", "0", "-i", str(reels),
            "-c:v", "libx264", "-preset", "slow", "-crf", "20",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(reel)])
    print(f"REEL {Path('.tmp/anim', char_id, 'showreel.mp4').as_posix()}")
    # clips are mp4, which this repo keeps out of git; publish them next to the
    # committed sheet so they live with the project instead of the temp folder
    pub = OUT / char_id
    pub.mkdir(parents=True, exist_ok=True)
    for clip in clips:
        shutil.copyfile(clip, pub / clip.name)
    shutil.copyfile(reel, pub / "showreel.mp4")
    print(f"CLIPS {pub.relative_to(ROOT).as_posix()}")
    contact_sheet(char_id, rows)


def main() -> int:
    # The Windows console uses a legacy code page and cannot encode the Bangla
    # clip labels, which killed a render mid-run; keep logging readable instead.
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):  # pragma: no cover - old Python
        pass
    cast = [cid for cid in fb.rc.CHARACTERS]
    targets = sys.argv[1:] or ["ref-young"]
    for cid in targets:
        if cid not in cast:
            raise SystemExit(f"unknown character {cid}; pick one of {cast}")
        render_character(cid)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
