#!/usr/bin/env python3
"""Regression tests for scripts/scene_compositor.py and the scene-plan schema.

These tests are pure Python: no FFmpeg, no Edge, no rendering. They pin the
numbers the compositor hands to FFmpeg and the contract that lets a 113 s Short
plan through while still holding long-form to 300 s.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import scene_compositor as comp  # noqa: E402
import schema_validator  # noqa: E402


def profile() -> dict:
    return comp.load_profile("explainer-limited")


def scene(**overrides) -> dict:
    base = {
        "scene_number": 7,
        "start": 10.0,
        "end": 18.0,
        "speaker": "ref-brother",
        "shot_type": "medium",
        "scene_plate": "assets/scenes/scenery/study-desk.svg",
        "grade": "warm-red",
        "ui_template": "info-card",
        "cut": {"type": "hard", "soft_frames": 0},
        "camera": {"push_in_pct": 5.6, "pan_pct": 1.6},
        "motion": {"tilt_deg": 0, "yaw_deg": 0, "blink_sec": 4, "hold_frames": 20},
        "captions": {"first_index": 0, "last_index": 10, "change_sec": 1.5},
    }
    base.update(overrides)
    return base


def test_layer_depth_order() -> None:
    spec = comp.build_spec(scene(), profile(), 1080, 1920, 30)
    layers = {item["id"]: item for item in spec["layers"]}
    assert layers["bg-base"]["zoom"] < layers["bg-props"]["zoom"] < layers["bg-bokeh"]["zoom"], layers
    assert layers["bg-base"]["pan_pct"] < layers["bg-bokeh"]["pan_pct"], layers
    assert layers["bg-vignette"]["zoom"] == 1.0, layers["bg-vignette"]
    assert layers["bg-vignette"]["screen"] is True, layers["bg-vignette"]


def test_duration_and_frames() -> None:
    spec = comp.build_spec(scene(), profile(), 1080, 1920, 30)
    assert spec["duration_sec"] == 8.0, spec
    assert spec["frames"] == 240, spec


def test_frames_follow_the_absolute_timeline() -> None:
    """Fractional scene lengths must not lose frames at every cut.

    video-008 has 48 scenes whose lengths are rounded to milliseconds; rounding
    each length on its own dropped 3 frames, so the assembled video ended before
    the voice track and -shortest clipped the last word. Frame counts must come
    from round(end*fps) - round(start*fps) so the cuts add up to the total.
    """
    first = comp.build_spec(scene(start=0.0, end=10.9), profile(), 1080, 1920, 30)
    second = comp.build_spec(scene(start=10.9, end=17.97), profile(), 1080, 1920, 30)
    assert first["frames"] == 327, first["frames"]
    assert second["frames"] == 212, second["frames"]
    assert first["frames"] + second["frames"] == round(17.97 * 30)


def test_overscan_follows_the_plan() -> None:
    spec = comp.build_spec(scene(), profile(), 1080, 1920, 30)
    assert spec["overscan"] == 1.12, spec
    try:
        comp.build_spec(
            scene(camera={"push_in_pct": 20, "pan_pct": 5}), profile(), 1080, 1920, 30
        )
    except comp.lib.SkillError as exc:
        assert "overscan" in str(exc) and "25.0%" in str(exc), str(exc)
    else:
        raise AssertionError("camera beyond the overscan was accepted")


def test_scene_length_is_refused() -> None:
    for start, end in ((0.0, 0.5), (0.0, 20.0)):
        try:
            comp.build_spec(scene(start=start, end=end), profile(), 1080, 1920, 30)
        except comp.lib.SkillError as exc:
            assert "compositor accepts" in str(exc), str(exc)
        else:
            raise AssertionError(f"{end - start}s scene was accepted")


def test_unknown_grade_lists_known_ones() -> None:
    try:
        comp.build_spec(scene(grade="neon-pink"), profile(), 1080, 1920, 30)
    except comp.lib.SkillError as exc:
        message = str(exc)
        assert "neon-pink" in message and "warm-red" in message, message
    else:
        raise AssertionError("unknown grade was accepted")


def test_unknown_speaker_lists_cast() -> None:
    try:
        comp.build_spec(scene(speaker="ref-nobody"), profile(), 1080, 1920, 30)
    except comp.lib.SkillError as exc:
        assert "ref-nobody" in str(exc) and "ref-brother" in str(exc), str(exc)
    else:
        raise AssertionError("unknown speaker was accepted")


def test_shot_scale_comes_from_profile() -> None:
    scales = profile()["character_motion"]["scale_by_shot"]
    wide = comp.build_spec(scene(shot_type="wide"), profile(), 1080, 1920, 30)
    close = comp.build_spec(scene(shot_type="closeup"), profile(), 1080, 1920, 30)
    assert wide["character"]["scale"] == scales["wide"]
    assert close["character"]["scale"] == scales["closeup"]
    assert wide["character"]["scale"] < close["character"]["scale"]


def test_character_scale_follows_frame_height() -> None:
    """A 16:9 frame must not render the figure twice its own height."""
    motion = profile()["character_motion"]
    reference = float(motion["scale_reference_height"])
    short = comp.build_spec(scene(shot_type="medium"), profile(), 1080, 1920, 30)
    wide = comp.build_spec(scene(shot_type="medium"), profile(), 1920, 1080, 30)
    assert short["character"]["scale"] == motion["scale_by_shot"]["medium"], short["character"]
    expected = motion["scale_by_shot"]["medium"] * 1080 / reference
    assert abs(wide["character"]["scale"] - expected) < 1e-9, wide["character"]
    # The feet stay on the floor line of whichever frame is rendered.
    assert abs(short["character"]["floor_y"] - 1920 * motion["floor_y_pct"]) < 0.01
    assert abs(wide["character"]["floor_y"] - 1080 * motion["floor_y_pct"]) < 0.01


def test_character_placement_puts_feet_on_the_floor() -> None:
    spec = comp.build_spec(scene(), profile(), 1080, 1920, 30)
    bbox = {"x1": 357, "x2": 722, "y1": 391, "y2": 1520}
    place = comp.character_placement(spec, bbox)
    feet = place["y"] + bbox["y2"] * place["scale"]
    assert abs(feet - spec["character"]["floor_y"]) < 0.01, (feet, spec["character"])
    centre = place["x"] + (bbox["x1"] + bbox["x2"]) / 2 * place["scale"]
    assert abs(centre - 540) < 0.01, centre


def test_grade_filter_reflects_warmth() -> None:
    warm = comp.grade_filter({"warmth": 0.45, "contrast": 1.08})
    cool = comp.grade_filter({"warmth": -0.35, "contrast": 1.12})
    assert "contrast=1.080" in warm and "contrast=1.120" in cool, (warm, cool)
    assert "rs=0.0270" in warm, warm
    assert "bs=0.0210" in cool, cool


def plan(**overrides) -> dict:
    payload = {
        "version": 1,
        "project": "video-007",
        "style_profile": "explainer-limited",
        "format": {"width": 1080, "height": 1920, "fps": 30},
        "total_duration_sec": 113.058,
        "scenes": [scene()],
    }
    payload.update(overrides)
    return payload


def schema_errors(payload: dict) -> list[str]:
    return schema_validator.validate(payload, schema_validator.load_schema("scene-plan"))


def test_short_plan_allows_130_seconds() -> None:
    assert schema_errors(plan()) == [], schema_errors(plan())
    assert schema_errors(plan(total_duration_sec=130.0)) == []
    assert schema_errors(plan(total_duration_sec=130.5)), "131 s Short should be refused"


def test_long_plan_requires_300_seconds() -> None:
    long_plan = plan(
        format={"width": 1920, "height": 1080, "fps": 30},
        total_duration_sec=300.0,
    )
    assert schema_errors(long_plan) == [], schema_errors(long_plan)
    short_long = plan(
        format={"width": 1920, "height": 1080, "fps": 30},
        total_duration_sec=120.0,
    )
    errors = schema_errors(short_long)
    assert any("total_duration_sec" in item for item in errors), errors


def test_style_profile_schema_covers_new_keys() -> None:
    errors = schema_validator.validate_file(
        "style-profile", ROOT / "config" / "style-profiles" / "explainer-limited.json"
    )
    assert errors == [], errors
    data = json.loads((ROOT / "config" / "style-profiles" / "explainer-limited.json").read_text(encoding="utf-8"))
    for key in ("overscan_pct", "screen_layers", "parallax_pct"):
        assert key in data["background"], key
    for key in ("bob_period_sec", "floor_y_pct", "scale_by_shot"):
        assert key in data["character_motion"], key


def main() -> int:
    tests = [
        ("deeper plate layers move faster, vignette stays in screen space", test_layer_depth_order),
        ("duration and frame count follow the plan", test_duration_and_frames),
        ("fractional scene lengths keep every frame", test_frames_follow_the_absolute_timeline),
        ("camera movement must fit the overscan", test_overscan_follows_the_plan),
        ("scene length outside 1-18 s is refused", test_scene_length_is_refused),
        ("unknown grade names the known grades", test_unknown_grade_lists_known_ones),
        ("unknown speaker names the cast", test_unknown_speaker_lists_cast),
        ("shot scale comes from the style profile", test_shot_scale_comes_from_profile),
        ("character scale is re-based on the frame height", test_character_scale_follows_frame_height),
        ("character feet land on the floor line", test_character_placement_puts_feet_on_the_floor),
        ("grade filter reflects warmth and contrast", test_grade_filter_reflects_warmth),
        ("a 113 s Short plan passes, 131 s fails", test_short_plan_allows_130_seconds),
        ("a 16:9 plan must reach 300 s", test_long_plan_requires_300_seconds),
        ("the style profile schema covers the new keys", test_style_profile_schema_covers_new_keys),
    ]
    failures = 0
    for label, test in tests:
        try:
            test()
        except AssertionError as exc:
            failures += 1
            print(f"FAIL scene-compositor: {label}: {exc}")
        else:
            print(f"PASS scene-compositor: {label}")
    if failures:
        print(f"FAIL scene-compositor: {failures} problem(s)")
        return 1
    print(f"PASS scene-compositor: {len(tests)} rules verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
