#!/usr/bin/env python3
"""Fail if any skill output is missing a format, uses an unknown profile,
disagrees with another skill about the same file, or is undocumented.

Run with the other repository tests.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTRACTS = ROOT / "config" / "skill-contracts.json"
FORMATS = ROOT / "config" / "output-formats.json"
SKILLS = ROOT / ".opencode" / "skills"


def split_paths(value: str) -> list[str]:
    return [part.strip() for part in value.split(" + ") if part.strip()]


def test_variants(errors: list[str]) -> None:
    """Media profiles pick a variant from probed facts, not from the path name."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import format_validator

    profiles = json.loads(FORMATS.read_text(encoding="utf-8")).get("profiles", {})

    def choose(profile: str, facts: dict) -> dict | None:
        return format_validator.select_variant(profiles[profile].get("variants", []), facts)

    cases = [
        ("mp4_final", {"width": 1080, "height": 1920, "duration_sec": 60}, "shorts-9x16"),
        ("mp4_final", {"width": 1920, "height": 1080, "duration_sec": 480}, "long-16x9"),
        ("mp4_final", {"width": 1280, "height": 720, "duration_sec": 480}, None),
        ("mp4_clip", {"width": 1920, "height": 1080, "duration_sec": 15}, "long-16x9"),
        ("mp4_clip", {"width": 1080, "height": 1920, "duration_sec": 15}, "shorts-9x16"),
        ("mp3_voice", {"duration_sec": 46}, "shorts"),
        ("mp3_voice", {"duration_sec": 200}, "long"),
        ("mp3_voice", {"duration_sec": 480}, "long"),
        ("wav_mix", {"duration_sec": 46}, "shorts"),
        ("wav_mix", {"duration_sec": 480}, "long"),
        ("mp4_final", {"width": 1920, "height": 1080, "duration_sec": 200}, "long-16x9"),
        ("png_frame", {"width": 1080, "height": 1920}, "shorts-9x16"),
        ("png_frame", {"width": 1920, "height": 1080}, "long-16x9"),
        ("png_frame", {"width": 1280, "height": 720}, "thumbnail-16x9"),
    ]
    for profile, facts, expected in cases:
        variant = choose(profile, facts)
        actual = variant.get("id") if variant else None
        if actual != expected:
            errors.append(f"{profile} {facts}: selected {actual!r}, expected {expected!r}")

    shorts = choose("mp4_final", {"width": 1080, "height": 1920, "duration_sec": 60}) or {}
    long = choose("mp4_final", {"width": 1920, "height": 1080, "duration_sec": 480}) or {}
    if shorts.get("checks", {}).get("max_duration_sec") != 130:
        errors.append("mp4_final shorts variant: expected a 130 s maximum")
    if long.get("checks", {}).get("min_duration_sec") != 180:
        errors.append("mp4_final long variant: expected a 180 s minimum")
    if profiles.get("mp3_voice", {}).get("variants", [{}])[0].get("checks", {}).get("max_duration_sec") != 130:
        errors.append("mp3_voice shorts variant: expected a 130 s maximum")


def main() -> int:
    errors: list[str] = []
    contracts = json.loads(CONTRACTS.read_text(encoding="utf-8"))
    registry = json.loads(FORMATS.read_text(encoding="utf-8"))
    profiles = registry.get("profiles", {})
    skills = contracts.get("skills", {})
    if not isinstance(profiles, dict) or not profiles:
        print("FAIL: config/output-formats.json has no profiles")
        return 1

    declarations: list[tuple[str, str, str]] = []
    total_outputs = 0

    for name, entry in skills.items():
        outputs = split_paths(entry.get("output", ""))
        declared = entry.get("format")
        total_outputs += len(outputs)
        if not isinstance(declared, dict) or not declared:
            errors.append(f"{name}: no format declared for any output")
            continue
        if set(declared) != set(outputs):
            errors.append(
                f"{name}: format paths do not match output paths "
                f"(missing={sorted(set(outputs) - set(declared))}, "
                f"extra={sorted(set(declared) - set(outputs))})"
            )
        for path, profile in declared.items():
            declarations.append((name, str(path), str(profile)))
            if profile not in profiles:
                errors.append(f"{name}: unknown profile {profile!r} for {path}")
                continue
            extension = profiles[profile].get("extension")
            if extension and not path.endswith("/") and not path.lower().endswith(str(extension)):
                errors.append(
                    f"{name}: {path} uses profile {profile} which requires {extension}"
                )
            md = SKILLS / name / "SKILL.md"
            if not md.is_file():
                errors.append(f"{name}: missing SKILL.md")
                continue
            body = md.read_text(encoding="utf-8")
            all_format_lines = [
                line for line in body.splitlines() if line.startswith("- Format `")
            ]
            if len(all_format_lines) != len(outputs):
                errors.append(
                    f"{name}: SKILL.md has {len(all_format_lines)} format lines "
                    f"for {len(outputs)} declared outputs"
                )
            matches = [
                line for line in body.splitlines()
                if line.startswith("- Format `") and profile in line and path in line
            ]
            if len(matches) != 1:
                errors.append(
                    f"{name}: SKILL.md has {len(matches)} format lines for "
                    f"{path} ({profile}), expected exactly 1"
                )

    by_path: dict[str, set[str]] = defaultdict(set)
    for _name, path, profile in declarations:
        by_path[path].add(profile)
    for path, values in sorted(by_path.items()):
        if len(values) > 1:
            errors.append(f"conflicting formats for {path}: {sorted(values)}")

    test_variants(errors)

    print(f"Format audit: {len(skills)} skills, {total_outputs} outputs, {len(profiles)} profiles")
    if errors:
        print(f"FAIL: {len(errors)} format problem(s)")
        for error in errors:
            print(" - " + error)
        return 1
    print("PASS: every output has one known format, documents it and agrees with every writer")
    return 0


if __name__ == "__main__":
    sys.exit(main())
