# How to use the Shorts production system

Every video is a folder under `projects/<project>/`. Set `PROJECT=my-video` (or use the default `_template`) before starting. Niche, language, location and style are **never typed into a prompt** — they are always read through `project-memory` from `config/channel.json` and `config/style-bible.json`.

## 0. One-time setup (do this once per channel)

Type:

```text
Use the project-memory skill with PROJECT=_template. Read config/channel.json and write config/style-bible.json. Never hardcode niche or language.
```

Expected: `config/style-bible.json` exists and contains `channel.niche`, `channel.language`, `channel.audience_location`.

If `config/channel.json` has a null value, the skill will stop and ask you once. Answer, then repeat this prompt; it saves the answer through project-memory.

Optional: when FFmpeg is usable, set `FFMPEG_PATH` to the executable before any video skill. While it is blocked, those skills report `BLOCKED ...` and the pipeline continues without a FAIL.

## 1. New video idea → research

```text
Use the book-finder skill with PROJECT=my-video. Find 3 niche ideas from config/channel.json via project-memory and write projects/my-video/01-research/niche-report.md.
```

```text
Use the trend-finder skill with PROJECT=my-video. Read free YouTube/Google/manual sources from project-memory and write research/trend-cache/trend-report.json.
```

Optional depth: `competitor-analyzer`, `audience-persona-builder`, `fact-checker`, `content-calendar` use the same pattern.

## 2. Story → hook → script

```text
Use the story-thinker skill with PROJECT=my-video. Turn projects/my-video/01-research/niche-report.md and research/trend-cache/trend-report.json into projects/my-video/02-script/story.json using the cached niche/language/style.
```

```text
Use the hook-writer skill with PROJECT=my-video. Write a 3-second hook into projects/my-video/02-script/hook.json.
```

```text
Use the script-writer skill with PROJECT=my-video. Write projects/my-video/02-script/latest_script.json (30-60s, 9:16) using story.json + hook.json + style context.
```

```text
Use the script-tester skill with PROJECT=my-video. Audit projects/my-video/02-script/latest_script.json and write the report to projects/my-video/02-script/script-tester.json.
```

## 3. Voice

```text
Use the voiceover-generator skill with PROJECT=my-video. Generate projects/my-video/03-voice/voiceover.mp3 and word timings projects/my-video/03-voice/captions.json from latest_script.json; read language from project-memory.
```

```text
Use the caption-maker skill with PROJECT=my-video. Turn projects/my-video/03-voice/captions.json into projects/my-video/07-edit/captions.json with safe-zone data, then burn it into projects/my-video/07-edit/captioned.mp4 and write projects/my-video/07-edit/caption-maker.json.
```

`voiceover-captions` is a legacy pointer only; use the two skills above.

## 4. Character + scene

```text
Use the character-designer skill with PROJECT=my-video. Read config/style-bible.json through project-memory and write assets/characters/creator-01/character.json plus its SVG/PNG expressions.
```

```text
Use the scenario-designer skill with PROJECT=my-video. Build projects/my-video/05-scene/scenario-designer.json from the final script and style context, plus assets/scenes/warm-desk-background.svg and assets/scenes/scene-warm-desk-smile.png.
```

## 5. Collect + render video

```text
Use the script-voice-character-collector skill with PROJECT=my-video. Combine projects/my-video/02-script/latest_script.json, projects/my-video/03-voice/voiceover.mp3, assets/characters/creator-01/character.json and assets/scenes/scene-warm-desk-smile.png into projects/my-video/05-scene/collection.json (including scene_images[] and scenes[]).
```

```text
Use the video-maker skill with PROJECT=my-video. Render projects/my-video/06-video/scenes/ from collection.json using FFMPEG_PATH.
```

If this prints `BLOCKED video-maker: ffmpeg ...`, leave it — the block is reported, not failed. Everything else can continue.

### Animated scenes (2.5D)

When `projects/my-video/05-scene/scene-plan.json` exists you can render moving clips instead
of stills. The scene plan is written by the scenario-designer and must take its `start`/`end`
from `03-voice/captions.json` (`scene_boundaries`), never from the script's `duration_sec`.

```powershell
python scripts\scene_compositor.py --project my-video --scene 3
python scripts\scene_compositor.py --project my-video --all
python scripts\format_validator.py projects\my-video\06-video\scenes\scene_003.mp4 mp4_clip
```

