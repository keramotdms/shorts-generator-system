#!/usr/bin/env python3
"""Author the 16:9 scene-plate library used by long-form projects.

The vertical library in ``assets/scenes/scenery`` is drawn for 1080x1920. A
long-form video is 1920x1080, and ``scene_compositor.plate_layers`` refuses a
plate whose viewBox does not match the project's frame, so long-form needs its
own plates. These are authored here as code instead of eleven hand-typed SVG
files so the palette, layer names and floor line stay identical across the set
and the whole library can be regenerated with one command.

Every plate keeps the four depth groups the compositor parallaxes:
``bg-base``, ``bg-props``, ``bg-bokeh``, ``bg-vignette``.

The floor sits at 864 px (80% of 1080) because ``character_motion.floor_y_pct``
is 0.80 and the figure's feet are pinned to that line. Backgrounds keep the
middle of the frame free of furniture so the character never stands inside a
sofa.

Run:
    python scripts/authored_wide_plates.py            # write .svg + .png
    python scripts/authored_wide_plates.py --svg-only  # skip the rasterizer
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import skill_lib as lib  # noqa: E402
import svg_scene_builder as builder  # noqa: E402

OUT_DIR = lib.ROOT / "assets" / "scenes" / "scenery" / "wide"
WIDTH, HEIGHT = 1920, 1080

# config/style-bible.json -> style_profiles.bd-explainer.scene_palette
MAROON = "#742C2A"
TAN = "#AC7D56"
CREAM = "#E3DED4"
BROWN = "#47211B"
NIGHT = "#141E24"
TEAL = "#6B7A71"
LAMP = "#D8C48E"
GOLD = "#F2C14E"
# Derived tints, mixed by hand from the six palette colours above.
STEEL = "#3B4340"
INK = "#1F2422"
WALL_WARM = "#5E4A3E"
WALL_COOL = "#2A2F2C"
MIST = "#A9BFC9"
SKY_DUSK = "#8C9490"
SKY_DUSK_DEEP = "#4E5754"
SKY_DAWN = "#C9A66B"
SKY_DAWN_DEEP = "#8E6C4A"
PAPER = "#D9D3C6"


def _svg(name: str, body: dict[str, str], fg: str = "") -> str:
    """Wrap the four layer groups (and an optional foreground) in one plate."""
    sky = body["sky"]
    vignette_id = f"vig-{name}"
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}">\n'
        "<defs>\n"
        f'<linearGradient id="sky-{name}" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{sky[0]}"/>'
        f'<stop offset="1" stop-color="{sky[1]}"/></linearGradient>\n'
        f'<radialGradient id="{vignette_id}" cx="0.5" cy="0.46" r="0.78">'
        f'<stop offset="0.44" stop-color="{NIGHT}" stop-opacity="0"/>'
        f'<stop offset="0.76" stop-color="{NIGHT}" stop-opacity="0.16"/>'
        f'<stop offset="1" stop-color="{NIGHT}" stop-opacity="0.42"/>'
        "</radialGradient>\n"
        f'<filter id="dof-{name}" x="-45%" y="-45%" width="190%" height="190%" '
        'color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="16"/></filter>\n'
        "</defs>\n"
        f'<g id="bg-base">\n{body["base"]}\n</g>\n'
        f'<g id="bg-props">\n{body["props"]}\n</g>\n'
        f'<g id="bg-bokeh">\n{body["bokeh"]}\n</g>\n'
        f'<g id="bg-vignette">\n'
        f'<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#{vignette_id})"/>\n'
        "</g>\n"
        + (f'<g id="fg-occluders">\n{fg}\n</g>\n' if fg else "")
        + "</svg>\n"
    )


def _rain(count: int, top: int, bottom: int, *, opacity: float = 0.18) -> str:
    """Slanted rain lines spread across the frame, seeded so they never jitter."""
    lines = []
    for index in range(count):
        x = (73 * index + 41) % 1960 - 20
        y = top + ((127 * index) % max(1, bottom - top))
        length = 120 + (37 * index) % 90
        lines.append(
            f'<line x1="{x}" y1="{y}" x2="{x - 34}" y2="{y + length}"/>'
        )
    return (
        f'<g stroke="#C9D3D0" stroke-opacity="{opacity}" stroke-width="3">'
        + "".join(lines)
        + "</g>"
    )


def _glow(name: str, cx: int, cy: int, radius: int, colour: str, opacity: float) -> str:
    return (
        f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="{colour}" '
        f'filter="url(#dof-{name})" fill-opacity="{opacity}"/>'
    )


# ------------------------------------------------------------------ plates
def village_rain(name: str = "village-rain-wide") -> str:
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#sky-{name})"/>
<rect x="0" y="618" width="{WIDTH}" height="120" fill="#4C5551"/>
<polygon points="0,600 120,548 260,592 400,536 560,596 720,552 900,604 1080,548 1260,600 1440,544 1600,596 1760,552 1920,600 1920,760 0,760" fill="#3F4844"/>
<rect x="0" y="740" width="{WIDTH}" height="340" fill="#2F3532"/>
<rect x="0" y="732" width="{WIDTH}" height="12" fill="#46504C"/>
<polygon points="700,1080 1220,1080 1080,740 840,740" fill="#3A423E"/>
<polygon points="760,1080 1160,1080 1060,740 880,740" fill="#333B38" fill-opacity="0.7"/>
"""
    props = f"""
<rect x="-40" y="430" width="470" height="330" fill="#2A2F2C"/>
<polygon points="-70,436 470,436 428,346 6,346" fill="{STEEL}"/>
<polygon points="-70,436 470,436 464,458 -64,458" fill="#2F3735"/>
<rect x="40" y="510" width="130" height="112" rx="6" fill="#C9BFA8"/>
<rect x="62" y="510" width="10" height="112" fill="#2A2F2C"/>
<rect x="40" y="562" width="130" height="10" fill="#2A2F2C"/>
<rect x="250" y="700" width="120" height="60" rx="6" fill="{INK}"/>
<rect x="1500" y="400" width="470" height="360" fill="#2A2F2C"/>
<polygon points="1480,406 1980,406 1938,316 1512,316" fill="{STEEL}"/>
<polygon points="1480,406 1980,406 1980,428 1480,428" fill="#2F3735"/>
<rect x="1570" y="480" width="126" height="108" rx="6" fill="#3F4A46"/>
<rect x="1740" y="480" width="126" height="108" rx="6" fill="#C9BFA8"/>
<rect x="1690" y="700" width="130" height="60" rx="6" fill="{INK}"/>
<rect x="480" y="700" width="16" height="150" fill="#222926"/>
<rect x="470" y="676" width="36" height="34" rx="5" fill="#2A322E"/>
<circle cx="488" cy="664" r="18" fill="{LAMP}"/>
<polygon points="452,688 524,688 600,880 380,880" fill="{LAMP}" fill-opacity="0.10"/>
<rect x="1380" y="712" width="16" height="138" fill="#222926"/>
<rect x="1370" y="688" width="36" height="34" rx="5" fill="#2A322E"/>
<circle cx="1388" cy="676" r="18" fill="{LAMP}"/>
<polygon points="1352,700 1424,700 1500,880 1280,880" fill="{LAMP}" fill-opacity="0.10"/>
<ellipse cx="640" cy="960" rx="190" ry="34" fill="#4A5450" fill-opacity="0.55"/>
<ellipse cx="1300" cy="1010" rx="210" ry="36" fill="#4A5450" fill-opacity="0.45"/>
<g stroke="{STEEL}" stroke-width="9">
<line x1="90" y1="800" x2="620" y2="800"/><line x1="90" y1="858" x2="620" y2="858"/>
</g>
<g fill="#2A2F2C">
<rect x="120" y="770" width="16" height="130"/><rect x="250" y="770" width="16" height="130"/>
<rect x="380" y="770" width="16" height="130"/><rect x="510" y="770" width="16" height="130"/>
</g>
{_rain(26, 60, 900)}
"""
    bokeh = (
        _glow(name, 500, 690, 96, LAMP, 0.20)
        + _glow(name, 1390, 700, 88, LAMP, 0.18)
        + _glow(name, 960, 520, 78, MIST, 0.16)
    )
    return _svg(name, {"sky": (SKY_DUSK, SKY_DUSK_DEEP), "base": base,
                       "props": props, "bokeh": bokeh})


