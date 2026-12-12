#!/usr/bin/env python3
"""Group word timings into caption phrases and write the ASS file to burn.

Word-level timings come from `03-voice/captions.json`. Burning one word at a
time flickers (about four captions a second), so this module groups words into
short phrases and turns each phrase into ASS dialogue lines that highlight the
word being spoken.

Every number comes from the style profile's `captions` block: font size as a
fraction of the frame height, the phrase length limits, the safe-zone margins
and the highlight colour. Nothing is hardcoded for 1080x1920.

ASS is used instead of SRT because libass lays SRT out on a 288-line virtual
canvas: `FontSize=44` on a 1920 px frame becomes about 293 real pixels and
`MarginV=220` jumps to the top of the screen. An ASS file carries
`PlayResX`/`PlayResY`, so font size and margins are real pixels.
"""

from __future__ import annotations

import colorsys
from typing import Any

# Fallbacks used only when a profile omits an optional key.
DEFAULT_FONT_SIZE_PCT = 0.048
DEFAULT_PHRASE_MAX_CHARS = 18
DEFAULT_GAP_BREAK_SEC = 0.45


def _caption_block(profile: dict[str, Any]) -> dict[str, Any]:
    block = profile.get("captions")
    if not isinstance(block, dict):
        raise ValueError("style profile has no captions block")
    return block


def style_numbers(profile: dict[str, Any], height: int, width: int) -> dict[str, int]:
    """Font size, outline and margins in real pixels for this frame size.

    The safe-zone fractions are what actually place the captions, so the same
    profile lands at the same relative spot on a 1080x1920 Short and on a
    1920x1080 long-form frame. The absolute ``side``/``bottom`` pixels stay in
    the profile as the 9:16 reference values and are only used when a profile
    predates the fractions.
    """
    block = _caption_block(profile)
    zone = block.get("safe_zone") or {}
    font_px = round(height * float(block.get("font_size_pct", DEFAULT_FONT_SIZE_PCT)))
    if font_px < 8:
        raise ValueError(f"caption font size {font_px}px is too small to read")
    side_pct = zone.get("side_pct")
    bottom_pct = zone.get("bottom_pct")
    side = (
        round(width * float(side_pct))
        if side_pct is not None
        else int(zone.get("side", round(width * 0.0667)))
    )
    bottom = (
        round(height * float(bottom_pct))
        if bottom_pct is not None
        else int(zone.get("bottom", round(height * 0.219)))
    )
    outline = max(2, round(font_px * float(block.get("outline_pct", 0.05))))
    return {
        "font_px": font_px,
        "outline": outline,
        "margin_lr": side,
        "margin_v": bottom,
    }


def usable_width(profile: dict[str, Any], width: int) -> int:
    numbers = style_numbers(profile, 1920, width)
    return width - 2 * numbers["margin_lr"]


def group_words(
    words: list[dict[str, Any]], profile: dict[str, Any]
) -> list[list[dict[str, Any]]]:
    """Split word events into phrases of `words_per_caption` within one scene.

    A phrase ends at the word limit, at the character limit, at the end of a
    scene (the cut would otherwise put one caption across two pictures) or at a
    pause longer than `phrase_gap_break_sec` (0.45 s today). A single long word
    is its own phrase: the character limit wins over the minimum word count.
    """
    block = _caption_block(profile)
    limits = block.get("words_per_caption") or [2, 5]
    min_words, max_words = int(limits[0]), int(limits[1])
    max_chars = int(block.get("phrase_max_chars", DEFAULT_PHRASE_MAX_CHARS))
    gap_break = float(block.get("phrase_gap_break_sec", DEFAULT_GAP_BREAK_SEC))

    def width(items: list[dict[str, Any]]) -> int:
        return len(" ".join(item["text"] for item in items))

    phrases: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    for word in words:
        text = str(word.get("text", "")).strip()
        if not text:
            continue
        item = {**word, "text": text}
        if current:
            previous = current[-1]
            full = len(current) >= max_words
            same_scene = item.get("scene_number") == previous.get("scene_number")
            no_pause = float(item["start"]) - float(previous["end"]) <= gap_break
            too_long = width(current + [item]) > max_chars
            if full or too_long or not same_scene or not no_pause:
                phrases.append(current)
                current = []
        current.append(item)
    if current:
        phrases.append(current)

    # A trailing one-word phrase looks odd; borrow a word from before it.
    if len(phrases) > 1 and len(phrases[-1]) < min_words:
        spare = len(phrases[-2]) - min_words
        if spare > 0:
            moved = phrases[-2][-spare:]
            if width(moved + phrases[-1]) <= max_chars:
                del phrases[-2][-spare:]
                phrases[-1] = moved + phrases[-1]
    return phrases


