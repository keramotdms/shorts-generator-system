#!/usr/bin/env python3
"""motion-graphic-designer: build the project's hero motion-graphic cards.

Reads the locked script, ``config/style-bible.json`` and the scene-to-plate map
written by ``scenery-designer``, then renders up to six full-frame 1080x1920
motion-graphic cards (chat, clock, result, law, stamp, counter) from a
deterministic SVG to PNG with the already-installed Microsoft Edge renderer.
The report it writes tells ``scenario-designer`` which scene cuts to which card.

Rules enforced here and re-checked by :func:`self_test`:

* one hero card every 2-3 scenes: at most six cards, the hook scene and the
  finale are skipped when the script is long enough, and the same card type is
  never used twice in a row;
* the hero text on a card is this project's own Bangla text - the longest
  number found in the narration (with its unit word) or the first clause of the
  narration - never a generic placeholder;
* every glyph is at least 64px (``caption.font_size``), every text block sits
  inside the 220/420/72 safe zone, and every text-on-fill pair reaches
  ``caption.min_contrast`` (4.5:1);
* every colour is a ``scene_palette`` entry, a ``caption``/``title`` colour from
  the style bible, or ``scenery_designer.blend()`` of two of them - the same
  choke point scenery-designer uses;
* Bangla text is drawn through ``@font-face`` with a font URL resolved relative
  to the SVG file. This machine has no Bangla font installed, so a plain
  ``font-family`` name silently falls back to empty boxes;
* SVG generation is pure and byte-identical between runs, and a card PNG render
  finishes inside ``MAX_RENDER_SECONDS``.

Stdlib only. No network, no installs.
"""

from __future__ import annotations

import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import scenery_designer as scenery
import skill_lib as lib
import svg_scene_builder as builder

SKILL = "motion-graphic-designer"
# Measured on this machine: a bare 1080x1920 Edge screenshot costs 2.9-3.7s and a
# card adds a font load, but desktop noise pushes single renders as high as 6.5s.
# scenery-designer already had to raise its 5s limit to 8s for the same reason.
MAX_RENDER_SECONDS = 8.0
WIDTH = builder.WIDTH
HEIGHT = builder.HEIGHT

# Fixed slots: contract paths may not contain placeholders, so every run fills
# exactly these six SVG/PNG pairs plus the report.
CARD_SLOTS = ("mg-01", "mg-02", "mg-03", "mg-04", "mg-05", "mg-06")
CARD_TYPES = ("chat-card", "clock-card", "result-card", "law-card",
              "stamp-card", "counter-card")
MAX_CARDS = len(CARD_SLOTS)
MIN_FONT_SIZE = 64
START_FONT_SIZE = 168
MAX_VALUE_CHARS = 40
LINE_RATIO = 1.25

# Bangla labels under the icon. The hero text comes from the script, the label
# only names what kind of card this is.
TYPE_LABELS = {
    "chat-card": "কথা হোক",
    "clock-card": "সময়ের হিসাব",
    "result-card": "ফলাফল",
    "law-card": "নিয়ম জানুন",
    "stamp-card": "সতর্কতা",
    "counter-card": "ধাপে ধাপে",
}

# Ordered keyword rules: the first hit wins, so a warning word beats a time
# word ("সতর্ক: ৭ দিনের মধ্যে" becomes a stamp card, not a clock card).
# Bare words that appear in almost every Bangla sentence (কর, ভুল) are left out
# on purpose - see docs/lessons.md.
TYPE_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("stamp-card", ("সতর্ক", "সাবধান", "ঝুঁকি", "বৈধ", "যাচাই", "প্রতারণা",
                    "scam", "warn", "careful", "risk", "verify")),
    ("law-card", ("আইন", "ট্যাক্স", "নিয়ম", "শর্ত", "সরকার", "ব্যাংক", "লাইসেন্স",
                  "সুদ", "law", "tax", "rule", "bank", "license")),
    ("clock-card", ("সময়", "দিন", "মাস", "বছর", "ঘণ্টা", "মিনিট", "দ্রুত", "জলদি",
                    "time", "days", "month", "year", "hour")),
    ("counter-card", ("ধাপ", "সংখ্যা", "তালিকা", "প্রথম", "দ্বিতীয়", "তৃতীয়",
                      "কতগুলো", "step", "list", "number", "top")),
    ("chat-card", ("চ্যাট", "মেসেজ", "প্রশ্ন", "উত্তর", "বলেন", "কথা", "মন্তব্য",
                   "chat", "message", "ask", "question")),
    ("result-card", ()),
)