def tea_stall(name: str = "tea-stall-wide") -> str:
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#sky-{name})"/>
<rect x="0" y="530" width="{WIDTH}" height="80" fill="#6E5F49" fill-opacity="0.55"/>
<g fill="#4E5A52" fill-opacity="0.85">
<path d="M0 590 L120 540 L240 588 L360 536 L480 590 L600 544 L720 592 L840 548 L960 596 L1080 546 L1200 592 L1320 542 L1440 590 L1560 548 L1680 594 L1800 546 L1920 592 L1920 620 L0 620 Z"/>
</g>
<rect x="0" y="604" width="{WIDTH}" height="10" fill="#5C6A5F" fill-opacity="0.5"/>
<rect x="0" y="614" width="1120" height="266" fill="{TEAL}"/>
<g stroke="#7F9186" stroke-opacity="0.45" stroke-width="6">
<line x1="60" y1="680" x2="380" y2="680"/><line x1="160" y1="726" x2="520" y2="726"/>
<line x1="60" y1="776" x2="300" y2="776"/><line x1="420" y1="822" x2="760" y2="822"/>
</g>
<rect x="1120" y="614" width="800" height="120" fill="#4E584E"/>
<rect x="0" y="880" width="{WIDTH}" height="200" fill="#3E3A32"/>
<rect x="0" y="872" width="{WIDTH}" height="12" fill="#5A5446"/>
<polygon points="0,880 1920,880 1920,1080 0,1080" fill="#443F36" fill-opacity="0.35"/>
<polygon points="1080,614 1920,614 1920,880 1040,880" fill="#4A4437"/>
"""
    props = f"""
<rect x="1160" y="540" width="18" height="330" fill="{BROWN}"/>
<rect x="1540" y="520" width="18" height="350" fill="{BROWN}"/>
<polygon points="1100,540 1900,540 1850,450 1150,450" fill="#7E6A50"/>
<polygon points="1100,540 1900,540 1900,564 1100,564" fill="#5C4B36"/>
<rect x="1180" y="680" width="620" height="26" rx="6" fill="{BROWN}"/>
<rect x="1200" y="706" width="20" height="174" fill="#5A4632"/>
<rect x="1760" y="706" width="20" height="174" fill="#5A4632"/>
<rect x="1240" y="592" width="120" height="86" fill="#C9BFA8" fill-opacity="0.28"/>
<rect x="1380" y="620" width="46" height="58" rx="6" fill="{CREAM}"/>
<rect x="1376" y="612" width="54" height="10" rx="4" fill="#B9AF9A"/>
<rect x="1450" y="634" width="38" height="44" rx="5" fill="#C9BFA8"/>
<ellipse cx="1403" cy="684" rx="70" ry="20" fill="{BROWN}"/>
<rect x="1620" y="592" width="90" height="86" rx="8" fill="{STEEL}"/>
<rect x="1636" y="580" width="58" height="16" rx="6" fill="#8A948F"/>
<g stroke="{CREAM}" stroke-opacity="0.35" stroke-width="6" stroke-linecap="round">
<path d="M1392 608 C1380 586 1410 576 1398 554"/><path d="M1420 610 C1412 590 1436 580 1426 562"/>
</g>
<g stroke="#8FA090" stroke-width="6" stroke-linecap="round">
<path d="M980 700 C960 660 990 640 972 606"/><path d="M1010 706 C996 670 1024 650 1008 620"/>
</g>
<circle cx="1200" cy="480" r="26" fill="{LAMP}" fill-opacity="0.55"/>
<rect x="1188" y="480" width="8" height="30" fill="{BROWN}"/>
{_rain(18, 60, 700, opacity=0.12)}
"""
    fg = f"""
<rect x="0" y="792" width="{WIDTH}" height="288" fill="{BROWN}"/>
<rect x="0" y="782" width="{WIDTH}" height="18" rx="4" fill="#8A5A3C"/>
<g stroke="#5A2F22" stroke-opacity="0.4" stroke-width="4">
<line x1="0" y1="890" x2="{WIDTH}" y2="890"/>
<line x1="0" y1="980" x2="{WIDTH}" y2="980"/>
<line x1="640" y1="800" x2="640" y2="1080"/>
<line x1="1340" y1="800" x2="1340" y2="1080"/>
</g>
<g>
<rect x="470" y="726" width="54" height="64" rx="6" fill="{CREAM}"/>
<rect x="466" y="718" width="62" height="10" rx="4" fill="#B9AF9A"/>
<ellipse cx="497" cy="724" rx="27" ry="7" fill="#8A5A3A"/>
<path d="M524 738 Q546 740 542 758 Q538 770 522 768" fill="none" stroke="{CREAM}" stroke-width="9"/>
<rect x="1310" y="730" width="50" height="60" rx="6" fill="{CREAM}"/>
<rect x="1306" y="722" width="58" height="10" rx="4" fill="#B9AF9A"/>
<ellipse cx="1335" cy="728" rx="25" ry="6" fill="#8A5A3A"/>
<g stroke="#FFFFFF" stroke-opacity="0.5" stroke-width="4" stroke-linecap="round">
<path d="M487 710 C479 692 498 686 490 668"/><path d="M505 710 C499 694 514 688 508 672"/>
<path d="M1325 714 C1317 696 1336 690 1328 672"/>
</g>
<ellipse cx="900" cy="780" rx="74" ry="14" fill="#C9BFA8"/>
<ellipse cx="900" cy="774" rx="54" ry="10" fill="#E3DED4"/>
</g>
"""
    bokeh = (
        _glow(name, 1200, 480, 84, LAMP, 0.24)
        + _glow(name, 1403, 610, 66, "#F6D9A6", 0.20)
        + _glow(name, 260, 760, 70, LAMP, 0.12)
    )
    return _svg(name, {"sky": (SKY_DAWN, SKY_DAWN_DEEP), "base": base,
                       "props": props, "bokeh": bokeh}, fg)


def study_desk(name: str = "study-desk-wide") -> str:
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#sky-{name})"/>
<rect x="0" y="812" width="{WIDTH}" height="268" fill="{BROWN}"/>
<rect x="0" y="812" width="{WIDTH}" height="14" fill="#5E2F27"/>
<rect x="0" y="900" width="{WIDTH}" height="6" fill="#5E2F27" fill-opacity="0.6"/>
<rect x="0" y="1000" width="{WIDTH}" height="6" fill="#5E2F27" fill-opacity="0.45"/>
"""
    props = f"""
<rect x="1220" y="150" width="620" height="470" rx="8" fill="{NIGHT}"/>
<rect x="1220" y="150" width="620" height="470" rx="8" fill="none" stroke="{BROWN}" stroke-width="16"/>
<line x1="1530" y1="158" x2="1530" y2="612" stroke="{BROWN}" stroke-width="12"/>
<line x1="1228" y1="386" x2="1832" y2="386" stroke="{BROWN}" stroke-width="12"/>
<circle cx="1400" cy="250" r="26" fill="{MIST}" fill-opacity="0.5"/>
<rect x="1300" y="470" width="60" height="120" fill="{NIGHT}"/>
<rect x="1370" y="440" width="46" height="150" fill="#0E161B"/>
<rect x="1440" y="490" width="70" height="100" fill="#0E161B"/>
<circle cx="1700" cy="210" r="16" fill="{LAMP}" fill-opacity="0.5"/>
<rect x="110" y="690" width="560" height="34" rx="6" fill="#5A3524"/>
<rect x="140" y="724" width="26" height="180" fill="#43281C"/>
<rect x="614" y="724" width="26" height="180" fill="#43281C"/>
<rect x="200" y="640" width="120" height="50" rx="4" fill="{PAPER}"/>
<rect x="214" y="628" width="96" height="16" rx="3" fill="#C7BFAE"/>
<rect x="360" y="652" width="150" height="38" rx="4" fill="{PAPER}" transform="rotate(-4 435 671)"/>
<g stroke="{MAROON}" stroke-width="3" stroke-opacity="0.55">
<line x1="380" y1="664" x2="490" y2="660"/><line x1="380" y1="676" x2="470" y2="672"/>
</g>
<circle cx="560" cy="668" r="22" fill="none" stroke="{TAN}" stroke-width="7"/>
<rect x="556" y="640" width="8" height="12" fill="{TAN}"/>
<rect x="430" y="600" width="14" height="90" fill="#3E3A34"/>
<polygon points="400,600 474,600 512,566 362,566" fill="{LAMP}"/>
<polygon points="404,604 470,604 560,760 314,760" fill="{LAMP}" fill-opacity="0.16"/>
<rect x="700" y="640" width="26" height="34" rx="4" fill="#5A3524"/>
<rect x="702" y="674" width="10" height="120" fill="#43281C"/>
<rect x="716" y="674" width="10" height="120" fill="#43281C"/>
<rect x="698" y="700" width="60" height="14" rx="4" fill="#5A3524"/>
"""
    bokeh = (
        _glow(name, 1180, 690, 96, LAMP, 0.22)
        + _glow(name, 1410, 230, 70, MIST, 0.16)
        + _glow(name, 1740, 210, 60, LAMP, 0.14)
    )
    return _svg(name, {"sky": ("#3A3F42", "#23272A"), "base": base,
                       "props": props, "bokeh": bokeh})


