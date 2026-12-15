#!/usr/bin/env python3
"""Reference-style 2D character for clone Shorts (chest-up, no black keylines).

Matches the reference video's drawing rules (docs/STYLE-ANALYSIS.md):
    - flat base colour + soft blurred shading only, no hard gradient seams
    - big white eyes with dark iris, thin upper-lid line, thick soft brows
    - minimal nose (one soft shadow wedge + a nostril tick), small mouth
    - one solid hair silhouette with a clean hairline; elder has a full
      white beard and mustache hugging the jaw
    - flat clothing: darker fold per side, lit panel on the top-left,
      thin collar/placket lines and small button dots
    - mitten hands with rounded fingers, cuff line at the wrist

Drawn directly in 1080x1920 frame coordinates, so compose.py can place it
without any transform.

Characters:
    ref-elder   grey-white skullcap hair, white beard, glasses, white panjabi
    ref-young   black side-part hair, light blue shirt
    ref-woman   centre-part hair with a long braid, green saree with a gold
                border, bindi, jhumka earrings and a gold necklace
    ref-elder-woman  grey low bun, off-white saree, glasses, bindi, wrinkles
    ref-father  short crop, moustache, khaki shirt
    ref-mother  black low bun, terracotta saree, bindi, necklace, wrinkles
    ref-brother young crop, green t-shirt
    ref-elder-brother 30-year-old slicked-back hair, moustache, green shirt
    ref-sister  centre part with a ponytail, purple kurti and yellow dupatta
    ref-boss    slick combed-back hair, navy suit, red tie, glasses
    ref-friend  short crop, orange t-shirt

Expressions: neutral, smile, surprised, worried, thinking
Poses:       idle, wave, point, think

Run:  python scripts/ref_character.py test      # 6 test frames in .tmp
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
        "brow": "#9A938C",
        "cloth": "#F4F1EC", "cloth_light": "#FFFFFF", "cloth_shadow": "#D6D0C6",
        "glasses": "#3B2E25", "gold": "#E0A93A",
        "beard": "#EDEAE4", "beard_dark": "#D3CEC6",
        "iris": "#4A3524",
    },
    "ref-young": {
        "skin": "#C8915F", "skin_light": "#E5B689", "skin_shadow": "#9D6A3C",
        "hair": "#211D1B", "hair_dark": "#15120F", "hair_light": "#4A423C",
        "brow": "#241F1C",
        "cloth": "#8FB3CD", "cloth_light": "#BCD5E6", "cloth_shadow": "#6B90AC",
        "glasses": "", "gold": "",
        "beard": "", "beard_dark": "",
        "iris": "#3A2A1C",
    },
    "ref-woman": {
        "skin": "#C08558", "skin_light": "#DFAE7E", "skin_shadow": "#96603A",
        "hair": "#2A211E", "hair_dark": "#171110", "hair_light": "#574941",
        "brow": "#2E2320", "lip": "#8E2A2E",
        "cloth": "#3E7C6A", "cloth_light": "#66A491", "cloth_shadow": "#2A5A4C",
        "glasses": "", "gold": "#D9A43C",
        "beard": "", "beard_dark": "",
        "bindi": "#B0342C", "saree": True,
        "iris": "#3A2A1C",
    },
    "ref-elder-woman": {
        "skin": "#BE8256", "skin_light": "#DCAB7C", "skin_shadow": "#8F5C35",
        "hair": "#DCD7CF", "hair_dark": "#B4ADA3", "hair_light": "#FFFFFF",
        "brow": "#9A938C", "lip": "#9B4A46",
        "cloth": "#F1EEE7", "cloth_light": "#FFFFFF", "cloth_shadow": "#D3CCC1",
        "glasses": "#4A3A2E", "gold": "#D9A43C",
        "beard": "", "beard_dark": "",
        "bindi": "#8E2A34", "saree": True, "hair_style": "bun",
        "wrinkles": True,
        "iris": "#43301F",
    },
    "ref-father": {
        "skin": "#B87B4E", "skin_light": "#D6A274", "skin_shadow": "#8A5732",
        "hair": "#2A2320", "hair_dark": "#161110", "hair_light": "#5A4A40",
        "brow": "#2E2622", "lip": "",
        "cloth": "#C6AE84", "cloth_light": "#E0CDA8", "cloth_shadow": "#9E8862",
        "glasses": "", "gold": "", "beard": "", "beard_dark": "",
        "hair_style": "crop", "garment": "shirt", "mustache": "#241D19",
        "iris": "#3A2A1C",
    },
    "ref-mother": {
        "skin": "#C08558", "skin_light": "#DFAE7E", "skin_shadow": "#96603A",
        "hair": "#241D1A", "hair_dark": "#131010", "hair_light": "#4E423C",
        "brow": "#2A2220", "lip": "#8E3A38",
        "cloth": "#C26A4A", "cloth_light": "#DC8E6E", "cloth_shadow": "#964A30",
        "glasses": "", "gold": "#D9A43C", "beard": "", "beard_dark": "",
        "bindi": "#8E2A34", "saree": True, "hair_style": "bun",
        "wrinkles": True,
        "iris": "#3A2A1C",
    },
    "ref-brother": {
        "skin": "#C8915F", "skin_light": "#E5B689", "skin_shadow": "#9D6A3C",
        "hair": "#231E1B", "hair_dark": "#141110", "hair_light": "#4A423C",
        "brow": "#241F1C", "lip": "",
        "cloth": "#5F8D6B", "cloth_light": "#82AC8C", "cloth_shadow": "#436B4E",
        "glasses": "", "gold": "", "beard": "", "beard_dark": "",
        "hair_style": "crop", "garment": "tee",
        "iris": "#3A2A1C",
    },
    "ref-elder-brother": {
        "skin": "#C8915F", "skin_light": "#E5B689", "skin_shadow": "#9D6A3C",
        "hair": "#231E1B", "hair_dark": "#141110", "hair_light": "#4A423C",
        "brow": "#241F1C", "lip": "",
        "cloth": "#3F6E5A", "cloth_light": "#5C8C76", "cloth_shadow": "#2C5243",
        "glasses": "", "gold": "", "beard": "", "beard_dark": "",
        "hair_style": "slick", "garment": "shirt", "mustache": "#241D19",
        "iris": "#3A2A1C",
    },
    "ref-sister": {
        "skin": "#CE9765", "skin_light": "#EABE8F", "skin_shadow": "#A06C3E",
        "hair": "#241D1A", "hair_dark": "#131010", "hair_light": "#4E423C",
        "brow": "#2A2220", "lip": "#A63C46",
        "cloth": "#7B5EA7", "cloth_light": "#9F86C4", "cloth_shadow": "#5B427F",
        "glasses": "", "gold": "#D9A43C", "beard": "", "beard_dark": "",
        "bindi": "#8E2A34", "hair_style": "ponytail", "garment": "kurti",
        "dupatta": "#E2B94E",
        "iris": "#3A2A1C",
    },
    "ref-boss": {
        "skin": "#C08558", "skin_light": "#DFAE7E", "skin_shadow": "#96603A",
        "hair": "#1E1A18", "hair_dark": "#100D0C", "hair_light": "#443A34",
        "brow": "#221D1A", "lip": "",
        "cloth": "#2F3A4A", "cloth_light": "#4A5670", "cloth_shadow": "#1E2733",
        "glasses": "#2B2B2B", "gold": "#B99A55", "beard": "", "beard_dark": "",
        "hair_style": "slick", "garment": "suit", "tie": "#8E2A2E",
        "iris": "#3A2A1C",
    },
    "ref-friend": {
        "skin": "#C68A5A", "skin_light": "#E3B183", "skin_shadow": "#9B663A",
        "hair": "#2A2320", "hair_dark": "#161110", "hair_light": "#5A4A40",
        "brow": "#2E2622", "lip": "",
        "cloth": "#D97742", "cloth_light": "#E79A6D", "cloth_shadow": "#A9572B",
        "glasses": "", "gold": "", "beard": "", "beard_dark": "",
        "hair_style": "crop", "garment": "tee",
        "iris": "#3A2A1C",
    },
}

EXPR_ALIASES = {
    "happy": "smile", "smiling": "smile", "shock": "surprised",
    "concerned": "worried", "think": "thinking", "sad": "worried",
    "mad": "angry", "furious": "angry", "annoyed": "angry",
}
EXPRESSIONS = ("neutral", "smile", "surprised", "worried", "thinking",
               "angry")
POSE_ALIASES = {"stand": "idle", "waving": "wave", "pointing": "point"}

# head and torso silhouettes (widest at the cheeks, small rounded chin)
HEAD_PATH = ("M540 335 C650 335 718 410 716 510 "
             "C715 575 704 626 684 664 C660 714 606 752 540 752 "
             "C474 752 420 714 396 664 C376 626 365 575 364 510 "
             "C362 410 430 335 540 335 Z")
TORSO_PATH = ("M96 1920 L108 1240 C120 1010 260 866 470 806 L540 912 L610 806 "
              "C820 866 960 1010 972 1240 L984 1920 Z")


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
    <filter id="b30-{cid}" x="-60%" y="-60%" width="220%" height="220%">
      <feGaussianBlur stdDeviation="30"/>
    </filter>
    <filter id="b14-{cid}" x="-60%" y="-60%" width="220%" height="220%">
      <feGaussianBlur stdDeviation="14"/>
    </filter>
    <filter id="b7-{cid}" x="-60%" y="-60%" width="220%" height="220%">
      <feGaussianBlur stdDeviation="7"/>
    </filter>
    <clipPath id="headclip-{cid}"><path d="{HEAD_PATH}"/></clipPath>
    <clipPath id="torsoclip-{cid}"><path d="{TORSO_PATH}"/></clipPath>
  </defs>"""


