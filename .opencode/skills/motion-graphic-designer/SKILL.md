---
name: motion-graphic-designer
description: Designs the project's hero motion-graphic cards.
category: scene
status: implemented
phase: later
type: script-backed
batch: F
schema: plan
---

> Context is always loaded via project-memory; all generated data lives under projects/<project>/.

# When to use

Use when the script is locked and `scenery-designer` has written the scene-to-plate map, before `scenario-designer` places characters and captions on top of the plates. Runs once per project.

# Purpose

Turn `projects/<project>/02-script/latest_script.json`, `config/style-bible.json` and `projects/<project>/05-scene/scenery-designer.json` into six full-frame 1080x1920 hero motion-graphic cards — chat, clock, result, law, stamp and counter — plus a report that tells `scenario-designer` which scene cuts to which card. Every card is a complete frame: a scene-palette backdrop in the mood of that scene's plate, a bordered card panel, a 128px type icon, a fixed Bangla label and the project's own Bangla hero text (the longest number in the narration with its unit, or the first clause of the narration). Nothing is hardcoded: every colour is a `scene_palette` entry, a `caption`/`title` colour from the style bible, or a `blend()` of two of them, and Bangla glyphs load through `@font-face` from `assets/fonts/` because this machine has no system Bangla font.

# Input

- `projects/<project>/02-script/latest_script.json`
- `config/style-bible.json`
- `projects/<project>/05-scene/scenery-designer.json`
- Context is read through project-memory from `config/channel.json` and `config/style-bible.json`; nothing niche/language/style is hardcoded.
- `PROJECT` environment variable (defaults to `_template`).

# Output

- `projects/<project>/05-scene/motion-graphic-designer.json` — plan-schema hand-off: one item per card with scene timings, constraints and card details
- `projects/<project>/05-scene/motion/mg-01.svg` — hero card, layered SVG with `@font-face` Bangla
- `projects/<project>/05-scene/motion/mg-01.png` — hero card at 1080x1920
- `projects/<project>/05-scene/motion/mg-02.svg` — hero card, layered SVG with `@font-face` Bangla
- `projects/<project>/05-scene/motion/mg-02.png` — hero card at 1080x1920
- `projects/<project>/05-scene/motion/mg-03.svg` — hero card, layered SVG with `@font-face` Bangla
- `projects/<project>/05-scene/motion/mg-03.png` — hero card at 1080x1920
- `projects/<project>/05-scene/motion/mg-04.svg` — hero card, layered SVG with `@font-face` Bangla
- `projects/<project>/05-scene/motion/mg-04.png` — hero card at 1080x1920
- `projects/<project>/05-scene/motion/mg-05.svg` — hero card, layered SVG with `@font-face` Bangla
- `projects/<project>/05-scene/motion/mg-05.png` — hero card at 1080x1920
- `projects/<project>/05-scene/motion/mg-06.svg` — hero card, layered SVG with `@font-face` Bangla
- `projects/<project>/05-scene/motion/mg-06.png` — hero card at 1080x1920

- Format `json_utf8`: `projects/<project>/05-scene/motion-graphic-designer.json`
- Format `svg_layered`: `projects/<project>/05-scene/motion/mg-01.svg`
- Format `png_frame_1080x1920`: `projects/<project>/05-scene/motion/mg-01.png`
- Format `svg_layered`: `projects/<project>/05-scene/motion/mg-02.svg`
- Format `png_frame_1080x1920`: `projects/<project>/05-scene/motion/mg-02.png`
- Format `svg_layered`: `projects/<project>/05-scene/motion/mg-03.svg`
- Format `png_frame_1080x1920`: `projects/<project>/05-scene/motion/mg-03.png`
- Format `svg_layered`: `projects/<project>/05-scene/motion/mg-04.svg`
- Format `png_frame_1080x1920`: `projects/<project>/05-scene/motion/mg-04.png`
- Format `svg_layered`: `projects/<project>/05-scene/motion/mg-05.svg`
- Format `png_frame_1080x1920`: `projects/<project>/05-scene/motion/mg-05.png`
- Format `svg_layered`: `projects/<project>/05-scene/motion/mg-06.svg`
- Format `png_frame_1080x1920`: `projects/<project>/05-scene/motion/mg-06.png`

# Output format (short example)
```json
{
  "status": "PASS",
  "skill": "motion-graphic-designer",
  "project": "bangla-finance",
  "generated_at": "2026-11-28T09:15:00+00:00",
  "items": [
    {"id": 1, "action": "cut to mg-01 (clock-card) in scene 3: সময়ের হিসাব / ৯০ দিনে",
     "reason": "warm backdrop, type \"clock-card\" from keyword/default match on scene narration",
     "start_sec": 10, "end_sec": 15}
  ],
  "constraints": [
    "at most 6 hero cards, one every 2-3 scenes, hook and finale skipped when the script has 6 or more scenes",
    "every glyph >= 64px inside the 220/420/72 safe zone at contrast >= 4.5:1",
    "Bangla glyphs load through @font-face from assets/fonts/, because this machine has no system Bangla font"
  ],
  "summary": "6 hero motion-graphic cards assigned to scenes 2, 3, 4, 6, 7, 8 and rendered at 1080x1920 from the bd-explainer palette.",
  "cards": [{"slot": "mg-01", "card_type": "clock-card", "scene_number": 3,
             "label": "সময়ের হিসাব", "value": "৯০ দিনে", "font_size": 168,
             "png": "projects/bangla-finance/05-scene/motion/mg-01.png"}],
  "counts": {"cards": 6, "scenes": 9}
}
```

# Steps