def dhaka_lobby(name: str = "dhaka-lobby-wide") -> str:
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#sky-{name})"/>
<rect x="0" y="0" width="{WIDTH}" height="90" fill="#7C888E"/>
<rect x="0" y="760" width="{WIDTH}" height="320" fill="#8A9298"/>
<rect x="0" y="760" width="{WIDTH}" height="16" fill="#9BA3A8"/>
<polygon points="0,1080 1920,1080 1500,776 420,776" fill="#959DA2" fill-opacity="0.55"/>
<g stroke="#AEB6BB" stroke-width="4" stroke-opacity="0.6">
<line x1="0" y1="880" x2="1920" y2="880"/><line x1="0" y1="950" x2="1920" y2="950"/>
<line x1="0" y1="1020" x2="1920" y2="1020"/>
</g>
<rect x="0" y="806" width="{WIDTH}" height="10" fill="#B7BFC3" fill-opacity="0.4"/>
"""
    props = f"""
<rect x="1120" y="90" width="800" height="672" fill="#B9CBD4"/>
<g fill="#9FB6C1">
<rect x="1140" y="110" width="180" height="300"/><rect x="1330" y="110" width="180" height="300"/>
<rect x="1520" y="110" width="180" height="300"/><rect x="1710" y="110" width="180" height="300"/>
<rect x="1140" y="430" width="180" height="300"/><rect x="1330" y="430" width="180" height="300"/>
<rect x="1520" y="430" width="180" height="300"/><rect x="1710" y="430" width="180" height="300"/>
</g>
<g fill="#42545E" fill-opacity="0.85">
<rect x="1160" y="250" width="60" height="420"/><rect x="1240" y="180" width="70" height="490"/>
<rect x="1350" y="290" width="56" height="380"/><rect x="1430" y="200" width="76" height="470"/>
<rect x="1540" y="260" width="64" height="410"/><rect x="1630" y="170" width="72" height="500"/>
<rect x="1730" y="300" width="58" height="370"/><rect x="1810" y="230" width="70" height="440"/>
</g>
<g stroke="#8A9AA3" stroke-width="14">
<line x1="1320" y1="96" x2="1320" y2="756"/><line x1="1510" y1="96" x2="1510" y2="756"/>
<line x1="1700" y1="96" x2="1700" y2="756"/><line x1="1128" y1="418" x2="1912" y2="418"/>
</g>
<rect x="60" y="560" width="600" height="220" rx="8" fill="#5E6A70"/>
<rect x="60" y="540" width="620" height="26" rx="6" fill="#7C888E"/>
<rect x="110" y="600" width="470" height="120" fill="#738086" fill-opacity="0.8"/>
<rect x="120" y="612" width="220" height="14" rx="4" fill="{CREAM}" fill-opacity="0.7"/>
<rect x="120" y="642" width="160" height="14" rx="4" fill="{CREAM}" fill-opacity="0.45"/>
<g stroke="{STEEL}" stroke-width="10">
<rect x="520" y="700" width="24" height="120"/><rect x="516" y="680" width="34" height="26" rx="4"/>
</g>
<path d="M532 680 C500 640 470 660 486 610 C520 626 536 648 532 680" fill="{TEAL}"/>
<rect x="880" y="120" width="60" height="640" fill="#96A2A8"/>
<rect x="860" y="96" width="100" height="34" rx="4" fill="#B7BFC3"/>
<rect x="0" y="920" width="1920" height="8" fill="{MAROON}" fill-opacity="0.35"/>
"""
    bokeh = (
        _glow(name, 300, 660, 110, CREAM, 0.14)
        + _glow(name, 1500, 300, 130, "#DCE8EE", 0.18)
        + _glow(name, 960, 240, 90, "#E7EEF2", 0.12)
    )
    return _svg(name, {"sky": ("#B7C4CB", "#D3DBDF"), "base": base,
                       "props": props, "bokeh": bokeh})


def press_room(name: str = "press-room-wide") -> str:
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#sky-{name})"/>
<rect x="0" y="800" width="{WIDTH}" height="280" fill="#252B28"/>
<rect x="0" y="792" width="{WIDTH}" height="10" fill="#39413C"/>
<g stroke="#39413C" stroke-width="5" stroke-opacity="0.7">
<line x1="0" y1="880" x2="1920" y2="880"/><line x1="0" y1="960" x2="1920" y2="960"/>
</g>
"""
    props = f"""
<rect x="70" y="250" width="700" height="560" rx="8" fill="{STEEL}"/>
<rect x="100" y="286" width="640" height="120" rx="6" fill="#2C332F"/>
<circle cx="240" cy="346" r="52" fill="#4A534D"/>
<circle cx="240" cy="346" r="18" fill="{INK}"/>
<circle cx="470" cy="346" r="52" fill="#4A534D"/>
<circle cx="470" cy="346" r="18" fill="{INK}"/>
<rect x="610" y="300" width="90" height="90" rx="6" fill="{INK}"/>
<rect x="100" y="440" width="640" height="60" fill="#3A423D"/>
<rect x="140" y="520" width="560" height="150" rx="6" fill="#2F3733"/>
<g fill="{PAPER}" fill-opacity="0.8">
<rect x="170" y="548" width="220" height="16" rx="4"/><rect x="170" y="578" width="300" height="16" rx="4"/>
<rect x="170" y="608" width="180" height="16" rx="4"/>
</g>
<rect x="300" y="690" width="30" height="160" fill="#1B211E"/>
<rect x="540" y="690" width="30" height="160" fill="#1B211E"/>
<rect x="1320" y="690" width="480" height="120" rx="6" fill="#2C332F"/>
<g fill="{PAPER}" fill-opacity="0.85">
<rect x="1340" y="706" width="180" height="12" rx="3"/><rect x="1340" y="728" width="200" height="12" rx="3"/>
<rect x="1340" y="750" width="150" height="12" rx="3"/><rect x="1340" y="772" width="220" height="12" rx="3"/>
</g>
<rect x="1240" y="760" width="80" height="110" rx="10" fill="{INK}"/>
<ellipse cx="1280" cy="760" rx="40" ry="10" fill="#0E1412"/>
<rect x="1840" y="640" width="70" height="230" rx="8" fill="#2C332F"/>
<rect x="900" y="120" width="10" height="180" fill="#3A423D"/>
<circle cx="905" cy="320" r="34" fill="{LAMP}"/>
<polygon points="857,336 953,336 1090,800 720,800" fill="{LAMP}" fill-opacity="0.12"/>
<g fill="{PAPER}" fill-opacity="0.55">
<rect x="760" y="884" width="120" height="10" rx="4" transform="rotate(-6 820 889)"/>
<rect x="1120" y="900" width="150" height="10" rx="4" transform="rotate(5 1195 905)"/>
</g>
"""
    bokeh = (
        _glow(name, 905, 330, 96, LAMP, 0.26)
        + _glow(name, 420, 800, 90, "#5B6660", 0.14)
        + _glow(name, 1420, 720, 70, LAMP, 0.10)
    )
    return _svg(name, {"sky": ("#39413C", "#1B211E"), "base": base,
                       "props": props, "bokeh": bokeh})