# ------------------------------------------------------------------- body
def neck(cid: str, c: dict[str, object]) -> str:
    return f"""
  <g id="neck">
    <rect x="460" y="672" width="160" height="264" rx="52" fill="{c['skin']}"/>
    <ellipse cx="540" cy="716" rx="126" ry="66" fill="{c['skin_shadow']}"
             opacity="0.42" filter="url(#b14-{cid})"/>
    <path d="M460 700 Q540 776 620 700 L620 740 Q540 812 460 740 Z"
          fill="{c['skin_shadow']}" opacity="0.5" filter="url(#b14-{cid})"/>
  </g>"""


def drape(cid: str, c: dict[str, object]) -> str:
    """Saree pallu over one shoulder with a gold border (woman only)."""
    if not c.get("saree"):
        return ""
    gold = str(c["gold"])
    return f"""
    <g clip-path="url(#torsoclip-{cid})">
      <path d="M250 800 L560 800 L1000 1920 L640 1920 Z"
            fill="{c['cloth_light']}" opacity="0.45"/>
      <path d="M250 800 L640 1920" fill="none" stroke="{gold}"
            stroke-width="20" opacity="0.9"/>
      <path d="M320 800 L716 1920" fill="none" stroke="{gold}"
            stroke-width="8" opacity="0.65"/>
      <rect x="60" y="1848" width="960" height="90" fill="{gold}" opacity="0.9"/>
      <rect x="60" y="1816" width="960" height="18" fill="{gold}" opacity="0.9"/>
    </g>"""