# Unit words kept next to the hero number so "১২,৫০০" becomes "১২,৫০০ টাকা".
UNIT_WORDS = frozenset(
    "টাকা দিন দিনে মাস মাসে বছর বছরে ঘণ্টা ঘণ্টায় মিনিট মিনিটে সেকেন্ড জন পাতা "
    "কিস্তি শতাংশ পার্সেন্ট লিটার কেজি "
    "taka tk bdt day days month months year years hour hours minutes people percent".split()
)
NUMBER_RE = re.compile(r"[০-৯0-9][০-৯0-9,.\-/%]*")
CLAUSE_RE = re.compile(r"[।!?;:\u0964,\u002C]")
HEX_IN_ATTR = re.compile(r'(?:fill|stroke|stop-color)="(#[0-9A-F]{6})"')
BANGLA_DIGITS = "০১২৩৪৫৬৭৮৯"

_STYLE: dict[str, Any] = {}
_PROFILE_COLOURS: set[str] = set()


# --------------------------------------------------------------------------
# style context
# --------------------------------------------------------------------------


def load_style(bible: dict[str, Any]) -> dict[str, Any]:
    """Reload the style-bible profile and the scenery palette."""
    scenery.load_palette(bible)
    _STYLE.clear()
    _PROFILE_COLOURS.clear()

    profile_name = str(bible.get("style_profile", ""))
    profiles = bible.get("style_profiles", {})
    profile = profiles.get(profile_name) if isinstance(profiles, dict) else None
    if not isinstance(profile, dict):
        raise lib.SkillError(
            "config/style-bible.json has no style_profile entry - run project-memory first"
        )
    caption = profile.get("caption", {})
    title = profile.get("title", {})
    style = bible.get("style", {})

    for key in ("font_size", "min_contrast"):
        if not isinstance(caption.get(key), (int, float)):
            raise lib.SkillError(f"style-bible caption.{key} is missing - run project-memory")
    safe = caption.get("safe_zone", {})
    for key in ("top", "bottom", "side"):
        if not isinstance(safe.get(key), int):
            raise lib.SkillError(f"style-bible caption.safe_zone.{key} is missing")
    for key in ("text_color", "box_fill", "highlight_color"):
        if not str(caption.get(key, "")).startswith("#"):
            raise lib.SkillError(f"style-bible caption.{key} is missing - run project-memory")

    font_path = str(style.get("font_path") or "")
    fallback_path = str(style.get("fallback_font_path") or "")
    for label, value in (("font_path", font_path), ("fallback_font_path", fallback_path)):
        if not value or not (lib.ROOT / value).is_file():
            raise lib.SkillError(
                f"style-bible {label} is missing or not a file: {value!r} - "
                "Bangla text cannot be drawn without it"
            )

    _STYLE.update({
        "profile": profile_name,
        "font_size": int(caption["font_size"]),
        "min_contrast": float(caption["min_contrast"]),
        "safe_zone": {key: int(safe[key]) for key in ("top", "bottom", "side")},
        "text": str(caption["text_color"]).upper(),
        "box_fill": str(caption["box_fill"]).upper(),
        "accent": str(caption["highlight_color"]).upper(),
        "border": str(title.get("border_color", scenery.colour("warm_tan"))).upper(),
        "font_family": str(style.get("font") or "Noto Sans Bengali"),
        "font_path": font_path,
        "fallback_font_path": fallback_path,
        "language": "bn",
    })
    _PROFILE_COLOURS.update(
        {_STYLE["text"], _STYLE["box_fill"], _STYLE["accent"], _STYLE["border"]}
    )
    return dict(_STYLE)


def allowed_colours() -> set[str]:
    """Palette colours, blend() results and the style-bible text/accent colours."""
    return scenery.allowed_colours() | set(_PROFILE_COLOURS)


def style(key: str) -> Any:
    if not _STYLE:
        raise lib.SkillError("load_style() must run first")
    return _STYLE[key]


