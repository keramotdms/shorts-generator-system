# 2D / 2.5D animation plan

Goal: turn a locked script into scene clips that actually move — layered background
parallax, a controlled camera push/pan, and a character standing in the scene — using
only what is already installed (FFmpeg, Microsoft Edge, Python stdlib).

Status: **steps 1-5 built and tested; video-007 renders 14 animated clips, a
rough cut with the narration and a captioned 113 s MP4.** The remaining gap is
content (three plates) plus the polish listed in section 7. Nothing here needs a
new install.

## 1. What "2.5D" means here

| Layer | Source | Motion |
|---|---|---|
| `bg-vignette` | plate SVG group | fixed, full frame |
| `bg-bokeh` | plate SVG group | parallax ×1.08, soft blur |
| `bg-props` | plate SVG group | parallax ×1.04 |
| `bg-base` | plate SVG group | camera push/pan ×1.00 |
| character | transparent character PNG | breathing bob, optional blink |
| motion card | `05-scene/motion/mg-NN.png` | cut in on the planned scene |
| captions | `07-edit/captions.json` | burned later, unchanged |

Real 3D is out of scope. This is flat art moved in depth -- the standard short-form
explainer look.

## 2. Proven today (measured, no new install)

| Check | Result |
|---|---|
| Plate layers are separable | `assets/scenes/scenery/study-desk.svg` and `street-night.svg` carry `bg-base`, `bg-props`, `bg-bokeh`, `bg-vignette` groups |
| Transparent character render | Edge `--default-background-color=00000000` gives `pix_fmt=rgba`, corner alpha `0` (verified on `ref-brother` via `ref_fullbody.frame_svg`) |
| Character + plate composite | 3 s clip built at 1080x1920 with a 6% push-in: `.tmp/smoke/composite.mp4` |
| Fonts + libass for captions | already in `assets/fonts/`, `subtitles`/`ass` filters present |

So the missing piece is **composition logic**, not tooling.

## 3. Blockers today (exact locations)

| # | Blocker | Where | Effect |
|---|---|---|---|
| 1 | Scene clips are a still PNG, resolution hardcoded | `scripts/skill_tools.py` -> `cmd_video_maker` (`scale=1080:1920`, no `zoompan`, no overlay) | no camera, no character, no 16:9 |
| 2 | `scene-plan` rejects anything over 60 s | `config/schemas/scene-plan.json` -> `total_duration_sec` `maximum: 60` | video-007 (128 s) and long-form (180 s+) fail validation |
| 3 | No `05-scene/scene-plan.json` exists for any project | `projects/*` | `scenario-designer` is prompt-only and has never been run |
| 4 | `svg_to_png` always flattens onto white | `scripts/svg_scene_builder.py` -> `svg_to_png` | character PNGs are opaque; alpha flag not passed |
| 5 | Character clips are opaque white | `assets/characters/anim/*/*.mp4` (boss corner `255,255,255`, `yuv420p`) | clips cannot be overlaid on plates; single-frame PNGs can |
| 6 | Camera and lip-sync plans are write-only | `virtual-camera-planner`, `lipsync-motion-planner` outputs | nothing reads them |

## 4. Build order (one step, then stop for OK)

### Step 1 — transparent + layered rasterizer — DONE
`scripts/svg_scene_builder.py`

- `svg_to_png(..., transparent=False, width=WIDTH, height=HEIGHT)` adds
  `--default-background-color=00000000` only when transparent, and checks the
  produced size against the requested size;
- `split_layers(plate_svg, out_dir, overscan=1.4)` copies `<defs>` into every layer
  and writes one transparent PNG per `bg-*` group, refusing a plate that lacks any
  of the four layers and naming the layer that is missing;
- `png_has_alpha()` reads the PNG colour type so the test can prove alpha instead
  of assuming it;
- new CLI: `split-layers --plate <svg> --out-dir <dir> [--overscan 1.4]` and
  `character ... --transparent`.