def jewel(c: dict[str, object]) -> str:
    """Necklace on the chest (woman only)."""
    if not c.get("saree"):
        return ""
    gold = str(c["gold"])
    return f"""
  <g id="jewel">
    <path d="M462 838 Q540 916 618 838" fill="none" stroke="{gold}"
          stroke-width="9" opacity="0.95" stroke-linecap="round"/>
    <path d="M486 842 Q540 900 594 842" fill="none"
          stroke="{mix(gold, '#FFFFFF', 0.45)}" stroke-width="4"
          opacity="0.9" stroke-linecap="round"/>
    <circle cx="540" cy="906" r="13" fill="{gold}"/>
    <circle cx="540" cy="912" r="6"
            fill="{mix(gold, str(c['cloth_shadow']), 0.6)}"/>
  </g>"""


def outfit(cid: str, c: dict[str, object], garment: str) -> str:
    """Garment-specific chest details drawn over the base torso."""
    if garment == "shirt":
        return f"""
    <path d="M470 800 L528 890 L462 912 Z" fill="{c['cloth_light']}"
          stroke="{c['cloth_shadow']}" stroke-width="7" stroke-linejoin="round"/>
    <path d="M610 800 L552 890 L618 912 Z" fill="{c['cloth_light']}"
          stroke="{c['cloth_shadow']}" stroke-width="7" stroke-linejoin="round"/>
    <rect x="646" y="1012" width="118" height="92" rx="10"
          fill="{c['cloth_shadow']}" opacity="0.35"/>
    <path d="M646 1012 L764 1012" stroke="{c['cloth_light']}"
          stroke-width="8" opacity="0.7"/>"""
    if garment == "tee":
        return f"""
    <rect x="492" y="880" width="96" height="740" fill="{c['cloth']}"/>
    <path d="M462 806 Q540 906 618 806" fill="none"
          stroke="{c['cloth_shadow']}" stroke-width="26"
          stroke-linecap="round"/>
    <path d="M474 800 Q540 888 606 800" fill="none"
          stroke="{c['cloth_light']}" stroke-width="6" opacity="0.55"/>"""
    if garment == "suit":
        tie = str(c["tie"])
        return f"""
    <path d="M300 828 L470 804 L546 1006 L430 1920 L286 1920 Z"
          fill="{c['cloth']}"/>
    <path d="M780 828 L610 804 L534 1006 L650 1920 L794 1920 Z"
          fill="{c['cloth']}"/>
    <path d="M470 804 L546 1006 L610 804 L636 826 L540 1050 L444 826 Z"
          fill="#F4F2EE"/>
    <path d="M300 828 L470 804" stroke="{c['cloth_light']}" stroke-width="10"
          opacity="0.5"/>
    <path d="M780 828 L610 804" stroke="{c['cloth_light']}" stroke-width="10"
          opacity="0.5"/>
    <path d="M516 862 L564 862 L576 918 L540 952 L504 918 Z" fill="{tie}"/>
    <path d="M540 952 L572 1044 L540 1180 L508 1044 Z" fill="{tie}"/>
    <path d="M540 952 L540 1180" stroke="{mix(tie, '#000000', 0.3)}"
          stroke-width="4" opacity="0.6"/>"""
    if garment == "kurti":
        dup = str(c.get("dupatta") or c["cloth_light"])
        return f"""
    <g clip-path="url(#torsoclip-{cid})">
      <path d="M300 846 L410 812 L520 1500 L392 1524 Z" fill="{dup}"
            opacity="0.8"/>
      <path d="M300 846 L410 812" stroke="{mix(dup, '#FFFFFF', 0.45)}"
            stroke-width="9" opacity="0.85"/>
      <path d="M392 1524 L520 1500" stroke="{mix(dup, '#FFFFFF', 0.45)}"
            stroke-width="9" opacity="0.85"/>
    </g>"""
    return ""