# --------------------------------------------------------------------------
# colour checks
# --------------------------------------------------------------------------


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio between two hex colours."""
    la, lb = scenery.luminance(a), scenery.luminance(b)
    high, low = max(la, lb), min(la, lb)
    return (high + 0.05) / (low + 0.05)


def readable_background(bg: str) -> str:
    """Darken or lighten a panel colour until every card text colour passes."""
    minimum = style("min_contrast")
    if min(contrast(style("text"), bg), contrast(style("accent"), bg)) >= minimum:
        return bg
    if bg not in scenery.allowed_colours():
        raise lib.SkillError(
            f"caption.box_fill {bg} is not a style-bible colour, so its contrast "
            "cannot be corrected - run project-memory instead of inventing a hex"
        )
    anchor = scenery.colour("night") if scenery.luminance(bg) > 0.5 else scenery.colour("cream")
    for step in range(1, 21):
        candidate = scenery.blend(bg, anchor, step / 20.0)
        if min(contrast(style("text"), candidate), contrast(style("accent"), candidate)) >= minimum:
            return candidate
    raise lib.SkillError(
        f"no panel colour derived from {bg} reaches {minimum}:1 against the style-bible text"
    )


# --------------------------------------------------------------------------
# text fitting (conservative advance estimate - no font metrics library here)
# --------------------------------------------------------------------------


def glyph_advance(character: str) -> float:
    """Advance width in em, deliberately rounded up so text never overflows."""
    if character.isspace():
        return 0.34
    code = ord(character)
    if 0x09E6 <= code <= 0x09EF or character.isdigit():
        return 0.60
    if 0x0980 <= code <= 0x09FF:
        # Bengali vowel signs and virama are combining marks: still charged
        # something, because overestimating only shrinks the hero text.
        return 0.40 if character in "ািীুূৃেৈোৌৗ়ঁংঃ" else 0.64
    if character.isupper():
        return 0.70
    if character.isalpha():
        return 0.58
    return 0.42


def estimate_width(text: str, size: int) -> float:
    return sum(glyph_advance(ch) for ch in text) * size * 1.05


def wrap_words(words: list[str], max_width: int, size: int) -> list[str]:
    """Greedy line wrap; a single word wider than the line is split by characters."""
    lines: list[str] = []
    current = ""
    for word in words:
        if estimate_width(word, size) > max_width:
            chunk = ""
            for ch in word:
                if chunk and estimate_width(chunk + ch, size) > max_width:
                    if current:
                        lines.append(current)
                        current = ""
                    lines.append(chunk)
                    chunk = ch
                else:
                    chunk += ch
            if current:
                lines.append(current)
                current = ""
            current = chunk
            continue
        candidate = word if not current else f"{current} {word}"
        if estimate_width(candidate, size) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def fit_text(text: str, max_width: int) -> tuple[list[str], int]:
    """Largest font size >= 64px that fits ``text`` in at most two lines."""
    words = [word for word in text.split() if word]
    if not words:
        raise lib.SkillError("motion-graphic-designer got an empty hero text")
    for size in range(START_FONT_SIZE, MIN_FONT_SIZE - 1, -8):
        lines = wrap_words(words, max_width, size)
        if 1 <= len(lines) <= 2 and all(estimate_width(line, size) <= max_width for line in lines):
            return lines, size
    # Even 64px cannot hold it: trim whole words, then characters.
    trimmed = list(words)
    while len(trimmed) > 1:
        trimmed.pop()
        lines = wrap_words(trimmed, max_width, MIN_FONT_SIZE)
        if len(lines) <= 2 and all(estimate_width(line, MIN_FONT_SIZE) <= max_width for line in lines):
            return lines, MIN_FONT_SIZE
    chars = list(text)
    while len(chars) > 1:
        chars.pop()
        candidate = "".join(chars).rstrip()
        lines = wrap_words(candidate.split(), max_width, MIN_FONT_SIZE)
        if len(lines) <= 2 and all(estimate_width(line, MIN_FONT_SIZE) <= max_width for line in lines):
            return lines + ["..."], MIN_FONT_SIZE
    raise lib.SkillError(f"cannot fit {text!r} into {max_width}px at {MIN_FONT_SIZE}px or larger")


# --------------------------------------------------------------------------
# script reading
# --------------------------------------------------------------------------


def clean(text: Any) -> str:
    return " ".join(str(text or "").split())


def scene_times(script: dict[str, Any]) -> list[tuple[float, float]]:
    """Start/end for every scene, from duration_sec or an even share of the total."""
    scenes = script.get("scenes") or []
    total = float(script.get("total_duration_sec") or 0)
    durations = [float(scene.get("duration_sec") or 0) for scene in scenes]
    if scenes and not any(durations) and total > 0:
        durations = [total / len(scenes)] * len(scenes)
    clock, out = 0.0, []
    for duration in durations:
        out.append((round(clock, 2), round(clock + duration, 2)))
        clock += duration
    return out


def scene_text(scene: dict[str, Any]) -> str:
    return clean(f"{scene.get('narration', '')} {scene.get('visual_prompt', '')}")


def match_type(text: str) -> str:
    lowered = text.lower()
    for card_type, words in TYPE_RULES:
        hit = next((word for word in words if word and word.lower() in lowered), None)
        if hit:
            return card_type
    return "result-card"


def next_type(chosen: str, previous: str | None) -> str:
    """Never repeat a card type back to back."""
    if chosen != previous:
        return chosen
    start = CARD_TYPES.index(chosen)
    for offset in range(1, len(CARD_TYPES)):
        candidate = CARD_TYPES[(start + offset) % len(CARD_TYPES)]
        if candidate != previous:
            return candidate
    return chosen


def hero_value(scene: dict[str, Any], script: dict[str, Any]) -> str:
    """The longest number in the narration (plus its unit), else the first clause."""
    text = clean(scene.get("narration") or scene.get("visual_prompt")
                 or script.get("title") or script.get("hook") or "")
    if not text:
        raise lib.SkillError("a scene has no narration, visual prompt or title to draw")

    best, span = "", (0, 0)
    for match in NUMBER_RE.finditer(text):
        if len(match.group()) > len(best):
            best, span = match.group(), match.span()
    if best:
        tail = text[span[1]:].strip()
        unit = tail.split(" ", 1)[0] if tail else ""
        if unit.rstrip("।.,;:!?") in UNIT_WORDS:
            return f"{best} {unit}"
        return best

    clause = next((part.strip() for part in CLAUSE_RE.split(text) if len(part.strip()) >= 3), "")
    return trim(clause or text, MAX_VALUE_CHARS)


def trim(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip() + "..."


def to_bangla_digits(value: int) -> str:
    return "".join(BANGLA_DIGITS[int(ch)] if ch.isdigit() else ch for ch in str(value))


# --------------------------------------------------------------------------
# card assignment
# --------------------------------------------------------------------------


def assign_cards(script: dict[str, Any], scenery_report: dict[str, Any]) -> list[dict[str, Any]]:
    """Fill the six fixed slots: hero scenes only, no repeated type in a row."""
    scenes = script.get("scenes") or []
    if not scenes:
        raise lib.SkillError("the script has no scenes - run script-writer first")

    plates = {plate.get("id"): plate for plate in scenery_report.get("plates", [])}
    scene_plate = {row.get("scene_number"): row.get("plate")
                   for row in scenery_report.get("scene_plates", [])}
    times = scene_times(script)

    # The hook scene and the finale carry the caption/lower-third, so a hero
    # graphic there would fight them. Six or more scenes are needed to skip both.
    indexed = list(enumerate(scenes))[1:-1] if len(scenes) >= MAX_CARDS else list(enumerate(scenes))
    count = len(indexed)
    cards: list[dict[str, Any]] = []
    previous: str | None = None

    for index, slot in enumerate(CARD_SLOTS):
        position = 0 if count == 1 else round(index * (count - 1) / (MAX_CARDS - 1))
        original, scene = indexed[position]
        number = int(scene.get("scene_number", original + 1))
        matched = match_type(scene_text(scene))
        chosen = next_type(matched, previous)
        previous = chosen

        plate = plates.get(scene_plate.get(number), {})
        mood = plate.get("mood", "warm")
        value = hero_value(scene, script)
        start, end = times[original] if original < len(times) else (0.0, 0.0)
        cards.append({
            "slot": slot,
            "card_type": chosen,
            "label": TYPE_LABELS[chosen],
            "value": value,
            "scene_number": number,
            "mood": mood,
            "match": "keyword" if chosen == matched else f"keyword shifted from {matched}",
            "start_sec": start,
            "end_sec": end,
        })
    return cards


# --------------------------------------------------------------------------
# SVG assembly
# --------------------------------------------------------------------------


def font_style_block(svg_dir: Path) -> str:
    """@font-face rules with URLs relative to the SVG file.

    No Bangla font is installed on this machine, so ``font-family="Noto Sans
    Bengali"`` alone renders empty boxes. A URL relative to the SVG resolves on
    any clone of the repo; an absolute one would not.
    """
    faces = []
    for family, relative in (("NotoBengali", style("font_path")),
                             ("HindSiliguri", style("fallback_font_path"))):
        url = os.path.relpath(lib.ROOT / relative, svg_dir).replace(os.sep, "/")
        target = Path(os.path.normpath(Path(svg_dir) / url))
        if not target.is_file():
            raise lib.SkillError(f"@font-face URL {url} does not resolve to a font file")
        faces.append(f'@font-face{{font-family:"{family}";src:url("{url}");}}')
    return "<style>" + "".join(faces) + "</style>"


def layout() -> dict[str, Any]:
    """Panel geometry, all derived from the style bible's safe zone."""
    safe = style("safe_zone")
    panel_x = safe["side"]
    panel_w = WIDTH - 2 * panel_x
    panel_top = safe["top"] + 250
    panel_bottom = HEIGHT - safe["bottom"] - 90
    if panel_bottom - panel_top < 600:
        raise lib.SkillError(f"safe zone {safe} leaves no room for a card panel")
    return {
        "x": panel_x,
        "y": panel_top,
        "w": panel_w,
        "h": panel_bottom - panel_top,
        "text_w": panel_w - 120,
        "icon_cy": panel_top + 150,
        "label_y": panel_top + 310,
        "value_top": panel_top + 370,
        "value_bottom": panel_bottom - 110,
        "scene_y": panel_bottom - 40,
        "safe": safe,
    }


