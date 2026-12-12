#!/usr/bin/env python3
"""Regression tests for scripts/caption_layout.py.

Pure Python: no FFmpeg, no fonts. They pin the numbers libass receives and the
grouping rules that keep one caption on one picture.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import caption_layout as cl  # noqa: E402
import schema_validator  # noqa: E402

PROFILE_PATH = ROOT / "config" / "style-profiles" / "explainer-limited.json"


def profile() -> dict:
    return json.loads(PROFILE_PATH.read_text(encoding="utf-8"))


def word(text: str, start: float, end: float, scene: int = 1) -> dict:
    return {"text": text, "start": start, "end": end, "scene_number": scene}


def chain(words: list[str], gap: float = 0.012, scene: int = 1) -> list[dict]:
    """Every word after the first starts `gap` after the previous one ends."""
    events, cursor = [], 0.0
    for text in words:
        end = cursor + 0.3
        events.append(word(text, round(cursor, 3), round(end, 3), scene))
        cursor = end + gap
    return events


def test_phrase_length_follows_the_profile() -> None:
    data = profile()
    _, high = data["captions"]["words_per_caption"]
    words = chain([f"শব্দ{i}" for i in range(12)])
    phrases = cl.group_words(words, data)
    for phrase in phrases:
        assert len(phrase) <= high, [len(p) for p in phrases]
        assert len(" ".join(i["text"] for i in phrase)) <= data["captions"]["phrase_max_chars"]
    assert sum(len(p) for p in phrases) == 12
    assert [i["text"] for p in phrases for i in p] == [i["text"] for i in words]


def test_short_tail_phrase_borrows_a_word() -> None:
    data = profile()
    phrases = cl.group_words(chain(["ক", "খ", "গ", "ঘ", "ঙ", "চ"]), data)
    assert [len(p) for p in phrases] == [2, 4], [len(p) for p in phrases]


def test_phrase_breaks_at_a_character_limit() -> None:
    data = profile()
    limit = data["captions"]["phrase_max_chars"]
    phrases = cl.group_words(chain(["ক" * 9, "খ" * 9, "গ" * 9]), data)
    for phrase in phrases:
        assert len(" ".join(item["text"] for item in phrase)) <= limit, phrase
    assert [len(p) for p in phrases] == [1, 1, 1], [len(p) for p in phrases]


def test_phrase_breaks_at_a_scene_cut() -> None:
    data = profile()
    words = chain([f"শব্দ{i}" for i in range(4)], scene=1)
    words += chain([f"পরে{i}" for i in range(4)], scene=2)
    for offset in range(4, 8):
        words[offset]["start"] += 10
        words[offset]["end"] += 10
    phrases = cl.group_words(words, data)
    for phrase in phrases:
        scenes = {item["scene_number"] for item in phrase}
        assert len(scenes) == 1, phrase


def test_phrase_breaks_at_a_pause() -> None:
    data = profile()
    pause = data["captions"]["phrase_gap_break_sec"] + 0.4
    words = chain(["এক", "দুই"]) + chain(["তিন", "চার"], gap=pause)
    phrases = cl.group_words(words, data)
    assert [[item["text"] for item in p] for p in phrases] == [["এক", "দুই"], ["তিন", "চার"]]


def test_font_size_is_real_pixels() -> None:
    data = profile()
    shorts = cl.style_numbers(data, 1920, 1080)
    long = cl.style_numbers(data, 1080, 1920)
    assert shorts["font_px"] == round(1920 * data["captions"]["font_size_pct"]), shorts
    assert long["font_px"] == round(1080 * data["captions"]["font_size_pct"]), long
    assert shorts["font_px"] > long["font_px"]
    assert shorts["margin_v"] == data["captions"]["safe_zone"]["bottom"]


def test_safe_zone_is_a_fraction_of_the_frame() -> None:
    """The caption band must sit at the same relative spot on both aspects."""
    data = profile()
    zone = data["captions"]["safe_zone"]
    tall = cl.style_numbers(data, 1920, 1080)
    wide = cl.style_numbers(data, 1080, 1920)
    assert abs(tall["margin_v"] / 1920 - zone["bottom_pct"]) < 0.002, tall
    assert abs(wide["margin_v"] / 1080 - zone["bottom_pct"]) < 0.002, wide
    assert abs(tall["margin_lr"] / 1080 - zone["side_pct"]) < 0.002, tall
    assert abs(wide["margin_lr"] / 1920 - zone["side_pct"]) < 0.002, wide


def test_ass_carries_the_frame_size() -> None:
    data = profile()
    text = cl.build_ass(cl.group_words(chain(["এক", "দুই"]), data), data, 1080, 1920, "Noto Sans Bengali")
    assert "PlayResX: 1080" in text and "PlayResY: 1920" in text, text[:400]
    size = cl.style_numbers(data, 1920, 1080)["font_px"]
    assert f",{size}," in text, text
    assert "Style: Cap,Noto Sans Bengali," in text


def test_each_word_gets_a_line_and_the_highlight_moves() -> None:
    data = profile()
    words = chain(["এক", "দুই", "তিন"])
    phrases = cl.group_words(words, data)
    text = cl.build_ass(phrases, data, 1080, 1920, "Noto Sans Bengali")
    dialogue = [line for line in text.splitlines() if line.startswith("Dialogue:")]
    assert len(dialogue) == sum(len(p) for p in phrases), dialogue
    highlight = cl._hex_to_ass(cl._readable_colour(data["captions"]["highlight_colors"][0]))
    assert dialogue[0].count(highlight) == 1, dialogue[0]
    assert dialogue[1].count(highlight) == 1, dialogue[1]
    assert dialogue[2].count(highlight) == 1, dialogue[2]


def test_fades_only_at_phrase_edges() -> None:
    data = profile()
    phrases = cl.group_words(chain(["এক", "দুই", "তিন"]), data)
    text = cl.build_ass(phrases, data, 1080, 1920, "Noto Sans Bengali")
    dialogue = [line for line in text.splitlines() if line.startswith("Dialogue:")]
    fade_in = round(data["captions"]["fade_frames"][0] / 30 * 1000)
    fade_out = round(data["captions"]["fade_frames"][1] / 30 * 1000)
    assert f"\\fad({fade_in},0)" in dialogue[0], dialogue[0]
    assert "\\fad" not in dialogue[1], dialogue[1]
    assert f"\\fad(0,{fade_out})" in dialogue[-1], dialogue[-1]


def test_timestamps_are_ass_shaped() -> None:
    assert cl.ass_time(0) == "0:00:00.00"
    assert cl.ass_time(12.345) == "0:00:12.34"
    assert cl.ass_time(3725.5) == "1:02:05.50"


def test_colours_convert_to_bgr_order() -> None:
    assert cl._hex_to_ass("#F2C14E") == "&H004EC1F2"
    assert cl._hex_to_ass("#FFFFFF") == "&H00FFFFFF"


def test_highlight_stays_readable() -> None:
    dark = cl._readable_colour("#20140A")
    pale = cl._readable_colour("#F2C14E")
    assert dark != "#20140A", dark
    assert pale == "#F2C14E", pale


def test_style_profile_schema_covers_caption_keys() -> None:
    errors = schema_validator.validate_file("style-profile", PROFILE_PATH)
    assert errors == [], errors
    captions = profile()["captions"]
    for key in ("font_size_pct", "outline_pct", "phrase_max_chars", "phrase_gap_break_sec"):
        assert key in captions, key


def main() -> int:
    tests = [
        ("phrase length follows the profile", test_phrase_length_follows_the_profile),
        ("a short tail phrase borrows a word", test_short_tail_phrase_borrows_a_word),
        ("phrases break at the character limit", test_phrase_breaks_at_a_character_limit),
        ("phrases never cross a scene cut", test_phrase_breaks_at_a_scene_cut),
        ("phrases break at a pause", test_phrase_breaks_at_a_pause),
        ("font size is real pixels, scaled per frame", test_font_size_is_real_pixels),
        ("the ASS file carries the frame size", test_ass_carries_the_frame_size),
        ("the caption band sits at the same fraction on both aspects", test_safe_zone_is_a_fraction_of_the_frame),
        ("every word gets a line and the highlight moves", test_each_word_gets_a_line_and_the_highlight_moves),
        ("fades only at phrase edges", test_fades_only_at_phrase_edges),
        ("timestamps are ASS shaped", test_timestamps_are_ass_shaped),
        ("colours convert to ASS byte order", test_colours_convert_to_bgr_order),
        ("the highlight colour stays readable", test_highlight_stays_readable),
        ("the style profile schema covers caption keys", test_style_profile_schema_covers_caption_keys),
    ]
    failures = 0
    for label, test in tests:
        try:
            test()
        except AssertionError as exc:
            failures += 1
            print(f"FAIL caption-layout: {label}: {exc}")
        else:
            print(f"PASS caption-layout: {label}")
    if failures:
        print(f"FAIL caption-layout: {failures} problem(s)")
        return 1
    print(f"PASS caption-layout: {len(tests)} rules verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