def torso(cid: str, c: dict[str, object]) -> str:
    garment = str(c.get("garment") or ("saree" if c.get("saree") else "panjabi"))
    return f"""
  <g id="torso">
    <path d="{TORSO_PATH}" fill="{c['cloth']}"/>
    <g clip-path="url(#torsoclip-{cid})">
      <ellipse cx="950" cy="1450" rx="215" ry="560"
               fill="{c['cloth_shadow']}" opacity="0.45" filter="url(#b30-{cid})"/>
      <ellipse cx="130" cy="1620" rx="145" ry="480"
               fill="{c['cloth_shadow']}" opacity="0.24" filter="url(#b30-{cid})"/>
      <path d="M136 1230 C186 1030 300 906 444 842" fill="none"
            stroke="{c['cloth_light']}" stroke-width="44" opacity="0.5"
            filter="url(#b14-{cid})" stroke-linecap="round"/>
      <path d="M930 1260 C900 1100 840 1000 760 940" fill="none"
            stroke="{c['cloth_shadow']}" stroke-width="60" opacity="0.35"
            filter="url(#b14-{cid})" stroke-linecap="round"/>
    </g>
    {drape(cid, c)}
    <path d="M474 812 L540 912 L606 812" fill="none"
          stroke="{c['cloth_shadow']}" stroke-width="13" opacity="0.95"/>
    <path d="M486 818 L540 900 L594 818" fill="none"
          stroke="{c['cloth_light']}" stroke-width="5" opacity="0.7"/>
    <path d="M540 916 L540 1500" fill="none" stroke="{c['cloth_shadow']}"
          stroke-width="8" stroke-dasharray="6 26" opacity="0.9"/>
    <circle cx="540" cy="1040" r="8" fill="{c['cloth_shadow']}"/>
    <circle cx="540" cy="1170" r="8" fill="{c['cloth_shadow']}"/>
    <circle cx="540" cy="1300" r="8" fill="{c['cloth_shadow']}"/>
    {outfit(cid, c, garment)}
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
              cid: str, cuff: bool = True) -> str:
    skin = str(c["skin"])
    shade_c = shade(c, 0.55)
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
    <path d="M-40 -30 L-40 -8 M-8 -36 L-8 -8 M24 -32 L24 -8"
          stroke="{shade_c}" stroke-width="5" opacity="0.3"
          stroke-linecap="round"/>
    {_wrist(c) if cuff else ""}
  </g>"""