def living_room(name: str = "living-room-wide") -> str:
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#sky-{name})"/>
<rect x="0" y="800" width="{WIDTH}" height="280" fill="#3A2A22"/>
<rect x="0" y="800" width="{WIDTH}" height="12" fill="#54382C"/>
<g stroke="#472B21" stroke-width="5" stroke-opacity="0.6">
<line x1="0" y1="890" x2="1920" y2="890"/><line x1="0" y1="980" x2="1920" y2="980"/>
</g>
<ellipse cx="960" cy="960" rx="560" ry="90" fill="{MAROON}" fill-opacity="0.22"/>
"""
    props = f"""
<rect x="40" y="600" width="640" height="220" rx="18" fill="{MAROON}"/>
<rect x="60" y="560" width="600" height="70" rx="16" fill="#8B3A36"/>
<rect x="90" y="586" width="240" height="34" rx="12" fill="{MAROON}" fill-opacity="0.55"/>
<rect x="380" y="586" width="240" height="34" rx="12" fill="{MAROON}" fill-opacity="0.55"/>
<rect x="80" y="812" width="26" height="60" fill="#3B2721"/>
<rect x="614" y="812" width="26" height="60" fill="#3B2721"/>
<rect x="1300" y="420" width="470" height="300" rx="10" fill="{INK}"/>
<rect x="1320" y="440" width="430" height="260" rx="6" fill="#0F171C"/>
<rect x="1380" y="700" width="40" height="80" fill="#2A2F2C"/>
<rect x="1650" y="700" width="40" height="80" fill="#2A2F2C"/>
<rect x="1500" y="300" width="120" height="120" rx="8" fill="#8A7458"/>
<circle cx="1560" cy="330" r="26" fill="{LAMP}" fill-opacity="0.5"/>
<rect x="1530" y="360" width="60" height="42" fill="{CREAM}" fill-opacity="0.35"/>
<circle cx="760" cy="250" r="64" fill="none" stroke="{TAN}" stroke-width="12"/>
<line x1="760" y1="250" x2="760" y2="212" stroke="{TAN}" stroke-width="7"/>
<line x1="760" y1="250" x2="792" y2="264" stroke="{TAN}" stroke-width="7"/>
<rect x="1180" y="700" width="90" height="110" rx="8" fill="#5A3524"/>
<rect x="1194" y="676" width="28" height="30" rx="4" fill="{CREAM}"/>
<rect x="1236" y="684" width="24" height="22" rx="4" fill="{CREAM}"/>
<g stroke="{BROWN}" stroke-width="12" stroke-linecap="round">
<line x1="1760" y1="180" x2="1860" y2="300"/><line x1="1860" y1="180" x2="1760" y2="300"/>
</g>
<rect x="1760" y="300" width="120" height="180" fill="{NIGHT}" fill-opacity="0.55"/>
<rect x="1840" y="120" width="60" height="700" fill="{BROWN}" fill-opacity="0.35"/>
"""
    bokeh = (
        _glow(name, 1520, 330, 90, LAMP, 0.22)
        + _glow(name, 1810, 240, 80, MIST, 0.12)
        + _glow(name, 960, 620, 120, MAROON, 0.10)
    )
    return _svg(name, {"sky": (WALL_WARM, "#3C2C24"), "base": base,
                       "props": props, "bokeh": bokeh})


def street_night(name: str = "street-night-wide") -> str:
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#sky-{name})"/>
<rect x="0" y="700" width="{WIDTH}" height="140" fill="#232C33"/>
<rect x="0" y="800" width="{WIDTH}" height="280" fill="#1B242A"/>
<polygon points="0,1080 1920,1080 1360,800 560,800" fill="#25303A"/>
<g stroke="#3A4A56" stroke-width="4" stroke-opacity="0.7">
<line x1="620" y1="800" x2="120" y2="1080"/><line x1="900" y1="800" x2="700" y2="1080"/>
<line x1="1100" y1="800" x2="1300" y2="1080"/><line x1="1340" y1="800" x2="1700" y2="1080"/>
</g>
"""
    props = f"""
<g fill="#26313A">
<rect x="0" y="360" width="300" height="340"/><rect x="320" y="440" width="200" height="260"/>
<rect x="1450" y="380" width="250" height="320"/><rect x="1720" y="300" width="200" height="400"/>
</g>
<g fill="{LAMP}" fill-opacity="0.5">
<rect x="60" y="430" width="60" height="70"/><rect x="160" y="430" width="60" height="70"/>
<rect x="1480" y="450" width="70" height="80"/><rect x="1600" y="450" width="70" height="80"/>
<rect x="1750" y="380" width="60" height="70"/><rect x="1840" y="380" width="60" height="70"/>
</g>
<rect x="700" y="180" width="440" height="54" rx="6" fill="{MAROON}"/>
<rect x="700" y="180" width="440" height="54" rx="6" fill="none" stroke="{GOLD}" stroke-width="4" stroke-opacity="0.5"/>
<g fill="{CREAM}" fill-opacity="0.5">
<rect x="722" y="198" width="64" height="8" rx="4"/>
<rect x="800" y="198" width="96" height="8" rx="4"/>
<rect x="908" y="198" width="52" height="8" rx="4"/>
<rect x="722" y="214" width="118" height="6" rx="3"/>
<rect x="856" y="214" width="86" height="6" rx="3"/>
</g>
<rect x="900" y="240" width="14" height="460" fill="#3A4A56"/>
<rect x="880" y="690" width="60" height="120" rx="8" fill="#2E3A44"/>
<circle cx="907" cy="248" r="22" fill="{LAMP}"/>
<polygon points="880,270 934,270 1020,700 790,700" fill="{LAMP}" fill-opacity="0.12"/>
<g stroke="{TEAL}" stroke-width="6">
<circle cx="380" cy="868" r="54" fill="none"/><circle cx="500" cy="868" r="54" fill="none"/>
<line x1="380" y1="814" x2="500" y2="814"/><line x1="340" y1="868" x2="440" y2="812"/>
</g>
<rect x="1380" y="800" width="180" height="80" rx="10" fill="#2E3A44"/>
<ellipse cx="1470" cy="800" rx="90" ry="22" fill="{STEEL}"/>
<g stroke="{GOLD}" stroke-opacity="0.35" stroke-width="10" stroke-linecap="round">
<line x1="1160" y1="880" x2="1160" y2="1000"/><line x1="1420" y1="900" x2="1420" y2="1020"/>
<line x1="1720" y1="870" x2="1720" y2="990"/>
</g>
{_rain(30, 60, 800, opacity=0.16)}
"""
    bokeh = (
        _glow(name, 907, 240, 100, LAMP, 0.28)
        + _glow(name, 760, 196, 80, MAROON, 0.18)
        + _glow(name, 1520, 480, 90, GOLD, 0.14)
    )
    return _svg(name, {"sky": (NIGHT, "#0B1216"), "base": base,
                       "props": props, "bokeh": bokeh})


