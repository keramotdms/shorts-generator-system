#!/usr/bin/env python3
"""Regression tests for the voiceover segment builder in scripts/generate_audio.py.

Two bugs are pinned here:
1. A script whose hook repeats scene 1 verbatim used to be spoken twice.
2. The mp3_voice profile wants 44100/48000 Hz, but edge-tts streams 24 kHz, so the
   output is now resampled instead of failing the profile.

No network and no ffmpeg are needed: only the pure helpers are exercised.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

# generate_audio exits on import when edge-tts is missing; the helpers under test
# do not need it, so a stub keeps this test runnable on a text-only PC.
try:  # pragma: no cover - depends on the machine
    import edge_tts  # noqa: F401
except Exception:  # noqa: BLE001
    stub = types.ModuleType("edge_tts")
    stub.Communicate = object  # type: ignore[attr-defined]
    sys.modules["edge_tts"] = stub

import generate_audio as ga  # noqa: E402


def script(hook: str, narrations: list[str]) -> dict:
    return {
        "hook": hook,
        "scenes": [
            {"scene_number": index, "narration": text}
            for index, text in enumerate(narrations, start=1)
        ],
    }


def test_hook_equal_to_scene_one() -> None:
    data = script("প্রথম লাইন।", ["প্রথম লাইন।", "দ্বিতীয় লাইন।"])
    segments = ga.build_segments(data)
    assert [s["scene_number"] for s in segments] == [1, 2], segments
    assert not any(s["label"] == "hook" for s in segments)


def test_hook_equal_but_punctuation_differs() -> None:
    data = script("প্রথম লাইন", ["প্রথম লাইন।"])
    segments = ga.build_segments(data)
    assert len(segments) == 1 and segments[0]["scene_number"] == 1, segments


def test_distinct_hook_is_kept_first() -> None:
    data = script("ভিন্ন হুক।", ["প্রথম লাইন।", "দ্বিতীয় লাইন।"])
    segments = ga.build_segments(data)
    assert [s["label"] for s in segments] == ["hook", "scene_1", "scene_2"], segments


def test_empty_narration_is_skipped() -> None:
    data = script("হুক।", ["", "দ্বিতীয় লাইন।"])
    segments = ga.build_segments(data)
    assert [s["scene_number"] for s in segments] == [0, 2], segments


def test_profile_rate_constants() -> None:
    assert ga.OUTPUT_RATE == 44100, ga.OUTPUT_RATE
    assert ga.OUTPUT_CHANNELS == 1, ga.OUTPUT_CHANNELS


def main() -> int:
    tests = [
        ("hook equal to scene 1 is not spoken twice", test_hook_equal_to_scene_one),
        ("punctuation-only difference still dedupes", test_hook_equal_but_punctuation_differs),
        ("distinct hook stays first", test_distinct_hook_is_kept_first),
        ("empty narration is skipped", test_empty_narration_is_skipped),
        ("voice sample rate constants match the profile", test_profile_rate_constants),
    ]
    failures = 0
    for label, test in tests:
        try:
            test()
        except AssertionError as exc:
            failures += 1
            print(f"FAIL audio-segments: {label}: {exc}")
        else:
            print(f"PASS audio-segments: {label}")
    if failures:
        print(f"FAIL audio-segments: {failures} problem(s)")
        return 1
    print(f"PASS audio-segments: {len(tests)} segment rules verified")
    return 0


if __name__ == "__main__":
    sys.exit(main())
