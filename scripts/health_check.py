#!/usr/bin/env python3
"""Basic repository health check. Stdlib only; no external packages."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / ".opencode" / "skills"
CONTRACTS_PATH = ROOT / "config" / "skill-contracts.json"

sys.path.insert(0, str(ROOT / "scripts"))
import skill_lib as lib  # noqa: E402

REQUIRED_DIRS = [
    ".opencode/skills",
    "config",
    "projects/_template",
    "assets/characters",
    "assets/scenes",
    "research/trend-cache",
    "research/trend-inputs",
    "tests/fixtures",
    "scripts",
    "docs",
]

REQUIRED_FILES = [
    ".gitignore",
    ".env.example",
    "requirements.txt",
    "AGENTS.md",
    "projects/_template/project.json",
    "docs/ROADMAP.md",
    "docs/SKILL-INDEX.md",
    "config/channel.json",
    "config/skill-contracts.json",
    "docs/lessons.md",
    "scripts/generate_audio.py",
    "scripts/generate_skill_scaffolds.py",
    "scripts/generate_skill_contents.py",
    "scripts/skill_lib.py",
    "scripts/skill_tools.py",
    "scripts/trend_finder.py",
    "scripts/effect_ffmpeg.py",
    "scripts/svg_scene_builder.py",
    "scripts/rewrite_template_skills.py",
    "scripts/audit_skill_status.py",
    "scripts/orchestrator.py",
    "config/defaults.json",
    "tests/test_skills.py",
    "tests/test_no_template.py",
    "tests/test_chain.py",
    "tests/test_scene_compositor.py",
    "tests/test_caption_layout.py",
    "tests/test_wide_plates.py",
    "tests/smoke/run_dummy_pipeline.py",
    "config/schemas/analysis.json",
    "config/schemas/plan.json",
    "config/schemas/selection.json",
    "config/schemas/inventory.json",
    "config/schemas/manual-input.json",
    "config/schemas/media-effect.json",
    "config/schemas/trend-report.json",
    "config/schemas/style-profile.json",
    "config/schemas/character-brief.json",
    "config/schemas/cast.json",
    "config/schemas/scene-plan.json",
    "config/style-profiles/explainer-limited.json",
    "docs/GUIDELINES.md",
    "tests/fixtures/latest_script.json",
    "tests/fixtures/captions.json",
    "assets/character-parts/parts.json",
    "assets/characters/creator-01/character.json",
    "assets/characters/mentor-01/character.json",
    "assets/characters/learner-01/character.json",
    "scripts/character_studio.py",
    "scripts/ref_character.py",
    "projects/_template/04-character/briefs/elder-01.json",
    "projects/_template/04-character/briefs/woman-01.json",
    "projects/_template/04-character/briefs/teen-01.json",
    "assets/characters/elder-01/rig.json",
    "assets/characters/woman-01/rig.json",
    "assets/characters/teen-01/rig.json",
    "assets/characters/props/props-sheet.svg",
    "assets/characters/props/props-sheet.png",
    "assets/scenes/warm-desk-background.svg",
    "assets/scenes/warm-desk-background.png",
    "assets/scenes/scene-warm-desk-smile.svg",
    "assets/scenes/scene-warm-desk-smile.png",
    "assets/scenes/scenery/bedroom-night.svg",
    "assets/scenes/scenery/bedroom-night.png",
    "assets/scenes/scenery/study-desk.svg",
    "assets/scenes/scenery/study-desk.png",
    "assets/scenes/scenery/classroom.svg",
    "assets/scenes/scenery/classroom.png",
    "assets/scenes/scenery/shop-interior.svg",
    "assets/scenes/scenery/shop-interior.png",
    "assets/scenes/scenery/street-night.svg",
    "assets/scenes/scenery/street-night.png",
    "assets/scenes/scenery/ceremony-hall.svg",
    "assets/scenes/scenery/ceremony-hall.png",
    # 16:9 plates for long-form videos (authored by scripts/authored_wide_plates.py).
    "assets/scenes/scenery/wide/village-rain-wide.svg",
    "assets/scenes/scenery/wide/village-rain-wide.png",
    "assets/scenes/scenery/wide/tea-stall-wide.svg",
    "assets/scenes/scenery/wide/tea-stall-wide.png",
    "assets/scenes/scenery/wide/study-desk-wide.svg",
    "assets/scenes/scenery/wide/study-desk-wide.png",
    "assets/scenes/scenery/wide/dhaka-lobby-wide.svg",
    "assets/scenes/scenery/wide/dhaka-lobby-wide.png",
    "assets/scenes/scenery/wide/press-room-wide.svg",
    "assets/scenes/scenery/wide/press-room-wide.png",
    "assets/scenes/scenery/wide/living-room-wide.svg",
    "assets/scenes/scenery/wide/living-room-wide.png",
    "assets/scenes/scenery/wide/street-night-wide.svg",
    "assets/scenes/scenery/wide/street-night-wide.png",
    "assets/scenes/scenery/wide/ceremony-hall-wide.svg",
    "assets/scenes/scenery/wide/ceremony-hall-wide.png",
    "assets/scenes/scenery/wide/bedroom-night-wide.svg",
    "assets/scenes/scenery/wide/bedroom-night-wide.png",
    "assets/scenes/scenery/wide/hospital-corridor-wide.svg",
    "assets/scenes/scenery/wide/hospital-corridor-wide.png",
    "assets/scenes/scenery/wide/hospital-cabin-wide.svg",
    "assets/scenes/scenery/wide/hospital-cabin-wide.png",
    "scripts/authored_wide_plates.py",
    "docs/HOW-TO-USE.md",
]

results: list[tuple[str, str]] = []

BANGLA_FONTS = [
    "assets/fonts/noto-sans-bengali/NotoSansBengali-Variable.ttf",
    "assets/fonts/noto-sans-bengali/OFL.txt",
    "assets/fonts/hind-siliguri/HindSiliguri-Regular.ttf",
    "assets/fonts/hind-siliguri/OFL.txt",
]


def report(status: str, message: str) -> None:
    results.append((status, message))
    print(f"[{status}] {message}")


def read_dotenv() -> dict[str, str]:
    """Read simple KEY=VALUE pairs from .env without exposing values."""
    path = ROOT / ".env"
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, value = text.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def pc_role() -> str:
    """PC_ROLE from the environment, then .env, then 'unknown'."""
    role = os.environ.get("PC_ROLE", "").strip().lower()
    if not role:
        role = read_dotenv().get("PC_ROLE", "").strip().lower()
    return role if role in {"home", "office"} else "unknown"


def check_pc_role() -> None:
    """Show this PC's role and whether production tools are optional here."""
    role = pc_role()
    if role == "home":
        report("PASS", "PC role: home (production: voice, render, installs)")
    elif role == "office":
        report("PASS", "PC role: office (text/skills/docs only; production tools optional)")
    else:
        report("INFO", "PC role not set (add PC_ROLE=home or PC_ROLE=office to .env)")