def ceremony_hall(name: str = "ceremony-hall-wide") -> str:
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#sky-{name})"/>
<rect x="0" y="760" width="{WIDTH}" height="320" fill="#3A2E28"/>
<rect x="0" y="752" width="{WIDTH}" height="12" fill="#54413A"/>
<ellipse cx="960" cy="980" rx="620" ry="80" fill="{MAROON}" fill-opacity="0.20"/>
"""
    props = f"""
<path d="M0 300 Q960 470 1920 300" stroke="#3A4A56" stroke-width="4" fill="none"/>
<g fill="{GOLD}">
<circle cx="180" cy="342" r="9"/><circle cx="360" cy="372" r="9"/><circle cx="540" cy="396" r="9"/>
<circle cx="720" cy="412" r="9"/><circle cx="900" cy="420" r="9"/><circle cx="1080" cy="418" r="9"/>
<circle cx="1260" cy="406" r="9"/><circle cx="1440" cy="386" r="9"/><circle cx="1620" cy="358" r="9"/>
<circle cx="1800" cy="326" r="9"/>
</g>
<rect x="120" y="520" width="380" height="240" rx="10" fill="{BROWN}"/>
<rect x="150" y="470" width="320" height="60" rx="8" fill="#5C3B2C"/>
<g fill="{CREAM}" fill-opacity="0.8">
<ellipse cx="200" cy="540" rx="34" ry="14"/><ellipse cx="290" cy="540" rx="34" ry="14"/>
<ellipse cx="380" cy="540" rx="34" ry="14"/><ellipse cx="470" cy="540" rx="30" ry="14"/>
</g>
<g fill="{TAN}">
<ellipse cx="200" cy="590" rx="30" ry="12"/><ellipse cx="290" cy="590" rx="30" ry="12"/>
<ellipse cx="380" cy="590" rx="30" ry="12"/>
</g>
<rect x="1180" y="640" width="620" height="30" rx="6" fill="#6B4A34"/>
<rect x="1220" y="670" width="22" height="150" fill="#4A3226"/>
<rect x="1740" y="670" width="22" height="150" fill="#4A3226"/>
<g fill="{CREAM}" fill-opacity="0.75">
<rect x="1240" y="600" width="40" height="40" rx="6"/><rect x="1300" y="590" width="40" height="50" rx="6"/>
<rect x="1360" y="600" width="40" height="40" rx="6"/><rect x="1420" y="586" width="40" height="54" rx="6"/>
</g>
<rect x="800" y="120" width="12" height="120" fill="#3A4A56"/>
<polygon points="740,240 884,240 860,360 764,360" fill="{TAN}" fill-opacity="0.85"/>
<polygon points="760,250 864,250 846,348 778,348" fill="{GOLD}" fill-opacity="0.35"/>
<rect x="1100" y="150" width="12" height="100" fill="#3A4A56"/>
<polygon points="1052,250 1160,250 1142,342 1070,342" fill="{TAN}" fill-opacity="0.8"/>
<polygon points="1068,258 1144,258 1130,334 1082,334" fill="{GOLD}" fill-opacity="0.3"/>
<g stroke="{TAN}" stroke-width="10" stroke-linecap="round">
<line x1="1700" y1="700" x2="1700" y2="880"/><line x1="1780" y1="700" x2="1780" y2="880"/>
</g>
"""
    bokeh = (
        _glow(name, 960, 420, 150, GOLD, 0.20)
        + _glow(name, 812, 300, 90, GOLD, 0.22)
        + _glow(name, 1106, 296, 80, GOLD, 0.20)
        + _glow(name, 300, 560, 80, LAMP, 0.12)
    )
    return _svg(name, {"sky": ("#1E2A34", "#141E24"), "base": base,
                       "props": props, "bokeh": bokeh})


def bedroom_night(name: str = "bedroom-night-wide") -> str:
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#sky-{name})"/>
<rect x="0" y="800" width="{WIDTH}" height="280" fill="#2A2E31"/>
<rect x="0" y="800" width="{WIDTH}" height="10" fill="#3B4145"/>
<g stroke="#343A3D" stroke-width="5" stroke-opacity="0.7">
<line x1="0" y1="900" x2="1920" y2="900"/><line x1="0" y1="990" x2="1920" y2="990"/>
</g>
"""
    props = f"""
<rect x="20" y="560" width="720" height="160" rx="12" fill="#4A545A"/>
<rect x="40" y="520" width="680" height="80" rx="14" fill="#5C686E"/>
<rect x="70" y="470" width="200" height="70" rx="12" fill="#8A949A"/>
<rect x="300" y="466" width="200" height="74" rx="12" fill="#8A949A"/>
<rect x="160" y="720" width="600" height="90" rx="10" fill="{TEAL}" fill-opacity="0.55"/>
<rect x="30" y="700" width="24" height="180" fill="#3A4247"/>
<rect x="700" y="700" width="24" height="180" fill="#3A4247"/>
<rect x="1180" y="150" width="420" height="420" fill="{NIGHT}"/>
<rect x="1180" y="150" width="420" height="420" fill="none" stroke="#3B4145" stroke-width="18"/>
<line x1="1390" y1="160" x2="1390" y2="560" stroke="#3B4145" stroke-width="12"/>
<circle cx="1300" cy="250" r="34" fill="{CREAM}" fill-opacity="0.75"/>
<rect x="1250" y="330" width="70" height="230" fill="#0F161B" fill-opacity="0.7"/>
<rect x="1330" y="300" width="50" height="260" fill="#0F161B" fill-opacity="0.7"/>
<polygon points="1180,570 1600,570 1860,900 900,900" fill="{CREAM}" fill-opacity="0.06"/>
<rect x="1380" y="700" width="380" height="200" rx="8" fill="{BROWN}"/>
<rect x="1400" y="730" width="340" height="60" rx="6" fill="#5A3524" fill-opacity="0.75"/>
<rect x="1440" y="806" width="120" height="26" rx="6" fill="{TAN}" fill-opacity="0.7"/>
<circle cx="1660" cy="790" r="18" fill="{TAN}"/>
<rect x="1620" y="700" width="20" height="34" fill="#5A3524"/>
<rect x="900" y="690" width="200" height="26" rx="6" fill="#3E464B"/>
<rect x="924" y="716" width="18" height="120" fill="#333A3E"/>
<rect x="1060" y="716" width="18" height="120" fill="#333A3E"/>
"""
    bokeh = (
        _glow(name, 1300, 250, 90, CREAM, 0.22)
        + _glow(name, 1560, 640, 80, MIST, 0.12)
        + _glow(name, 300, 700, 80, TEAL, 0.10)
    )
    return _svg(name, {"sky": ("#40474B", "#2A2E31"), "base": base,
                       "props": props, "bokeh": bokeh})


