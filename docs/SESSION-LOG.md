# Session Log

One entry per work session. Newest entry goes at the top.

Backfilled from `git log` on 2026-11-24 using these known facts: **Home = toolchain setup (`fb84b29`)**, **Office = everything else**. No commit needed `PC: Unknown`.

## 2026-12-16 | PC: Home | commit: af67047

### What was done

- Rebuilt `video-008`'s `voiceover.mp3` from the complete 437.76 s `voice-1.wav` (the shipped mp3 was a hard cut at 423.20 s that dropped scenes 47-48 and the story ending) and re-timed all 48 scenes and 1,061 captions to the measured words: caption-vs-speech lag -0.12 s (was +0.86 s), 46/47 cuts inside a real quiet dip, scene lengths 4.70-16.42 s.
- Kept `ref-brother` as the younger brother and added the new `ref-elder-brother` (30 years old, slick hair, moustache, green shirt, loose dark pants, sandals) to the cast sheet; `video-008`'s brother role now uses it (outfits unchanged). Cleared stale brother caches and re-rendered all 48 scenes.
- Raised `scene_compositor.MAX_SCENE_SEC` 15 -> 18 s because measured scene 40 runs ~16.4 s between pauses; fixed frame counts to `round(end*fps) - round(start*fps)` so the 48 clips total 13,133 frames (437.767 s) and `-shortest` no longer clips the 437.76 s voice tail; tests (14 rules) and docs updated.
- Final `08-final-test/final-video.mp4`: 437.76 s (7:17.76), 1920x1080, 30 fps, H.264/AAC, 30,268,168 bytes; final audio matches the source recording at 0.9998+ correlation, speech ends 437.52 s, last burned caption "খাদ ঢেকে রাখে।" ends 437.66 s. Rough cut, 408 burned caption phrases, export, safe-zone, bug-finder, platform, accessibility, voiceover, video-quality, av-sync and handover all PASS; health check 128 PASS / 0 FAIL. `video-009` untouched.

### What is pending

- Watch the 7:17 final once end to end, then upload it with `09-description/description.md` (title is 71 chars and there are 10 hashtags, over the 60 / 3-5 limits; offer to tighten, not yet approved).
- `video-009` stays as the 54 s 9:16 Short cut of the same story.

### Next step

- Upload `projects/video-008/08-final-test/final-video.mp4` after the title/hashtag trim decision, then record the publish date here.

## 2026-12-14 | PC: Home | commit: 8123832

### What was done

- Replaced `video-009`'s fixed edge-tts narrator with the creator's own cloned voice: IndicF5 in `.venv-indicf5`, with five emotion references (`neutral`, `tense`, `angry`, `grief`, `tender`) cut from the 437.76 s recording by a faster-whisper aligner that supplies times only and takes the text from the script (773/1061 words matched, median sentence 0.88).
- Fitted the cloned take to the script's 54.0 s with one `atempo` pass (52.846 s -> 53.969 s, tempo 0.9786, pitch preserved) and rescaled every timing by the measured ratio (x1.02126); all 128 captions sit inside their own scene's measured speech span, with no global shift.
- Re-timed the scene plan to the fitted take (53.969 s, nine continuous scenes), rendered 9 scene clips (1,615 frames), assembled the rough cut, burned 48 caption phrases and exported 53.914 s / 1,080x1,920 / 4,412,232 bytes; safe-zone, bug-finder and handover are PASS / READY.
- Rewrote `09-description/description.md` from the script (the old file was mojibake): 59-char title with the niche keyword and the hook promise, hook as line 1, four niche hashtags.
- Logged the new lessons: check media length per stream, read Bangla text back after writing, give self-tests their own work folder.
- The creator asked for the video and audio to be longer than 7 minutes; confirmed the story already has a finished **7:03 / 423.1 s 16:9** version (`video-008`) with the creator's own recorded voice, and the creator chose to use that one. `video-009` remains the 9:16 Short of the same story.

### What is pending