def hand_point(x: float, y: float, rot: float, c: dict[str, object],
               cid: str, cuff: bool = True) -> str:
    skin = str(c["skin"])
    shade_c = shade(c, 0.55)
    return f"""
  <g id="point-{x:.0f}-{y:.0f}" transform="translate({x},{y}) rotate({rot})">
    <rect x="-46" y="-138" width="36" height="96" rx="18" fill="{skin}"/>
    <rect x="-56" y="-58" width="112" height="112" rx="44" fill="{skin}"/>
    <rect x="8" y="-36" width="40" height="76" rx="20" fill="{skin}"
          transform="rotate(-18 8 -36)"/>
    <path d="M-30 -6 L28 -6" stroke="{shade_c}" stroke-width="7" opacity="0.45"
          stroke-linecap="round"/>
    <path d="M-40 -66 L40 -66" stroke="{shade_c}" stroke-width="6" opacity="0.28"
          stroke-linecap="round"/>
    {_wrist(c) if cuff else ""}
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
    <path d="{sleeve_path}" fill="none" stroke="{edge}" opacity="0.55"
          stroke-width="154" stroke-linecap="round"/>
    <path d="{sleeve_path}" fill="none" stroke="{c['cloth']}"
          stroke-width="142" stroke-linecap="round"/>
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
def eyes(c: dict[str, object], cid: str, expr: str,
         blink: float = 0.0) -> str:
    """Eye whites, iris and crease. `blink` 0..1 drops a skin lid over the eye
    (1 = shut), and an angry face keeps the lids 35% down."""
    iris_y = 566
    lid = max(0.0, min(1.0, blink))
    if expr == "angry":
        lid = max(lid, 0.35)
    top, bottom = 542.0, 602.0
    out = ""
    for cx in (478, 602):
        out += f"""
    <ellipse cx="{cx}" cy="572" rx="41" ry="30" fill="#FFFFFF" opacity="0.97"/>
    <circle cx="{cx}" cy="{iris_y}" r="19" fill="{c['iris']}"/>
    <circle cx="{cx}" cy="{iris_y}" r="9.5" fill="#14100C"/>
    <circle cx="{cx - 11}" cy="{iris_y - 10}" r="6.5" fill="#FFFFFF"/>
    <path d="M{cx - 41} 568 Q{cx} 538 {cx + 41} 568" fill="none"
          stroke="{c['brow']}" stroke-width="6" stroke-linecap="round"
          opacity="0.9"/>"""
        if lid > 0.02:
            ly = top + (bottom - top) * lid
            cy = (top + ly) / 2
            ry = max(1.5, (ly - top) / 2 + 1.5)
            out += f"""
    <ellipse cx="{cx}" cy="{cy:.1f}" rx="43" ry="{ry:.1f}" fill="{c['skin']}"/>
    <path d="M{cx - 42} {ly:.1f} Q{cx} {ly + 9 * lid:.1f} {cx + 42} {ly:.1f}"
          fill="none" stroke="{c['brow']}" stroke-width="6"
          stroke-linecap="round" opacity="0.9"/>"""
    return out


def brows(c: dict[str, object], expr: str) -> str:
    color = str(c["brow"])
    paths = {
        "neutral": ("M436 510 Q478 488 524 504", "M556 504 Q602 488 644 510"),
        "smile": ("M436 504 Q478 482 524 498", "M556 498 Q602 482 644 504"),
        "surprised": ("M432 484 Q478 460 524 478", "M556 478 Q602 460 648 484"),
        "worried": ("M436 520 Q478 500 524 484", "M556 484 Q602 500 644 520"),
        "thinking": ("M432 486 Q478 466 524 480", "M556 508 Q602 494 644 512"),
        "angry": ("M436 494 Q482 502 526 532", "M554 532 Q598 502 644 494"),
    }
    left, right = paths.get(expr, paths["neutral"])
    return f"""
    <path d="{left}" fill="none" stroke="{color}" stroke-width="21"
          stroke-linecap="round"/>
    <path d="{right}" fill="none" stroke="{color}" stroke-width="21"
          stroke-linecap="round"/>"""


def mouth(expr: str, c: dict[str, object], jaw: float = 0.0) -> str:
    """`jaw` 0..1 opens the mouth for talking; 0 keeps the drawn expression."""
    dark = (str(c["lip"]) if c.get("lip")
            else mix(str(c["skin"]), "#4A2418", 0.85))
    if jaw > 0.04:
        w = 24 + 7 * jaw
        h = 9 + 30 * jaw
        cy = 694 + h * 0.35
        return (f'<ellipse cx="540" cy="{cy:.1f}" rx="{w:.1f}" ry="{h:.1f}" '
                f'fill="{dark}"/>'
                f'<path d="M{540 - w * 0.55:.1f} {694 + h * 0.1:.1f} '
                f'L{540 + w * 0.55:.1f} {694 + h * 0.1:.1f}" '
                f'stroke="#FFFFFF" stroke-width="{2.5 + 2 * jaw:.1f}" '
                f'opacity="0.9" stroke-linecap="round"/>'
                f'<ellipse cx="540" cy="{694 + h * 1.05:.1f}" rx="{w * 0.6:.1f}" '
                f'ry="{h * 0.35:.1f}" fill="{mix(dark, "#8C3A34", 0.55)}"/>')
    shapes = {
        "neutral": f'<path d="M508 694 Q540 704 572 694" fill="none" '
                   f'stroke="{dark}" stroke-width="9" stroke-linecap="round"/>',
        "smile": f'<path d="M502 686 Q540 718 578 686" fill="none" '
                 f'stroke="{dark}" stroke-width="10" stroke-linecap="round"/>',
        "surprised": f'<ellipse cx="540" cy="694" rx="28" ry="36" fill="{dark}"/>'
                     f'<path d="M520 708 Q540 726 560 708 Z" '
                     f'fill="{mix(dark, "#8C3A34", 0.6)}"/>',
        "worried": f'<path d="M510 708 Q540 682 570 708" fill="none" '
                   f'stroke="{dark}" stroke-width="9" stroke-linecap="round"/>',
        "thinking": f'<path d="M512 698 Q540 688 568 698" fill="none" '
                    f'stroke="{dark}" stroke-width="9" stroke-linecap="round"/>',
        "angry": f'<path d="M504 696 Q540 706 576 696" fill="none" '
                 f'stroke="{dark}" stroke-width="11" stroke-linecap="round"/>'
                 f'<path d="M520 712 Q540 704 560 712" fill="none" '
                 f'stroke="{dark}" stroke-width="5" opacity="0.7"/>',
    }
    return shapes.get(expr, shapes["neutral"])


def nose(c: dict[str, object], cid: str) -> str:
    n = str(c["skin_shadow"])
    return f"""
    <path d="M552 604 Q570 634 548 644" fill="none" stroke="{n}"
          stroke-width="9" stroke-linecap="round" opacity="0.5"
          filter="url(#b7-{cid})"/>
    <path d="M534 648 Q544 654 554 648" fill="none" stroke="{n}"
          stroke-width="6" stroke-linecap="round" opacity="0.55"/>"""


def mustache(c: dict[str, object]) -> str:
    """Trimmed moustache for the father figure."""
    color = c.get("mustache")
    if not color:
        return ""
    return f"""
    <path d="M490 674 Q518 652 540 666 Q562 652 590 674 Q562 692 540 680
             Q518 692 490 674 Z" fill="{color}"/>"""


def wrinkles(c: dict[str, object]) -> str:
    """Subtle age lines: crow's feet and nasolabial folds."""
    if not c.get("wrinkles"):
        return ""
    s = str(c["skin_shadow"])
    return f"""
    <path d="M432 574 L410 560 M430 588 L406 584" fill="none" stroke="{s}"
          stroke-width="5" opacity="0.3" stroke-linecap="round"/>
    <path d="M648 574 L670 560 M650 588 L674 584" fill="none" stroke="{s}"
          stroke-width="5" opacity="0.3" stroke-linecap="round"/>
    <path d="M498 648 Q486 674 492 694" fill="none" stroke="{s}"
          stroke-width="6" opacity="0.25" stroke-linecap="round"/>
    <path d="M582 648 Q594 674 588 694" fill="none" stroke="{s}"
          stroke-width="6" opacity="0.25" stroke-linecap="round"/>"""


def beard(c: dict[str, object], expr: str) -> str:
    """Full white beard hugging the jaw + mustache (reference elder)."""
    if not c.get("beard"):
        return ""
    bd, bm = str(c["beard"]), str(c["beard_dark"])
    return f"""
    <path d="M398 548 C396 636 412 700 446 740 C474 776 508 796 540 796
             C572 796 606 776 634 740 C668 700 684 636 682 548
             C678 596 664 624 638 640 C610 658 578 666 540 666
             C502 666 470 658 442 640 C416 624 402 596 398 548 Z"
          fill="{bd}"/>
    <path d="M466 658 C500 646 580 646 614 658 C596 680 566 690 540 690
             C514 690 484 680 466 658 Z" fill="{bm}"/>
    <path d="M470 662 C500 654 580 654 610 662" fill="none"
          stroke="{mix(bd, '#8A8378', 0.5)}" stroke-width="5"
          opacity="0.6" stroke-linecap="round"/>"""