def hospital_corridor(name: str = "hospital-corridor-wide") -> str:
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#sky-{name})"/>
<rect x="0" y="0" width="{WIDTH}" height="70" fill="#8FA6AE"/>
<rect x="0" y="800" width="{WIDTH}" height="280" fill="#7E929A"/>
<rect x="0" y="792" width="{WIDTH}" height="10" fill="#9FB3BA"/>
<polygon points="0,1080 1920,1080 1230,800 690,800" fill="#879BA3"/>
<g stroke="#6E838B" stroke-width="4" stroke-opacity="0.6">
<line x1="0" y1="880" x2="1920" y2="880"/><line x1="0" y1="960" x2="1920" y2="960"/>
</g>
<rect x="0" y="760" width="1920" height="10" fill="#A9BCC3" fill-opacity="0.5"/>
"""
    props = f"""
<g fill="#A9BCC3" stroke="#8FA6AE" stroke-width="6">
<rect x="120" y="300" width="220" height="480" rx="6"/><rect x="560" y="330" width="180" height="450" rx="6"/>
<rect x="1180" y="330" width="180" height="450" rx="6"/><rect x="1580" y="300" width="220" height="480" rx="6"/>
</g>
<g fill="#7FA0AC">
<rect x="150" y="330" width="160" height="200" rx="4"/><rect x="590" y="358" width="120" height="180" rx="4"/>
<rect x="1210" y="358" width="120" height="180" rx="4"/><rect x="1610" y="330" width="160" height="200" rx="4"/>
</g>
<g fill="#C6D4D8">
<rect x="380" y="420" width="150" height="360" rx="4"/><rect x="1390" y="420" width="150" height="360" rx="4"/>
</g>
<g fill="#5F7C86" fill-opacity="0.7">
<rect x="400" y="450" width="110" height="120" rx="4"/><rect x="1410" y="450" width="110" height="120" rx="4"/>
</g>
<rect x="860" y="120" width="220" height="680" fill="#D6E2E6"/>
<rect x="880" y="140" width="180" height="300" fill="#BFE0E8"/>
<polygon points="860,800 1080,800 1240,1080 700,1080" fill="#E7F2F5" fill-opacity="0.18"/>
<rect x="820" y="520" width="30" height="280" fill="#7E929A"/>
<rect x="1090" y="520" width="30" height="280" fill="#7E929A"/>
<circle cx="970" cy="500" r="26" fill="#EAF4F7" fill-opacity="0.85"/>
<g stroke="#8FA6AE" stroke-width="8">
<rect x="1460" y="800" width="300" height="14" rx="6"/><rect x="1478" y="814" width="18" height="90"/>
<rect x="1720" y="814" width="18" height="90"/>
</g>
<rect x="1440" y="830" width="340" height="16" rx="6" fill="#9FB3BA"/>
<g stroke="#6E838B" stroke-width="8" fill="none">
<circle cx="330" cy="860" r="46"/><circle cx="330" cy="860" r="14"/>
<line x1="330" y1="770" x2="330" y2="814"/><line x1="240" y1="860" x2="284" y2="860"/>
</g>
"""
    bokeh = (
        _glow(name, 970, 300, 150, "#EAF4F7", 0.30)
        + _glow(name, 970, 700, 110, "#EAF4F7", 0.16)
        + _glow(name, 300, 500, 80, MIST, 0.10)
    )
    return _svg(name, {"sky": ("#D5E0E4", "#B6C7CD"), "base": base,
                       "props": props, "bokeh": bokeh})


def hospital_cabin(name: str = "hospital-cabin-wide") -> str:
    """A side-on cabin: real bed, headboard, pillow, IV stand and morning light.

    The bed body sits in ``fg-occluders`` so a full-body cast member dropped in
    at hip height reads as sitting up under the blanket instead of standing
    behind a white slab. The blanket curves over a lap and a pair of knees, so
    the empty space under it never reads as missing legs.
    """
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#sky-{name})"/>
<rect x="0" y="796" width="{WIDTH}" height="284" fill="#A2B6BA"/>
<rect x="0" y="796" width="{WIDTH}" height="14" fill="#C4D4D7"/>
<rect x="0" y="810" width="{WIDTH}" height="10" fill="#8FA4A8" fill-opacity="0.55"/>
<rect x="24" y="140" width="900" height="656" rx="18" fill="#DDEAEC" fill-opacity="0.7"/>
<path d="M1430 760 L1900 760 L1920 1060 L1300 1060 Z" fill="{GOLD}" fill-opacity="0.12"/>
"""
    props = f"""
<rect x="40" y="420" width="130" height="380" rx="16" fill="#AEC6CA"/>
<rect x="40" y="420" width="130" height="380" rx="16" fill="none" stroke="#8FA8AC" stroke-width="6"/>
<line x1="74" y1="452" x2="74" y2="790" stroke="#93ADB1" stroke-width="4"/>
<line x1="136" y1="452" x2="136" y2="790" stroke="#93ADB1" stroke-width="4"/>
<path d="M56 438 L154 438" stroke="#CBDFE3" stroke-width="5" opacity="0.8"/>
<rect x="168" y="540" width="272" height="262" rx="46" fill="#FFFFFF"/>
<rect x="168" y="540" width="272" height="262" rx="46" fill="none" stroke="#AFC6CA" stroke-width="6"/>
<path d="M204 630 Q304 662 404 630" stroke="#D9E6E8" stroke-width="7" fill="none" opacity="0.95"/>
<rect x="1490" y="170" width="410" height="470" rx="8" fill="#F3FAFB"/>
<rect x="1490" y="170" width="410" height="470" rx="8" fill="none" stroke="#B0C5C9" stroke-width="18"/>
<line x1="1695" y1="184" x2="1695" y2="626" stroke="#B0C5C9" stroke-width="12"/>
<circle cx="1600" cy="310" r="46" fill="{GOLD}" fill-opacity="0.4"/>
<circle cx="1600" cy="310" r="74" fill="{GOLD}" fill-opacity="0.10"/>
<rect x="196" y="330" width="12" height="566" fill="#7F9599"/>
<path d="M202 332 Q202 300 172 300" fill="none" stroke="#7F9599" stroke-width="12" stroke-linecap="round"/>
<rect x="134" y="300" width="78" height="152" rx="12" fill="#E9F4F4" fill-opacity="0.95"/>
<rect x="134" y="300" width="78" height="152" rx="12" fill="none" stroke="#AFC6CA" stroke-width="4"/>
<rect x="144" y="362" width="58" height="80" rx="6" fill="#C6E0DE"/>
<line x1="174" y1="452" x2="174" y2="562" stroke="#AFC6CA" stroke-width="5"/>
<rect x="158" y="558" width="32" height="16" rx="4" fill="#AFC6CA"/>
<rect x="144" y="892" width="116" height="14" rx="7" fill="#7F9599"/>
<circle cx="160" cy="916" r="12" fill="#6B8286"/>
<circle cx="244" cy="916" r="12" fill="#6B8286"/>
<rect x="1128" y="700" width="152" height="142" rx="18" fill="#C2D4D7"/>
<rect x="1128" y="700" width="152" height="142" rx="18" fill="none" stroke="#A2B9BD" stroke-width="5"/>
<rect x="1114" y="838" width="180" height="26" rx="10" fill="#D2E0E2"/>
<rect x="1126" y="864" width="16" height="110" fill="#8FA5A9"/>
<rect x="1266" y="864" width="16" height="110" fill="#8FA5A9"/>
<line x1="1148" y1="756" x2="1260" y2="756" stroke="#DCE8EA" stroke-width="8" opacity="0.85"/>
<rect x="1570" y="760" width="190" height="24" rx="8" fill="#C2D4D7"/>
<rect x="1570" y="760" width="190" height="24" rx="8" fill="none" stroke="#A2B9BD" stroke-width="4"/>
<rect x="1584" y="784" width="14" height="150" fill="#8FA5A9"/>
<rect x="1732" y="784" width="14" height="150" fill="#8FA5A9"/>
<rect x="1622" y="700" width="54" height="62" rx="8" fill="#CFE0E2"/>
<path d="M1649 702 C1644 660 1634 640 1622 624" fill="none" stroke="#6E8C6A" stroke-width="5"/>
<path d="M1649 702 C1654 662 1666 646 1680 632" fill="none" stroke="#6E8C6A" stroke-width="5"/>
<circle cx="1622" cy="620" r="14" fill="#C9796E"/>
<circle cx="1682" cy="628" r="12" fill="#D9A15C"/>
<circle cx="1652" cy="600" r="11" fill="#C9796E" fill-opacity="0.85"/>
<circle cx="1348" cy="248" r="46" fill="#F1F7F8" stroke="#A2B9BD" stroke-width="8"/>
<path d="M1348 222 L1348 248 L1368 260" stroke="#7F9599" stroke-width="6" fill="none" stroke-linecap="round"/>
<rect x="268" y="196" width="84" height="84" rx="14" fill="#EAF3F4" stroke="#A2B9BD" stroke-width="6"/>
<path d="M298 216 L298 260 M276 238 L320 238" stroke="#3F7A74" stroke-width="14" stroke-linecap="round"/>
"""
    fg = f"""
<rect x="752" y="650" width="62" height="300" rx="14" fill="#D2E0E2" stroke="#A2B9BD" stroke-width="6"/>
<g transform="rotate(-6 783 744)">
<rect x="746" y="700" width="66" height="88" rx="6" fill="#F6FAFA" stroke="#AFC6CA" stroke-width="4"/>
<path d="M758 720 L798 720 M758 738 L792 738 M758 756 L784 756" stroke="#8FA5A9" stroke-width="4"/>
</g>
<path d="M150 792 Q150 742 190 742 L300 742 Q380 726 450 734 Q560 746 700 766 Q760 776 792 794 L792 902 L150 902 Z" fill="#A8CBBE"/>
<path d="M172 754 L300 750 Q382 736 450 744 Q560 756 700 776 Q764 786 790 800" stroke="#BCDBD0" stroke-width="24" fill="none" stroke-linecap="round"/>
<path d="M166 776 L300 772 Q382 758 450 766 Q560 778 698 798 Q760 808 790 822" stroke="#8FB3A7" stroke-width="4" fill="none" opacity="0.85"/>
<path d="M336 800 C332 840 336 872 342 900" stroke="#8FB3A7" stroke-width="6" fill="none" opacity="0.75"/>
<path d="M556 818 C552 850 556 878 562 902" stroke="#8FB3A7" stroke-width="6" fill="none" opacity="0.75"/>
<path d="M166 896 L788 896" stroke="#8FA5A9" stroke-width="4" opacity="0.5"/>
<rect x="140" y="900" width="660" height="34" fill="#EDF4F5"/>
<rect x="140" y="900" width="660" height="34" fill="none" stroke="#AFC2C4" stroke-width="4"/>
<rect x="124" y="932" width="692" height="22" rx="10" fill="#8FA5A9"/>
<rect x="168" y="954" width="26" height="60" fill="#7F9599"/>
<rect x="744" y="954" width="26" height="60" fill="#7F9599"/>
<circle cx="181" cy="1022" r="13" fill="#6B8286"/>
<circle cx="757" cy="1022" r="13" fill="#6B8286"/>
"""
    bokeh = (
        _glow(name, 1600, 320, 150, GOLD, 0.18)
        + _glow(name, 300, 700, 120, "#FFFFFF", 0.10)
    )
    return _svg(name, {"sky": ("#E7F1F2", "#C6D8DB"), "base": base,
                       "props": props, "bokeh": bokeh}, fg)