Test: `python scripts/svg_scene_builder.py --self-test`

```
PASS svg-scene-builder: 3 expressions, background and scene validated
PASS svg-scene-builder: PNG 1080x1920 rendered with installed Edge
PASS svg-scene-builder: transparent character render carries an alpha channel
PASS svg-scene-builder: 4 plate layers split at 1.2x, upper layers transparent
```

Measured on `study-desk.svg` at 1.4x: four PNGs at 1512x2688, `bg-base` opaque by
design (`rgb24`), `bg-props`/`bg-bokeh`/`bg-vignette` `rgba`.

### Step 2 — `scripts/scene_compositor.py` — DONE
Reads one `scene-plan.json` scene and writes one `06-video/scenes/scene_NNN.mp4`.

- inputs: `05-scene/scene-plan.json`, `05-scene/collection.json` (for the visual
  prompt that picks the expression), `project.json`, the style profile, the plate
  SVG and the cast id in `speaker`;
- `build_spec()` is a pure function: it turns one plan entry into frame count,
  per-layer zoom/pan, character scale, floor line and grade numbers, so the maths
  is unit tested without FFmpeg;
- the plate is split once per project, then each layer gets `zoompan` with its own
  speed (`bg-base` slowest, `bg-bokeh` fastest, `bg-vignette` locked to the screen);
- the character PNG is rendered transparent once per expression/pose, measured with
  FFmpeg's `bbox` filter, and placed so its feet sit on
  `character_motion.floor_y_pct`; it breathes with `breathing_pct` / `bob_period_sec`;
- output is `mp4_clip` (Shorts 1080x1920, long 1920x1080), 30 fps, H.264
  `yuv420p`, no audio — the voiceover joins in the rough cut;
- refuses with the exact value when: the scene is outside 1-18 s, the grade id is
  unknown, the speaker is not a cast id, the shot type has no scale entry, the
  camera move is bigger than `background.overscan_pct`, or the plate has no `bg-*`
  groups / the wrong aspect ratio.

Test: `python scripts/scene_compositor.py --self-test`

```
PASS scene-compositor: deeper layers move faster, vignette stays in screen space
PASS scene-compositor: 5 invalid plans refused with the offending value named
PASS scene-compositor: a plate without bg-* groups is refused
PASS scene-compositor: 2.00s clip is 1080x1920 h264/yuv420p at 30.0 fps with no audio
PASS scene-compositor: character overlay changes the frame (PSNR 19.4 dB)
PASS scene-compositor: all four corners carry plate colour at 0.05s, 1.0s and 1.95s
```

Measured speed on this PC: a 9.8 s scene renders in about 37 s (four layers,
character, 30 fps), so a 113 s Short is roughly 8 minutes.

### Step 3 — wire it in — DONE
- `scene-plan` schema: `total_duration_sec` is mode-aware — a 9:16 plan allows up
  to 130 s, a 1920x1080 plan must reach 180 s (same if/then/else shape as
  `latest_script`);
- `cmd_video_maker`: when `05-scene/scene-plan.json` exists it delegates to the
  compositor and writes `06-video/video-maker-report.json` with `mode: 2.5d`;
  projects without a plan keep the old still-image renderer;
- resolution and fps come from `project.json` and the style profile, not from a
  hardcoded `scale=1080:1920`.

Test: `python tests/test_scene_compositor.py` (12 rules), `python tests/test_formats.py`,
`python tests/test_chain.py`, `python tests/test_no_template.py`.

### Step 4 — first real video
Scene plan, project file and collection for video-007 exist and all 14 clips
render (`06-video/scenes/scene_001..014.mp4`, 113.03 s total), the rough cut
carries the narration, and `07-edit/captioned.mp4` is 1080x1920, 30 fps, with
the captions burned in and `+faststart` for upload. Four story plates were
drawn for this script (village-rain, tea-stall-dawn, press-room,
hospital-corridor), so the picture now matches the narration instead of
reusing a night street for a monsoon village.