def adorn(c: dict[str, object]) -> str:
    """Bindi and jhumka earrings (woman only)."""
    if not c.get("bindi"):
        return ""
    gold, gem = str(c["gold"]), str(c["bindi"])
    out = (f'<circle cx="540" cy="498" r="12" fill="{gem}"/>'
           f'<circle cx="540" cy="498" r="5" '
           f'fill="{mix(gem, "#FFFFFF", 0.35)}"/>')
    for ex in (362, 718):
        out += (f'<circle cx="{ex}" cy="640" r="15" fill="{gold}"/>'
                f'<path d="M{ex - 15} 640 Q{ex} 702 {ex + 15} 640 Z" '
                f'fill="{gold}"/>'
                f'<circle cx="{ex}" cy="704" r="9" fill="{gold}"/>')
    return out


def glasses(c: dict[str, object]) -> str:
    if not c.get("glasses"):
        return ""
    g = c["glasses"]
    return f"""
  <g id="glasses" opacity="0.95">
    <rect x="418" y="534" width="120" height="84" rx="26" fill="none"
          stroke="{g}" stroke-width="8"/>
    <rect x="542" y="534" width="120" height="84" rx="26" fill="none"
          stroke="{g}" stroke-width="8"/>
    <path d="M538 568 L542 568 M418 562 L374 552 M662 562 L706 552"
          stroke="{g}" stroke-width="8" stroke-linecap="round"/>
  </g>"""