def _rect(x: float, y: float, w: float, h: float, fill: str, rx: int = 0, extra: str = "") -> str:
    radius = f' rx="{rx}"' if rx else ""
    tail = f" {extra}" if extra else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}"{radius} fill="{fill}"{tail}/>'


def _line(x1: float, y1: float, x2: float, y2: float, stroke: str, width: int) -> str:
    return (f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" '
            f'stroke-width="{width}" stroke-linecap="round"/>')


def backdrop_layer(card: dict[str, Any]) -> str:
    """Full-frame backdrop in the scene's mood, taken from the scenery plate."""
    if card["mood"] == "night":
        top = scenery.blend(scenery.colour("night"), scenery.colour("teal_grey"), 0.35)
        bottom = scenery.blend(scenery.colour("night"), scenery.colour("maroon"), 0.35)
    else:
        top = scenery.blend(scenery.colour("cream"), scenery.colour("warm_tan"), 0.30)
        bottom = scenery.blend(scenery.colour("warm_tan"), scenery.colour("brown_dark"), 0.50)
    accent = scenery.blend(scenery.colour("warm_tan"), scenery.colour("cream"), 0.45)
    parts = [
        '<linearGradient id="mg-sky" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="{top}"/>'
        f'<stop offset="1" stop-color="{bottom}"/>'
        "</linearGradient>",
        '<radialGradient id="mg-vig" cx="0.5" cy="0.45" r="0.85">'
        f'<stop offset="0.35" stop-color="{scenery.colour("night")}" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="{scenery.colour("night")}" stop-opacity="0.55"/>'
        "</radialGradient>",
        _rect(0, 0, WIDTH, HEIGHT, "url(#mg-sky)"),
    ]
    for cx, cy, radius in ((150, 300, 90), (930, 420, 64), (240, 1560, 76),
                           (880, 1660, 110), (540, 250, 52), (120, 980, 44)):
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="{radius}" fill="{accent}" '
                     'fill-opacity="0.16"/>')
    parts.append(_rect(0, 0, WIDTH, HEIGHT, "url(#mg-vig)"))
    return '<g id="mg-backdrop">' + "".join(parts) + "</g>"