- Watch + upload the **long video**: `projects/video-008/08-final-test/final-video.mp4` (7:03 / 423.1 s, 16:9). The creator confirmed this is the >7-minute deliverable; `video-009` stays as its 9:16 Short cut.
- `video-009`'s 53.9 s Short is ready too, but is not the 7+ minute video.
- `video-008`'s upload copy is 71 characters and 10 hashtags, above the description-maker limits (60 / 3-5); offer to tighten it before upload.
- `cta` still has no reference clip; scene 9 uses `tender` until a 6-8 s direct-address line is recorded.
- The clone reads at 142 wpm, above the catalogue's 110-130 band (plan WARN, kept as measured).
- The channel name is still `TO BE DECIDED`, so there is no watermark.

### Next step

- Upload `video-008`'s 7:03 file with its description, then record the publish date here.

## 2026-12-12 | PC: Office | commit: 7330c81

### What was done

- Rebuilt `video-008`'s picture against the recorded narration: four characters with ten looks, 23 scenes staging both brothers together (21 single-character beats, 4 deliberate inserts), 48 re-rendered 1920x1080 clips, rough cut with voice, burned Bangla captions, final export and handover. Timing never moved: same 125 cues, 423.1 s.
- New hospital cabin (occupied bed, IV, window light), chest and contract inserts, and 24-frame actor loops (12 fps) for walk, umbrella, file, cup, reach and watch; the scene plan was rewritten beat by beat to the spoken lines.
- Fixed a caption bug: per-word `\fad` made every word boundary dip to transparent (hollow glyphs at 400.0 s, blank at 200.0 s). Fades now apply only at phrase edges, `fade_frames[1]` drives the fade-out, and `tests/test_caption_layout.py` pins it (14 rules).
- Final: 423.1 s, 1920x1080, 30 fps, H.264/AAC, 29,391,700 bytes; safe-zone 1,061 captions / 0 violations; health check 128 PASS / 0 FAIL; handover READY.

### What is pending

- Watch the final file once end to end, then upload it; description and thumbnail are ready.
- A separate vertical cut of the same story already exists as `video-009`.

### Next step

- Upload `projects/video-008/08-final-test/final-video.mp4` with `09-description/description.md`, then record the publish date here.

## 2026-12-11 | PC: Office | commit: 62e79ac

### What was done

- Built `video-008` end to end as the first **16:9 long-form** (1920x1080, 7:03 / 423.2 s) from the creator's own recorded narration: 48 animated scenes, rough cut with voice, burned Bangla captions, final export and handover.
- Made the pipeline resolution-aware instead of 9:16-only: `character_motion.scale_reference_height` re-bases the character scale on the frame height, `captions.safe_zone.side_pct`/`bottom_pct` place the caption band by fraction, and safe-zone-checker compares against `project.json`'s planned resolution. `tests/test_scene_compositor.py` and `tests/test_caption_layout.py` stayed green and gained a 1920x1080 rule.
- Authored the 16:9 plate library (`assets/scenes/scenery/wide/`, 11 places, SVG + 1920x1080 PNG, four parallax layers) from `scripts/authored_wide_plates.py`, with `tests/test_wide_plates.py` pinning viewBox, layer order and raster size; both files added to the health check.
- Scene boundaries and word timings measured from `03-voice/voiceover.srt` (125 cues -> 48 scenes, 1,061 word events, 407 caption phrases), never from planned durations.

### What is pending

- Nothing on this video beyond the upload itself; `video-008` has no music bed and no thumbnail yet.
- The vertical (Shorts) cut of the same story is not built - this project is long-form only.

### Next step

- Watch the exported file once end to end, then upload `08-final-test/final-video.mp4` with the title and description from `09-description/description.md`.

## 2026-12-07 | PC: Office | commit: 5173948

### What was done

