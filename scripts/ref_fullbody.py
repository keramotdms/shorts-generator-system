#!/usr/bin/env python3
"""Full-body reference-style characters (head and hair reused from ref_character).

The bust art in ref_character.py is drawn for a head-and-chest frame. This
module keeps that head and hair (scaled to 40% and anchored under the jaw) and
builds an adult body underneath:

    head top 385 · chin 560 · shoulders 690 · chest 800 · waist 888 ·
    crotch 1120 · trouser hem 1412 · sole 1526
    head 175 px, figure 385-1526 px  ->  6.5 heads tall

Males get broad shoulders and a narrow waist; females get narrower shoulders,
a high waist and wider hips (the saree/kurti hides the hip line but the shoulder
and waist still read female). Each arm is one filled silhouette drawn behind the
torso, so the deltoid merges into the body with no cap seam, and short sleeves
end on a perpendicular cut so a raised arm matches a hanging one.

Run:  python scripts/ref_fullbody.py test
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ref_character as rc  # noqa: E402
import svg_scene_builder as b  # noqa: E402

S = 0.40
HEAD_Y = 648
HEAD_ANCHOR = f"translate(540 {HEAD_Y}) scale({S}) translate(-540 -972)"
HAND_S = 0.46
FIGURE_CX = 540          # the body is drawn around this x in the 1080 frame
SOLE_Y = 1526            # bottom of the shoes; the compositor pins this to the floor

SHOULDER_Y = 664
WAIST_Y = 888
HIP_Y = 1000
ANKLE_Y = 1440

WRIST_L = (378, 992)
WRIST_R = (702, 992)

# --------------------------------------------------------------- extra wardrobe
EXTRAS: dict[str, dict[str, object]] = {
    "ref-elder": {
        "age": "৬৮ বছর", "garment": "panjabi", "sex": "m",
        "cloth": "#FFFFFF", "cloth_light": "#FFFFFF", "cloth_shadow": "#DCD6C8",
        "pants": "#F7F4EC", "pants_kind": "pyjama", "shoes": "sandal",
        "watch": False, "necklace": False, "tilak": "#D9A43C", "gold": "",
    },
    "ref-elder-woman": {
        "age": "৬২ বছর", "garment": "saree", "sex": "f",
        "cloth": "#E3A06A", "cloth_light": "#F2BE90", "cloth_shadow": "#B87A48",
        "pants": "#E3A06A", "blouse": "#DA9463", "shoes": "sandal",
        "necklace": True, "gold": "#D9A43C", "tilak": "", "watch": False,
    },
    "ref-father": {
        "age": "৪৮ বছর", "garment": "shirt", "sex": "m",
        "pants": "#4A5568", "shoes": "formal", "watch": True,
        "necklace": False, "tilak": "", "gold": "",
    },
    "ref-mother": {
        "age": "৪২ বছর", "garment": "saree", "sex": "f",
        "pants": "#C26A4A", "blouse": "#B65F42", "shoes": "sandal",
        "necklace": True, "gold": "#D9A43C", "tilak": "", "watch": False,
    },
    "ref-brother": {
        "age": "১৯ বছর", "garment": "tee", "sex": "m",
        "pants": "#2F3A4A", "shoes": "sneaker", "watch": True,
        "necklace": False, "tilak": "", "gold": "",
    },
    "ref-elder-brother": {
        "age": "৩০ বছর", "garment": "shirt", "sex": "m",
        "mustache": "#241D19",
        "pants": "#4A4438", "shoes": "sandal", "watch": True,
        "necklace": False, "tilak": "", "gold": "",
    },
    "ref-sister": {
        "age": "২১ বছর", "garment": "kurti", "sex": "f", "hair_style": "braid",
        "pants": "#4B3A6B", "shoes": "sandal", "watch": False,
        "necklace": True, "gold": "#D9A43C", "tilak": "",
    },
    "ref-boss": {
        "age": "৪৪ বছর", "garment": "suit", "sex": "m",
        "hair": "#6E6259", "hair_dark": "#4A403A", "hair_light": "#C9C2B8",
        "brow": "#4A403A",
        "pants": "#39445C", "shoes": "formal", "watch": True,
        "necklace": False, "tilak": "", "gold": "", "tie": "#8E2A2E",
    },
    "ref-friend": {
        "age": "২৫ বছর", "garment": "tee", "sex": "m", "hair_style": "slick",
        "pants": "#3D4657", "shoes": "sneaker", "watch": True,
        "necklace": False, "tilak": "", "gold": "",
    },
    "ref-woman": {
        "age": "২৪ বছর", "garment": "saree", "sex": "f",
        "pants": "#3E7C6A", "blouse": "#357062", "shoes": "sandal",
        "necklace": True, "gold": "#D9A43C", "tilak": "", "watch": False,
    },
    "ref-young": {
        "age": "২৫ বছর", "garment": "shirt", "sex": "m",
        "pants": "#3B4757", "shoes": "formal", "watch": True,
        "necklace": False, "tilak": "", "gold": "",
    },
}

# hem (y) and extra hem width for each garment
HEMS = {"panjabi": 1216, "kurti": 1150, "shirt": 1028, "tee": 1014,
        "saree": 852, "suit": 1078, "coat": 1166}
FLARE = {"panjabi": 22, "kurti": 16, "shirt": 4, "tee": 4, "saree": 0,
         "suit": 2, "coat": 18}

# Project casts live in projects/<project>/04-character/cast.json. Registering
# one adds its ids to ref_character.CHARACTERS and keeps each outfit as a named
# override, so the scene plan can say "brother / press" without a colour here.
OUTFITS: dict[str, dict[str, dict[str, object]]] = {}


def register_cast(path: Path) -> dict[str, object]:
    """Merge a project cast file into the global character tables (idempotent)."""
    import json

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    characters = data.get("characters") if isinstance(data, dict) else None
    if not isinstance(characters, dict):
        raise SystemExit(f"{path}: expected a 'characters' object")
    for char_id, entry in characters.items():
        if not isinstance(entry, dict):
            raise SystemExit(f"{path}: character '{char_id}' must be an object")
        source = str(entry.get("head") or char_id)
        if source not in rc.CHARACTERS:
            raise SystemExit(f"{path}: '{char_id}' points at unknown head '{source}'")
        base = dict(rc.CHARACTERS[source])
        base.update(entry.get("look") or {})
        # An outfit is a full look override; store it without mutating the base.
        outfits = {}
        for outfit_id, outfit in (entry.get("outfits") or {}).items():
            merged = dict(base)
            merged.update(outfit if isinstance(outfit, dict) else {})
            outfits[str(outfit_id)] = merged
        rc.CHARACTERS[char_id] = base
        EXTRAS[char_id] = dict(entry.get("look") or {})
        OUTFITS[char_id] = outfits
        if not outfits:
            OUTFITS[char_id] = {"default": dict(base)}
    return data


def look(char_id: str, outfit: str | None = None) -> dict[str, object]:
    base = dict(rc.CHARACTERS[char_id])
    base.update(EXTRAS.get(char_id, {}))
    if outfit:
        choices = OUTFITS.get(char_id) or {}
        if outfit not in choices:
            raise SystemExit(
                f"Character '{char_id}' has no outfit '{outfit}'. "
                f"Known: {sorted(choices)}"
            )
        base.update(choices[outfit])
    base["bindi"] = ""          # no forehead dot on any full-body character
    return base


# ------------------------------------------------------------------- torso
def dims(sex: str) -> tuple[int, int, int, int]:
    """Ribcage half-widths: shoulder, chest, waist, hip. The deltoids come from
    the arm shapes, so the torso itself stays narrow at the top."""
    return (150, 158, 148, 160) if sex == "m" else (132, 144, 118, 166)


def torso_path(sex: str, hem: int, flare: int) -> str:
    sw, cw, ww, hw = dims(sex)
    return (f"M{540 - sw} 676 "
            f"C{540 - sw + 12} 636 {540 - sw + 62} 606 486 604 "
            f"L594 604 "
            f"C{540 + sw - 62} 606 {540 + sw - 12} 636 {540 + sw} 676 "
            f"C{540 + cw} 752 {540 + cw - 6} 796 {540 + ww} {WAIST_Y} "
            f"C{540 + ww + 8} 940 {540 + hw + flare} 962 "
            f"{540 + hw + flare} {hem - 26} "
            f"Q540 {hem + 12} {540 - hw - flare} {hem - 26} "
            f"C{540 - hw - flare} 962 {540 - ww - 8} 940 {540 - ww} {WAIST_Y} "
            f"C{540 - cw + 6} 796 {540 - cw} 752 {540 - sw} 676 Z")


def blouse_path() -> str:
    """Saree blouse: covers the sides of the waist and arches up at the front so
    the midriff shows through the gap (the skin patch is drawn behind it)."""
    return ("M408 676 C420 636 462 606 486 604 L594 604 C618 606 660 636 672 676 "
            "C684 748 682 800 666 874 Q604 890 570 858 Q540 830 510 858 "
            "Q476 890 414 874 C398 800 396 748 408 676 Z")


def garment_path(sex: str, kind: str, hem: int, flare: int) -> str:
    return blouse_path() if kind == "saree" else torso_path(sex, hem, flare)


def body_defs(cid: str, hem: int, flare: int, sex: str, kind: str) -> str:
    base = (f'<clipPath id="bodyclip-{cid}">'
            f'<path d="{garment_path(sex, kind, hem, flare)}"/></clipPath>')
    extra = ""
    if kind == "saree":
        extra = (f'<clipPath id="sareeclip-{cid}">'
                 f'<path d="{garment_path(sex, kind, hem, flare)}"/>'
                 f'<path d="M420 898 L660 898 L772 {ANKLE_Y - 30} '
                 f'Q540 {ANKLE_Y + 4} 308 {ANKLE_Y - 30} Z"/></clipPath>')
    return f"""
  <defs>
    {base}
    {extra}
  </defs>"""


def neck_markup(c: dict[str, object]) -> str:
    """Short tapered neck: 74 wide under the jaw, flaring into the shoulders."""
    skin = str(c["skin"])
    shade = str(c["skin_shadow"])
    return (f'<path d="M503 540 L577 540 L592 690 Q540 714 488 690 Z" '
            f'fill="{skin}"/>'
            f'<path d="M503 540 L577 540 L580 580 Q540 600 500 580 Z" '
            f'fill="{shade}" opacity="0.3"/>')


def collar(c: dict[str, object], kind: str) -> str:
    cloth = c["cloth"]
    light = c["cloth_light"]
    dark = c["cloth_shadow"]
    if kind == "panjabi":
        return (f'<path d="M480 592 Q540 620 600 592 L604 640 '
                f'Q540 672 476 640 Z" fill="{light}" stroke="{dark}" '
                f'stroke-width="4"/>')
    if kind == "kurti":
        return (f'<path d="M474 594 Q540 668 606 594" fill="none" '
                f'stroke="{rc.mix(str(cloth), "#000000", 0.2)}" '
                f'stroke-width="14" stroke-linecap="round" opacity="0.9"/>')
    if kind == "shirt":
        return (f'<path d="M488 592 L540 604 L592 592 L600 642 L552 654 '
                f'L540 622 L528 654 L480 642 Z" fill="{light}" '
                f'stroke="{dark}" stroke-width="4" stroke-linejoin="round"/>')
    if kind == "tee":
        return (f'<path d="M474 592 Q540 640 606 592 L606 610 Q540 660 474 610 Z" '
                f'fill="{dark}" opacity="0.55"/>')
    if kind == "suit":
        return (f'<path d="M486 592 L540 600 L594 592 L600 640 L540 664 '
                f'L480 640 Z" fill="#F4F2EE" stroke="{dark}" stroke-width="4"/>')
    if kind == "coat":
        return (f'<path d="M488 592 L540 606 L592 592 L598 632 L540 660 '
                f'L482 632 Z" fill="{light}" stroke="{dark}" stroke-width="4" '
                f'stroke-linejoin="round"/>')
    if kind == "saree":
        blouse = str(c.get("blouse") or cloth)
        return (f'<path d="M474 596 Q540 664 606 596" fill="none" '
                f'stroke="{rc.mix(blouse, "#000000", 0.2)}" '
                f'stroke-width="12" stroke-linecap="round" opacity="0.85"/>')
    return ""


def torso(cid: str, c: dict[str, object], kind: str) -> str:
    hem = HEMS[kind]
    flare = FLARE[kind]
    sw, cw, ww, hw = dims(str(c.get("sex") or "m"))
    cloth = c["cloth"]
    light = c["cloth_light"]
    dark = c["cloth_shadow"]
    path = garment_path(str(c.get("sex") or "m"), kind, hem, flare)
    base = str(c.get("blouse") or cloth) if kind == "saree" else str(cloth)
    glow = rc.mix(base, "#FFFFFF", 0.32)
    out = [f'<path d="{path}" fill="{base}"/>',
           f'<g clip-path="url(#bodyclip-{cid})">',
           # soft volume: shadow along the right side, light down the left chest
           f'<ellipse cx="{540 + cw - 30}" cy="{820}" rx="{cw // 2 + 40}" '
           f'ry="260" fill="{dark}" opacity="0.30" filter="url(#b30-{cid})"/>',
           f'<ellipse cx="{540 - sw + 40}" cy="{760}" rx="90" ry="150" '
           f'fill="{glow}" opacity="0.3" filter="url(#b30-{cid})"/>',
           f'<path d="M{540 - ww + 30} 700 C{540 - ww + 20} 800 '
           f'{540 - ww + 16} 880 {540 - ww + 26} 960" fill="none" '
           f'stroke="{light}" stroke-width="26" opacity="0.30" '
           f'filter="url(#b14-{cid})" stroke-linecap="round"/>']
    if kind != "saree":
        # yoke + armhole seams: the sleeve reads as a separate panel, which
        # stops the shoulders from looking like one round hump
        out.append(f'<path d="M486 606 Q{540 - sw + 34} 630 {540 - sw + 8} 672" '
                   f'fill="none" stroke="{dark}" stroke-width="4" '
                   f'opacity="0.35"/>'
                   f'<path d="M594 606 Q{540 + sw - 34} 630 {540 + sw - 8} 672" '
                   f'fill="none" stroke="{dark}" stroke-width="4" '
                   f'opacity="0.35"/>')
        out.append(f'<path d="M{540 - sw + 8} 672 Q{540 - sw - 4} 744 '
                   f'{540 - cw + 6} 800" fill="none" stroke="{dark}" '
                   f'stroke-width="4.5" opacity="0.4"/>'
                   f'<path d="M{540 + sw - 8} 672 Q{540 + sw + 4} 744 '
                   f'{540 + cw - 6} 800" fill="none" stroke="{dark}" '
                   f'stroke-width="4.5" opacity="0.4"/>')
    if kind in ("panjabi", "kurti"):
        out.append(f'<path d="M540 640 L540 {hem - 18}" fill="none" '
                   f'stroke="{dark}" stroke-width="5" opacity="0.55"/>')
        out.append(f'<path d="M520 640 L520 {hem - 18}" fill="none" '
                   f'stroke="{light}" stroke-width="3" opacity="0.6"/>')
        for by in (720, 800, 880, 960, 1040):
            if by < hem - 20:
                out.append(f'<circle cx="534" cy="{by}" r="6" fill="{dark}"/>')
        # side slits
        out.append(f'<path d="M{540 - hw - flare + 14} {hem - 120} '
                   f'L{540 - hw - flare + 18} {hem - 6}" fill="none" '
                   f'stroke="{dark}" stroke-width="5" opacity="0.5"/>')
        out.append(f'<path d="M{540 + hw + flare - 14} {hem - 120} '
                   f'L{540 + hw + flare - 18} {hem - 6}" fill="none" '
                   f'stroke="{dark}" stroke-width="5" opacity="0.5"/>')
        # hem shadow keeps a white panjabi from melting into white pyjamas
        out.append(f'<path d="M{540 - hw - flare + 26} {hem - 16} '
                   f'Q540 {hem + 2} {540 + hw + flare - 26} {hem - 16}" '
                   f'fill="none" stroke="{dark}" stroke-width="7" '
                   f'opacity="0.55"/>')
    elif kind == "shirt":
        out.append(f'<path d="M540 646 L540 {hem - 16}" fill="none" '
                   f'stroke="{dark}" stroke-width="5" opacity="0.55"/>')
        out.append(f'<path d="M522 646 L522 {hem - 16}" fill="none" '
                   f'stroke="{light}" stroke-width="3" opacity="0.6"/>')
        for by in (716, 790, 864, 938):
            if by < hem - 16:
                out.append(f'<circle cx="534" cy="{by}" r="6" fill="{dark}"/>')
        out.append(f'<rect x="{540 + 52}" y="820" width="86" height="64" '
                   f'rx="8" fill="{dark}" opacity="0.22"/>')
        if c.get("tie"):
            tie = str(c["tie"])
            out.append(f'<path d="M528 618 L552 618 L556 650 L540 662 L524 650 Z" '
                       f'fill="{rc.mix(tie, "#000000", 0.35)}"/>')
            out.append(f'<path d="M540 658 L558 676 L550 780 L540 796 L530 780 '
                       f'L522 676 Z" fill="{tie}"/>')
            out.append(f'<path d="M540 668 L540 786" '
                       f'stroke="{rc.mix(tie, "#000000", 0.35)}" stroke-width="4" '
                       f'opacity="0.5"/>')
    elif kind == "coat":
        inner = str(c.get("inner") or "#3F7A74")
        # the scrub tunic shows through the open neckline, so a white coat on a
        # patient-white frame still reads as staff instead of a passer-by
        out.append(f'<path d="M492 600 L540 836 L588 600 Z" fill="{inner}"/>')
        out.append(f'<path d="M492 600 L540 836 L588 600" fill="none" '
                   f'stroke="{rc.mix(inner, "#000000", 0.3)}" stroke-width="4" '
                   f'opacity="0.5"/>')
        out.append(f'<path d="M540 704 L540 {hem - 8}" fill="none" '
                   f'stroke="{dark}" stroke-width="7" opacity="0.55"/>')
        out.append(f'<path d="M470 596 L540 728 L510 800 L432 640 Z" '
                   f'fill="{light}" stroke="{dark}" stroke-width="4" '
                   f'stroke-linejoin="round"/>')
        out.append(f'<path d="M610 596 L540 728 L570 800 L648 640 Z" '
                   f'fill="{light}" stroke="{dark}" stroke-width="4" '
                   f'stroke-linejoin="round"/>')
        out.append(f'<path d="M470 596 L540 728" stroke="{light}" '
                   f'stroke-width="6" opacity="0.55"/>'
                   f'<path d="M610 596 L540 728" stroke="{light}" '
                   f'stroke-width="6" opacity="0.55"/>')
        # breast pocket with a pen, then the two hip pockets
        out.append(f'<rect x="600" y="780" width="80" height="60" rx="8" '
                   f'fill="none" stroke="{dark}" stroke-width="5" opacity="0.65"/>')
        out.append(f'<rect x="616" y="760" width="9" height="32" rx="4" '
                   f'fill="{inner}"/>')
        for px in (376, 604):
            out.append(f'<rect x="{px}" y="946" width="104" height="88" rx="10" '
                       f'fill="none" stroke="{dark}" stroke-width="5" '
                       f'opacity="0.5"/>')
        out.append(f'<path d="M{540 - hw - flare + 30} {hem - 14} '
                   f'Q540 {hem + 4} {540 + hw + flare - 30} {hem - 14}" '
                   f'fill="none" stroke="{dark}" stroke-width="7" opacity="0.45"/>')
    elif kind == "tee":
        out.append(f'<path d="M{540 - ww + 6} 900 Q540 936 {540 + ww - 6} 900" '
                   f'fill="none" stroke="{dark}" stroke-width="5" '
                   f'opacity="0.35"/>')
    elif kind == "suit":
        tie = str(c.get("tie") or "#8E2A2E")
        out.append(f'<path d="M472 600 L540 806 L608 600 L630 618 L540 892 '
                   f'L450 618 Z" fill="#F4F2EE"/>')
        # lapels folded back over the shirt, with a lit edge
        out.append(f'<path d="M472 600 L540 806 L512 868 L442 620 Z" '
                   f'fill="{cloth}" stroke="{dark}" stroke-width="4" '
                   f'stroke-linejoin="round"/>')
        out.append(f'<path d="M608 600 L540 806 L568 868 L638 620 Z" '
                   f'fill="{cloth}" stroke="{dark}" stroke-width="4" '
                   f'stroke-linejoin="round"/>')
        out.append(f'<path d="M472 600 L540 806" stroke="{light}" '
                   f'stroke-width="6" opacity="0.4"/>'
                   f'<path d="M608 600 L540 806" stroke="{light}" '
                   f'stroke-width="6" opacity="0.4"/>')
        # tie on top, inside the V so the lapels never cut it
        out.append(f'<path d="M520 662 L560 662 L566 704 L540 726 L514 704 Z" '
                   f'fill="{rc.mix(tie, "#000000", 0.12)}"/>')
        out.append(f'<path d="M540 726 L566 800 L540 900 L514 800 Z" '
                   f'fill="{tie}"/>')
        out.append(f'<path d="M540 734 L540 894" '
                   f'stroke="{rc.mix(tie, "#000000", 0.35)}" stroke-width="4" '
                   f'opacity="0.55"/>')
        out.append(f'<path d="M{540 - hw} {hem - 40} Q540 {hem - 22} '
                   f'{540 + hw} {hem - 40}" fill="none" stroke="{dark}" '
                   f'stroke-width="7" opacity="0.45"/>')
        for by in (800, 874):
            out.append(f'<circle cx="596" cy="{by}" r="7" fill="{dark}"/>')
    elif kind == "saree":
        pass
    out.append('</g>')
    return "\n".join(out)


# ------------------------------------------------------------------ lower
def trousers(cid: str, c: dict[str, object], kind: str) -> str:
    """One trouser silhouette: hips merged, crotch at 1120, legs tapering to
    the ankle so no white gap shows between them."""
    if kind == "saree":
        return ""
    sex = str(c.get("sex") or "m")
    sw, cw, ww, hw = dims(sex)
    color = str(c.get("pants") or "#3A4A5A")
    dark = rc.mix(color, "#000000", 0.32)
    light = rc.mix(color, "#FFFFFF", 0.12)
    if c.get("pants_kind") == "pyjama":
        o_l, o_r, cr, i_l, i_r = 378, 702, 1150, 522, 558
        al, ai, ari, ar = 424, 486, 594, 656
    elif sex == "f":
        o_l, o_r, cr, i_l, i_r = 386, 694, 1120, 524, 556
        al, ai, ari, ar = 428, 486, 594, 652
    else:
        o_l, o_r, cr, i_l, i_r = 376, 704, 1120, 514, 566
        al, ai, ari, ar = 422, 488, 592, 658
    shape = (f"M{o_l} 906 L{o_r} 906 L{ar} 1412 L{ari} 1412 "
             f"L540 {cr} L{ai} 1412 L{al} 1412 Z")
    out = [f'<clipPath id="trousers-{cid}"><path d="{shape}"/></clipPath>',
           f'<path d="{shape}" fill="{color}"/>',
           f'<g clip-path="url(#trousers-{cid})">',
           f'<path d="M{ai + 14} {cr + 30} L{ai + 4} 1412" stroke="{dark}" '
           f'stroke-width="26" opacity="0.3" filter="url(#b14-{cid})"/>'
           f'<path d="M{ari - 14} {cr + 30} L{ari - 4} 1412" stroke="{dark}" '
           f'stroke-width="26" opacity="0.3" filter="url(#b14-{cid})"/>'
           f'<path d="M{o_l + 30} 930 L{al + 26} 1412" stroke="{dark}" '
           f'stroke-width="20" opacity="0.16" filter="url(#b14-{cid})"/>',
           f'<path d="M{o_l + 8} 936 L{al + 10} 1412" stroke="{light}" '
           f'stroke-width="9" opacity="0.22"/>'
           f'<path d="M{o_r - 8} 936 L{ar - 10} 1412" stroke="{light}" '
           f'stroke-width="9" opacity="0.16"/>',
           f'<path d="M{al + 40} 1268 Q{al + 80} 1288 {ai - 12} 1268" '
           f'fill="none" stroke="{dark}" stroke-width="5" opacity="0.2"/>'
           f'<path d="M{ar - 40} 1268 Q{ar - 80} 1288 {ari + 12} 1268" '
           f'fill="none" stroke="{dark}" stroke-width="5" opacity="0.2"/>',
           f'<path d="M540 {cr} L540 {cr + 46}" stroke="{dark}" '
           f'stroke-width="7" opacity="0.45"/>'
           f'</g>']
    return f'<g id="trousers">{"".join(out)}</g>'


def saree_skirt(cid: str, c: dict[str, object]) -> str:
    cloth = c["cloth"]
    light = str(c["cloth_light"])
    dark = str(c["cloth_shadow"])
    gold = str(c.get("gold") or "#D9A43C")
    hem = ANKLE_Y - 30
    skin = str(c["skin"])
    shade = str(c["skin_shadow"])
    out = [f'<path d="M400 790 Q540 830 680 790 L682 908 L398 908 Z" '
           f'fill="{skin}"/>',
           f'<path d="M406 850 Q540 890 674 850 L676 908 L404 908 Z" '
           f'fill="{shade}" opacity="0.12"/>',
           f'<ellipse cx="540" cy="884" rx="8" ry="14" fill="{shade}" '
           f'opacity="0.45"/>',
           # shade at the sides so the midriff reads apart from the bare arms
           f'<path d="M418 800 L414 908" stroke="{shade}" stroke-width="26" '
           f'opacity="0.35" filter="url(#b14-{cid})"/>'
           f'<path d="M662 800 L666 908" stroke="{shade}" stroke-width="26" '
           f'opacity="0.3" filter="url(#b14-{cid})"/>',
           # skirt: waist band, pleats fanning from the navel, gold border
           f'<path d="M420 898 L660 898 C700 1040 744 1250 772 {hem} '
           f'Q540 {hem + 34} 308 {hem} C336 1250 380 1040 420 898 Z" '
           f'fill="{cloth}"/>']
    for hx in (404, 454, 500, 540, 580, 626, 676):
        x0 = 540 + (hx - 540) * 0.22
        out.append(f'<path d="M{x0:.0f} 904 Q{(x0 + hx) / 2:.0f} '
                   f'{(904 + hem) / 2:.0f} {hx} {hem - 2}" stroke="{dark}" '
                   f'stroke-width="5" opacity="0.26"/>')
    out.append(f'<path d="M308 {hem} Q540 {hem + 34} 772 {hem} L772 {hem + 22} '
               f'Q540 {hem + 56} 308 {hem + 22} Z" fill="{gold}" '
               f'opacity="0.92"/>')
    out.append(f'<path d="M314 {hem - 14} Q540 {hem + 18} 766 {hem - 14}" '
               f'fill="none" stroke="{gold}" stroke-width="5" opacity="0.55"/>')
    out.append(f'<path d="M420 898 L660 898" stroke="{gold}" stroke-width="9" '
               f'opacity="0.7"/>')
    out.append(f'<path d="M420 898 C380 1040 336 1250 308 {hem} L308 {hem + 22} '
               f'C344 1256 392 1050 436 906 Z" fill="{dark}" opacity="0.16"/>')
    out.append(f'<path d="M660 898 C700 1040 744 1250 772 {hem}" fill="none" '
               f'stroke="{light}" stroke-width="8" opacity="0.35"/>')
    return "\n".join(out)


def pallu(cid: str, c: dict[str, object]) -> str:
    """Saree pallu: one band from the left shoulder across the chest to the
    right hip, tucked into the waistband. Not clipped, so it can lie over the
    shoulder and the blouse without breaking into pieces."""
    cloth = str(c["cloth"])
    gold = str(c.get("gold") or "#D9A43C")
    band = "M402 606 Q470 716 540 800 Q600 860 648 926"
    return (f'<g id="pallu">'
            f'<path d="{band}" fill="none" stroke="{gold}" stroke-width="104" '
            f'stroke-linecap="butt"/>'
            f'<path d="{band}" fill="none" stroke="{cloth}" stroke-width="90" '
            f'stroke-linecap="butt"/>'
            f'<path d="{band}" fill="none" stroke="{gold}" stroke-width="3" '
            f'stroke-linecap="butt" opacity="0.5"/></g>')


def dupatta(cid: str, c: dict[str, object]) -> str:
    """Kurti dupatta: a band over the left shoulder across the chest to the
    right hip, one end hanging past the kurti hem. Drawn unclipped so it drapes
    over the sleeve without breaking into pieces."""
    dup = str(c.get("dupatta") or c["cloth_light"])
    edge = rc.mix(dup, "#FFFFFF", 0.45)
    dark = rc.mix(dup, "#000000", 0.22)
    band = "M400 604 Q460 714 532 800 Q584 856 618 900"
    tail = "M618 894 Q636 1040 630 1252"
    return (f'<g id="dupatta">'
            f'<path d="{band}" fill="none" stroke="{dark}" stroke-width="74" '
            f'stroke-linecap="butt"/>'
            f'<path d="{band}" fill="none" stroke="{dup}" stroke-width="64" '
            f'stroke-linecap="butt"/>'
            f'<path d="{tail}" fill="none" stroke="{dark}" stroke-width="74" '
            f'stroke-linecap="butt"/>'
            f'<path d="{tail}" fill="none" stroke="{dup}" stroke-width="64" '
            f'stroke-linecap="butt"/>'
            f'<path d="M{540} 820 Q580 860 610 896" fill="none" '
            f'stroke="{edge}" stroke-width="3" opacity="0.45"/>'
            f'<path d="M594 1214 Q630 1226 664 1212" fill="none" '
            f'stroke="{edge}" stroke-width="8" opacity="0.85"/></g>')


def shoes(kind: str, c: dict[str, object]) -> str:
    """Front-view footwear: narrow at the ankle, widening into a rounded toe
    box. Top edge 1388 sits under the trouser hem (1412); sole bottom 1526."""
    skin = str(c["skin"])
    shade = str(c["skin_shadow"])
    top = 1388
    out = []
    for cx, tilt in ((455, -4), (625, 4)):
        if kind == "sandal":
            out.append(f'<g transform="rotate({tilt} {cx} {top})">'
                       f'<path d="M{cx - 36} {top} L{cx + 36} {top} '
                       f'C{cx + 50} {top + 34} {cx + 56} {top + 74} '
                       f'{cx + 52} {top + 100} Q{cx + 44} {top + 118} '
                       f'{cx} {top + 118} Q{cx - 44} {top + 118} '
                       f'{cx - 52} {top + 100} C{cx - 56} {top + 74} '
                       f'{cx - 50} {top + 34} {cx - 36} {top} Z" '
                       f'fill="{skin}"/>'
                       f'<path d="M{cx - 40} {top + 14} L{cx - 46} '
                       f'{top + 104}" stroke="{shade}" stroke-width="11" '
                       f'opacity="0.22"/>'
                       f'<path d="M{cx + 40} {top + 14} L{cx + 46} '
                       f'{top + 104}" stroke="{shade}" stroke-width="11" '
                       f'opacity="0.15"/>'
                       # toe separations at the front, then the straps
                       f'<path d="M{cx - 20} {top + 86} L{cx - 22} {top + 108} '
                       f'M{cx + 2} {top + 88} L{cx + 2} {top + 110} '
                       f'M{cx + 24} {top + 86} L{cx + 26} {top + 108}" '
                       f'fill="none" stroke="{shade}" stroke-width="3.5" '
                       f'opacity="0.45"/>'
                       f'<path d="M{cx - 44} {top + 62} Q{cx} {top + 78} '
                       f'{cx + 44} {top + 62}" fill="none" stroke="#7A4A2C" '
                       f'stroke-width="11" stroke-linecap="round"/>'
                       f'<path d="M{cx - 38} {top + 28} Q{cx} {top + 44} '
                       f'{cx + 38} {top + 28}" fill="none" stroke="#7A4A2C" '
                       f'stroke-width="10" stroke-linecap="round"/>'
                       f'<path d="M{cx - 54} {top + 96} Q{cx} {top + 108} '
                       f'{cx + 54} {top + 96} L{cx + 56} {top + 118} '
                       f'Q{cx} {top + 138} {cx - 56} {top + 118} Z" '
                       f'fill="#4A2E1A"/></g>')
        else:
            color = "#23262C" if kind == "formal" else "#2E4A6B"
            sole = "#101317" if kind == "formal" else "#EFEBE2"
            hi = rc.mix(color, "#FFFFFF", 0.4)
            out.append(f'<g transform="rotate({tilt} {cx} {top})">'
                       # rounded ankle collar, then the flared toe box
                       f'<clipPath id="shoe-{cx}"><path d="M{cx - 35} {top + 26} '
                       f'Q{cx - 36} {top + 2} {cx - 16} {top} '
                       f'L{cx + 16} {top} Q{cx + 36} {top + 2} '
                       f'{cx + 35} {top + 26} C{cx + 48} {top + 52} '
                       f'{cx + 56} {top + 78} {cx + 53} {top + 100} '
                       f'Q{cx + 46} {top + 124} {cx} {top + 125} '
                       f'Q{cx - 46} {top + 124} {cx - 53} {top + 100} '
                       f'C{cx - 56} {top + 78} {cx - 48} {top + 52} '
                       f'{cx - 35} {top + 26} Z"/></clipPath>'
                       f'<path d="M{cx - 35} {top + 26} '
                       f'Q{cx - 36} {top + 2} {cx - 16} {top} '
                       f'L{cx + 16} {top} Q{cx + 36} {top + 2} '
                       f'{cx + 35} {top + 26} C{cx + 48} {top + 52} '
                       f'{cx + 56} {top + 78} {cx + 53} {top + 100} '
                       f'Q{cx + 46} {top + 124} {cx} {top + 125} '
                       f'Q{cx - 46} {top + 124} {cx - 53} {top + 100} '
                       f'C{cx - 56} {top + 78} {cx - 48} {top + 52} '
                       f'{cx - 35} {top + 26} Z" fill="{color}"/>'
                       f'<g clip-path="url(#shoe-{cx})">'
                       f'<path d="M{cx - 46} {top + 30} L{cx - 42} '
                       f'{top + 108}" stroke="{rc.mix(color, "#000000", 0.45)}" '
                       f'stroke-width="30" opacity="0.22"/></g>'
                       f'<path d="M{cx - 53} {top + 104} Q{cx} {top + 112} '
                       f'{cx + 53} {top + 104} L{cx + 52} {top + 124} '
                       f'Q{cx} {top + 142} {cx - 52} {top + 124} Z" '
                       f'fill="{sole}"/>'
                       f'<path d="M{cx - 50} {top + 104} Q{cx} {top + 112} '
                       f'{cx + 50} {top + 104}" fill="none" '
                       f'stroke="{rc.mix(sole, "#FFFFFF", 0.3)}" '
                       f'stroke-width="3" opacity="0.45"/>')
            if kind == "sneaker":
                out.append(f'<path d="M{cx - 24} {top + 22} Q{cx} {top + 14} '
                           f'{cx + 24} {top + 22} L{cx + 30} {top + 70} '
                           f'Q{cx} {top + 80} {cx - 30} {top + 70} Z" '
                           f'fill="#F2EFE8" opacity="0.95"/>'
                           f'<path d="M{cx - 18} {top + 38} L{cx + 18} '
                           f'{top + 38} M{cx - 20} {top + 52} L{cx + 20} '
                           f'{top + 52} M{cx - 20} {top + 66} L{cx + 20} '
                           f'{top + 66}" stroke="#BFC6D0" stroke-width="4" '
                           f'opacity="0.9"/>')
            else:
                # laces at the throat, a toecap seam and a lit toe
                out.append(f'<path d="M{cx - 13} {top + 30} L{cx + 13} '
                           f'{top + 30} M{cx - 15} {top + 44} L{cx + 15} '
                           f'{top + 44} M{cx - 14} {top + 58} L{cx + 14} '
                           f'{top + 58}" stroke="{hi}" stroke-width="4" '
                           f'opacity="0.55"/>'
                           f'<path d="M{cx - 44} {top + 84} Q{cx} {top + 98} '
                           f'{cx + 44} {top + 84}" fill="none" stroke="{hi}" '
                           f'stroke-width="3.5" opacity="0.35"/>'
                           f'<path d="M{cx - 34} {top + 108} Q{cx} {top + 116} '
                           f'{cx + 34} {top + 108}" fill="none" stroke="{hi}" '
                           f'stroke-width="9" opacity="0.16"/>')
            out.append('</g>')
    return "\n".join(out)


# ------------------------------------------------------------------- arms
# shoulders sit inside the torso edge so the deltoid reads as part of the body
SHOULDER_OFFSET = {"m": 132, "f": 118}
ARM_WIDTHS = {"m": (46, 36, 23), "f": (40, 30, 21)}


def arm_pose(pose: str, base: int) -> tuple[tuple[int, int], tuple[int, int]]:
    """Return (right elbow, right wrist) for the given pose."""
    if pose == "wave":
        return (base + 92, 742), (base + 116, 606)
    if pose == "point":
        return (base + 78, 726), (base + 196, 668)
    if pose == "think":
        return (base - 44, 812), (base - 82, 700)
    return (base + 16, 884), (base + 10, 992)


def arm_joints(c: dict[str, object], pose: str, anim: dict | None = None):
    """Shoulder, elbow and wrist for both arms. `anim` may override either arm
    with absolute (elbow, wrist) points so a clip can animate a gesture."""
    a = anim or {}
    sex = str(c.get("sex") or "m")
    off = SHOULDER_OFFSET.get(sex, 140)
    sl, sr = (540 - off, 690), (540 + off, 690)
    relb, rwrist = arm_pose(pose, sr[0])
    left = ((sl[0] - 16, 884), (sl[0] - 10, 992))
    right = (relb, rwrist)
    if a.get("arm_l"):
        left = a["arm_l"]
    if a.get("arm_r"):
        right = a["arm_r"]
    return (sl, left[0], left[1], sr, right[0], right[1])


def _joint_offsets(pts, widths):
    """Inner/outer outline points for a 3-joint limb, outer away from x=540."""
    ns = []
    for i, p in enumerate(pts):
        if i == 0:
            a, b = pts[0], pts[1]
        elif i == len(pts) - 1:
            a, b = pts[-2], pts[-1]
        else:
            a, b = pts[i - 1], pts[i + 1]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = dy / ln, -dx / ln
        if abs(p[0] + nx - 540) < abs(p[0] - nx - 540):
            nx, ny = -nx, -ny
        ns.append((nx, ny))
    outer = [(p[0] + n[0] * w, p[1] + n[1] * w)
             for p, n, w in zip(pts, ns, widths)]
    inner = [(p[0] - n[0] * w, p[1] - n[1] * w)
             for p, n, w in zip(pts, ns, widths)]
    return outer, inner


def _curve(pts) -> str:
    d = ""
    for i in range(1, len(pts) - 1):
        mx = (pts[i][0] + pts[i + 1][0]) / 2
        my = (pts[i][1] + pts[i + 1][1]) / 2
        d += f" Q{pts[i][0]:.0f} {pts[i][1]:.0f} {mx:.0f} {my:.0f}"
    d += f" L{pts[-1][0]:.0f} {pts[-1][1]:.0f}"
    return d


def arm_shape(sh, el, wr, widths) -> str:
    """Closed silhouette: rounded shoulder cap, inner edge, wrist, outer edge."""
    outer, inner = _joint_offsets([sh, el, wr], widths)
    d = f"M{outer[0][0]:.0f} {outer[0][1]:.0f}"
    d += (f" Q{sh[0]:.0f} {sh[1] - widths[0] * 1.15:.0f} "
          f"{inner[0][0]:.0f} {inner[0][1]:.0f}")
    d += _curve(inner)
    d += f" L{outer[2][0]:.0f} {outer[2][1]:.0f}"
    d += _curve(list(reversed(outer)))
    return d + " Z"


def sleeves(cid: str, c: dict[str, object], pose: str, kind: str,
            anim: dict | None = None) -> str:
    """Each arm is one filled silhouette drawn behind the torso, so the
    shoulder merges into the body with no cap seam. Long sleeves are cloth to
    the wrist; the saree blouse and kurti show a bare arm below a clipped
    sleeve."""
    cloth = str(c.get("blouse") or c["cloth"]) if kind == "saree" else c["cloth"]
    light = str(c["cloth_light"])
    dark = rc.mix(str(cloth), str(c["cloth_shadow"]), 0.55)
    skin = str(c["skin"])
    skin_dark = str(c["skin_shadow"])
    sex = str(c.get("sex") or "m")
    long_sleeve = (
        kind not in ("saree", "kurti", "tee")
        and str(c.get("sleeve") or "") != "short"
    )
    end_y = {"saree": 796, "kurti": 884}.get(kind, 0)
    sl, el_l, wr_l, sr, el_r, wr_r = arm_joints(c, pose, anim)
    w_long = ARM_WIDTHS.get(sex, (46, 36, 23))
    arms = (("l", sl, el_l, wr_l), ("r", sr, el_r, wr_r))
    out = []
    for side, sh, el, wr in arms:
        d = arm_shape(sh, el, wr, w_long)
        sgn = -1 if side == "l" else 1
        if long_sleeve:
            out.append(f'<path d="{d}" fill="{cloth}"/>')
            out.append(f'<path d="{d}" fill="none" '
                       f'stroke="{rc.mix(str(cloth), "#000000", 0.34)}" '
                       f'stroke-width="3.5" opacity="0.55"/>')
            out.append(f'<clipPath id="armclip-{cid}-{side}"><path d="{d}"/>'
                       f'</clipPath>')
            out.append(f'<g clip-path="url(#armclip-{cid}-{side})">'
                       f'<path d="M{sh[0] + sgn * 30} {sh[1]} L{wr[0] + sgn * 14} '
                       f'{wr[1]}" stroke="{dark}" stroke-width="30" '
                       f'opacity="0.26" filter="url(#b14-{cid})"/>'
                       f'<path d="M{sh[0] + sgn * 18} {sh[1] + 60} '
                       f'L{wr[0] - sgn * 6} {wr[1] - 40}" stroke="{light}" '
                       f'stroke-width="18" opacity="0.28" '
                       f'filter="url(#b14-{cid})"/>'
                       f'<path d="M{el[0] - 30} {el[1]} L{el[0] + 30} '
                       f'{el[1]}" stroke="{dark}" stroke-width="5" '
                       f'opacity="0.22"/></g>')
        else:
            out.append(f'<path d="{d}" fill="{skin}"/>')
            out.append(f'<path d="{d}" fill="none" stroke="{skin_dark}" '
                       f'stroke-width="3" opacity="0.45"/>')
            out.append(f'<clipPath id="armclip-{cid}-{side}"><path d="{d}"/>'
                       f'</clipPath>')
            out.append(f'<g clip-path="url(#armclip-{cid}-{side})">'
                       f'<path d="M{sh[0] + sgn * 34} {sh[1]} L{wr[0] + sgn * 12} '
                       f'{wr[1]}" stroke="{skin_dark}" stroke-width="24" '
                       f'opacity="0.28" filter="url(#b14-{cid})"/></g>')
            # sleeve end: a perpendicular cut part-way down the upper arm, so
            # a raised arm gets the same short sleeve as a hanging one
            ux, uy = el[0] - sh[0], el[1] - sh[1]
            ln = math.hypot(ux, uy) or 1.0
            ux, uy = ux / ln, uy / ln
            frac = {"saree": 0.62, "kurti": 0.55, "tee": 0.52}.get(kind, 0.5)
            ex, ey = sh[0] + ux * frac * ln, sh[1] + uy * frac * ln
            nx, ny = -uy, ux
            quad = (f"M{ex - nx * 260 - ux * 900:.0f} "
                    f"{ey - ny * 260 - uy * 900:.0f} "
                    f"L{ex - nx * 260:.0f} {ey - ny * 260:.0f} "
                    f"L{ex + nx * 260:.0f} {ey + ny * 260:.0f} "
                    f"L{ex + nx * 260 - ux * 900:.0f} "
                    f"{ey + ny * 260 - uy * 900:.0f} Z")
            out.append(f'<clipPath id="sleeve-{cid}-{side}">'
                       f'<path d="{quad}"/></clipPath>')
            out.append(f'<g clip-path="url(#sleeve-{cid}-{side})">'
                       f'<g clip-path="url(#armclip-{cid}-{side})">'
                       f'<path d="{d}" fill="{cloth}"/>'
                       f'<path d="M{sh[0] + sgn * 22} {sh[1] + 30} '
                       f'L{ex + sgn * 8} {ey - 40}" stroke="{light}" '
                       f'stroke-width="20" opacity="0.3" '
                       f'filter="url(#b14-{cid})"/></g></g>')
            out.append(f'<g clip-path="url(#armclip-{cid}-{side})">'
                       f'<path d="M{ex - nx * 70:.0f} {ey - ny * 70:.0f} '
                       f'L{ex + nx * 70:.0f} {ey + ny * 70:.0f}" '
                       f'stroke="{dark}" stroke-width="7" opacity="0.35" '
                       f'stroke-linecap="round"/></g>')
    return "\n".join(out)


def hands(c: dict[str, object], cid: str, pose: str, kind: str,
          anim: dict | None = None) -> str:
    """Hands follow the forearm line: hanging hands point down, a raised arm
    points along the forearm. Long sleeves get a cuff laid across the wrist."""
    cloth = str(c.get("blouse") or c["cloth"]) if kind == "saree" else c["cloth"]
    hs = HAND_S
    sl, el_l, wr_l, sr, el_r, wr_r = arm_joints(c, pose, anim)
    long_sleeve = (
        kind not in ("saree", "kurti", "tee")
        and str(c.get("sleeve") or "") != "short"
    )

    def ang(el, wr) -> float:
        return math.degrees(math.atan2(wr[1] - el[1], wr[0] - el[0])) + 90

    out: list[str] = []
    gold = str(c.get("gold") or "")
    for el, wr in ((el_l, wr_l), (el_r, wr_r)):
        dx, dy = wr[0] - el[0], wr[1] - el[1]
        ln = math.hypot(dx, dy) or 1.0
        ux, uy = dx / ln, dy / ln
        a = math.degrees(math.atan2(dy, dx))
        if long_sleeve:
            # cuff sits on the sleeve, behind the hand, so no line crosses a palm
            cx, cy = wr[0] - ux * 26, wr[1] - uy * 26
            out.append(f'<ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="30" ry="11" '
                       f'fill="{cloth}" transform="rotate({a:.0f} '
                       f'{cx:.0f} {cy:.0f})"/>'
                       f'<path d="M{cx - uy * 30:.0f} {cy + ux * 30:.0f} '
                       f'L{cx + uy * 30:.0f} {cy - ux * 30:.0f}" '
                       f'stroke="{rc.mix(str(cloth), "#000000", 0.3)}" '
                       f'stroke-width="3" opacity="0.35"/>')
        if gold:
            # thin bangles stacked on the wrist
            for back, rx, ry, sw in ((30, 26, 9, 7), (44, 24, 8, 6)):
                cx, cy = wr[0] - ux * back, wr[1] - uy * back
                out.append(f'<ellipse cx="{cx:.0f}" cy="{cy:.0f}" rx="{rx}" '
                           f'ry="{ry}" fill="none" stroke="{gold}" '
                           f'stroke-width="{sw}" transform="rotate({a + 90:.0f} '
                           f'{cx:.0f} {cy:.0f})"/>')
    out.append(f'<g transform="translate({wr_l[0]} {wr_l[1]}) '
               f'rotate({ang(el_l, wr_l):.0f}) scale({-hs} {hs})">'
               f'{rc.hand_open(0, 0, 0, c, cid, cuff=False)}</g>')
    hand = rc.hand_point if pose == "point" else rc.hand_open
    out.append(f'<g transform="translate({wr_r[0]} {wr_r[1]}) '
               f'rotate({ang(el_r, wr_r):.0f}) scale({hs})">'
               f'{hand(0, 0, 0, c, cid, cuff=False)}</g>')
    prop = str((anim or {}).get("prop") or "")
    if not prop and pose in ("cup", "file", "phone"):
        prop = pose
    if prop:
        out.append(prop_markup(prop, wr_r))
    return "\n".join(out)


def prop_markup(prop: str, wrist: tuple[int, int]) -> str:
    """Hand props drawn at the right wrist so they follow the gesture."""
    x, y = wrist
    if prop == "cup":
        return (
            f'<g transform="translate({x} {y - 26})">'
            f'<path d="M-26 -18 L26 -18 L20 30 Q0 40 -20 30 Z" fill="#F3EFE4" '
            f'stroke="#B9AF9A" stroke-width="3"/>'
            f'<path d="M26 -8 Q46 -6 42 12 Q38 24 22 22" fill="none" '
            f'stroke="#F3EFE4" stroke-width="9"/>'
            f'<ellipse cx="0" cy="-18" rx="26" ry="7" fill="#8A5A3A"/>'
            f'<g stroke="#FFFFFF" stroke-opacity="0.55" stroke-width="4" '
            f'stroke-linecap="round"><path d="M-8 -34 C-16 -52 4 -58 -4 -74"/>'
            f'<path d="M10 -34 C4 -50 20 -56 14 -70"/></g></g>'
        )
    if prop == "file":
        return (
            f'<g transform="translate({x} {y - 40}) rotate(-6)">'
            f'<rect x="-52" y="-58" width="104" height="118" rx="4" '
            f'fill="#D8C9A6" stroke="#A38F68" stroke-width="3"/>'
            f'<rect x="-40" y="-44" width="66" height="8" rx="2" fill="#8C7A58"/>'
            f'<rect x="-40" y="-28" width="80" height="5" rx="2" fill="#B4A383"/>'
            f'<rect x="-40" y="-16" width="72" height="5" rx="2" fill="#B4A383"/>'
            f'<rect x="-40" y="-4" width="52" height="5" rx="2" fill="#B4A383"/>'
            f'<circle cx="34" cy="42" r="9" fill="#8E2A2E"/></g>'
        )
    if prop == "phone":
        return (
            f'<g transform="translate({x} {y - 18}) rotate(12)">'
            f'<rect x="-16" y="-30" width="32" height="60" rx="6" '
            f'fill="#20242B" stroke="#4A505C" stroke-width="2"/>'
            f'<rect x="-12" y="-24" width="24" height="42" rx="3" '
            f'fill="#8FA6AE" fill-opacity="0.55"/></g>'
        )
    if prop == "watch":
        return (
            f'<g transform="translate({x} {y - 12}) rotate(-8)">'
            f'<rect x="-16" y="-34" width="32" height="20" rx="6" fill="#6B4A2E"/>'
            f'<rect x="-16" y="14" width="32" height="22" rx="6" fill="#6B4A2E"/>'
            f'<circle cx="0" cy="0" r="22" fill="#E8D9A8" stroke="#B08A3E" '
            f'stroke-width="5"/><circle cx="0" cy="0" r="15" fill="#F7F1DE"/>'
            f'<path d="M0 -9 L0 0 L6 5" stroke="#3A342C" stroke-width="3" '
            f'fill="none" stroke-linecap="round"/></g>'
        )
    if prop == "umbrella":
        top = -430
        return (
            f'<g transform="translate({x} {y})">'
            f'<line x1="0" y1="0" x2="0" y2="{top + 30}" '
            f'stroke="#4A3A2C" stroke-width="8"/>'
            f'<path d="M-420 {top + 30} Q0 {top - 160} 420 {top + 30} '
            f'Q310 {top + 84} 210 {top + 30} '
            f'Q105 {top + 84} 0 {top + 30} '
            f'Q-105 {top + 84} -210 {top + 30} '
            f'Q-310 {top + 84} -420 {top + 30} Z" '
            f'fill="#2F4B57" stroke="#1D3138" stroke-width="4"/>'
            f'<path d="M0 {top - 120} L0 {top + 40}" '
            f'stroke="#223A43" stroke-width="4" opacity="0.5"/>'
            f'<path d="M0 0 Q-2 26 -22 26" fill="none" stroke="#4A3A2C" '
            f'stroke-width="8" stroke-linecap="round"/></g>'
        )
    return ""


# -------------------------------------------------------------- accessories
def wrist_items(c: dict[str, object], pose: str,
                anim: dict | None = None) -> str:
    if not c.get("watch"):
        return ""
    _, _, wr_l, _, _, _ = arm_joints(c, pose, anim)
    lx, ly = wr_l[0], wr_l[1] - 24
    return (f'<g id="watch" transform="translate({lx} {ly}) rotate(-8)">'
            f'<rect x="-18" y="-10" width="36" height="20" rx="5" '
            f'fill="#20242B"/><circle cx="0" cy="0" r="6.5" fill="#E8E4DA"/>'
            f'<path d="M0 -3 L0 0 L3 2" stroke="#20242B" stroke-width="2" '
            f'fill="none"/></g>')


def chest_jewellery(c: dict[str, object]) -> str:
    if not c.get("necklace"):
        return ""
    gold = str(c.get("gold") or "#D9A43C")
    pale = rc.mix(gold, "#FFFFFF", 0.45)
    beads = "".join(f'<circle cx="{x}" cy="{y}" r="5" fill="{gold}"/>'
                    for x, y in ((500, 706), (520, 730), (560, 730), (580, 706)))
    return (f'<path d="M484 682 Q540 752 596 682" fill="none" stroke="{gold}" '
            f'stroke-width="7" opacity="0.95" stroke-linecap="round"/>'
            f'<path d="M498 688 Q540 740 582 688" fill="none" stroke="{pale}" '
            f'stroke-width="3" opacity="0.85" stroke-linecap="round"/>'
            f'{beads}'
            f'<circle cx="540" cy="748" r="11" fill="{gold}"/>'
            f'<circle cx="540" cy="748" r="5" fill="{pale}"/>')


def forehead_mark(c: dict[str, object]) -> str:
    tilak = c.get("tilak")
    if not tilak:
        return ""
    return (f'<g transform="{HEAD_ANCHOR}"><rect x="532" y="446" width="16" '
            f'height="54" rx="8" fill="{tilak}" opacity="0.95"/></g>')


# ------------------------------------------------------------------ markup
def stethoscope(c: dict[str, object]) -> str:
    """A stethoscope over the coat, so the doctor is readable in one glance."""
    tube = str(c.get("stet_tube") or "#2B3238")
    metal = str(c.get("stet_metal") or "#B9C3C8")
    return (
        f'<g fill="none" stroke="{tube}" stroke-width="9" stroke-linecap="round">'
        f'<path d="M498 650 C486 724 496 802 520 848"/>'
        f'<path d="M582 650 C594 724 584 802 560 848"/>'
        f'</g>'
        f'<circle cx="540" cy="862" r="22" fill="{metal}" stroke="#7E8A90" '
        f'stroke-width="5"/>'
        f'<circle cx="540" cy="862" r="9" fill="#7E8A90"/>'
    )


def markup(char_id: str, expression: str = "neutral",
           pose: str = "idle", anim: dict | None = None,
           outfit: str | None = None) -> str:
    """`anim` carries one animation frame:
        bob        upper-body rise in px (feet stay planted)
        figure     (dx, dy) shift of the whole figure, for a hop or a step
        head       (dx, dy, degrees) head offset and tilt on the neck
        blink      0..1 eyelid, jaw 0..1 mouth opening
        arm_l      (elbow, wrist) absolute points for the left arm
        arm_r      (elbow, wrist) absolute points for the right arm
        prop       cup / file / phone drawn at the right wrist
    """
    a = dict(anim or {})
    c = look(char_id, outfit)
    sex = str(c.get("sex") or "m")
    kind = str(c.get("garment") or "shirt")
    hem, flare = HEMS[kind], FLARE[kind]
    expr = rc.EXPR_ALIASES.get(expression, expression)
    if expr not in rc.EXPRESSIONS:
        expr = "neutral"
    bob = float(a.get("bob", 0.0))
    fdx, fdy = a.get("figure", (0.0, 0.0))
    hdx, hdy, hrot = a.get("head", (0.0, 0.0, 0.0))
    blink = float(a.get("blink", 0.0))
    jaw = float(a.get("jaw", 0.0))
    head_tf = (f'translate({hdx:.2f} {hdy:.2f}) rotate({hrot:.2f} 540 618) '
               f'{HEAD_ANCHOR}')
    head = f'<g transform="{head_tf}">{rc.head(char_id, c, expr, blink, jaw)}</g>'
    hair = f'<g transform="{head_tf}">{rc.hair(char_id, c)}</g>'

    lower = [shoes(str(c.get("shoes") or "formal"), c)]
    if kind != "saree":
        lower.append(trousers(char_id, c, kind))
    else:
        lower.append(saree_skirt(char_id, c))
    upper = [neck_markup(c), head,
             # arms sit behind the torso so the shoulder is one silhouette
             sleeves(char_id, c, pose, kind, a),
             torso(char_id, c, kind),
             collar(c, kind)]
    if kind == "saree":
        upper.append(pallu(char_id, c))
    if kind == "kurti" and c.get("dupatta"):
        upper.append(dupatta(char_id, c))
    upper += [chest_jewellery(c)]
    if kind == "coat" and c.get("stethoscope"):
        upper.append(stethoscope(c))
    upper += [hands(c, char_id, pose, kind, a),
              wrist_items(c, pose, a),
              forehead_mark(c), hair]
    return (f'  <g id="fullbody" transform="translate({fdx:.2f} {fdy:.2f})">'
            f'{rc.defs(char_id, c)}{body_defs(char_id, hem, flare, sex, kind)}'
            f'<g id="lower">{"".join(lower)}</g>'
            f'<g id="upper" transform="translate(0 {-bob:.2f})">'
            f'{"".join(upper)}</g></g>')


def frame_svg(char_id: str, expression: str = "neutral",
              pose: str = "idle", anim: dict | None = None,
              outfit: str | None = None, shadow: bool = False) -> str:
    body = markup(char_id, expression, pose, anim, outfit)
    if shadow:
        body = ground_shadow() + body
    return b.wrap_svg(body)


def ground_shadow() -> str:
    """Soft contact shadow under the soles, drawn once per animation frame."""
    return (
        '<defs><radialGradient id="ground-shadow" cx="50%" cy="50%" r="50%">'
        '<stop offset="0%" stop-color="#2B2B33" stop-opacity="0.20"/>'
        '<stop offset="55%" stop-color="#2B2B33" stop-opacity="0.11"/>'
        '<stop offset="100%" stop-color="#2B2B33" stop-opacity="0"/>'
        "</radialGradient></defs>"
        f'<ellipse cx="{FIGURE_CX}" cy="{SOLE_Y - 6}" rx="290" ry="46" '
        'fill="url(#ground-shadow)"/>'
    )


def main() -> int:
    out_dir = ROOT / ".tmp" / "ref-fullbody"
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = [
        ("fb-elder", "ref-elder", "smile", "idle"),
        ("fb-elder-woman", "ref-elder-woman", "smile", "idle"),
        ("fb-father", "ref-father", "neutral", "idle"),
        ("fb-mother", "ref-mother", "smile", "idle"),
        ("fb-brother", "ref-brother", "smile", "idle"),
        ("fb-elder-brother", "ref-elder-brother", "smile", "idle"),
        ("fb-sister", "ref-sister", "smile", "idle"),
        ("fb-boss", "ref-boss", "neutral", "idle"),
        ("fb-friend", "ref-friend", "smile", "idle"),
        ("fb-woman", "ref-woman", "smile", "idle"),
        ("fb-young", "ref-young", "smile", "idle"),
        ("fb-young-point", "ref-young", "surprised", "point"),
        ("fb-woman-wave", "ref-woman", "smile", "wave"),
    ]
    if len(sys.argv) > 1 and sys.argv[1] != "test":
        raise SystemExit("usage: python scripts/ref_fullbody.py [test]")
    for name, cid, expr, pose in cases:
        svg = out_dir / f"{name}.svg"
        png = out_dir / f"{name}.png"
        b.write_svg(svg, frame_svg(cid, expr, pose))
        b.svg_to_png(svg, png)
        print(f"OUTPUT {png.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