def icon_shapes(card: dict[str, Any], accent: str) -> str:
    """A 128px mark that names the card type without any words."""
    kind = card["card_type"]
    cx, cy = WIDTH // 2, card["_layout"]["icon_cy"]
    if kind == "clock-card":
        return (
            f'<circle cx="{cx}" cy="{cy}" r="62" fill="none" stroke="{accent}" stroke-width="8"/>'
            + _line(cx, cy, cx, cy - 42, accent, 8) + _line(cx, cy, cx + 34, cy + 8, accent, 8)
        )
    if kind == "chat-card":
        return (
            _rect(cx - 78, cy - 52, 128, 82, accent, 24)
            + _poly([(cx - 74, cy + 30), (cx - 34, cy + 30), (cx - 74, cy + 62)], accent)
            + _rect(cx + 6, cy + 4, 74, 52, accent, 18, 'fill-opacity="0.55"')
        )
    if kind == "result-card":
        return "".join(
            _rect(cx - 66 + index * 46, cy + 46 - height, 34, height, accent, 8)
            for index, height in enumerate((48, 86, 124))
        )
    if kind == "law-card":
        return (
            _rect(cx - 56, cy - 66, 112, 132, "none", 12,
                  f'stroke="{accent}" stroke-width="7"')
            + _rect(cx - 38, cy - 42, 76, 9, accent, 4)
            + _rect(cx - 38, cy - 18, 76, 9, accent, 4)
            + _rect(cx - 38, cy + 6, 48, 9, accent, 4)
            + f'<circle cx="{cx + 30}" cy="{cy + 44}" r="22" fill="{accent}"/>'
        )
    if kind == "stamp-card":
        return (
            f'<circle cx="{cx}" cy="{cy}" r="64" fill="none" stroke="{accent}" stroke-width="10"/>'
            + f'<path d="M{cx - 34} {cy} L{cx - 8} {cy + 28} L{cx + 38} {cy - 30}" '
              f'fill="none" stroke="{accent}" stroke-width="13" stroke-linecap="round" '
              'stroke-linejoin="round"/>'
        )
    # counter-card
    return "".join(
        f'<circle cx="{cx - 76 + index * 76}" cy="{cy}" r="30" fill="{accent}"'
        + ("" if index == 0 else ' fill-opacity="0.35"') + "/>"
        for index in range(3)
    )


def _poly(points: list[tuple[int, int]], fill: str) -> str:
    packed = " ".join(f"{x},{y}" for x, y in points)
    return f'<polygon points="{packed}" fill="{fill}"/>'


def card_layer(card: dict[str, Any]) -> str:
    box = readable_background(style("box_fill"))
    accent, border = style("accent"), style("border")
    geo = card["_layout"]
    parts = [
        _rect(geo["x"] + 8, geo["y"] + 12, geo["w"], geo["h"], scenery.colour("night"), 40,
              'fill-opacity="0.45"'),
        _rect(geo["x"], geo["y"], geo["w"], geo["h"], box, 40,
              f'stroke="{border}" stroke-width="4"'),
        _rect(geo["x"], geo["y"], geo["w"], 14, accent, 7),
        icon_shapes(card, accent),
    ]
    return '<g id="mg-card">' + "".join(parts) + "</g>"


