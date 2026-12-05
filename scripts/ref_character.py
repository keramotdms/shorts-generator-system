#!/usr/bin/env python3
"""Reference-style 2D character for clone Shorts (chest-up, no black keylines).

The generic character library draws full bodies with thick outlines; the
reference video draws a chest-up bust with soft shading only.  This module
draws that look directly in 1080x1920 frame coordinates, so compose.py can
place it without any transform.

Characters:
    ref-elder   grey-white hair, glasses, white panjabi, gold wristbands
    ref-young   black side-part hair, light blue shirt, no glasses

Expressions: neutral, smile, surprised, worried, thinking
Poses:       idle, wave, point, think

Run:  python scripts/ref_character.py test      # 4 test frames in .tmp
No packages are installed; PNG conversion uses the installed Edge renderer.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import svg_scene_builder as b  # noqa: E402

# ------------------------------------------------------------------ palette
CHARACTERS: dict[str, dict[str, object]] = {
    "ref-elder": {
        "skin": "#C68A5A", "skin_light": "#E3B183", "skin_shadow": "#9B663A",
        "hair": "#DDD9D3", "hair_dark": "#B6B0A8", "hair_light": "#FFFFFF",
        "brow": "#98908A",
        "cloth": "#F4F1EC", "cloth_light": "#FFFFFF", "cloth_shadow": "#D6D0C6",
        "glasses": "#3B2E25", "gold": "#E0A93A",
        "iris": "#4A3524",
    },
    "ref-young": {
        "skin": "#C8915F", "skin_light": "#E5B689", "skin_shadow": "#9D6A3C",
        "hair": "#211D1B", "hair_dark": "#15120F", "hair_light": "#4A423C",
        "brow": "#241F1C",
        "cloth": "#8FB3CD", "cloth_light": "#BCD5E6", "cloth_shadow": "#6B90AC",
        "glasses": "", "gold": "",
        "iris": "#3A2A1C",
    },
}

EXPR_ALIASES = {
    "happy": "smile", "smiling": "smile", "shock": "surprised",
    "concerned": "worried", "think": "thinking",
}
POSE_ALIASES = {"stand": "idle", "waving": "wave", "pointing": "point"}


def _hex(color: str) -> tuple[int, int, int]:
    value = color.lstrip("#")
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def mix(a: str, b: str, t: float) -> str:
    """Deterministic blend: t=0 keeps a, t=1 returns b."""
    x, y = _hex(a), _hex(b)
    return "#" + "".join(
        f"{round(x[i] + (y[i] - x[i]) * t):02X}" for i in range(3)
    )


def shade(c: dict[str, object], amount: float = 0.5) -> str:
    return mix(str(c["skin"]), str(c["skin_shadow"]), amount)


# -------------------------------------------------------------------- defs
def defs(cid: str, c: dict[str, object]) -> str:
    return f"""
  <defs>
    <radialGradient id="skin-{cid}" cx="0.34" cy="0.26" r="0.92">
      <stop offset="0%" stop-color="{c['skin_light']}"/>
      <stop offset="55%" stop-color="{c['skin']}"/>
      <stop offset="100%" stop-color="{mix(str(c['skin']), str(c['skin_shadow']), 0.55)}"/>
    </radialGradient>
    <linearGradient id="cloth-{cid}" x1="0.1" y1="0" x2="0.7" y2="1">
      <stop offset="0%" stop-color="{c['cloth_light']}"/>
      <stop offset="55%" stop-color="{c['cloth']}"/>
      <stop offset="100%" stop-color="{mix(str(c['cloth']), str(c['cloth_shadow']), 0.7)}"/>
    </linearGradient>
    <linearGradient id="hair-{cid}" x1="0.2" y1="0" x2="0.8" y2="1">
      <stop offset="0%" stop-color="{c['hair_light']}"/>
      <stop offset="60%" stop-color="{c['hair']}"/>
      <stop offset="100%" stop-color="{c['hair_dark']}"/>
    </linearGradient>
    <clipPath id="headclip-{cid}"><ellipse cx="540" cy="545" rx="172" ry="205"/></clipPath>
    <clipPath id="torsoclip-{cid}">
      <path d="M96 1920 L108 1240 C120 1010 260 866 470 806 L540 912 L610 806
               C820 866 960 1010 972 1240 L984 1920 Z"/>
    </clipPath>
  </defs>"""


# ------------------------------------------------------------------- body
def neck(cid: str, c: dict[str, object]) -> str:
    return f"""
  <g id="neck">
    <rect x="466" y="672" width="148" height="264" rx="52" fill="url(#skin-{cid})"/>
    <path d="M452 706 Q540 792 628 706 L628 752 Q540 842 452 752 Z"
          fill="{shade(c, 0.75)}" opacity="0.55"/>
  </g>"""


def torso(cid: str, c: dict[str, object]) -> str:
    return f"""
  <g id="torso">
    <path d="M96 1920 L108 1240 C120 1010 260 866 470 806 L540 912 L610 806
             C820 866 960 1010 972 1240 L984 1920 Z" fill="url(#cloth-{cid})"/>
    <g clip-path="url(#torsoclip-{cid})">
      <ellipse cx="930" cy="1420" rx="230" ry="560"
               fill="{c['cloth_shadow']}" opacity="0.55"/>
      <ellipse cx="170" cy="1560" rx="150" ry="460"
               fill="{c['cloth_shadow']}" opacity="0.26"/>
      <path d="M138 1150 C175 1010 285 900 440 838" fill="none"
            stroke="{c['cloth_light']}" stroke-width="18" opacity="0.45"
            stroke-linecap="round"/>
    </g>
    <path d="M474 812 L540 912 L606 812" fill="none"
          stroke="{c['cloth_shadow']}" stroke-width="12" opacity="0.9"/>
    <path d="M540 912 L540 1520" fill="none" stroke="{c['cloth_shadow']}"
          stroke-width="8" stroke-dasharray="6 26" opacity="0.85"/>
    <circle cx="540" cy="1030" r="9" fill="{c['cloth_shadow']}"/>
    <circle cx="540" cy="1160" r="9" fill="{c['cloth_shadow']}"/>
    <circle cx="540" cy="1290" r="9" fill="{c['cloth_shadow']}"/>
  </g>"""


# ------------------------------------------------------------------- hands
def _wrist(c: dict[str, object]) -> str:
    """Cuff (and gold band) sit below the palm, at the wrist."""
    band = (f'<rect x="-76" y="44" width="152" height="44" rx="22" '
            f'fill="{c["gold"]}"/>') if c.get("gold") else ""
    return (f'<rect x="-74" y="30" width="148" height="54" rx="20" '
            f'fill="{c["cloth"]}"/>'
            f'<path d="M-72 78 L72 78" stroke="{c["cloth_shadow"]}" '
            f'stroke-width="7" opacity="0.9"/>{band}')


def hand_open(x: float, y: float, rot: float, c: dict[str, object],
              cid: str) -> str:
    skin = f"url(#skin-{cid})"
    shade_c = shade(c, 0.6)
    fingers = ""
    for fx, fh in ((-58, 84), (-26, 96), (6, 92), (38, 78)):
        fingers += (f'<rect x="{fx}" y="{-16 - fh}" width="30" height="{fh}" '
                    f'rx="15" fill="{skin}"/>')
    return f"""
  <g id="hand-{x:.0f}-{y:.0f}" transform="translate({x},{y}) rotate({rot})">
    {fingers}
    <rect x="48" y="-40" width="34" height="76" rx="17" fill="{skin}"
          transform="rotate(-32 48 -40)"/>
    <rect x="-62" y="-72" width="124" height="112" rx="46" fill="{skin}"/>
    <path d="M-32 4 Q0 22 32 2" fill="none" stroke="{shade_c}" stroke-width="7"
          opacity="0.5" stroke-linecap="round"/>
    <path d="M-40 -30 L-40 -6 M-8 -36 L-8 -6 M24 -32 L24 -6"
          stroke="{shade_c}" stroke-width="5" opacity="0.35"
          stroke-linecap="round"/>
    {_wrist(c)}
  </g>"""


def hand_point(x: float, y: float, rot: float, c: dict[str, object],
               cid: str) -> str:
    skin = f"url(#skin-{cid})"
    shade_c = shade(c, 0.6)
    return f"""
  <g id="point-{x:.0f}-{y:.0f}" transform="translate({x},{y}) rotate({rot})">
    <rect x="-46" y="-138" width="36" height="96" rx="18" fill="{skin}"/>
    <rect x="-56" y="-58" width="112" height="112" rx="44" fill="{skin}"/>
    <rect x="8" y="-36" width="40" height="76" rx="20" fill="{skin}"
          transform="rotate(-18 8 -36)"/>
    <path d="M-30 -4 L28 -4" stroke="{shade_c}" stroke-width="7" opacity="0.5"
          stroke-linecap="round"/>
    <path d="M-40 -66 L40 -66" stroke="{shade_c}" stroke-width="6" opacity="0.3"
          stroke-linecap="round"/>
    {_wrist(c)}
  </g>"""


def arm(sleeve_path: str, wrist: tuple[int, int], rot: float, pose: str,
        c: dict[str, object], cid: str) -> str:
    if pose == "point":
        hand = hand_point(wrist[0], wrist[1], rot, c, cid)
    else:
        hand = hand_open(wrist[0], wrist[1], rot, c, cid)
    # a slightly wider soft edge keeps the sleeve readable against the torso
    # without ever drawing a black keyline
    edge = mix(str(c["cloth"]), str(c["cloth_shadow"]), 0.55)
    return f"""
  <g id="arm">
    <path d="{sleeve_path}" fill="none" stroke="{edge}"
          stroke-width="158" stroke-linecap="round"/>
    <path d="{sleeve_path}" fill="none" stroke="url(#cloth-{cid})"
          stroke-width="140" stroke-linecap="round"/>
    {hand}
  </g>"""


def arms(c: dict[str, object], cid: str, pose: str) -> str:
    idle_left = arm("M272 972 Q322 1170 424 1258", (430, 1272), -12, "idle", c, cid)
    right_idle = arm("M808 972 Q758 1170 656 1258", (650, 1272), 12, "idle", c, cid)
    if pose == "wave":
        right = arm("M816 984 Q900 880 874 790", (872, 778), 14, "wave", c, cid)
    elif pose == "point":
        right = arm("M806 968 Q896 918 962 842", (972, 828), 46, "point", c, cid)
    elif pose == "think":
        right = arm("M816 992 Q744 950 662 890", (652, 878), -34, "think", c, cid)
    else:
        right = right_idle
    return idle_left + right


# -------------------------------------------------------------------- face
def eyes(c: dict[str, object], expr: str) -> str:
    iris_y = 556 if expr != "surprised" else 560
    lid = ""
    if expr in {"smile", "thinking"}:
        lid = ""
    whites = ""
    for cx in (476, 604):
        whites += f"""
    <ellipse cx="{cx}" cy="566" rx="37" ry="28" fill="#FFFFFF" opacity="0.96"/>
    <circle cx="{cx}" cy="{iris_y}" r="17" fill="{c['iris']}"/>
    <circle cx="{cx}" cy="{iris_y}" r="8" fill="#150F0A"/>
    <circle cx="{cx - 8}" cy="{iris_y - 8}" r="6" fill="#FFFFFF"/>
    <path d="M{cx - 37} 562 Q{cx} 534 {cx + 37} 562" fill="none"
          stroke="{c['brow']}" stroke-width="7" stroke-linecap="round" opacity="0.85"/>"""
    return whites + lid


def brows(c: dict[str, object], expr: str) -> str:
    color = c["brow"]
    paths = {
        "neutral": ("M434 488 Q476 466 520 482", "M560 482 Q604 466 646 488"),
        "smile": ("M434 482 Q476 460 520 476", "M560 476 Q604 460 646 482"),
        "surprised": ("M430 458 Q476 434 522 454", "M558 454 Q604 434 650 458"),
        "worried": ("M434 500 Q476 480 520 466", "M560 466 Q604 480 646 500"),
        "thinking": ("M430 462 Q476 442 522 458", "M560 484 Q604 470 646 488"),
    }
    left, right = paths.get(expr, paths["neutral"])
    return f"""
    <path d="{left}" fill="none" stroke="{color}" stroke-width="19"
          stroke-linecap="round"/>
    <path d="{right}" fill="none" stroke="{color}" stroke-width="19"
          stroke-linecap="round"/>"""


def mouth(expr: str, c: dict[str, object]) -> str:
    dark = mix(str(c["skin"]), "#4A2418", 0.85)
    shapes = {
        "neutral": f'<path d="M498 686 Q540 698 582 686" fill="none" stroke="{dark}"'
                   ' stroke-width="9" stroke-linecap="round"/>',
        "smile": f'<path d="M492 674 Q540 722 588 674" fill="none" stroke="{dark}"'
                 ' stroke-width="10" stroke-linecap="round"/>',
        "surprised": f'<ellipse cx="540" cy="690" rx="30" ry="38" fill="{dark}"/>'
                     f'<path d="M518 706 Q540 726 562 706 Z" fill="{mix(dark, "#8C3A34", 0.6)}"/>',
        "worried": f'<path d="M500 702 Q540 676 580 702" fill="none" stroke="{dark}"'
                   ' stroke-width="9" stroke-linecap="round"/>',
        "thinking": f'<path d="M502 692 Q540 678 578 694" fill="none" stroke="{dark}"'
                    ' stroke-width="9" stroke-linecap="round"/>',
    }
    return shapes.get(expr, shapes["neutral"])


def nose(c: dict[str, object]) -> str:
    n = shade(c, 0.65)
    return f"""
    <path d="M542 604 Q556 632 536 638" fill="none" stroke="{n}" stroke-width="7"
          stroke-linecap="round" opacity="0.6"/>
    <path d="M552 634 Q560 638 552 642" fill="none" stroke="{n}" stroke-width="5"
          stroke-linecap="round" opacity="0.45"/>"""


def glasses(c: dict[str, object]) -> str:
    if not c.get("glasses"):
        return ""
    g = c["glasses"]
    return f"""
  <g id="glasses" opacity="0.95">
    <rect x="416" y="524" width="120" height="88" rx="28" fill="none"
          stroke="{g}" stroke-width="9"/>
    <rect x="544" y="524" width="120" height="88" rx="28" fill="none"
          stroke="{g}" stroke-width="9"/>
    <path d="M536 562 L544 562 M416 554 L372 542 M664 554 L708 542"
          stroke="{g}" stroke-width="9" stroke-linecap="round"/>
  </g>"""


def hair(cid: str, c: dict[str, object]) -> str:
    fill = f"url(#hair-{cid})"
    strands = f"""
    <path d="M470 372 Q540 350 616 374" fill="none" stroke="{c['hair_light']}"
          stroke-width="9" opacity="0.5" stroke-linecap="round"/>
    <path d="M426 430 Q470 400 528 388" fill="none" stroke="{c['hair_light']}"
          stroke-width="7" opacity="0.35" stroke-linecap="round"/>"""
    if cid == "ref-elder":
        # grey-white cap: high hairline, temples down past the ears
        shape = ("M362 588 C356 384 432 330 540 330 C648 330 724 384 718 588 "
                 "C706 486 664 436 596 424 C520 410 448 442 410 494 "
                 "C386 528 370 556 362 588 Z")
        tone = ""
    else:
        shape = ("M362 578 C356 372 432 326 540 326 C652 326 724 372 718 578 "
                 "C706 470 668 420 604 406 C540 392 466 418 424 470 "
                 "C394 508 372 540 362 578 Z")
        tone = f"""
    <path d="M596 340 C520 356 442 402 406 474 C420 420 470 386 540 376
             C610 366 660 384 700 428 C676 372 644 344 596 340 Z"
          fill="{c['hair_light']}" opacity="0.18"/>"""
    return f"""
  <g id="hair">
    <path d="{shape}" fill="{fill}"/>
    {tone}{strands}
  </g>"""


def head(c: dict[str, object], cid: str, expr: str) -> str:
    skin = f"url(#skin-{cid})"
    return f"""
  <g id="head">
    <ellipse cx="368" cy="576" rx="32" ry="46" fill="{skin}"/>
    <ellipse cx="712" cy="576" rx="32" ry="46" fill="{skin}"/>
    <ellipse cx="540" cy="545" rx="172" ry="205" fill="{skin}"/>
    <g clip-path="url(#headclip-{cid})">
      <ellipse cx="690" cy="620" rx="150" ry="200" fill="{c['skin_shadow']}"
               opacity="0.22"/>
      <ellipse cx="470" cy="742" rx="150" ry="70" fill="{c['skin_shadow']}"
               opacity="0.20"/>
      <ellipse cx="452" cy="596" rx="72" ry="56" fill="{mix(str(c['skin']), '#E08A6A', 0.45)}"
               opacity="0.35"/>
    </g>
    {nose(c)}
    {brows(c, expr)}
    {eyes(c, expr)}
    {mouth(expr, c)}
    {glasses(c)}
  </g>"""


# ------------------------------------------------------------------ markup
def markup(char_id: str, expression: str = "neutral", pose: str = "idle") -> str:
    if char_id not in CHARACTERS:
        raise ValueError(f"unknown reference character: {char_id}")
    c = CHARACTERS[char_id]
    expr = EXPR_ALIASES.get(expression, expression)
    if expr not in {"neutral", "smile", "surprised", "worried", "thinking"}:
        expr = "neutral"
    pose = POSE_ALIASES.get(pose, pose)
    if pose not in {"idle", "wave", "point", "think"}:
        pose = "idle"
    return f"""  <g id="ref-character">
    {defs(char_id, c)}
    {neck(char_id, c)}
    {torso(char_id, c)}
    {arms(c, char_id, pose)}
    {head(c, char_id, expr)}
    {hair(char_id, c)}
  </g>"""


def frame_svg(char_id: str, expression: str = "neutral", pose: str = "idle") -> str:
    return b.wrap_svg(markup(char_id, expression, pose))


# --------------------------------------------------------------------- CLI
def main() -> int:
    out_dir = ROOT / ".tmp" / "ref-character"
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = [
        ("elder-neutral", "ref-elder", "neutral", "idle"),
        ("elder-smile-wave", "ref-elder", "smile", "wave"),
        ("elder-surprised-point", "ref-elder", "surprised", "point"),
        ("elder-thinking", "ref-elder", "thinking", "think"),
        ("young-neutral", "ref-young", "neutral", "idle"),
        ("young-worried", "ref-young", "worried", "idle"),
    ]
    if len(sys.argv) > 1 and sys.argv[1] != "test":
        raise SystemExit("usage: python scripts/ref_character.py [test]")
    for name, cid, expr, pose in cases:
        svg = out_dir / f"{name}.svg"
        png = out_dir / f"{name}.png"
        b.write_svg(svg, frame_svg(cid, expr, pose))
        b.svg_to_png(svg, png)
        print(f"OUTPUT {png.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