def old_chest_insert(name: str = "old-chest-insert") -> str:
    """Insert plate: the wooden chest, lid thrown back, papers inside.

    Used for the hook, the discovery and the closing gratitude beat, so the
    object that carries the story is seen three times in three different lights.
    """
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="url(#sky-{name})"/>
<rect x="0" y="812" width="{WIDTH}" height="268" fill="#2A2523"/>
<rect x="0" y="806" width="{WIDTH}" height="10" fill="#3A332F"/>
<path d="M0 1080 L1920 1080 L1560 806 320 806 Z" fill="#332C28" fill-opacity="0.85"/>
<ellipse cx="960" cy="1006" rx="620" ry="44" fill="#151110" opacity="0.55"/>
<circle cx="1500" cy="230" r="140" fill="{LAMP}" fill-opacity="0.10"/>
<circle cx="1500" cy="230" r="76" fill="{LAMP}" fill-opacity="0.16"/>
"""
    props = f"""
<g id="chest">
<path d="M520 620 L1400 620 L1370 470 L550 470 Z" fill="#946B4A"/>
<path d="M520 620 L1400 620 L1370 470 L550 470 Z" fill="none" stroke="#4A3122" stroke-width="8"/>
<g stroke="#7A563B" stroke-width="6" opacity="0.8">
<line x1="548" y1="512" x2="1372" y2="512"/>
<line x1="544" y1="560" x2="1376" y2="560"/>
</g>
<rect x="640" y="478" width="24" height="138" fill="#3E3630"/>
<rect x="1256" y="478" width="24" height="138" fill="#3E3630"/>
<path d="M400 720 L520 620 L1400 620 L1520 720 Z" fill="#2E2118"/>
<path d="M400 720 L520 620 L1400 620 L1520 720 Z" fill="none" stroke="#4A3122" stroke-width="7"/>
<g transform="rotate(-4 900 690)">
<path d="M690 722 L760 606 L1150 606 L1100 722 Z" fill="#F3EFE4"/>
<g stroke="#B9AF9A" stroke-width="4" opacity="0.75">
<path d="M742 636 L1082 636"/><path d="M734 660 L1074 660"/>
<path d="M726 684 L1066 684"/><path d="M718 708 L1058 708"/>
</g>
</g>
<g transform="rotate(6 1200 680)">
<path d="M1130 722 L1180 612 L1330 612 L1300 722 Z" fill="#E8E0CF"/>
<path d="M1160 640 L1300 640 M1152 668 L1292 668" stroke="#BFB39C" stroke-width="4"/>
</g>
<path d="M980 722 L1030 640 L1120 640 L1100 722 Z" fill="#F7F3E8"/>
<rect x="400" y="720" width="1120" height="280" rx="6" fill="#7A563B"/>
<g stroke="#6A4830" stroke-width="5" opacity="0.8">
<line x1="406" y1="800" x2="1514" y2="800"/>
<line x1="406" y1="884" x2="1514" y2="884"/>
<line x1="406" y1="950" x2="1514" y2="950"/>
</g>
<rect x="400" y="720" width="1120" height="280" rx="6" fill="none" stroke="#4A3122" stroke-width="9"/>
<rect x="418" y="720" width="30" height="280" fill="#3E3630"/>
<rect x="1472" y="720" width="30" height="280" fill="#3E3630"/>
<rect x="946" y="720" width="30" height="280" fill="#3E3630" opacity="0.55"/>
<rect x="930" y="716" width="62" height="52" rx="6" fill="#B7A98E"/>
<rect x="930" y="716" width="62" height="52" rx="6" fill="none" stroke="#8A7A5A" stroke-width="4"/>
<g transform="rotate(-8 961 800)">
<rect x="932" y="766" width="58" height="62" rx="8" fill="#C9A24A"/>
<rect x="932" y="766" width="58" height="62" rx="8" fill="none" stroke="#8A6A2A" stroke-width="5"/>
<path d="M944 766 C944 738 976 736 978 762" fill="none" stroke="#8A6A2A" stroke-width="7"/>
<path d="M946 794 L976 794" stroke="#8A6A2A" stroke-width="6"/>
</g>
<path d="M1230 760 Q1310 776 1400 768" fill="none" stroke="#4A3122" stroke-width="8" stroke-linecap="round"/>
</g>
<g fill="#B9AF9A" opacity="0.65">
<circle cx="640" cy="400" r="5"/><circle cx="720" cy="340" r="4"/>
<circle cx="1180" cy="392" r="5"/><circle cx="1320" cy="452" r="4"/>
<circle cx="880" cy="300" r="3"/>
</g>
"""
    bokeh = (
        _glow(name, 1500, 250, 170, GOLD, 0.18)
        + _glow(name, 480, 520, 120, TAN, 0.12)
    )
    return _svg(name, {"sky": ("#3A2C24", "#1C1714"), "base": base,
                       "props": props, "bokeh": bokeh})


def documents_insert(name: str = "documents-insert") -> str:
    """Insert plate: the papers from the chest spread on a table."""
    base = f"""