def text_layer(card: dict[str, Any]) -> str:
    geo = card["_layout"]
    accent, text_colour = style("accent"), style("text")
    family = 'font-family="NotoBengali, HindSiliguri, sans-serif"'
    size = card["font_size"]
    line_height = round(size * LINE_RATIO)

    block_height = line_height * len(card["lines"])
    top = geo["value_top"] + max(0, (geo["value_bottom"] - geo["value_top"] - block_height) / 2)
    first_baseline = round(top + size * 0.78)
    baselines = [round(first_baseline + index * line_height) for index in range(len(card["lines"]))]

    parts = [
        f'<text x="{WIDTH // 2}" y="{geo["label_y"]}" {family} font-size="{MIN_FONT_SIZE}" '
        f'fill="{accent}" text-anchor="middle">{escape(card["label"])}</text>',
    ]
    for line, baseline in zip(card["lines"], baselines):
        parts.append(
            f'<text x="{WIDTH // 2}" y="{baseline}" {family} font-size="{size}" '
            f'fill="{text_colour}" text-anchor="middle">{escape(line)}</text>'
        )
    parts.append(
        f'<text x="{WIDTH // 2}" y="{geo["scene_y"]}" {family} font-size="{MIN_FONT_SIZE}" '
        f'fill="{text_colour}" text-anchor="middle">'
        f'{escape("সিন " + to_bangla_digits(card["scene_number"]))}</text>'
    )
    card["_baselines"] = baselines
    return '<g id="mg-text">' + "".join(parts) + "</g>"


def build_card(card: dict[str, Any], svg_dir: Path) -> str:
    """Deterministic 1080x1920 SVG for one hero card."""
    card["_layout"] = layout()
    box = readable_background(style("box_fill"))
    card["_fill"] = box
    card["lines"], card["font_size"] = fit_text(card["value"], card["_layout"]["text_w"])
    content = (
        font_style_block(svg_dir)
        + backdrop_layer(card)
        + card_layer(card)
        + text_layer(card)
    )
    svg = builder.wrap_svg(content)
    card["contrast"] = {
        "value": round(contrast(style("text"), box), 2),
        "label": round(contrast(style("accent"), box), 2),
        "scene": round(contrast(style("text"), box), 2),
    }
    card["backdrop"] = "night" if card["mood"] == "night" else "warm"
    return svg


# --------------------------------------------------------------------------
# run / self-test
# --------------------------------------------------------------------------


def motion_dir() -> Path:
    return lib.stage(5, "motion")


def run() -> None:
    bible = lib.load_style_bible()
    load_style(bible)

    script_path = lib.stage(2, "latest_script.json")
    script = lib.read_json(script_path)
    scenery_path = lib.stage(5, "scenery-designer.json")
    scenery_report = lib.read_json(scenery_path)

    cards = assign_cards(script, scenery_report)
    target = motion_dir()
    for index, card in enumerate(cards):
        svg_path = target / f'{card["slot"]}.svg'
        builder.write_svg(svg_path, build_card(card, target))
        png_path = builder.svg_to_png(svg_path, svg_path.with_suffix(".png"))
        lib.ok(SKILL, f'{card["slot"]} {card["card_type"]} for scene {card["scene_number"]} '
                      f'({card["font_size"]}px, contrast {card["contrast"]["value"]}:1)',
               svg_path)
        print(f"OUTPUT {lib.relative(png_path)}")

    report = build_report(script, scenery_report, cards, script_path, scenery_path)
    report_path = lib.stage(5, "motion-graphic-designer.json")
    lib.write_json(report_path, report)
    lib.validate_schema("plan", report_path)
    lib.ok(SKILL, f"{len(cards)} hero cards over {len(script.get('scenes', []))} scenes "
                  f"-> {lib.relative(report_path)}")