def hair(cid: str, c: dict[str, object]) -> str:
    style = str(c.get("hair_style") or
                ("elder-man" if cid == "ref-elder"
                 else "braid" if c.get("saree") else "side-part"))
    extra = ""
    if style == "elder-man":
        # high skullcap hairline, temples down past the ears
        shape = ("M364 596 C356 392 434 316 540 316 C648 316 722 392 714 596 "
                 "C710 530 702 470 692 440 C670 452 636 458 596 452 "
                 "C540 444 486 452 440 476 C404 496 374 540 364 596 Z")
        bands = f"""
    <path d="M386 470 C430 402 500 372 560 368" fill="none"
          stroke="{c['hair_light']}" stroke-width="34" opacity="0.5"
          filter="url(#b14-{cid})" stroke-linecap="round"/>
    <path d="M404 540 C440 490 500 466 560 462" fill="none"
          stroke="{c['hair_dark']}" stroke-width="26" opacity="0.35"
          filter="url(#b14-{cid})" stroke-linecap="round"/>
    <path d="M470 396 Q540 376 616 398" fill="none" stroke="{c['hair_dark']}"
          stroke-width="7" opacity="0.4" stroke-linecap="round"/>
    <path d="M436 448 Q470 424 520 410" fill="none" stroke="{c['hair_dark']}"
          stroke-width="6" opacity="0.35" stroke-linecap="round"/>"""
    elif style == "braid":
        # centre part, hair pulled back, long braid over the right shoulder
        shape = ("M362 604 C354 400 432 312 540 312 C648 312 726 400 718 604 "
                 "C714 540 706 486 694 452 C676 472 646 482 610 478 "
                 "C584 474 552 472 540 472 C528 472 496 474 470 478 "
                 "C434 482 404 472 386 452 C374 486 366 540 362 604 Z")
        bands = f"""
    <path d="M404 446 Q540 396 676 444" fill="none"
          stroke="{c['hair_light']}" stroke-width="30" opacity="0.35"
          filter="url(#b14-{cid})" stroke-linecap="round"/>
    <path d="M540 322 L540 468" fill="none" stroke="{c['hair_dark']}"
          stroke-width="7" opacity="0.6" stroke-linecap="round"/>
    <path d="M446 420 Q500 398 556 396" fill="none"
          stroke="{c['hair_light']}" stroke-width="7" opacity="0.4"
          stroke-linecap="round"/>"""
        seg = [(704, 776, 46), (692, 842, 46), (680, 906, 44),
               (668, 970, 42), (658, 1030, 38), (650, 1088, 34)]
        braid = ('<g id="braid">'
                 f'<ellipse cx="708" cy="700" rx="26" ry="20" '
                 f'fill="{c["hair_dark"]}"/>')
        braid += "".join(
            f'<ellipse cx="{x}" cy="{y}" rx="{r}" ry="{round(r * 1.35)}" '
            f'fill="{c["hair"]}"/>' for x, y, r in seg)
        for i, (x, y, r) in enumerate(seg):
            braid += (f'<path d="M{x - r + 6} {y - r * 1.1} L{x + r - 6} '
                      f'{y + r * 1.1}" fill="none" '
                      f'stroke="{c["hair_light"]}" stroke-width="6" '
                      f'opacity="{0.4 if i % 2 else 0.24}" '
                      f'stroke-linecap="round"/>')
        braid += (f'<ellipse cx="646" cy="1130" rx="20" ry="24" '
                  f'fill="{c["hair_dark"]}"/></g>')
        extra = braid
    elif style == "bun":
        # centre part, low bun sitting behind the crown
        shape = ("M362 604 C354 400 432 312 540 312 C648 312 726 400 718 604 "
                 "C714 540 706 486 694 452 C676 472 646 482 610 478 "
                 "C584 474 552 472 540 472 C528 472 496 474 470 478 "
                 "C434 482 404 472 386 452 C374 486 366 540 362 604 Z")
        bands = f"""
    <path d="M404 446 Q540 396 676 444" fill="none"
          stroke="{c['hair_light']}" stroke-width="30" opacity="0.35"
          filter="url(#b14-{cid})" stroke-linecap="round"/>
    <path d="M540 322 L540 468" fill="none" stroke="{c['hair_dark']}"
          stroke-width="7" opacity="0.6" stroke-linecap="round"/>"""
        extra = (f'<g id="bun">'
                 f'<ellipse cx="540" cy="298" rx="76" ry="50" '
                 f'fill="{c["hair"]}"/>'
                 f'<path d="M474 302 Q540 266 606 302" fill="none" '
                 f'stroke="{c["hair_light"]}" stroke-width="13" '
                 f'opacity="0.3" stroke-linecap="round"/>'
                 f'<path d="M492 334 Q540 350 588 334" fill="none" '
                 f'stroke="{c["hair_dark"]}" stroke-width="8" '
                 f'opacity="0.45" stroke-linecap="round"/></g>')
    elif style == "ponytail":
        # shoulder-length bob framing the face (no tail in front of the body)
        shape = ("M348 700 C340 430 424 306 540 306 C656 306 740 430 732 700 "
                 "C724 762 700 802 668 826 C692 720 692 560 664 500 "
                 "C630 440 572 436 540 436 C508 436 450 440 416 500 "
                 "C388 560 390 720 412 826 C380 802 356 762 348 700 Z")
        bands = f"""
    <path d="M396 420 Q540 350 684 420" fill="none"
          stroke="{c['hair_light']}" stroke-width="34" opacity="0.28"
          filter="url(#b14-{cid})" stroke-linecap="round"/>
    <path d="M368 620 Q352 676 366 760" fill="none"
          stroke="{c['hair_light']}" stroke-width="9" opacity="0.3"
          stroke-linecap="round"/>
    <path d="M712 620 Q728 676 714 760" fill="none"
          stroke="{c['hair_light']}" stroke-width="9" opacity="0.3"
          stroke-linecap="round"/>"""
        extra = ""
    elif style == "crop":
        # short cropped hair, trimmed sideburns
        shape = ("M368 566 C362 420 438 330 540 330 C642 330 718 420 712 566 "
                 "C710 596 708 618 704 640 C700 592 692 552 680 522 "
                 "C660 470 620 448 566 444 C520 442 470 454 436 486 "
                 "C414 508 396 546 386 600 C380 588 372 578 368 566 Z")
        bands = f"""
    <path d="M424 440 Q520 386 640 424" fill="none"
          stroke="{c['hair_light']}" stroke-width="26" opacity="0.32"
          filter="url(#b14-{cid})" stroke-linecap="round"/>
    <path d="M470 428 Q540 408 610 430" fill="none"
          stroke="{c['hair_light']}" stroke-width="7" opacity="0.4"
          stroke-linecap="round"/>
    <path d="M404 520 Q436 486 486 470" fill="none"
          stroke="{c['hair_light']}" stroke-width="6" opacity="0.3"
          stroke-linecap="round"/>"""
    elif style == "slick":
        # combed-back hair with a hard side part
        shape = ("M360 552 C356 392 436 314 540 314 C650 314 724 396 718 560 "
                 "C714 512 700 470 684 446 C660 468 600 476 540 468 "
                 "C474 460 424 478 402 516 C390 538 380 570 376 600 "
                 "C370 584 364 568 360 552 Z")
        bands = f"""
    <path d="M410 440 Q540 386 690 442" fill="none"
          stroke="{c['hair_light']}" stroke-width="30" opacity="0.3"
          filter="url(#b14-{cid})" stroke-linecap="round"/>
    <path d="M470 400 Q560 380 668 410" fill="none"
          stroke="{c['hair_light']}" stroke-width="7" opacity="0.4"
          stroke-linecap="round"/>
    <path d="M470 434 Q560 414 668 444" fill="none"
          stroke="{c['hair_light']}" stroke-width="6" opacity="0.3"
          stroke-linecap="round"/>"""
    else:
        shape = ("M366 555 C358 388 434 316 540 316 C646 316 722 390 714 555 "
                 "C713 580 711 600 708 622 C704 590 700 560 694 536 "
                 "C686 480 664 452 630 444 C584 434 540 452 496 462 "
                 "C452 472 424 494 404 528 C396 548 388 576 382 604 "
                 "C376 586 370 570 366 555 Z")
        bands = f"""
    <path d="M420 412 Q520 356 646 400" fill="none"
          stroke="{c['hair_light']}" stroke-width="30" opacity="0.35"
          filter="url(#b14-{cid})" stroke-linecap="round"/>
    <path d="M474 430 Q546 408 622 434" fill="none" stroke="{c['hair_light']}"
          stroke-width="7" opacity="0.45" stroke-linecap="round"/>
    <path d="M410 500 Q452 470 512 456" fill="none" stroke="{c['hair_light']}"
          stroke-width="6" opacity="0.35" stroke-linecap="round"/>"""
    return f"""
  <g id="hair">
    <path d="{shape}" fill="{c['hair']}"/>
    {bands}
  </g>{extra}"""