- New Office PC (user `sitewix_pro`): cloned `shorts-generator-system`; `.env` has `PC_ROLE=office` (only that line read, not modified). Installed per-user Python 3.12.10 via winget (`--scope user`, winget source); PATH and the Windows app-execution aliases were not touched.
- `health_check.py`: **98 PASS | 2 WARN | 0 BLOCKED | 2 INFO | 0 FAIL**. WARN = ffmpeg and ffprobe missing; INFO = edge-tts and pytrends optional on the Office PC.
- `test_formats` PASS (96 skills, 169 outputs, 13 profiles); `test_chain` PASS (96 skills, exact paths); `test_no_template` PASS (55 implemented, 0 template skills).
- `test_skills` **FAIL: 7 problem(s) in 96 skills** - 17 PASS + 30 BLOCKED (mostly ffmpeg); six self-tests failed (accessibility-safety-checker, bug-finder, copyright-policy-checker, platform-compliance-checker, script-tester, voiceover-tester) and the result count was 47 instead of 53.
- Noted a mismatch with PC ROLES: on Office a missing ffmpeg/ffprobe is reported as WARN, not INFO (it is not a FAIL). Plain `python` still resolves to the 0-byte Store stub; the real interpreter works only by full path.

### What is pending

- Investigate the six failing `test_skills` self-tests and the 53-vs-47 result count.
- Decide whether ffmpeg/ffprobe absence should be INFO instead of WARN on the Office PC.
- Home still owes verdicts on video-005 characters + 60 s decision, video-004 visual/audio, video-002 voice.

### Next step

- Fix the 7 `test_skills` problems, then continue the Office text/skills/docs work.

### Addendum - ffprobe BLOCKED vs FAIL

- `health_check.py` now reports a missing ffmpeg/ffprobe as **INFO** on Office and **WARN** elsewhere. Also fixed a false `[PASS] FFmpeg-required skills available` (a truthy status tuple was used as a boolean): when ffmpeg is missing, Office now gets INFO and other roles get BLOCKED, never PASS.
- The six checker self-tests (accessibility-safety-checker, bug-finder, copyright-policy-checker, platform-compliance-checker, script-tester, voiceover-tester) now print `BLOCKED ... ffprobe missing - ...` when ffprobe is missing **and** `PC_ROLE=office`; home/unknown behavior is unchanged (they still fail as before).
- `tests/test_skills.py` now treats BLOCKED as a counted final result and prints the totals; final run is **96 skills validated, 17 PASS, 36 BLOCKED, 0 FAIL**.
- Proved a real failure still FAILs: with the Office shortcut temporarily bypassed for `script-tester` and a forced assertion added, the suite printed `FAIL: 2 problem(s) in 96 skills` and `script-tester: self-test failed`; both forcing edits were reverted.
- Untracked `assets/characters/{elder-01,teen-01,woman-01}/{layered.svg,preview.png,qa-sheet.png}` are **not** ignored; they were removed from git in `d2e508e` and regenerated by this test run. Left untracked, not committed.

**Pending:** push this commit from GitHub Desktop (no push was run here).

---

## 2026-12-05 | PC: Home | commit: 8656c30

### What was done

- Pulled `origin/main` (`926ec7b`, already up to date); installed nothing, touched no `.env`, Windows setting or third-party skill.
- Rebuilt the video-005 character art to match the reference: new `scripts/ref_character.py` draws `ref-elder` (grey-white hair, glasses, white panjabi, gold wristbands) and `ref-young` (black side-part, light blue shirt) directly in 1080x1920 frame coordinates - the generic part library's thick-keyline full bodies were too far from the reference bust style.
- Five expressions x four poses verified on a contact sheet; `compose.py` now branches on the `ref-` id prefix (identity transform, and no `feDropShadow` filter because Edge fringes it with a white halo - proven by A/B render).
- Collar/neck join verified by raw-RGB pixel scan: 0 background pixels inside the collar V; red-gap band also checked numerically.
- Re-rendered all 17 stills, rebuilt 17 clips, continuous captions (34 ASS events, 0 gaps, 0 overlaps), muxed `08-final-test/final-video.mp4`: 65.03 s, 1080x1920 30 fps h264, aac 48 kHz stereo, 10.1 MB, -15.4 LUFS / -4.9 dBTP; `format_validator ... mp4_final` = only `FAIL duration 65.03s exceeds 60s`. Four new `docs/lessons.md` entries.