1. Read `projects/<project>/02-script/latest_script.json`, `config/style-bible.json` and `projects/<project>/05-scene/scenery-designer.json` through project-memory. Stop if any is missing — the scenery report supplies the mood (warm/night) of every card backdrop.
2. Run `python scripts/skill_tools.py motion-graphic-designer`. The script loads the active style profile's `caption.font_size`, `caption.min_contrast`, `caption.safe_zone`, `caption.text_color`, `caption.box_fill`, `caption.highlight_color`, `title.border_color` and `style.font_path`, and refuses to continue if any of them or either TTF file is missing.
3. Scenes are chosen for hero cards: the hook scene and the finale are skipped when the script has six or more scenes, then six slots are spread evenly across what is left (a short script reuses scenes so all six fixed slots are always filled).
4. Each slot gets a card type from ordered Bangla/English keyword rules — stamp, law, clock, counter, chat, then result as the default — and a type is never repeated back to back; a repeat shifts forward one type in the rotation.
5. The hero text is this project's own text: the longest number in the scene's narration with its unit word (for example `৫০০০ টাকা`), otherwise the first clause of the narration trimmed to 40 characters. It is wrapped to at most two lines at the largest font size from 168px down to the 64px floor, using a conservative advance estimate so nothing overflows.
6. Each card is one deterministic SVG with three layer groups — `mg-backdrop` (mood gradient, six bokeh dots, radial vignette), `mg-card` (shadow, panel, 14px accent stripe, type icon) and `mg-text` (label, hero lines, `সিন ০৩`). The `@font-face` URLs are computed relative to the SVG's own folder and checked to exist before writing.
7. Every text-on-panel pair is checked against `caption.min_contrast` and the panel colour is blended toward `night` until it passes; the self-test then fails on any hex outside the style bible. Each SVG is rasterised to `projects/<project>/05-scene/motion/<slot>.png` at exactly 1080x1920 with the installed Edge renderer.
8. The hand-off — one `items` entry per card with `start_sec`/`end_sec` from the scene durations, plus `constraints`, `summary`, `cards` and `counts` — is written to `projects/<project>/05-scene/motion-graphic-designer.json` and validated against `config/schemas/plan.json` before the run reports PASS.

**Acceptance criteria (numeric)**
- Exactly 6 card pairs plus 1 report = 13 output files, named `mg-01` … `mg-06`.
- A script with 9 scenes uses scenes 2, 3, 4, 6, 7 and 8 — hook and finale skipped.
- No two adjacent slots share a card type, and the keyword path is proven: a scene mentioning `আইন` becomes `law-card`, a scene mentioning `সতর্ক` becomes `stamp-card`.
- Every hero value is non-empty, at least one card carries a real number plus unit from the narration, and every glyph size is ≥ 64px.
- Every text baseline sits inside the 220/420/72 safe zone and every text-on-fill contrast ratio is ≥ 4.5:1.
- Every `fill`, `stroke` and `stop-color` is a style-bible colour or a `blend()` result — the self-test fails on any other hex.
- Each SVG contains `@font-face` with a URL that resolves from its own folder, and `id="mg-backdrop"`, `id="mg-card"`, `id="mg-text"`.
- Building the six SVGs twice produces byte-identical text; two PNG renders of one card are byte-identical at exactly 1080x1920.
- One card PNG render stays under `MAX_RENDER_SECONDS` (8 s; a bare Edge screenshot already costs 2.9–3.7 s on this machine).
- Re-rendering a card with a broken `@font-face` URL changes the pixels — proof the Bangla font is really embedded and not falling back to boxes.
- `projects/<project>/05-scene/motion-graphic-designer.json` passes the `plan` schema and declares `counts.cards` = 6.

# How to test

- `python scripts/skill_tools.py motion-graphic-designer --self-test` → expected `PASS motion-graphic-designer: bd-explainer style bible loaded ...`, then slot/type, determinism, safe-zone/contrast, `@font-face`, plan-schema, PNG render and font-embedding PASS lines.
- `PROJECT=<project> python scripts/skill_tools.py motion-graphic-designer` → expected `PASS motion-graphic-designer: mg-01 <type> for scene N (…px, contrast …:1)` six times, `OUTPUT` lines for the 12 card files, then `PASS motion-graphic-designer: 6 hero cards over N scenes`.
- Open `projects/<project>/05-scene/motion/mg-01.png` and one other card: the Bangla must read as real glyphs (not empty boxes), the panel must stay clear of the top 220px and bottom 420px bands, and the icon must match the card type.
- `python scripts/schema_validator.py plan projects/<project>/05-scene/motion-graphic-designer.json` → expected no errors.
- `python scripts/format_validator.py projects/<project>/05-scene/motion/mg-01.png png_frame_1080x1920` → expected `PASS`.
- Checklist: context came from project-memory; no hex outside the style bible; no generated file lands inside a skill folder; `projects/_template/05-scene/motion/` is regenerated output and is not committed.

# Depends on / feeds into

script-writer, project-memory and scenery-designer -> scenario-designer

# Failure handling

If a required input is missing or invalid, stop without writing a partial output, log the reason to `projects/<project>/08-final-test/error-log.jsonl` via error-log-keeper, and report the exact missing path. If `style.font_path` or `style.fallback_font_path` is missing, report it and run project-memory instead of drawing with a fallback font — Bangla would render as empty boxes. If a text colour cannot reach `caption.min_contrast` on the configured panel colour, report the colour names rather than inventing a hex. If Edge is unavailable, report `BLOCKED: svg-to-png` with the exact message from `scripts/svg_scene_builder.py`; never install a converter or change Windows application-control settings to make it run. If a rendered PNG is not 1080x1920 or two renders differ, delete the card pair and re-run after fixing the SVG — never hand-edit a generated SVG or PNG.