### Step 5 — captions that are readable (`scripts/caption_layout.py`) — DONE
The first burn-in drew 293 px letters near the top of the frame: libass lays an
SRT out on a 288-line virtual canvas, so `FontSize` and `MarginV` are not pixels.
The burn-in now writes an ASS file with `PlayResX`/`PlayResY` set to the real
frame, so both numbers are pixels.

- `group_words()` joins the word timings into 2-5 word phrases (profile
  `words_per_caption`), breaking on an 18-character cap, a scene cut, or a pause
  over 0.45 s. One word per caption would flash ~4 times a second.
- one `Dialogue` line per spoken word, so the current word is highlighted with
  the profile's `highlight_colors`; a dark brand colour is lightened until it
  reads on a dark frame.
- the band comes from the profile: `safe_zone.bottom` 420 px, `side` 72 px,
  `font_size_pct` 0.054. Measured on a real frame: the longest 18-character
  phrase is 816 px wide (936 px available) and covers 72.7-78.0 % of the height,
  inside the profile's `y_pct` `[72, 80]`.

Test: `python tests/test_caption_layout.py` (12 rules).

Known limit: the caption band ends just above the plate's dark floor strip, so a
caption can overlap the character's shoes. That is deliberate — the bottom
420 px are the platform's own UI area.

## 5. Numbers come from config, never from code

| Value | Source | Status |
|---|---|---|
| push-in speed | `camera.push_in_pct_per_sec` `[0.5, 1.0]` | read |
| pan cap | `camera.pan_pct_per_sec_max` `0.2` | read |
| soft cut length | `cuts.soft_frames` `[3, 7]` | read |
| breathing bob | `character_motion.breathing_pct` `0.5` | read |
| overscan | `background.overscan_pct` `12` | added |
| layer parallax | `background.parallax_pct` base 0 / props 4 / bokeh 8 | added |
| screen-space layer | `background.screen_layers` `["bg-vignette"]` | added |
| character scale per shot | `character_motion.scale_by_shot` | added |
| floor line | `character_motion.floor_y_pct` `0.80` | added |
| bob period | `character_motion.bob_period_sec` `3.2` | added |
| caption font size | `captions.font_size_pct` `0.054` of the frame height | added |
| caption outline | `captions.outline_pct` `0.05` of the font size | added |
| caption phrase length | `captions.words_per_caption` `[2, 5]`, `phrase_max_chars` `18` | read / added |
| caption pause break | `captions.phrase_gap_break_sec` `0.45` | added |
| caption safe zone | `captions.safe_zone` top 220 / bottom 420 / side 72 | read |
| caption highlight | `captions.highlight_colors[0]` `#F2C14E` | read |
| grade | `grades[]` (`warm-red`, `night-blue`, `golden`) | read |

## 6. Verification

1. Self-test per step (real ffmpeg run, not a mock).
2. Golden frames at 0 %, 50 %, 100 % of a clip: corners must carry plate colour,
   character must stay inside the caption safe zone (`top 220`, `bottom 420`,
   `side 72` for shorts).
3. `python scripts/format_validator.py <clip> mp4_clip` must PASS.
4. `python tests/test_formats.py`, `tests/test_chain.py`, `tests/test_no_template.py`,
   `python scripts/health_check.py` stay green.
5. Honest failure: missing plate layer, missing character, out-of-range duration
   must fail with the exact path, never a silent fallback.

## 7. Honest limits

- **No lip sync.** Mouth motion needs a mouth layer plus `captions.json` alignment;
  that is Level 4, not this plan.
- **Parallax only works on 4-layer plates.** `projects/video-004/05-scene/svg/*.svg`
  are flat single-layer `1920x1080`; they can zoom but cannot parallax.
- **Story plates are drawn, not generated.** `scenery-designer` still produces the
  six palette-fitted library plates. A story that needs a place outside that set
  (a village path, a hospital) needs a new SVG authored by hand; the layer split
  and the alpha check are what keep it honest.