def check_optional_tools() -> None:
    """Production tooling: required on home, informational on office."""
    role = pc_role()
    optional = role == "office"
    absent = "INFO" if optional else "WARN"

    if importlib.util.find_spec("edge_tts") is not None:
        report("PASS", "edge-tts Python package is installed")
    else:
        report(absent, "edge-tts is not installed" + (" (optional on office PC)" if optional else ""))

    if importlib.util.find_spec("pytrends") is not None:
        report("PASS", "pytrends Python package is installed")
    else:
        report(absent, "pytrends is not installed" + (" (optional on office PC)" if optional else ""))

    missing_fonts = [item for item in BANGLA_FONTS if not (ROOT / item).is_file()]
    if not missing_fonts:
        report("PASS", "Bangla fonts and OFL licenses present (Noto Sans Bengali, Hind Siliguri)")
    else:
        report(
            absent,
            "Missing Bangla font files: " + ", ".join(missing_fonts)
            + (" (optional on office PC)" if optional else ""),
        )


def check_python() -> None:
    if sys.version_info >= (3, 9):
        report("PASS", f"Python {sys.version.split()[0]}")
    else:
        report("FAIL", "Python 3.9+ is required")


def check_ffmpeg() -> None:
    """Verify the configured ffmpeg actually executes (FFMPEG_PATH is honored)."""
    optional = pc_role() == "office"
    absent = "INFO" if optional else "WARN"
    suffix = " (optional on office PC)" if optional else ""

    status, detail = lib.ffmpeg_status()
    if status == "OK":
        report("PASS", f"ffmpeg runs: {detail}")
    else:
        report(absent, f"ffmpeg {status}: {detail}{suffix}")

    status, detail = lib.ffprobe_status()
    if status == "OK":
        report("PASS", f"ffprobe runs: {detail}")
    else:
        report(absent, f"ffprobe {status}: {detail}{suffix}")


