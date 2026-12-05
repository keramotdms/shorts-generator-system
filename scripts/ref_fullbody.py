#!/usr/bin/env python3
"""Full-body reference-style characters (head/hair/face reused from ref_character).

The bust art in ref_character.py is drawn for a head-and-chest frame. This
module keeps that head, hair and hand art (head/hands scaled to 60%) and adds a
full body: tapered torso with a garment-specific hem, arms hanging at the
sides, trousers or saree skirt, shoes, and age-appropriate accessories
(watch, bangles, tilak, necklace).

Proportions: head 262 px, figure 280-1600 px => 5 heads tall.
Run:  python scripts/ref_fullbody.py test
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ref_character as rc  # noqa: E402
import svg_scene_builder as b  # noqa: E402

S = 0.60
HEAD_Y = 726
HEAD_ANCHOR = f"translate(540 {HEAD_Y}) scale({S}) translate(-540 -972)"
HAND_L = (352, 952)
HAND_R = (728, 952)

# --------------------------------------------------------------- extra wardrobe
EXTRAS: dict[str, dict[str, object]] = {
    "ref-elder": {
        "age": "৬৮ বছর", "garment": "panjabi",
        "cloth": "#8E5A5E", "cloth_light": "#B07A7E", "cloth_shadow": "#6B4145",
        "pants": "#EDE7DA", "pants_kind": "pyjama", "shoes": "sandal",
        "watch": False, "bangles": False, "tilak": "#D9A43C", "gold": "",
    },
    "ref-elder-woman": {
        "age": "৬২ বছর", "garment": "saree",
        "cloth": "#E3A06A", "cloth_light": "#F2BE90", "cloth_shadow": "#B87A48",
        "pants": "#E3A06A", "shoes": "sandal",
        "bangles": True, "tilak": "", "watch": False,
    },
    "ref-father": {
        "age": "৪৮ বছর", "garment": "shirt",
        "pants": "#4A5568", "shoes": "formal", "watch": True,
        "bangles": False, "tilak": "",
    },
    "ref-mother": {
        "age": "৪২ বছর", "garment": "saree",
        "pants": "#C26A4A", "shoes": "sandal", "bangles": True,
        "tilak": "", "watch": False,
    },
    "ref-brother": {
        "age": "১৯ বছর", "garment": "tee",
        "pants": "#2F3A4A", "shoes": "sneaker", "watch": True,
        "bangles": False, "tilak": "",
    },
    "ref-sister": {
        "age": "২১ বছর", "garment": "kurti", "hair_style": "braid",
        "pants": "#4B3A6B", "shoes": "sandal", "watch": False,
        "bangles": True, "tilak": "#D9A43C",
    },
    "ref-boss": {
        "age": "৪৪ বছর", "garment": "suit",
        "hair": "#6E6259", "hair_dark": "#4A403A", "hair_light": "#C9C2B8",
        "brow": "#4A403A",
        "pants": "#39445C", "shoes": "formal", "watch": True,
        "bangles": False, "tilak": "", "gold": "",
    },
    "ref-friend": {
        "age": "২৫ বছর", "garment": "tee", "hair_style": "slick",
        "pants": "#3D4657", "shoes": "sneaker", "watch": True,
        "bangles": False, "tilak": "",
    },
    "ref-woman": {
        "age": "২৪ বছর", "garment": "saree",
        "pants": "#3E7C6A", "shoes": "sandal", "bangles": True,
        "tilak": "", "watch": False,
    },
    "ref-young": {
        "age": "২৫ বছর", "garment": "shirt",
        "pants": "#3B4757", "shoes": "formal", "watch": True,
        "bangles": False, "tilak": "",
    },
}

HEMS = {"panjabi": 1200, "kurti": 1120, "shirt": 1000, "tee": 1010,
        "saree": 930, "suit": 1080}
TORSO = ("M342 690 C376 640 452 618 540 618 C628 618 704 640 738 690 "
         "L702 900 L{hem_w} {hem} Q540 {hem_q} {hem_w2} {hem} L378 900 Z")


def torso_path(hem: int) -> str:
    return (f"M342 690 C376 640 452 618 540 618 C628 618 704 640 738 690 "
            f"L702 900 L716 {hem - 26} Q540 {hem + 16} 364 {hem - 26} "
            f"L378 900 Z")


def look(char_id: str) -> dict[str, object]:
    base = dict(rc.CHARACTERS[char_id])
    base.update(EXTRAS[char_id])
    return base


# ------------------------------------------------------------------- body
def body_defs(cid: str, hem: int, kind: str) -> str:
    saree = ""
    if kind == "saree":
        saree = (f'<clipPath id="sareeclip-{cid}">'
                 f'<path d="{torso_path(hem)}"/>'
                 f'<path d="M348 892 L732 892 L790 1400 Q540 1414 290 1400 Z"/>'
                 f'<path d="M290 1400 Q540 1414 790 1400 L790 1446 Q540 1460 '
                 f'290 1446 Z"/></clipPath>')
    return f"""
  <defs>
    <clipPath id="bodyclip-{cid}"><path d="{torso_path(hem)}"/></clipPath>
    {saree}
  </defs>"""


def torso(cid: str, c: dict[str, object], kind: str) -> str:
    hem = HEMS[kind]
    cloth, light, dark = c["cloth"], c["cloth_light"], c["cloth_shadow"]
    out = [f'<path d="{torso_path(hem)}" fill="{cloth}"/>',
           f'<g clip-path="url(#bodyclip-{cid})">',
           f'<ellipse cx="690" cy="850" rx="120" ry="280" fill="{dark}" '
           f'opacity="0.35" filter="url(#b30-{cid})"/>',
           f'<ellipse cx="390" cy="900" rx="86" ry="240" fill="{dark}" '
           f'opacity="0.22" filter="url(#b30-{cid})"/>',
           f'<path d="M402 690 C420 800 424 900 434 980" fill="none" '
           f'stroke="{light}" stroke-width="26" opacity="0.35" '
           f'filter="url(#b14-{cid})" stroke-linecap="round"/>',
           "</g>"]
    if kind in ("panjabi", "kurti"):
        out.append(f'<path d="M472 632 L540 716 L608 632" fill="none" '
                   f'stroke="{dark}" stroke-width="8"/>')
        out.append(f'<path d="M488 640 L540 706 L592 640" fill="none" '
                   f'stroke="{light}" stroke-width="4" opacity="0.7"/>')
        out.append(f'<path d="M540 720 L540 {hem - 26}" fill="none" '
                   f'stroke="{dark}" stroke-width="6" stroke-dasharray="5 20" '
                   f'opacity="0.85"/>')
        for by in (800, 880, 960):
            out.append(f'<circle cx="540" cy="{by}" r="6" fill="{dark}"/>')
    elif kind == "shirt":
        out.append(f'<path d="M464 624 L520 710 L454 728 Z" fill="{light}" '
                   f'stroke="{dark}" stroke-width="6" stroke-linejoin="round"/>')
        out.append(f'<path d="M616 624 L560 710 L626 728 Z" fill="{light}" '
                   f'stroke="{dark}" stroke-width="6" stroke-linejoin="round"/>')
        out.append(f'<path d="M540 718 L540 {hem - 16}" fill="none" '
                   f'stroke="{dark}" stroke-width="6" opacity="0.8"/>')
        for by in (790, 860):
            out.append(f'<circle cx="540" cy="{by}" r="6" fill="{dark}"/>')
        out.append(f'<rect x="612" y="800" width="72" height="56" rx="8" '
                   f'fill="{dark}" opacity="0.3"/>')
    elif kind == "tee":
        out.append(f'<path d="M468 622 Q540 714 612 622" fill="none" '
                   f'stroke="{dark}" stroke-width="18" stroke-linecap="round"/>')
        out.append(f'<path d="M480 616 Q540 698 600 616" fill="none" '
                   f'stroke="{light}" stroke-width="5" opacity="0.5"/>')
    elif kind == "suit":
        tie = str(c.get("tie") or "#8E2A2E")
        out.append(f'<g clip-path="url(#bodyclip-{cid})">')
        out.append(f'<path d="M488 624 L540 872 L592 624 L624 642 L540 934 '
                   f'L456 642 Z" fill="#F4F2EE"/>')
        out.append(f'<path d="M488 624 L540 872 L462 898 L452 642 Z" '
                   f'fill="{cloth}" stroke="{dark}" stroke-width="4" '
                   f'stroke-linejoin="round"/>')
        out.append(f'<path d="M592 624 L540 872 L618 898 L628 642 Z" '
                   f'fill="{cloth}" stroke="{dark}" stroke-width="4" '
                   f'stroke-linejoin="round"/>')
        out.append(f'<path d="M518 678 L562 678 L574 732 L540 764 L506 732 Z" '
                   f'fill="{tie}"/>')
        out.append(f'<path d="M540 764 L568 850 L540 944 L512 850 Z" '
                   f'fill="{tie}"/>')
        out.append(f'<path d="M540 764 L540 944" '
                   f'stroke="{rc.mix(tie, "#000000", 0.3)}" stroke-width="4" '
                   f'opacity="0.6"/>')
        out.append(f'<path d="M488 624 L540 872" stroke="{light}" '
                   f'stroke-width="8" opacity="0.45"/>')
        out.append(f'<path d="M592 624 L540 872" stroke="{light}" '
                   f'stroke-width="8" opacity="0.45"/>')
        out.append(f'<path d="M540 760 L540 1044" stroke="{dark}" '
                   f'stroke-width="6" opacity="0.55"/>')
        out.append(f'<path d="M378 {hem - 44} Q540 {hem - 26} 702 {hem - 44}" '
                   f'fill="none" stroke="{dark}" stroke-width="7" '
                   f'opacity="0.5"/>')
        for by in (812, 892):
            out.append(f'<circle cx="596" cy="{by}" r="7" fill="{dark}"/>')
        out.append('</g>')
    elif kind == "saree":
        out.append(f'<path d="M468 632 Q540 704 612 632" fill="none" '
                   f'stroke="{rc.mix(str(cloth), "#000000", 0.25)}" '
                   f'stroke-width="9" opacity="0.7"/>')
    if kind == "kurti" and c.get("dupatta"):
        dup = str(c["dupatta"])
        edge = rc.mix(dup, "#FFFFFF", 0.4)
        out.append(f'<g clip-path="url(#bodyclip-{cid})">'
                   f'<path d="M414 620 Q494 726 548 838 Q586 914 604 996" '
                   f'fill="none" stroke="{dup}" stroke-width="54" '
                   f'stroke-linecap="round" opacity="0.95"/>'
                   f'<path d="M420 630 Q498 730 552 840" fill="none" '
                   f'stroke="{edge}" stroke-width="6" opacity="0.85"/></g>')
        out.append(f'<path d="M602 990 Q610 1120 598 1240" fill="none" '
                   f'stroke="{dup}" stroke-width="54" stroke-linecap="round" '
                   f'opacity="0.95"/>'
                   f'<path d="M604 996 Q612 1122 600 1236" fill="none" '
                   f'stroke="{edge}" stroke-width="6" opacity="0.85"/>')
    return "\n".join(out)


# ------------------------------------------------------------------ lower
def trousers(c: dict[str, object], kind: str) -> str:
    if kind == "saree":
        return ""
    color = str(c.get("pants") or "#3A4A5A")
    dark = rc.mix(color, "#000000", 0.3)
    light = rc.mix(color, "#FFFFFF", 0.12)
    if c.get("pants_kind") == "pyjama":
        return (f'<g id="trousers"><path d="M372 906 L524 906 L520 1450 '
                f'L374 1450 Z" fill="{color}"/><path d="M556 906 L708 906 '
                f'L706 1450 L560 1450 Z" fill="{color}"/>'
                f'<path d="M392 1160 Q430 1176 452 1160" fill="none" '
                f'stroke="{dark}" stroke-width="5" opacity="0.35"/>'
                f'<path d="M590 1160 Q630 1176 652 1160" fill="none" '
                f'stroke="{dark}" stroke-width="5" opacity="0.35"/></g>')
    return (f'<g id="trousers"><path d="M362 906 L520 906 L516 1450 L364 1450 Z" '
            f'fill="{color}"/><path d="M560 906 L718 906 L716 1450 L564 1450 Z" '
            f'fill="{color}"/>'
            f'<path d="M382 960 L382 1460" stroke="{light}" stroke-width="9" '
            f'opacity="0.32"/><path d="M598 960 L598 1460" stroke="{light}" '
            f'stroke-width="9" opacity="0.28"/>'
            f'<path d="M540 906 L540 976" stroke="{dark}" stroke-width="7"/></g>')


def saree_skirt(c: dict[str, object]) -> str:
    cloth, light, dark = c["cloth"], c["cloth_light"], c["cloth_shadow"]
    gold = str(c.get("gold") or "#D9A43C")
    out = [f'<path d="M348 892 L732 892 L790 1400 Q540 1414 290 1400 Z" '
           f'fill="{cloth}"/>']
    for x0, x1 in ((392, 368), (452, 444), (514, 518), (576, 592), (638, 666),
                   (700, 738)):
        out.append(f'<path d="M{x0} 940 L{x1} 1400" stroke="{dark}" '
                   f'stroke-width="6" opacity="0.35"/>')
    out.append(f'<path d="M290 1400 Q540 1414 790 1400 L790 1446 Q540 1460 '
               f'290 1446 Z" fill="{gold}" opacity="0.9"/>')
    out.append(f'<path d="M290 1398 Q540 1412 790 1398 L790 1434 Q540 1448 '
               f'290 1434 Z" fill="{gold}" opacity="0.9"/>')
    return "\n".join(out)


def pallu(cid: str, c: dict[str, object]) -> str:
    """The saree drape: across the blouse to the right hip, then down."""
    light = c["cloth_light"]
    gold = str(c.get("gold") or "#D9A43C")
    band = "M410 654 Q486 742 556 842 Q616 924 662 1006"
    tail = "M662 1006 Q704 1180 714 1434"
    return (f'<g id="pallu" clip-path="url(#sareeclip-{cid})">'
            f'<path d="{band}" fill="none" stroke="{gold}" stroke-width="112" '
            f'stroke-linecap="round"/>'
            f'<path d="{band}" fill="none" stroke="{light}" stroke-width="92" '
            f'stroke-linecap="round"/>'
            f'<path d="{tail}" fill="none" stroke="{gold}" stroke-width="112" '
            f'stroke-linecap="round"/>'
            f'<path d="{tail}" fill="none" stroke="{light}" stroke-width="92" '
            f'stroke-linecap="round"/></g>')


def shoes(kind: str, c: dict[str, object]) -> str:
    """Feet and footwear, top edge at y 1440, ground line at y 1540."""
    skin = str(c["skin"])
    top = 1440
    out = []
    for base in (378, 568):
        if kind == "sandal":
            x = base
            out.append(f'<path d="M{x + 2} {top} Q{x + 56} {top - 10} '
                       f'{x + 110} {top} L{x + 108} {top + 88} '
                       f'Q{x + 56} {top + 102} {x + 6} {top + 88} Z" '
                       f'fill="{skin}"/>')
            out.append(f'<path d="M{x - 4} {top + 84} L{x + 114} {top + 84} '
                       f'L{x + 110} {top + 100} L{x - 2} {top + 100} Z" '
                       f'fill="#4A2E1A"/>')
            out.append(f'<path d="M{x + 6} {top + 20} Q{x + 56} {top + 6} '
                       f'{x + 104} {top + 20}" fill="none" '
                       f'stroke="#7A4A2C" stroke-width="14" opacity="0.92" '
                       f'stroke-linecap="round"/>')
            out.append(f'<path d="M{x + 8} {top + 56} Q{x + 56} {top + 42} '
                       f'{x + 102} {top + 56}" fill="none" '
                       f'stroke="#7A4A2C" stroke-width="10" opacity="0.85" '
                       f'stroke-linecap="round"/>')
        else:
            x = base - 8
            color = "#20242B" if kind == "formal" else "#2E4A6B"
            sole = "#E8E4DA" if kind == "sneaker" else "#14171C"
            out.append(f'<path d="M{x} {top} L{x + 132} {top} L{x + 132} '
                       f'{top + 58} Q{x + 68} {top + 84} {x} {top + 58} Z" '
                       f'fill="{color}"/>')
            out.append(f'<path d="M{x} {top + 58} L{x + 132} {top + 58} '
                       f'L{x + 130} {top + 80} Q{x + 64} {top + 100} {x + 2} '
                       f'{top + 80} Z" fill="{sole}"/>')
            if kind == "sneaker":
                out.append(f'<path d="M{x + 12} {top + 22} L{x + 120} '
                           f'{top + 22}" stroke="#F2EFE8" stroke-width="8" '
                           f'opacity="0.9"/>')
            else:
                out.append(f'<path d="M{x + 16} {top + 8} L{x + 52} '
                           f'{top + 18}" stroke="#5C6472" stroke-width="7" '
                           f'opacity="0.7"/>')
    return "\n".join(out)


# ------------------------------------------------------------------- arms
def arms(c: dict[str, object], cid: str, pose: str) -> str:
    """Sleeves hanging at the sides, hands at hip height."""
    edge = rc.mix(str(c["cloth"]), str(c["cloth_shadow"]), 0.55)
    paths = ["M356 700 Q342 830 350 930"]
    if pose == "wave":
        paths.append("M726 706 Q788 650 772 578")
    elif pose == "point":
        paths.append("M722 706 Q800 664 840 610")
    elif pose == "think":
        paths.append("M724 712 Q640 700 586 664")
    else:
        paths.append("M724 700 Q738 830 730 930")
    out = []
    for d in paths:
        out.append(f'<path d="{d}" fill="none" stroke="{edge}" opacity="0.55" '
                   f'stroke-width="104" stroke-linecap="round"/>')
        out.append(f'<path d="{d}" fill="none" stroke="{c["cloth"]}" '
                   f'stroke-width="94" stroke-linecap="round"/>')
    return "\n".join(out)


def hands(c: dict[str, object], cid: str, pose: str) -> str:
    """Hands hang at the sides: the bust hand art is turned upside down so the
    fingers point down and the cuff sits at the sleeve.""" 
    out = [f'<g transform="translate({HAND_L[0]} {HAND_L[1]}) rotate(180) '
           f'scale({S})">{rc.hand_open(0, 0, 0, c, cid)}</g>']
    if pose == "wave":
        out.append(f'<g transform="translate(772 592) scale({S})">'
                   f'{rc.hand_open(0, 0, 0, c, cid)}</g>')
    elif pose == "point":
        out.append(f'<g transform="translate(838 598) scale({S})">'
                   f'{rc.hand_point(0, 0, 0, c, cid)}</g>')
    else:
        out.append(f'<g transform="translate({HAND_R[0]} {HAND_R[1]}) '
                   f'rotate(180) scale({S})">{rc.hand_open(0, 0, 0, c, cid)}</g>')
    return "".join(out)


# -------------------------------------------------------------- accessories
def wrist_items(c: dict[str, object]) -> str:
    """Watch on the wrist cuff (the gold cuff band comes from hand_open)."""
    if not c.get("watch"):
        return ""
    lx, ly = HAND_L[0], HAND_L[1] - 38
    return (f'<g id="watch" transform="translate({lx} {ly})">'
            f'<rect x="-19" y="-12" width="38" height="24" rx="6" '
            f'fill="#20242B"/><circle cx="0" cy="0" r="7" fill="#E8E4DA"/>'
            f'<path d="M0 -3 L0 0 L3 2" stroke="#20242B" stroke-width="2" '
            f'fill="none"/></g>')


def chest_jewellery(c: dict[str, object]) -> str:
    if not c.get("bindi"):
        return ""
    gold = str(c.get("gold") or "#D9A43C")
    return (f'<path d="M492 668 Q540 722 588 668" fill="none" stroke="{gold}" '
            f'stroke-width="6" opacity="0.95" stroke-linecap="round"/>'
            f'<circle cx="540" cy="720" r="9" fill="{gold}"/>')


def forehead_mark(c: dict[str, object]) -> str:
    tilak = c.get("tilak")
    if not tilak:
        return ""
    return (f'<g transform="{HEAD_ANCHOR}"><rect x="532" y="452" width="16" '
            f'height="52" rx="8" fill="{tilak}" opacity="0.95"/></g>')


# ------------------------------------------------------------------ markup
def markup(char_id: str, expression: str = "neutral",
           pose: str = "idle") -> str:
    c = look(char_id)
    kind = str(c.get("garment") or "shirt")
    expr = rc.EXPR_ALIASES.get(expression, expression)
    if expr not in {"neutral", "smile", "surprised", "worried", "thinking"}:
        expr = "neutral"
    parts = [rc.defs(char_id, c), body_defs(char_id, HEMS[kind], kind)]
    if kind != "saree":
        parts.append(trousers(c, kind))
    parts.append(shoes(str(c.get("shoes") or "formal"), c))
    if kind == "saree":
        parts.append(saree_skirt(c))
    parts.append(f'<g transform="{HEAD_ANCHOR}">{rc.neck(char_id, c)}</g>')
    parts.append(torso(char_id, c, kind))
    if kind == "saree":
        parts.append(pallu(char_id, c))
    parts.append(arms(c, char_id, pose))
    parts.append(hands(c, char_id, pose))
    parts.append(wrist_items(c))
    parts.append(chest_jewellery(c))
    parts.append(forehead_mark(c))
    parts.append(f'<g transform="{HEAD_ANCHOR}">{rc.head(char_id, c, expr)}'
                 f'{rc.hair(char_id, c)}</g>')
    return f'  <g id="fullbody">{"".join(parts)}</g>'


def frame_svg(char_id: str, expression: str = "neutral",
              pose: str = "idle") -> str:
    return b.wrap_svg(markup(char_id, expression, pose))


def main() -> int:
    out_dir = ROOT / ".tmp" / "ref-fullbody"
    out_dir.mkdir(parents=True, exist_ok=True)
    cases = [
        ("fb-elder", "ref-elder", "smile", "idle"),
        ("fb-elder-woman", "ref-elder-woman", "smile", "idle"),
        ("fb-father", "ref-father", "neutral", "idle"),
        ("fb-mother", "ref-mother", "smile", "idle"),
        ("fb-brother", "ref-brother", "smile", "idle"),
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