def head(cid: str, c: dict[str, object], expr: str,
         blink: float = 0.0, jaw: float = 0.0) -> str:
    blush = mix(str(c["skin"]), "#D9694A", 0.5)
    return f"""
  <g id="head">
    <ellipse cx="362" cy="588" rx="33" ry="47" fill="{c['skin']}"/>
    <ellipse cx="718" cy="588" rx="33" ry="47" fill="{c['skin']}"/>
    <ellipse cx="368" cy="588" rx="15" ry="24" fill="{c['skin_shadow']}"
             opacity="0.35" filter="url(#b7-{cid})"/>
    <ellipse cx="712" cy="588" rx="15" ry="24" fill="{c['skin_shadow']}"
             opacity="0.35" filter="url(#b7-{cid})"/>
    <path d="{HEAD_PATH}" fill="{c['skin']}"/>
    <g clip-path="url(#headclip-{cid})">
      <ellipse cx="726" cy="600" rx="150" ry="230" fill="{c['skin_shadow']}"
               opacity="0.32" filter="url(#b30-{cid})"/>
      <ellipse cx="540" cy="800" rx="210" ry="96" fill="{c['skin_shadow']}"
               opacity="0.38" filter="url(#b30-{cid})"/>
      <ellipse cx="452" cy="620" rx="64" ry="44" fill="{blush}"
               opacity="0.3" filter="url(#b14-{cid})"/>
      <ellipse cx="474" cy="430" rx="132" ry="92" fill="{c['skin_light']}"
               opacity="0.5" filter="url(#b30-{cid})"/>
      <ellipse cx="648" cy="478" rx="84" ry="62" fill="{c['skin_shadow']}"
               opacity="0.2" filter="url(#b14-{cid})"/>
    </g>
    {nose(c, cid)}
    {beard(c, expr)}
    {mustache(c)}
    {'<g transform="translate(0,10)">' + mouth(expr, c, jaw) + '</g>'
     if c.get("beard") else mouth(expr, c, jaw)}
    {wrinkles(c)}
    {brows(c, expr)}
    {eyes(c, cid, expr, blink)}
    {glasses(c)}
    {adorn(c)}
  </g>"""


# ------------------------------------------------------------------ markup
def markup(char_id: str, expression: str = "neutral", pose: str = "idle") -> str:
    if char_id not in CHARACTERS:
        raise ValueError(f"unknown reference character: {char_id}")
    c = CHARACTERS[char_id]
    expr = EXPR_ALIASES.get(expression, expression)
    if expr not in EXPRESSIONS:
        expr = "neutral"
    pose = POSE_ALIASES.get(pose, pose)
    if pose not in {"idle", "wave", "point", "think"}:
        pose = "idle"
    return f"""  <g id="ref-character">
    {defs(char_id, c)}
    {neck(char_id, c)}
    {torso(char_id, c)}
    {jewel(c)}
    {arms(c, char_id, pose)}
    {head(char_id, c, expr)}
    {hair(char_id, c)}
  </g>"""


def frame_svg(char_id: str, expression: str = "neutral", pose: str = "idle") -> str:
    return b.wrap_svg(markup(char_id, expression, pose))


# --------------------------------------------------------------------- CLI
def main() -> int:
    out_dir = ROOT / ".tmp" / "ref-character"
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = [
        ("v2-elder-neutral", "ref-elder", "neutral", "idle"),
        ("v2-elder-smile-wave", "ref-elder", "smile", "wave"),
        ("v2-elder-surprised-point", "ref-elder", "surprised", "point"),
        ("v2-elder-thinking", "ref-elder", "thinking", "think"),
        ("v2-young-neutral", "ref-young", "neutral", "idle"),
        ("v2-young-worried", "ref-young", "worried", "idle"),
        ("v3-woman-neutral", "ref-woman", "neutral", "idle"),
        ("v3-woman-smile", "ref-woman", "smile", "wave"),
        ("v3-woman-thinking", "ref-woman", "thinking", "think"),
        ("v3-woman-worried", "ref-woman", "worried", "idle"),
        ("cast-elder-woman", "ref-elder-woman", "smile", "idle"),
        ("cast-elder-woman-worried", "ref-elder-woman", "worried", "idle"),
        ("cast-father", "ref-father", "neutral", "idle"),
        ("cast-father-point", "ref-father", "surprised", "point"),
        ("cast-mother", "ref-mother", "smile", "idle"),
        ("cast-mother-worried", "ref-mother", "worried", "idle"),
        ("cast-brother", "ref-brother", "smile", "idle"),
        ("cast-brother-point", "ref-brother", "surprised", "point"),
        ("cast-elder-brother", "ref-elder-brother", "smile", "idle"),
        ("cast-elder-brother-point", "ref-elder-brother", "surprised", "point"),
        ("cast-sister", "ref-sister", "smile", "wave"),
        ("cast-sister-worried", "ref-sister", "worried", "idle"),
        ("cast-boss", "ref-boss", "neutral", "idle"),
        ("cast-boss-point", "ref-boss", "thinking", "point"),
        ("cast-friend", "ref-friend", "smile", "idle"),
        ("cast-friend-thinking", "ref-friend", "thinking", "think"),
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