<rect x="0" y="0" width="{WIDTH}" height="{HEIGHT}" fill="#5E4330"/>
<g stroke="#6E4F39" stroke-width="8" opacity="0.55">
<line x1="0" y1="200" x2="1920" y2="200"/>
<line x1="0" y1="430" x2="1920" y2="430"/>
<line x1="0" y1="700" x2="1920" y2="700"/>
<line x1="0" y1="960" x2="1920" y2="960"/>
</g>
<circle cx="1480" cy="180" r="260" fill="{LAMP}" fill-opacity="0.10"/>
<circle cx="1480" cy="180" r="150" fill="{LAMP}" fill-opacity="0.10"/>
"""
    props = f"""
<g transform="rotate(-6 760 560)">
<rect x="300" y="330" width="620" height="800" rx="4" fill="#F3EFE4"/>
<g fill="#B9AF9A" opacity="0.75">
<rect x="350" y="380" width="520" height="16" rx="4"/>
<rect x="350" y="420" width="470" height="12" rx="4"/>
<rect x="350" y="452" width="500" height="12" rx="4"/>
<rect x="350" y="484" width="430" height="12" rx="4"/>
<rect x="350" y="540" width="520" height="16" rx="4"/>
<rect x="350" y="580" width="490" height="12" rx="4"/>
<rect x="350" y="612" width="510" height="12" rx="4"/>
<rect x="350" y="644" width="380" height="12" rx="4"/>
<rect x="350" y="700" width="520" height="16" rx="4"/>
<rect x="350" y="740" width="460" height="12" rx="4"/>
<rect x="350" y="772" width="500" height="12" rx="4"/>
<rect x="350" y="804" width="320" height="12" rx="4"/>
</g>
<rect x="340" y="860" width="180" height="180" rx="90" fill="none" stroke="#8E2A2E" stroke-width="10" opacity="0.65"/>
<path d="M380 950 L420 990 L500 900" stroke="#8E2A2E" stroke-width="12" fill="none" opacity="0.55"/>
</g>
<g transform="rotate(8 1180 600)">
<rect x="1060" y="300" width="520" height="700" rx="4" fill="#EDE7D9"/>
<g fill="#B3A892" opacity="0.7">
<rect x="1100" y="350" width="430" height="14" rx="4"/>
<rect x="1100" y="386" width="380" height="10" rx="4"/>
<rect x="1100" y="414" width="410" height="10" rx="4"/>
<rect x="1100" y="442" width="350" height="10" rx="4"/>
</g>
<path d="M1100 520 L1490 520" stroke="#8E2A2E" stroke-width="8" opacity="0.7"/>
<rect x="1100" y="560" width="430" height="120" fill="#8E2A2E" fill-opacity="0.12"/>
<g fill="#B3A892" opacity="0.7">
<rect x="1120" y="590" width="380" height="10" rx="4"/>
<rect x="1120" y="618" width="340" height="10" rx="4"/>
<rect x="1120" y="646" width="360" height="10" rx="4"/>
</g>
<g fill="#B3A892" opacity="0.7">
<rect x="1100" y="740" width="400" height="10" rx="4"/>
<rect x="1100" y="768" width="330" height="10" rx="4"/>
</g>
<circle cx="1420" cy="900" r="54" fill="#8E2A2E" fill-opacity="0.75"/>
<circle cx="1420" cy="900" r="38" fill="#742C2A" fill-opacity="0.8"/>
</g>
<g transform="rotate(-14 620 930)">
<rect x="440" y="880" width="360" height="240" rx="6" fill="#E8E0CF"/>
<rect x="440" y="880" width="360" height="240" rx="6" fill="none" stroke="#C9BFA8" stroke-width="4"/>
<g fill="#A89C86" opacity="0.8">
<rect x="478" y="920" width="280" height="12" rx="4"/>
<rect x="478" y="950" width="240" height="10" rx="4"/>
<rect x="478" y="978" width="260" height="10" rx="4"/>
</g>
</g>
<rect x="930" y="790" width="26" height="240" rx="12" fill="#2A2523" transform="rotate(22 943 910)"/>
<ellipse cx="980" cy="1010" rx="64" ry="18" fill="#3A332F" opacity="0.5"/>
"""
    bokeh = (
        _glow(name, 1480, 200, 220, GOLD, 0.16)
        + _glow(name, 600, 300, 120, TAN, 0.10)
    )
    return _svg(name, {"sky": ("#7A5B41", "#3A2A1E"), "base": base,
                       "props": props, "bokeh": bokeh})




PLATES = {
    "village-rain-wide": village_rain,
    "tea-stall-wide": tea_stall,
    "study-desk-wide": study_desk,
    "dhaka-lobby-wide": dhaka_lobby,
    "press-room-wide": press_room,
    "living-room-wide": living_room,
    "street-night-wide": street_night,
    "ceremony-hall-wide": ceremony_hall,
    "bedroom-night-wide": bedroom_night,
    "hospital-corridor-wide": hospital_corridor,
    "hospital-cabin-wide": hospital_cabin,
    "old-chest-insert": old_chest_insert,
    "documents-insert": documents_insert,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Author the 16:9 plate library")
    parser.add_argument("--svg-only", action="store_true", help="skip PNG rendering")
    parser.add_argument("--only", default="", help="author one plate by name")
    args = parser.parse_args(argv)

    names = [args.only] if args.only else list(PLATES)
    failures = 0
    for name in names:
        maker = PLATES.get(name)
        if maker is None:
            raise SystemExit(f"unknown plate {name!r}; known: {sorted(PLATES)}")
        svg = maker(name)
        path = builder.write_svg(OUT_DIR / f"{name}.svg", svg)
        print(f"OUTPUT {lib.relative(path)}")
        if args.svg_only:
            continue
        try:
            png = builder.svg_to_png(path, OUT_DIR / f"{name}.png", width=WIDTH, height=HEIGHT)
        except lib.SkillError as exc:
            failures += 1
            print(f"WARN {name}: {exc}")
            continue
        print(f"OUTPUT {lib.relative(png)}")
    if failures:
        print(f"WARN {failures} plate(s) written as SVG only: no rasterizer")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