def build_report(script: dict[str, Any], scenery_report: dict[str, Any],
                 cards: list[dict[str, Any]], script_path: Path,
                 scenery_path: Path) -> dict[str, Any]:
    scenes = len(script.get("scenes", []))
    return {
        "status": "PASS",
        "skill": SKILL,
        "project": lib.project_name(),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "language": str(script.get("language", "bn")),
        "items": [
            {
                "id": index + 1,
                "action": f'cut to {card["slot"]} ({card["card_type"]}) in scene '
                          f'{card["scene_number"]}: {card["label"]} / {card["value"]}',
                "reason": f'{card["mood"]} backdrop, type "{card["card_type"]}" from '
                          f'keyword/default match on scene narration',
                "start_sec": card["start_sec"],
                "end_sec": card["end_sec"],
            }
            for index, card in enumerate(cards)
        ],
        "constraints": [
            f"at most {MAX_CARDS} hero cards, one every 2-3 scenes, hook and finale skipped "
            f"when the script has {MAX_CARDS} or more scenes",
            f"every glyph >= {MIN_FONT_SIZE}px inside the "
            f'{style("safe_zone")["top"]}/{style("safe_zone")["bottom"]}/'
            f'{style("safe_zone")["side"]} safe zone at contrast >= '
            f'{style("min_contrast")}:1',
            "Bangla glyphs load through @font-face from assets/fonts/, because this machine "
            "has no system Bangla font",
        ],
        "summary": f"{len(cards)} hero motion-graphic cards "
                   f'({", ".join(card["card_type"] for card in cards)}) assigned to scenes '
                   f'{", ".join(str(card["scene_number"]) for card in cards)} and rendered at '
                   f"{WIDTH}x{HEIGHT} from the {style('profile')} palette.",
        "style_profile": style("profile"),
        "rules": {
            "card_types": list(CARD_TYPES),
            "slots": list(CARD_SLOTS),
            "max_cards": MAX_CARDS,
            "min_font_size": MIN_FONT_SIZE,
            "min_contrast": style("min_contrast"),
            "safe_zone": dict(style("safe_zone")),
            "resolution": [WIDTH, HEIGHT],
        },
        "cards": [
            {
                "slot": card["slot"],
                "card_type": card["card_type"],
                "scene_number": card["scene_number"],
                "mood": card["mood"],
                "label": card["label"],
                "value": card["value"],
                "font_size": card["font_size"],
                "lines": card["lines"],
                "contrast": card["contrast"],
                "svg": f'projects/{lib.project_name()}/05-scene/motion/{card["slot"]}.svg',
                "png": f'projects/{lib.project_name()}/05-scene/motion/{card["slot"]}.png',
            }
            for card in cards
        ],
        "script": {
            "path": lib.relative(script_path),
            "scene_count": scenes,
            "total_duration_sec": script.get("total_duration_sec"),
        },
        "scenery": {"path": lib.relative(scenery_path),
                    "plates": len(scenery_report.get("plates", []))},
        "counts": {"cards": len(cards), "scenes": scenes},
    }