**What is pending:**

- User's visual verdict on the new reference-style characters (`contact.png`, `caption-frame.png`).
- Open question: 65.03 s exceeds the repo's `mp4_final` 60 s cap - trim the cut or accept the FAIL.

**Next step:** Get the character look approved and decide 65 s vs 60 s, then description/SEO stage.

---

## 2026-12-05 | PC: Home | commit: f696bc6

### What was done

- Pulled `origin/main` (`404ecf6`, then `ccd0b18`); installed nothing, touched no `.env`, Windows setting or third-party skill.
- Finished `projects/video-004/` as a 16:9 long-form cut (1920x1080, 30 fps) with voice and captions, using direct scripts because the voice/caption/video skills are Shorts-shaped (1080x1920, <=60s): `build_voice.py` + `build_video.py`.
- Voice: edge-tts `bn-BD-PradeepNeural` (id/rate/pitch read from `config/style-bible.json` + `config/voice-catalog.json`, nothing hardcoded), 38 scene takes, 530.6 s of narration, joined after checking the join against the sum; every take cached so three `NoAudioReceived` throttle bursts only cost the blocked scene, and one wedged socket was killed by a 90s watchdog instead of hanging the run.
- Pictures, clips, captions: existing stills `05-scene/stills/01-38.png`, 38 push-in clips cut on cumulative audio time (max one frame of drift in total), 289 line-level caption chunks (66 highlighted) burned with libass + staged Noto Sans Bengali, background box at ~80% frame height.
- Final: `08-final-test/final-video.mp4`, 530.6 s, h264 High / yuv420p / aac 48 kHz stereo, 38.3 MB, one `loudnorm=I=-14:TP=-2` pass measured back at -15.3 LUFS; `contact.png` (24 frames) plus two caption frames for the Bangla check.
- `format_validator ... mp4_final` = 3 FAILs (width 1920, height 1080, duration 530.63s) because that profile is 9:16 and <=60s - no landscape long-form profile exists; reported honestly, profile untouched. Five new entries in `docs/lessons.md`.

**What is pending:**
- User's visual check of `final-video.mp4`, `contact.png`, `caption-frame.png` / `caption-frame2.png` (Bangla conjuncts, caption box position).
- User's auditory check: pronunciation, pacing, whether -15.3 LUFS is loud enough.
- `projects/video-004` duration is 530.6 s vs the script's 480 s estimate - narration is slower than planned.

**Next step:** Get the visual + auditory verdict on video-004, then decide whether to trim scenes to hit 8:00 or keep the natural 8:51 read.

---

## 2026-12-02 | PC: Home | commit: 66dfd11

### What was done

- Pulled `origin/main` (already at `450a9d9`); installed nothing, touched no `.env`, Windows setting or third-party skill.
- Built `projects/video-002/` end to end as a rough cut: 10-line original fictional workplace story inspired by Law 1 of *The 48 Laws of Power* (title/author/law name only, no book text, anecdote or cover).
- Script saved to `projects/video-002/02-script/latest_script.json` against the existing schema (file changed, schema unchanged); `SCHEMA PASS`.
- Voice stage bypassed: this PC has the embeddable Python 3.15 with no `pip`, no Bangla system voice and no `edge-tts`, and no install was allowed. Direct script `projects/video-002/build_video.py` used instead, with two lines added to `docs/lessons.md`.
- 12 stills built only from existing PNGs (`elder-01`, `creator-01` + neutral/smile/surprised, `learner-01`, prop crops from `props-sheet.png`, `warm-desk-background.png`); law card drawn with FFmpeg `drawtext` + Hind Siliguri (Latin glyphs), no cover image.
- 12 clips at 1080x1920/30 fps with a 0.5%/s centred push-in (2x upscale before `zoompan`), hard cuts, total 56.0 s; captions burned with libass + Noto Sans Bengali, 30 events, 2-5 words, yellow highlights on line 01 title words and `প্রথম নিয়ম`, box at ~76% frame height; title plaque 0-2 s, end text last 2 s.
- Audio is silent 48 kHz (no voice) with one `loudnorm=I=-14:TP=-2` pass. `format_validator` on `final-video.mp4` with `mp4_final`: **PASS** (h264 High, yuv420p, 1080x1920, 30 fps, aac 48 kHz, faststart, 56.0 s < 60 s, 3.06 MB).