def ffmpeg_usable() -> tuple[str, str]:
    """Status and detail from the configured ffmpeg."""
    return lib.ffmpeg_status()


def check_blocked_skills() -> None:
    """Report ffmpeg-dependent skills as BLOCKED, never FAIL."""
    requires: list[str] = []
    if SKILLS_DIR.is_dir():
        for folder in sorted(SKILLS_DIR.iterdir()):
            skill_md = folder / "SKILL.md"
            if not folder.is_dir() or not skill_md.is_file():
                continue
            fields, _ = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
            if fields.get("requires", "").lower() == "ffmpeg":
                requires.append(folder.name)
    if not requires:
        return
    usable, detail = ffmpeg_usable()
    if usable == "OK":
        report("PASS", f"FFmpeg-required skills available: {len(requires)}")
        return
    report(
        "INFO" if pc_role() == "office" else "BLOCKED",
        f"{len(requires)} skills require ffmpeg and are BLOCKED (not FAIL): {detail}",
    )
    report("INFO" if pc_role() == "office" else "BLOCKED", "Blocked skills: " + ", ".join(requires))


def check_dirs() -> None:
    for item in REQUIRED_DIRS:
        if (ROOT / item).is_dir():
            report("PASS", f"Folder exists: {item}")
        else:
            report("FAIL", f"Missing folder: {item}")


def check_files() -> None:
    for item in REQUIRED_FILES:
        if (ROOT / item).is_file():
            report("PASS", f"File exists: {item}")
        else:
            report("FAIL", f"Missing file: {item}")