- **Plates are 1080x1920 only.** A 1920x1080 long-form video needs the plates
  re-rendered at 16:9; same for the character PNGs.
- **One character per scene** in Step 2. Two-shots need a second overlay slot and
  are a follow-up.
- **Still opaque clips.** Unless Step 1's transparent mode is used, the existing
  `assets/characters/anim/*.mp4` clips cannot be composited.

## 8. What is needed from you

| Item | Why |
|---|---|
| cast per role (e.g. video-007: brother -> `ref-brother`, narrator -> `ref-young`, father -> `ref-father`) | the compositor needs one character id per speaker |

The plates are no longer on this list. video-007 needed a rain-soaked village
path, a tea stall at dawn, a hospital corridor and an old press room, so four
story plates were drawn in the same flat-vector language and split into the same
four parallax layers:

| Plate | Used by |
|---|---|
| `assets/scenes/scenery/village-rain.svg` | scenes 1, 2, 6, 7 |
| `assets/scenes/scenery/tea-stall-dawn.svg` | scenes 3, 4 |
| `assets/scenes/scenery/press-room.svg` | scene 5 |
| `assets/scenes/scenery/hospital-corridor.svg` | scenes 12, 13, 14 |

They are authored assets, not `scenery-designer` output: that skill still
generates exactly its six palette-fitted plates. These four are hand-drawn to
match a specific story, and `svg_scene_builder.split_layers()` proves each one
carries `bg-base`, `bg-props`, `bg-bokeh`, `bg-vignette` and that the three upper
layers keep alpha. To reuse them, point `scene_plate` at the file — the
compositor checks the plate exists and the layers split.

The remaining six scenes reuse the existing library plates (bedroom-night,
study-desk), because they are close-up or insert shots where the background is
mostly dark and the story is carried by the character.

The voiceover is no longer on this list either: video-007 has
`03-voice/voiceover.mp3` (bn-BD-PradeepNeural, 44.1 kHz mono, 113.06 s) and
`03-voice/captions.json` (260 word events, 14 scene boundaries).

### Measured timeline for video-007 (real voice, not the plan)

| Scene | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| script `duration_sec` | 11.0 | 12.0 | 11.0 | 8.0 | 10.0 | 9.0 | 10.0 |
| speech in `captions.json` | 5.50 | 8.15 | 8.79 | 7.12 | 8.77 | 8.42 | 6.76 |
| screen time (to next start) | 6.50 | 9.15 | 9.80 | 8.10 | 9.73 | 9.40 | 7.73 |

| Scene | 8 | 9 | 10 | 11 | 12 | 13 | 14 |
|---|---|---|---|---|---|---|---|
| script `duration_sec` | 11.0 | 9.0 | 9.0 | 8.0 | 5.0 | 7.0 | 8.0 |
| speech in `captions.json` | 7.94 | 7.33 | 7.46 | 7.32 | 4.75 | 4.58 | 6.21 |
| screen time (to next start) | 8.88 | 8.31 | 8.46 | 8.29 | 5.75 | 5.59 | 7.28 |

Total: script planned 128 s, the voice speaks 99.11 s, the file is 113.06 s
because edge-tts drops ~1 s of silence at every sentence end (13 gaps of
0.94-1.01 s). So **screen time per scene = next scene start - this scene start**,
and the last scene runs to `total_duration_sec`. Reading `duration_sec` from the
script would stretch every clip ~25 % too long.

Consequence for Step 2: the compositor takes its duration from
`captions.json` `scene_boundaries`, never from `latest_script.json`.

## 9. Effort estimate

| Step | Size | Depends on |
|---|---|---|
| 1 transparent + layers | small | nothing |
| 2 compositor | medium (the real work) | Step 1 |
| 3 schema + wiring | small | Step 2 |
| 4 first video | medium | your voiceover, cast, plates |