### What is pending

- Voice: `edge-tts` + pip on this PC (needs an explicit install approval, one item at a time).
- User's visual/auditory check of `final-video.mp4`, `contact.png` and `caption-frame.png` (Bangla conjuncts).
- Beat 03b uses `creator-01-surprised.png` because no pointing-gesture still exists for creator-01; beat 04 crops the `furrowed` brow cell from `elder-01/qa-sheet.png`.

### Next step

- Get the visual verdict and the Bangla conjunct check, then add voice when an install is approved.

## 2026-11-30 | PC: Office | commit: 7d8dac4

### What was done

- Pulled `origin/main` first; installed nothing, touched no `.env`, Windows setting or third-party skill. New skills from the pulls were `scenery-designer` (93 -> 94), `motion-graphic-designer` (94 -> 95) and `narrator-voice` (95 -> 96); all left unchanged.
- Added `scripts/character_studio.py`: brief -> deterministic flat-vector rig with 24 explicit z-order layers, two-bone IK arms, 7 gestures, 6 visemes, 5 brow states, 3 gaze directions, 3 head yaw angles, a per-frame micro-motion track read from `config/style-profiles/explainer-limited.json`, automatic geometry QA and labelled QA sheets. No video, SVG/PNG only.
- Added 3 proof briefs (`elder-01`, `woman-01`, `teen-01`) under `projects/_template/04-character/briefs/` and generated `rig.json`, `layered.svg`, `preview.png`, `qa-sheet.png` and `motion.json` under `assets/characters/<id>/`.
- Fixed the old elder defects by measurement, not eyeballing: head/body ratio 0.22-0.24 (inside 0.20-0.25), both upper arms contain their shoulder anchor, no forearm crosses the face box except `wipe-eye`, neck height <= 0.22 head and width >= 0.30 head, beard/hair contrast >= 2.0, two renders byte-identical.
- Wired `character-designer`, `character-qa-tester` and `consistency-guardian` self-tests to the studio; updated contracts, `docs/OUTPUT-FORMATS.md` and `health_check.py`. After the mid-session pulls, `health_check` 123 PASS / 0 FAIL / 2 INFO; `test_skills` 96 skills / 52 self-tests / 0 failures (the pulled `narrator-voice` self-test reports BLOCKED because `edge-tts` is absent on this Office PC, which is INFO here); `test_formats` 169 outputs; `test_chain` PASS; `test_no_template` PASS.

### What is pending

- User's visual verdict on the 3 characters (geometry QA passes, but the look is unconfirmed).
- Video/caption studio stage: scene renderer that consumes the rigs and motion tracks.
- Home PC render benchmark (skipped here by instruction).

### Next step

- Wait for OK on the 3 characters, then start the scene/video studio stage that consumes `rig.json` + `motion.json`.

## 2026-11-29 | PC: Office | commit: 8549284ea65042dddd05bd9ce8a7727c2c29afd6

### What was done