def ass_time(seconds: float) -> str:
    """ASS timestamps look like 0:00:12.34 (centiseconds, one digit hour)."""
    total = max(0, int(round(float(seconds) * 100)))
    hours, rest = divmod(total, 360_000)
    minutes, rest = divmod(rest, 6_000)
    secs, centis = divmod(rest, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def _hex_to_ass(value: str, alpha: int = 0) -> str:
    """#RRGGBB -> &HAABBGGRR, the byte order libass expects."""
    text = value.lstrip("#")
    if len(text) != 6:
        raise ValueError(f"{value} is not a #RRGGBB colour")
    red, green, blue = text[0:2], text[2:4], text[4:6]
    return f"&H{alpha:02X}{blue}{green}{red}"


def _readable_colour(value: str) -> str:
    """Keep the profile's highlight colour readable on a dark frame.

    A brand colour is used as-is when it is bright enough; otherwise it is
    lightened while keeping its hue, so the highlight never disappears into the
    background.
    """
    text = value.lstrip("#")
    red, green, blue = (int(text[i : i + 2], 16) / 255 for i in (0, 2, 4))
    hue, light, saturation = colorsys.rgb_to_hls(red, green, blue)
    if light < 0.55:
        light = 0.66
        saturation = max(saturation, 0.6)
        red, green, blue = colorsys.hls_to_rgb(hue, light, saturation)
    return "#{:02X}{:02X}{:02X}".format(
        round(red * 255), round(green * 255), round(blue * 255)
    )


def build_ass(phrases: list[list[dict[str, Any]]], profile: dict[str, Any],
              width: int, height: int, font_name: str) -> str:
    """One Dialogue line per spoken word, so the active word is highlighted."""
    block = _caption_block(profile)
    numbers = style_numbers(profile, height, width)
    base = _hex_to_ass(str(block.get("text_color", "#FFFFFF")))
    colours = block.get("highlight_colors") or ["#F2C14E"]
    highlight = _hex_to_ass(_readable_colour(str(colours[0])))
    fade = list(block.get("fade_frames") or [0, 0])
    fade_in_ms = max(0, round(int(fade[0]) / 30 * 1000)) if int(fade[0]) else 0
    fade_out_ms = (
        max(0, round(int(fade[1]) / 30 * 1000))
        if len(fade) > 1 and int(fade[1]) else 0
    )

    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {width}",
        f"PlayResY: {height}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding",
        f"Style: Cap,{font_name},{numbers['font_px']},{base},&H000000FF,"
        f"&H00141414,&H96000000,-1,0,0,0,100,100,0,0,1,{numbers['outline']},"
        f"0,2,{numbers['margin_lr']},{numbers['margin_lr']},{numbers['margin_v']},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]

    for phrase in phrases:
        start_of = [float(item["start"]) for item in phrase]
        end_of = [float(item["end"]) for item in phrase]
        ends = start_of[1:] + [end_of[-1]]
        for index, item in enumerate(phrase):
            begin = start_of[index]
            finish = max(ends[index], begin + 0.08)
            parts = []
            for position, other in enumerate(phrase):
                if position == index:
                    parts.append(f"{{\\c{highlight}&}}{other['text']}{{\\c{base}&}}")
                else:
                    parts.append(other["text"])
            text = " ".join(parts)
            # Fade only the phrase, never each word: word lines touch end-to-start,
            # so a per-word fade leaves a transparent frame at every boundary.
            fade_in = fade_in_ms if index == 0 else 0
            fade_out = fade_out_ms if index == len(phrase) - 1 else 0
            effect = (
                f"{{\\fad({fade_in},{fade_out})}}" if fade_in or fade_out else ""
            )
            lines.append(
                f"Dialogue: 0,{ass_time(begin)},{ass_time(finish)},Cap,,0,0,0,,{effect}{text}"
            )
    return "\n".join(lines) + "\n"


def phrase_texts(phrases: list[list[dict[str, Any]]]) -> list[str]:
    return [" ".join(item["text"] for item in phrase) for phrase in phrases]


def longest_phrase(phrases: list[list[dict[str, Any]]]) -> str:
    return max(phrase_texts(phrases), key=len, default="")