def self_test() -> int:
    bible = lib.load_style_bible()
    style_info = load_style(bible)
    safe = style_info["safe_zone"]
    minimum = style_info["min_contrast"]
    print(f"PASS {SKILL}: {style_info['profile']} style bible loaded "
          f"(font {style_info['font_size']}px, contrast {minimum}:1, safe zone {safe})")

    fixture_script = lib.read_json(lib.ROOT / "tests" / "fixtures" / "latest_script.json")
    scenery_report = {
        "plates": [{"id": "study-desk", "mood": "warm"},
                   {"id": "street-night", "mood": "night"}],
        "scene_plates": [{"scene_number": 1, "plate": "study-desk"}],
    }
    cards = assign_cards(fixture_script, scenery_report)
    assert [card["slot"] for card in cards] == list(CARD_SLOTS), cards
    assert all(card["value"] for card in cards)
    fixture_types = [card["card_type"] for card in cards]
    assert all(a != b for a, b in zip(fixture_types, fixture_types[1:])), fixture_types
    print(f"PASS {SKILL}: 6 slots filled from {len(fixture_script['scenes'])} fixture scene(s), "
          f"types {fixture_types}")

    # A realistic 9-scene script: hook and finale skipped, no repeated type in a row.
    scenes = []
    narration = [
        "শুরু করুন আজই", "প্রথম ধাপ: একটি ছোট আইডি বানানো", "আইন অনুযায়ী কর দিতে হবে",
        "মাসে ৫০০০ টাকা সাশ্রয়", "সতর্ক থাকুন, এটি প্রতারণা", "১৫ দিনে ফলাফল আসবে",
        "৯০ শতাংশ মানুষ ভুল করে", "দ্রুত সিদ্ধান্ত নিন", "শেষ কথা: ভালো থাকুন",
    ]
    for number, line in enumerate(narration, 1):
        scenes.append({"scene_number": number, "narration": line,
                       "visual_prompt": f"scene {number} illustration", "duration_sec": 5})
    long_script = {"language": "bn", "title": "Nine scene script", "hook": "শুরু",
                   "total_duration_sec": 45, "scenes": scenes}
    long_report = {
        "plates": [{"id": "study-desk", "mood": "warm"}, {"id": "street-night", "mood": "night"}],
        "scene_plates": [{"scene_number": number, "plate": "study-desk" if number % 2 else "street-night"}
                         for number in range(1, 10)],
    }
    picked = assign_cards(long_script, long_report)
    assert [card["scene_number"] for card in picked] == [2, 3, 4, 6, 7, 8], picked
    types = [card["card_type"] for card in picked]
    assert all(a != b for a, b in zip(types, types[1:])), types
    assert picked[2]["card_type"] == "clock-card", picked[2]
    assert picked[4]["card_type"] == "law-card", picked[4]
    assert picked[2]["value"] == "৫০০০ টাকা", picked[2]["value"]
    assert picked[3]["value"] == "১৫ দিনে", picked[3]["value"]
    print(f"PASS {SKILL}: hook/finale skipped, types {types} never repeat in a row")

    target = lib.ROOT / ".tmp" / "self-test" / SKILL
    target.mkdir(parents=True, exist_ok=True)
    real_dir = motion_dir()
    svg_texts = [build_card(card, real_dir) for card in cards]
    rebuilt = [build_card(card, real_dir) for card in cards]
    assert svg_texts == rebuilt, "card SVG is not deterministic"
    print(f"PASS {SKILL}: 6 card SVGs are byte-identical between two builds")

    for card, svg in zip(cards, svg_texts):
        assert card["font_size"] >= MIN_FONT_SIZE, (card["slot"], card["font_size"])
        geo = card["_layout"]
        assert geo["y"] >= safe["top"] and geo["y"] + geo["h"] <= HEIGHT - safe["bottom"], geo
        assert geo["x"] >= safe["side"] and geo["x"] + geo["w"] <= WIDTH - safe["side"], geo
        for baseline in card["_baselines"]:
            assert safe["top"] <= baseline <= HEIGHT - safe["bottom"], (card["slot"], baseline)
        assert min(card["contrast"].values()) >= minimum, (card["slot"], card["contrast"])
        used = set(HEX_IN_ATTR.findall(svg))
        stray = sorted(used - allowed_colours())
        assert not stray, (card["slot"], stray)
        assert '@font-face' in svg and 'url("' in svg, card["slot"]
        for group in ("mg-backdrop", "mg-card", "mg-text"):
            assert f'id="{group}"' in svg, (card["slot"], group)
        assert len(svg) < 200_000, card["slot"]
    print(f"PASS {SKILL}: all text >= {MIN_FONT_SIZE}px inside the safe zone, "
          f"contrast >= {minimum}:1, style-bible colours only (no hardcoded hex)")

    # The font URL must resolve from a real output folder, not just from cwd.
    probe_url = os.path.relpath(lib.ROOT / style_info["font_path"],
                                real_dir).replace(os.sep, "/")
    assert Path(os.path.normpath(real_dir / probe_url)).is_file(), probe_url
    print(f"PASS {SKILL}: @font-face resolves from {lib.relative(real_dir)}/ ({probe_url})")

    report = build_report(fixture_script, scenery_report, cards,
                          lib.ROOT / "tests" / "fixtures" / "latest_script.json",
                          real_dir / "scenery-designer.json")
    import schema_validator
    errors = schema_validator.validate(report, schema_validator.load_schema("plan"))
    assert not errors, errors
    assert len(report["constraints"]) >= 2 and len(report["items"]) == 6
    print(f"PASS {SKILL}: report passes the plan schema "
          f"({len(report['items'])} items, {len(report['constraints'])} constraints)")

    first_svg = target / "mg-01.svg"
    second_svg = target / "mg-01-02.svg"
    builder.write_svg(first_svg, build_card(cards[0], target))
    builder.write_svg(second_svg, build_card(cards[0], target))
    assert first_svg.read_bytes() == second_svg.read_bytes(), "SVG write is not deterministic"

    # Warm Edge before the measured render: a cold launch alone costs ~3s here.
    start = time.perf_counter()
    first_png = builder.svg_to_png(first_svg, target / "mg-01.png")
    cold_elapsed = time.perf_counter() - start
    start = time.perf_counter()
    second_png = builder.svg_to_png(second_svg, target / "mg-01-02.png")
    elapsed = time.perf_counter() - start
    assert elapsed < MAX_RENDER_SECONDS, elapsed
    assert builder.png_size(first_png) == (WIDTH, HEIGHT), builder.png_size(first_png)
    assert first_png.read_bytes() == second_png.read_bytes(), "PNG render is not deterministic"
    print(f"PASS {SKILL}: mg-01 PNG is {WIDTH}x{HEIGHT}, byte-identical, rendered in "
          f"{elapsed:.2f}s (limit {MAX_RENDER_SECONDS:.0f}s; cold first render "
          f"{cold_elapsed:.2f}s)")

    # Proof that Bangla really came from the embedded font: point @font-face at a
    # missing file and the pixels must change. If they do not, the text was drawn
    # with a fallback and would render as empty boxes.
    broken = re.sub(r'url\("[^"]*NotoSansBengali-Variable\.ttf"\)',
                    'url("does-not-exist.ttf")', first_svg.read_text(encoding="utf-8"), count=1)
    assert "does-not-exist.ttf" in broken
    broken_svg = target / "mg-01-nofont.svg"
    builder.write_svg(broken_svg, broken)
    broken_png = builder.svg_to_png(broken_svg, target / "mg-01-nofont.png")
    assert broken_png.read_bytes() != first_png.read_bytes(), (
        "the embedded Bangla font did not change the pixels - text would render as boxes"
    )
    print(f"PASS {SKILL}: embedded @font-face changes the pixels (no system Bangla font needed)")

    print(f"PASS {SKILL}: motion-graphic-designer self-test complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(self_test())