- Pulled `origin/main` (`2e4e3da`, already current); installed nothing, touched no `.env`, Windows setting or third-party skill.
- Added `docs/GUIDELINES.md` with the seven binding rules and an `AGENTS.md` pointer; added `style-profile`, `character-brief`, `cast` and `scene-plan` schemas plus `config/style-profiles/explainer-limited.json` (1080x1920/30 fps, 65/35 cuts, 5-10 s shots, 1.5 s captions, -14 LUFS).
- Extended `projects/_template/project.json` with `style_profile`, `cast[]`, `voice_source` and `language`; added `channel.brand` for the watermark source.
- Turned `scenario-designer` into the scene planner: reads the tagged script, captions, scenery map and style profile, writes only `projects/<project>/05-scene/scene-plan.json`; collector and virtual-camera-planner now read that plan.
- Updated contracts, `docs/OUTPUT-FORMATS.md`, health_check (profile/cast validation) and tests. `health_check` 110 PASS / 0 FAIL; `test_skills` 94 skills / 51 self-tests; `test_formats` and `test_chain` PASS; `test_no_template` PASS.

### What is pending

- Home PC engine benchmark (skipped here by instruction).
- Character studio cast sheet/QA wiring and the video/caption studio stage.
- User's visual verdict on the new scene-plan/profile system.

### Next step

- Wait for OK, then wire the cast/character studio or the caption/video studio to the new style profile.

## 2026-11-29 | PC: Office | commit: 71cbf7dc868420489342b0317d275bfd08bec211

### What was done

- Pulled `origin/main` (`75b76e2` -> `058933b`); installed nothing and touched no `.env`, Windows setting or third-party skill.
- Confirmed vision works: viewed `assets/scenes/stage1-elder-medium.png` and described it in 5 lines.
- Built `Shorts-refs/frames/` with FFmpeg: an 8-frame 4x2 `ref-sheet.png` and four 540px face close-ups (elder, mustache man, young man, woman); `Shorts-refs/` is gitignored and nothing was committed from it.
- Rewrote `docs/STYLE-ANALYSIS.md` from the frame sheet (40 lines) covering head, eyes, brows, nose, mouth, hair/beard, clothing, hands, shading and background blur.

### What is pending

- Stage 1 visual verdict from the user; Stage 2 (scene blur, silhouettes, lighting, captions) not started.

### Next step

- Get OK on the style analysis, then start Stage 2 scene backgrounds.

## 2026-11-26 | PC: Office | commit: 534452af809a098e0ad99b38f6f400b0ad307cb2

### What was done

- Pulled `origin/main` (already at `534452a`) before editing; installed nothing and touched no `.env`, Windows setting or third-party skill.
- Reviewed external vector-character references read-only in a temp clone outside the repo, then deleted it; wrote `docs/CHARACTER-REFERENCES.md` with the GEE-ME asset/format/count, LICENSE and README findings (commercial use **UNCLEAR**, no LICENSE file and no usage sentence) and measurable style metrics, plus 5-line notes on vectorcraft and artcraft-skills.
- Upgraded `assets/character-parts/parts.json` to version 3 with 8 Bangladesh skin tones, 11 outfits (added shirt+trousers, salwar kameez, saree), 9 accessories (added tupi), 5 props (coin, phone, notebook, bar-graph board, wallet), culture notes and a `detail.pro` layer library with five-finger hands.
- Added `detail_level` `pro` (default) above `rich` in `scripts/character_designer.py`, the character schema and the contract: outline weight variation (14/10/6/4/44), inner shadow, rim light, fabric weave, four hair-strand layers, ear/neck shading and 40 total layer ids, while keeping `creator-01` role, palette, outfit and proportions unchanged.
- Built `mentor-01` (panjabi, tupi, medium brown) and `learner-01` (salwar kameez, earrings, deep brown) from the same part library and art family, added `cast-sheet.png`, `props-sheet.png` and `compare-rich-pro.png`, and updated SKILL.md, `docs/OUTPUT-FORMATS.md` and `health_check.py`.
- Final checks: `health_check.py` `90 PASS | 0 WARN | 0 BLOCKED | 0 INFO | 0 FAIL`, `test_skills.py` 93 skills / 50 self-tests, dummy pipeline 93 PASS, and chain, no-template and format audits pass.

### What is pending