- input: `05-scene/scene-plan.json`, `05-scene/collection.json`, `project.json`,
  `config/style-profiles/<style_profile>.json`, the plate SVG and the cast id in `speaker`;
- output: `06-video/scenes/scene_NNN.mp4` — 1080x1920 (Shorts) or 1920x1080 (long form),
  30 fps, H.264, `yuv420p`, no audio (the voiceover joins in the rough cut);
- the plate's four depth layers move at different speeds, the camera pushes in by
  `camera.push_in_pct`, the character stands on the floor with a breathing bob and the
  grade shifts warm/cool from `grades[]`.

It refuses, with the exact path or value, when the plate is missing a `bg-*` layer, the
`speaker` is not a cast id, the grade is unknown, the camera move is larger than
`background.overscan_pct`, or the scene is shorter than 1 s / longer than 18 s.

Where plates come from: `scenery-designer` generates the six palette-fitted library
plates, all drawn for 1080x1920. A story that happens somewhere else needs its own SVG in
`assets/scenes/scenery/` — video-007 added `village-rain.svg`, `tea-stall-dawn.svg`,
`press-room.svg` and `hospital-corridor.svg`. Keep the same four layer ids
(`bg-base`, `bg-props`, `bg-bokeh`, `bg-vignette`); `svg_scene_builder.split_layers()`
rasterises them and refuses a plate that is missing one, and `tests/test_scene_compositor.py`
covers the rule.

Long form (1920x1080) cannot reuse those: the compositor refuses a plate whose
`viewBox` is not the project's frame. `scripts/authored_wide_plates.py` therefore
authors the 16:9 library in `assets/scenes/scenery/wide/` — eleven places, each as
`.svg` plus a 1920x1080 `.png`, all with the same four layer ids. Run it with
`python scripts\authored_wide_plates.py` (add `--only <name>` for one plate);
`tests/test_wide_plates.py` pins the viewBox size, the layer order and the raster size.
Note the file stem is the cache key for `.tmp/scene-compositor/layers/`, which is why
the wide plates carry a `-wide` suffix instead of shadowing the vertical ones.

Test it: `python scripts\scene_compositor.py --self-test`

## 6. Edit

```text
Use the rough-cut-assembler skill with PROJECT=my-video. Assemble projects/my-video/06-video/scenes/ into projects/my-video/07-edit/rough-cut.mp4.
```

If `03-voice/voiceover.mp3` exists the narration is laid on the cut in the same
step (`-c:v copy`, AAC 128k), so every later step already has audio.

```text
Use the caption-maker skill with PROJECT=my-video. Produce projects/my-video/07-edit/captions.json and burn projects/my-video/07-edit/captioned.mp4.
```

`caption-maker` reads the word timings, joins them into 2-5 word phrases and
writes `07-edit/captions.ass`, then burns it. The numbers come from the style
profile's `captions` block, so nothing is hardcoded to 1080x1920:

