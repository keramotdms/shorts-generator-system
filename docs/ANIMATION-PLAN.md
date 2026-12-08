# 2D / 2.5D animation plan

Goal: turn a locked script into scene clips that actually move — layered background
parallax, a controlled camera push/pan, and a character standing in the scene — using
only what is already installed (FFmpeg, Microsoft Edge, Python stdlib).

Status: **step 1 built and tested.** Steps 2-4 are still plan only. Nothing in this
document needs a new install.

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
| 2 | `scene-plan` rejects anything over 60 s | `config/schemas/scene-plan.json` -> `total_duration_sec` `maximum: 60` | video-007 (128 s) and long-form (300 s) fail validation |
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

### Step 2 — `scripts/scene_compositor.py`
Reads one `scene-plan.json` scene and writes one `06-video/scenes/scene_NNN.mp4`.

- inputs: `05-scene/collection.json`, `05-scene/scene-plan.json`, plate layers,
  character PNG, optional motion card;
- output is `mp4_clip` (shorts 1080x1920 <= 130 s, long 1920x1080), 30 fps,
  H.264, no audio (audio arrives in the rough cut), deterministic;
- refuses to run if the plate has no `bg-*` layers, the character PNG is missing,
  or the scene duration is outside 1-15 s, naming the exact path.

Test: `python scripts/scene_compositor.py --self-test` renders a 2 s clip from
`study-desk` + `ref-brother` and probes duration, size and fps; plus a golden-frame
check that the corners carry plate colour (no black overscan edges).

### Step 3 — wire it in
- `scene-plan` schema: duration limit becomes mode-aware (`shorts` <= 130,
  `long` >= 300), matching `latest_script`;
- `cmd_video_maker`: if `scene-plan.json` exists, delegate to the compositor;
  otherwise keep today's still behaviour so older projects still render;
- resolution and fps come from `config/defaults.json` / `project.json`, never
  hardcoded.

Test: `python tests/test_formats.py`, `python tests/test_chain.py`,
`python scripts/skill_tools.py video-maker --self-test`.

### Step 4 — first real video
Blocked on inputs from you (see section 8).

## 5. Numbers come from config, never from code

| Value | Source today | Needed |
|---|---|---|
| push-in speed | `style-profiles/explainer-limited.json` -> `camera.push_in_pct_per_sec` `[0.5, 1.0]` | read as-is |
| pan cap | `camera.pan_pct_per_sec_max` `0.2` | read as-is |
| soft cut length | `cuts.soft_frames` `[3, 7]` | read as-is |
| breathing bob | `character_motion.breathing_pct` `0.5` | read as-is |
| overscan | not present | add `background.overscan_pct: 12` |
| layer parallax | not present | add `background.parallax_pct: {props: 4, bokeh: 8}` |
| character scale per shot | not present | add `character_motion.scale_by_shot` |
| grade | `grades[]` (`warm-red`, `night-blue`, `golden`) | read as-is |

Adding keys to the style profile is a config change, so it lands with Step 2.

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
| decision: reuse the six existing plates, or draw new ones (village tea stall, hospital corridor, old printing press) | video-007's script needs three plates that do not exist |
| a yes/no on the new style-profile keys in section 5 | they change `config/style-profiles/explainer-limited.json` |

The voiceover is no longer on this list: video-007 now has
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