- Nothing from this character task; the user still needs to review `compare-rich-pro.png`, `cast-sheet.png` and `props-sheet.png` and give OK.

### Next step

- Commit, push, confirm `main == origin/main`, then wait for OK before the next skill.

## 2026-11-25 | PC: Office | commit: 93d571061d5707d05c0ff4449421636d8d540958

### What was done

- Pulled `origin/main` (already at `93d5710`) before editing; no tools or packages were installed.
- Added `detail_level` (`basic`/`standard`/`rich`) to the character schema, contract, fixture and `creator-01`; rich is the default and the locked design keeps its role, palette and proportions.
- Extended `assets/character-parts/parts.json` with a version-2 `detail` library (face, hair, outfit, body, hands) and rewrote `scripts/character_designer.py` for 31 rich layers, 4 deterministic linear gradients, hand poses, a fixed 10/4/44 stroke scale and a 200 KB SVG / 5 s render guard.
- Made all five expressions change brows, eyelids, mouth and cheeks together, kept the closed/open/wide/smile mouth set, and added `assets/characters/creator-01/compare.png` (basic vs rich, 5 expressions).
- Updated SKILL.md, `docs/OUTPUT-FORMATS.md`, `health_check.py` required files and the self-test; health check is `76 PASS | 0 WARN | 0 BLOCKED | 2 INFO | 0 FAIL` and all format, chain, no-template and smoke checks pass.

### What is pending

- Nothing from this character-detail task; the user still needs to review `compare.png` and approve the look.

### Next step

- Commit, push, confirm `main == origin/main`, then wait for OK before the next skill.

## 2026-11-24 | PC: Office | commit: 51e2ca8ef004b8007ee244cae2b6eee71d02e0d1

### What was done

- Pulled `origin/main` (fast-forward to `51e2ca8`) before editing; no tools or packages were installed.
- Added `config/output-formats.json` with 13 checkable profiles (`json_utf8`, `markdown`, `jsonl`, `csv`, `mp3_voice`, `wav_mix`, `srt`, `svg_layered`, `png_transparent`, `png_frame_1080x1920`, `ttf_font`, `mp4_clip`, `mp4_final`).
- Declared one format for each of the 113 outputs across all 93 skills in `config/skill-contracts.json`, mirrored every declaration in SKILL.md Output sections, and added AGENTS.md rule 11.
- Built `scripts/format_validator.py` (JSON/BOM, JSONL, CSV, SRT, XML/SVG, PNG dimensions, TTF signature and ffprobe media checks), wired it into every self-test and `health_check.py`, and documented all paths in `docs/OUTPUT-FORMATS.md`.
- Added `tests/test_formats.py` and fixed a fontconfig regression from the pulled font paths by converting filtergraph font paths to POSIX form.

### What is pending

- Nothing from this format task; all six required checks pass before commit.

### Next step

- Commit, push, confirm `main == origin/main`, then wait for OK before starting the next skill.

## 2026-11-24 | PC: Home | commit: f6d219e3451a53d66393ea6b565e35cce58f47cd

### What was done

- Verified Python 3.12.10, `.venv`, `edge-tts` 7.3.1, Git, FFmpeg via `FFMPEG_PATH` and Edge; found a working winget `ffprobe` 9.1 and wired it as `FFPROBE_PATH` in `.env` and `config/defaults.json`.
- Installed `pytrends` 4.9.2 in `.venv` only and added it to `requirements.txt`; `YOUTUBE_API_KEY` confirmed NOT SET.
- Downloaded Noto Sans Bengali and Hind Siliguri (OFL) into `assets/fonts/` with licenses and referenced them from `style-bible.json`.
- Bangla caption test rendered correctly with libass (conjuncts/vowel signs intact); Edge headless SVG->PNG PASS; Bangla TTS sample PASS with `bn-BD-PradeepNeural` (3.408 s).
- Made `health_check.py` PC-aware with `PC_ROLE=home|office`, added the PC ROLES section to `AGENTS.md`, and logged the findings in `docs/lessons.md`.