| Number | Where it comes from |
|---|---|
| font size | `font_size_pct` (0.054 of the frame height = 104 px on 1080x1920) |
| outline | `outline_pct` (0.05 of the font size) |
| side margin | `safe_zone.side_pct` (0.0667 of the width = 72 px on 1080x1920) |
| bottom margin | `safe_zone.bottom_pct` (0.2188 of the height = 420 px, the platform's own UI area) |
| words per caption | `words_per_caption` `[2, 5]`, `phrase_max_chars` 18 |
| pause break | `phrase_gap_break_sec` 0.45 s |
| highlight colour | `highlight_colors[0]`, lightened only if it is too dark to read |

The margins are fractions of the frame, so the same profile lands at the same
relative spot on a 1080x1920 Short and on a 1920x1080 long-form frame. The
absolute `safe_zone.side` / `safe_zone.bottom` / `safe_zone.top` pixels stay in
the profile as the 9:16 reference values, and are only used when a profile
predates the `*_pct` keys.

An ASS file is used instead of SRT because libass lays SRT out on a 288-line
canvas: `FontSize=44` on a 1920 px frame becomes about 293 real pixels and
`MarginV=220` jumps to the top of the screen.

```text
Use the safe-zone-checker skill with PROJECT=my-video. Validate projects/my-video/07-edit/captions.json and write projects/my-video/07-edit/safe-zone-checker.json.
```

All other editing skills (animator, transitions, color, audio sync, thumbnails) follow the same `Use the <skill> skill with PROJECT=my-video` pattern and read FFMPEG_PATH when needed.

Export the one canonical final video before final tests:

```text
Use the render-export-optimizer skill with PROJECT=my-video. Export projects/my-video/07-edit/captioned.mp4 to projects/my-video/08-final-test/final-video.mp4 and write projects/my-video/07-edit/render-export-optimizer.json.
```

Every later skill (bug-finder, platform/accessibility checkers, handover, publishing) reads that exact path.

## 7. Final test

```text
Use the bug-finder skill with PROJECT=my-video. Check projects/my-video/08-final-test/final-video.mp4 and write projects/my-video/08-final-test/bug-finder.json.
```

```text
Use the platform-compliance-checker skill with PROJECT=my-video. Validate the final video and metadata against YouTube Shorts and Facebook Reels rules.
```

## 8. Description / SEO → handover

```text
Use the description-maker skill with PROJECT=my-video. Write projects/my-video/09-description/description.md using the final script and style context.
```

```text
Use the handover skill with PROJECT=my-video. Verify projects/my-video/08-final-test/final-video.mp4, projects/my-video/07-edit/captions.json and projects/my-video/09-description/description.md, then write projects/my-video/10-publish/handover.md and projects/my-video/10-publish/handover-check.json.
```

Expected: `ready: true`. If any asset is missing, handover writes both files but exits non-zero and lists the exact missing paths; fix them and repeat.

### Upload SEO pack (every video)

Every time a finished video is handed over, give the creator a copy-paste SEO pack (saved next to the description as `projects/<project>/09-description/seo-pack.md`) with:

- **Author / channel name** (from `config/channel.json` `brand.name`; ask once if it is still `TO BE DECIDED`)
- **Title** (<=60 chars) plus 1-2 alternative titles
- **Description** (same as `description.md`)
- **Tags** (YouTube Tags field, comma-separated, <=500 chars)
- **Hashtags** (3-5, specific to this video — do not force the channel niche word if the story is not about it)
- **Pinned comment** (one engaging question)
- **গল্পের শিক্ষা** — one line, starting with `গল্পের শিক্ষা:`, saying what the story teaches; also placed in the description
- **Category, Language, Audience, Made for kids**
- **Thumbnail path** and a short upload checklist

## Shortcut: voiceover + SRT → captioned video

Use this when you already have a recorded voiceover and a subtitle file and do
not need the animated scene pipeline. It burns the Bengali subtitles with
libass and the fonts in `assets/fonts/`, then validates the result against the
`mp4_final` profile.

Input:

- a voiceover audio file (`.mp3`, `.wav`, `.m4a`)
- an SRT file: UTF-8, no BOM, `-->` timestamps
- a background: `color:0xRRGGBB`, a still image, or a looping video clip

Output: `projects/<project>/08-final-test/final-video.mp4` (or `--out <path>`).

```powershell
$env:PROJECT="my-video"
python scripts\make_captioned_video.py `
  --voice projects\my-video\03-voice\voiceover.mp3 `
  --srt   projects\my-video\03-voice\captions.srt `
  --background color:0x1e2a38
```

- `--mode auto` (default) picks the shape from the audio duration: 1080x1920
  and at most 130 s for shorts, 1920x1080 and at least 180 s for long-form.
  Audio between 130 s and 180 s fails, because it fits neither profile.
- `--font` defaults to `Hind Siliguri`; `--crf`/`--preset` control x264 quality.
- A wrong duration, a BOM, a malformed timestamp or a missing font fails before
  or after rendering instead of shipping a broken file.

This path skips the scene pipeline: the video is your audio plus burned
captions over one background. Real 2D scenes still need
`projects/<project>/05-scene/collection.json` and its PNGs/clips.

## Testing the whole system (no real media needed)

```powershell
python tests\smoke\run_dummy_pipeline.py
python tests\test_skills.py
python tests\test_captioned_video.py
python scripts\health_check.py
```

The dummy pipeline uses a 5-second fixture at `tests/fixtures/latest_script.json`, writes to `projects/dummy/`, and prints `PASS`, `FAIL` or `BLOCKED` for every one of the 96 skills.