def check_json() -> None:
    for item in ["config/channel.json", "config/defaults.json", "config/skill-contracts.json"]:
        path = ROOT / item
        if not path.is_file():
            continue
        try:
            json.loads(path.read_text(encoding="utf-8"))
            report("PASS", f"Valid JSON: {item}")
        except json.JSONDecodeError as exc:
            report("FAIL", f"Invalid JSON: {item} ({exc})")


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Return simple frontmatter fields and the body text."""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text

    fields: dict[str, str] = {}
    for line in text[3:end].splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields, text[end + 4 :]


def check_skills() -> None:
    """Validate skill folders against contracts and count statuses."""
    if not SKILLS_DIR.is_dir():
        report("FAIL", "Missing .opencode/skills folder")
        return

    contracts: dict = {}
    if CONTRACTS_PATH.is_file():
        try:
            contracts = json.loads(CONTRACTS_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            contracts = {}

    contract_skills = contracts.get("skills", {})
    if not isinstance(contract_skills, dict):
        report("FAIL", "skill-contracts.json: 'skills' must be an object")
        contract_skills = {}

    for name in sorted(contract_skills):
        folder = SKILLS_DIR / name
        if not folder.is_dir():
            report("FAIL", f"Contract skill has no folder: {name}")
        elif not (folder / "SKILL.md").is_file():
            report("FAIL", f"Contract skill has no SKILL.md: {name}")

    known_statuses = ("mvp", "planned", "implemented", "legacy")
    status_counts: Counter[str] = Counter()
    real_content = 0
    total = 0
    for folder in sorted(SKILLS_DIR.iterdir()):
        if not folder.is_dir():
            continue
        total += 1
        skill_md = folder / "SKILL.md"
        if not skill_md.is_file():
            report("FAIL", f"Skill folder has no SKILL.md: {folder.name}")
            continue

        fields, body = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        frontmatter_name = fields.get("name", "")
        if frontmatter_name != folder.name:
            report(
                "FAIL",
                f"Frontmatter name '{frontmatter_name}' does not match folder '{folder.name}'",
            )

        status = fields.get("status", "unknown")
        status_counts[status] += 1
        if status != "legacy" and "TODO" not in body:
            real_content += 1

    parts = [f"{total} total"]
    for status in known_statuses:
        parts.append(f"{status_counts.get(status, 0)} {status}")
    report("PASS", "Skills by status: " + " | ".join(parts))
    report("PASS", f"Implemented with real content (non-legacy): {real_content}")

    unknown = sorted(set(status_counts) - set(known_statuses))
    if unknown:
        report("WARN", f"Unrecognized skill statuses: {', '.join(unknown)}")


def check_output_formats() -> None:
    """Validate every declared output file that exists on this PC."""
    try:
        import format_validator

        profiles = format_validator.load_profiles()
        summary = format_validator.validate_all_existing()
    except Exception as exc:
        report("FAIL", f"output format validation error: {exc}")
        return
    report("PASS", f"output format registry has {len(profiles)} profiles")
    for note in sorted(set(summary["infos"])):
        report("INFO", note)
    for error in summary["errors"]:
        report("FAIL", error)
    if not summary["errors"]:
        report("PASS", f"{summary['checked']} declared output file(s) match their formats")


def check_style_profiles() -> None:
    """Validate every style profile and the template project's profile/cast links."""
    try:
        import schema_validator
    except Exception as exc:
        report("FAIL", f"style profile check could not import schema_validator: {exc}")
        return

    folder = ROOT / "config" / "style-profiles"
    profiles = sorted(folder.glob("*.json")) if folder.is_dir() else []
    if not profiles:
        report("FAIL", "No style profiles in config/style-profiles")
        return
    for path in profiles:
        errors = schema_validator.validate_file("style-profile", path)
        if errors:
            report("FAIL", f"Style profile invalid: {path.name} ({errors[0]})")
        else:
            report("PASS", f"Style profile valid: {path.name}")

    template = ROOT / "projects" / "_template" / "project.json"
    if not template.is_file():
        return
    try:
        data = json.loads(template.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        report("FAIL", f"Invalid JSON: projects/_template/project.json ({exc})")
        return
    missing = [key for key in ("language", "style_profile", "cast", "voice_source") if key not in data]
    if missing:
        report("FAIL", f"projects/_template/project.json missing: {', '.join(missing)}")
        return
    report("PASS", "projects/_template/project.json declares language, style_profile, cast and voice_source")
    profile = folder / f"{data['style_profile']}.json"
    if profile.is_file():
        report("PASS", f"Template style profile exists: {profile.name}")
    else:
        report("FAIL", f"Template style profile missing: {profile.name}")
    for character_id in data.get("cast", []):
        design = ROOT / "assets" / "characters" / str(character_id) / "character.json"
        if design.is_file():
            report("PASS", f"Cast member has a character design: {character_id}")
        else:
            report("WARN", f"Cast member has no character design yet: {character_id}")


def check_gitignore() -> None:
    path = ROOT / ".gitignore"
    if not path.is_file():
        report("FAIL", "Missing .gitignore")
        return
    content = path.read_text(encoding="utf-8")
    required = [".env", "*.mp4", "*.mp3", "output/", "projects/*/0[3-8]-*/*.mp4"]
    missing = [pattern for pattern in required if pattern not in content]
    if missing:
        report("FAIL", f".gitignore missing patterns: {', '.join(missing)}")
    else:
        report("PASS", ".gitignore covers secrets and large media")


def main() -> None:
    print("=== Shorts project health check ===")
    check_pc_role()
    check_python()
    check_ffmpeg()
    check_dirs()
    check_files()
    check_json()
    check_style_profiles()
    check_skills()
    check_blocked_skills()
    check_optional_tools()
    check_output_formats()
    check_gitignore()

    passes = sum(1 for status, _ in results if status == "PASS")
    warns = sum(1 for status, _ in results if status == "WARN")
    blocked = sum(1 for status, _ in results if status == "BLOCKED")
    infos = sum(1 for status, _ in results if status == "INFO")
    fails = sum(1 for status, _ in results if status == "FAIL")
    print()
    print(
        f"Summary: {passes} PASS | {warns} WARN | {blocked} BLOCKED "
        f"| {infos} INFO | {fails} FAIL"
    )

    if fails:
        sys.exit(1)


if __name__ == "__main__":
    main()