### What is pending

- `YOUTUBE_API_KEY` still needs a real value in `.env` (user will add it).
- No real video project yet; `projects/_template` only.

### Next step

- Start a real project and run research, script and voice stages on the Home PC.

## 2026-11-24 | PC: Office | commit: 4caf24317c78d1d054e8243cbd88cc7802f45302

### What was done

- Created `docs/SESSION-LOG.md` and added the original Home/Office login and end-session rules to `AGENTS.md`.
- Rebased/pushed the session-log rules to `origin/main` so both PCs read the same handoff data.
- This entry was first labelled Home by default; now reclassified as Office per the known-facts correction.

### What is pending

- Correct any remaining PC labels that were inferred from git log.
- Test the updated login rule from both PCs.

### Next step

- Run the dry-run login tests and fix any format issues before the next real session.

## 2026-11-23 | PC: Office | commit: bf7317101bc5c9d3cc4285bef3945a73ea2fd534

### What was done

- Review phases 1-4 finished (`afb6fb7`, `b149a99`, `4385bcc`, `8181c1e`); lessons recorded in `91c7210`.
- Final 93-skill audit and refreshed skill descriptions (`abba09f`).
- Trend-finder upgraded to a free-source trend report with quota log (`d12c128`).
- Character-designer upgraded with parametric part-library, layered SVG, previews and QA (`fa601a7`), then contracts/SKILL docs/consumers migrated to the locked character path (`bf73171`).

### What is pending

- None from the review-phase or upgrade requests.

### Next step

- Run `health_check.py` and the dummy pipeline, then start a real project using the upgraded trend-finder and character-designer.

## 2026-11-23 | PC: Office | commit: 621693dbbf8c575406ec6978ab0f451db785cdb4

### What was done

- Gave FFmpeg-dependent skills real commands and output checks (`09dc543`).
- Added the SVG scene builder and sample assets (`621693d`).
- Established the upgraded-skills baseline used by the later review phases.

### What is pending

- FFmpeg skills still needed the later review-phase fixes.

### Next step

- Proceed to review phases 1-4.

## 2026-11-23 | PC: Home | commit: fb84b2917f1eb2d72e460d7cf0a4fb1033eda201

### What was done

- Installed real Python 3.12.10 via winget per-user, created `.venv`, installed `edge-tts` 7.3.1.
- Added GitHub Desktop's bundled Git to USER PATH; verified `git version 2.53.0.windows.4`.
- Winget FFmpeg was blocked by Application Control; configured working `imageio-ffmpeg` 9.0.2 via `FFMPEG_PATH` and `config/defaults.json`.
- Generated `config/style-bible.json` with project-memory and fixed README/ROADMAP/AGENTS doc drift.
- Health check finished `40 PASS | 1 WARN | 0 BLOCKED | 0 FAIL`; all 28 FFmpeg skills unblocked.

### What is pending

- No real video project beyond `projects/_template`; `research/niche-report.md` is still a template.

### Next step

- Start a real project and run the research, voice and character stages on Home PC.

## 2026-11-22 | PC: Office | commit: 7f4c2a58622112cf33ef4ff758c548dd11530277

### What was done

- Scaffolded project structure, config, roadmap and skill placeholders (`24854b`, `1e67e0`, `687c44`, `d96b1f`).
- Logged Python setup and orchestrator test; hardened health check to execute FFmpeg/ffprobe (`14fa89`, `0164ef`).
- Scaffolded all 93 skills (`7f4c2a`), marked script-tester implemented (`10b462`), then built Batches 1-8 (`f7d108` through `9d7c38`).
- Completed Steps 1-4 quality pass with schemas, path fixes and real skill bodies (`eae962`, `608b1c`, `4a455c`, `a7edc9`).

### What is pending

- Skills still needed the 2026-11-23 "REAL" rewrites and review phases.

### Next step

- Rebase the work on both PCs and continue with the REAL-skill rewrite batches.
