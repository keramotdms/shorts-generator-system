---
name: scenario-designer
description: Plans every scene from a tagged script and a style profile.
category: scene
status: implemented
phase: later
type: prompt-only
batch: 5
schema: scene-plan
---

> Context is always loaded via project-memory; all generated data lives under projects/<project>/.

# When to use

Use after the script, the voice captions and the scenery plates exist, and before
the collector builds `collection.json`. This is the scene-planner role; the folder
name stays `scenario-designer`.

# Purpose

Turns a speaker-tagged script plus word-level captions into one deterministic
scene plan: shot type, scene plate, cut, camera move, character micro-motion,
caption block and grade for every scene. Every number comes from the chosen style
profile, never from this skill.

# Input

- `projects/<project>/project.json` — `style_profile`, `cast[]`, `voice_source`, `language`.
- `projects/<project>/02-script/latest_script.json` — scenes, narration, visual prompts, durations.
- `projects/<project>/03-voice/captions.json` — word timings used for caption blocks.
- `config/style-bible.json` — channel-level style context.
- `config/style-profiles/explainer-limited.json` — the numbers for cuts, camera, motion, captions, grades and background.
- `projects/<project>/05-scene/scenery-designer.json` — scene-to-plate map; use its plates as backgrounds.
- `projects/<project>/05-scene/motion-graphic-designer.json` — hero card hand-off from motion-graphic-designer; its `cards` entries say which scene cuts to which ready-to-use 1080x1920 PNG under `projects/<project>/05-scene/motion/`, with the label, hero text and timings.
- `PROJECT` environment variable (defaults to `_template`).

# Output

- `projects/<project>/05-scene/scene-plan.json`

- Format `json_utf8`: `projects/<project>/05-scene/scene-plan.json`

# Steps

1. Read niche, language and location through project-memory (`config/channel.json` + `config/style-bible.json`); never hardcode them.
2. Open `projects/<project>/project.json`, take `style_profile` (fall back to `explainer-limited` only when the field is absent) and load `config/style-profiles/<style_profile>.json`; validate it with `python scripts/schema_validator.py style-profile config/style-profiles/<style_profile>.json` and stop on error.
3. Validate `projects/<project>/02-script/latest_script.json` and `projects/<project>/03-voice/captions.json` with `scripts/schema_validator.py`; check that every speaker tag in the script exists in `cast[]` and passed character QA. If a tag is missing or QA is not PASS, stop and report the exact tag — character first.
4. Map each script scene to one plate from `projects/<project>/05-scene/scenery-designer.json`, and pick `shot_type`, `ui_template`, `grade` and `cut` from the profile lists so the story beats stay hook question -> info card -> end question.
5. Compute the per-scene numbers from the profile only: `push_in_pct` = push-in rate x scene length, `pan_pct` <= pan cap x scene length, `tilt_deg` within the tilt limit, `yaw_deg` from the yaw list, `blink_sec` inside the blink interval, `hold_frames` from the hold percentage x fps x scene length, caption `first_index`/`last_index` from `captions.json` and `change_sec` from the profile. Never invent a number; if the profile lacks one, stop.
6. Write `projects/<project>/05-scene/scene-plan.json` (create the folder first), then validate it with `python scripts/schema_validator.py scene-plan projects/<project>/05-scene/scene-plan.json`; re-open it, confirm one scene per script scene and start/end continuity, and log any problem via error-log-keeper at `projects/<project>/08-final-test/error-log.jsonl`.

**Acceptance criteria**
- `scene-plan.json` passes `config/schemas/scene-plan.json` and has exactly one entry per script scene.
- Scene `start`/`end` cover the script duration with no gap or overlap.
- Every numeric value matches the chosen style profile; no niche, language or colour is hardcoded here.
- Every speaker tag exists in the cast with `qa_status: PASS`.
- Each `scene_plate` points at a file listed in `scenery-designer.json`.

**Output format (short example)**
```json
{
  "version": 1,
  "project": "my-video",
  "style_profile": "explainer-limited",
  "format": {"width": 1080, "height": 1920, "fps": 30},
  "total_duration_sec": 40,
  "scenes": [
    {"scene_number": 1, "start": 0, "end": 12, "speaker": "SPEAKER_1",
     "shot_type": "medium", "scene_plate": "assets/scenes/scenery/study-desk.png",
     "grade": "warm-red", "ui_template": "hook-question",
     "cut": {"type": "hard", "soft_frames": 0},
     "camera": {"push_in_pct": 9.6, "pan_pct": 1.2},
     "motion": {"tilt_deg": 6, "yaw_deg": 0, "blink_sec": 4, "hold_frames": 198},
     "captions": {"first_index": 0, "last_index": 3, "change_sec": 1.5}}
  ]
}
```

**Quality rules**
1. Plan, do not render: no PNG, SVG or MP4 is written by this skill.
2. One plate per scene, chosen from the scenery map; do not invent a background path.
3. Keep the plan readable: 2-5 caption words per block, one highlighted idea per block.

# How to test

- Run `python scripts/skill_tools.py scenario-designer --self-test` -> expected `PASS scenario-designer: scene plan ...`.
- Run `python scripts/schema_validator.py scene-plan tests/fixtures/valid/scene-plan.json` -> expected `PASS scene-plan`.
- Type: `Use the scenario-designer skill with PROJECT=<project>`. Expected: `projects/<project>/05-scene/scene-plan.json` exists, parses, and every number matches the style profile.
- Checklist: context came from project-memory; cast QA checked; output path is exact; no placeholder steps remain.

# Depends on / feeds into

script-writer + voiceover-generator + scenery-designer -> script-voice-character-collector

# Failure handling

If a required input is missing or invalid, stop without writing a partial output, log the reason to `projects/<project>/08-final-test/error-log.jsonl` via error-log-keeper, and report the exact missing path. If a speaker tag is missing from the cast or its QA is not PASS, stop and name the tag. If the output fails validation, delete it and re-run after fixing the input. For FFmpeg-required skills, report `BLOCKED: ffmpeg` with the `FFMPEG_PATH` hint instead of FAIL; do not change Windows application-control settings.
