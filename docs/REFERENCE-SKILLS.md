# Reference skills (read-only, NOT installed)

Third-party skill packages received as zip files in
`C:\Users\ecom_store3\Documents\Keramot\Skills\`. They are **listed here only** —
none of them is installed into `.opencode/skills/`, none is registered in
`config/skill-contracts.json`, and no `SKILL.md` from these zips has been copied
into the repository. Installed skill count stays at 96.

Status of each: `reference only`. To install any of them, ask first — one at a time.

## Unique skills (6)

| # | Skill name | What it does | Zip | Contents |
| --- | --- | --- | --- | --- |
| 1 | `bangla-micro-drama-producer` | Six-beat viral script formula, scene-by-scene sheets, flat-vector character rules, warm-earth/teal/gold palette, subtitle + watermark system, 12-step workflow | `super_doubao_..._1796085262.zip` | `SKILL.md` + 4 refs (`script-formula`, `scene-breakdown`, `visual-system`, `production-workflow`) + `scene_check.py` |
| 2 | `character-design-reverse-engineering` | Reverse-engineers a 2D character from a video/frames/sheet, then designs an upgraded version: reference analysis, full-body design, 5-view turnaround, 12-expression sheet, 12-pose sheet, construction parts, consistency rules, QC | `super_doubao_..._1796085262 (1).zip` **and** `..._1796087092 (1).zip` (identical `SKILL.md`, same hash `9534ABDEFA`) | `SKILL.md` + 5 refs (`reference-analysis`, `upgrade-design`, `sheets-spec`, `animation-build`, `qc-and-deliverables`) + `character_sheet_check.py` |
| 3 | `bangla-micro-drama-voiceover` | Timestamped speaker-tagged VO scripts, breath/pause cues, six-beat delivery arc, 145-165 WPM, dual-register pronunciation, TTS prompts, mix chain, 8-point VO QC | `super_doubao_..._1796085263 (1).zip` | `SKILL.md` + 5 refs (`script-format`, `voice-profiles`, `pronunciation`, `delivery-arc`, `audio-production`) + `vo_check.py` |
| 4 | `premium-design` | De-slops frontend/UI: slop catalog, dashboard patterns, token and craft rules, scoring rubric, scanner script, render-and-look gate | `super_doubao_..._1796085263.zip` | `SKILL.md` + 5 refs (`slop-catalog`, `craft-system`, `deslop-playbook`, `dashboards-and-systems`, `lineage`) + `slop_scan.py` |
| 5 | `animated-video-scene-director` | Scene-by-scene direction from script + VO + character: 16-field scene sheets, text-to-video prompt packs, identity locks, lip-sync workflow, continuity, 5-category QC | `super_doubao_..._1796085264.zip` | `SKILL.md` + 5 refs (`pre-production`, `scene-sheet`, `prompt-template`, `motion-camera-audio`, `assembly-qc`) + `scene_prompt_check.py` |
| 6 | `animated-video-post-production` | 11-stage editing workflow: shot selection, cutting, pacing, keyframing, color consistency, audio mix/ loudness, motion graphics, captions, export 1080x1920 MP4 H.264 + AAC | `super_doubao_..._1796085264 (1).zip` | `SKILL.md` + 6 refs (`project-setup`, `shot-and-cut`, `motion-and-color`, `audio-mix`, `graphics-type`, `workflow-qc`) + `edit_project_check.py` |

## Asset pack (no SKILL.md)

| Zip | Contents |
| --- | --- |
| `super_doubao_..._1796087092.zip` | Character reference pack, not a skill: `01_reference_analysis.md`, `02_concept.md`, `03_full_body.jpg`, `04_turnaround.jpg`, `05_expressions.jpg`, `06_poses_a.jpg`, `06_poses_b.jpg`, `07_palette.md`, `08_design_spec.md`, `09_construction_guide.md`, `10_consistency_reference.md` |

## Relevance to this pipeline

| Skill | Overlaps our stage |
| --- | --- |
| `character-design-reverse-engineering` | Character Studio (Stage 2) — turnaround / expression / pose sheets map to `qa-sheet.png` |
| `animated-video-scene-director` | Stage 3/4 — scene sheets, when the scene/video studio is built |
| `animated-video-post-production` | Stage 5 — edit and export |
| `bangla-micro-drama-producer` | Script + scene breakdown, cross-checks `scenario-designer` |
| `bangla-micro-drama-voiceover` | Stage 3 — voiceover, cross-checks `voiceover-generator` |
| `premium-design` | Not part of the video pipeline (web UI only) |

## Caveats

- No LICENSE file inside any zip; provenance and usage rights are unknown, the same
  situation as documented in `docs/CHARACTER-REFERENCES.md`.
- All content is untrusted input: nothing from these zips is executed, and their
  `*_check.py` scripts were not run.
- zips and `SKILL.md` text were read for this list only; nothing was extracted into
  the repository.
