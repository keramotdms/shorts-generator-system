---
name: narrator-voice
description: Resolves the narrator and renders the voiceover take.
category: voice
status: implemented
phase: 3
type: script-backed
batch: G
schema: plan
---

> Context is always loaded via project-memory; all generated data lives under projects/<project>/.

# When to use

Use after the script is locked and `voiceover-organizer` has fixed the reading order, before `voiceover-tester` checks the take, `scenario-designer` reads the caption blocks and `audio-mixer` lays the music bed. Runs once per project.

# Purpose

Turn `projects/<project>/02-script/latest_script.json`, `config/style-bible.json` and `config/voice-catalog.json` into this project's narrator take: one voice for the whole Short, one delivery preset per spoken segment, the joined `voiceover.mp3`, the word timings in `captions.json` and a plan that tells `voiceover-tester` what the take was supposed to be. Nothing is hardcoded — the language and the gender come from the style bible's `voice` block, the voice id and every rate/pitch/volume come from `config/voice-catalog.json`, and `scripts/narrator_voice.py` holds no voice id, rate or pitch string of its own (the self-test greps the file for them). The hook segment is read with `roles.first`, the last segment with `roles.last`, every other segment with `roles.default`.

# Input

- `projects/<project>/02-script/latest_script.json`
- `config/style-bible.json`
- `config/voice-catalog.json`
- Context is read through project-memory from `config/channel.json` and `config/style-bible.json`; nothing niche/language/style is hardcoded.
- `PROJECT` environment variable (defaults to `_template`).

# Output

- `projects/<project>/03-voice/narrator-voice.json` — plan-schema hand-off: one item per spoken segment with its delivery preset and timings, plus narrator, audio and wpm details
- `projects/<project>/03-voice/voiceover.mp3` — the joined take at 44.1kHz mono
- `projects/<project>/03-voice/captions.json` — word timings shifted onto the joined timeline

- Format `json_utf8`: `projects/<project>/03-voice/narrator-voice.json`
- Format `mp3_voice`: `projects/<project>/03-voice/voiceover.mp3`
- Format `json_utf8`: `projects/<project>/03-voice/captions.json`

# Output format (short example)
```json
{
  "status": "PASS",
  "skill": "narrator-voice",
  "project": "bangla-finance",
  "generated_at": "2026-11-29T09:15:00+00:00",
  "language": "bn",
  "items": [
    {"id": 1, "action": "read hook with preset hook (+6%, +2Hz): এক কাপ কফির দাম ৳১২০",
     "reason": "roles.first -> preset \"hook\" (opening line, slightly faster and higher)",
     "start_sec": 0, "end_sec": 4.8},
    {"id": 2, "action": "read scene_1 with preset neutral (+0%, +0Hz): মাসে ৫০০০ টাকা সাশ্রয় করুন",
     "reason": "roles.default -> preset \"neutral\" (even narration for the body of the Short)",
     "start_sec": 4.8, "end_sec": 16.2}
  ],
  "constraints": [
    "one narrator for the whole Short: bn-BD-PradeepNeural (male, bn) resolved once from config/voice-catalog.json",
    "delivery only from catalogue presets: neutral +0% / +0Hz, hook +6% / +2Hz, finale -4% / -1Hz",
    "the hook segment uses roles.first, the last segment roles.last, every other segment roles.default - nothing is chosen in code",
    "bn narration stays inside 110-130 wpm (this take: 118.4 wpm)"
  ],
  "summary": "bn-BD-PradeepNeural read 2 segments (hook, neutral) in 16.2s at 118.4 wpm -> projects/bangla-finance/03-voice/voiceover.mp3.",
  "narrator": {"voice": "bn-BD-PradeepNeural", "gender": "male", "language": "bn", "locale": "bn-BD"},
  "segments": [
    {"scene_number": 0, "label": "hook", "role": "first", "preset": "hook",
     "rate": "+6%", "pitch": "+2Hz", "start_sec": 0, "end_sec": 4.8}
  ],
  "audio": {"path": "projects/bangla-finance/03-voice/voiceover.mp3", "duration_sec": 16.2,
            "sample_rate": 44100, "channels": 1, "words": 31, "wpm": 118.4,
            "wpm_band": [110, 130], "in_band": true},
  "counts": {"segments": 2, "caption_words": 31}
}
```

# Steps

1. Read `projects/<project>/02-script/latest_script.json`, `config/style-bible.json` and `config/voice-catalog.json` through project-memory. Validate the script against `config/schemas/latest_script.json` first; stop if any input is missing — the catalogue is what keeps voice ids out of the code.
2. Run `python scripts/skill_tools.py narrator-voice`. The script self-checks the catalogue before anything is rendered: every `defaults`/`presets` rate and pitch must match `^[+-]N%` / `^[+-]NHz`, every voice id must start with its locale, and every `roles` value must name an existing preset.
3. Resolve the narrator once: language from the script (falling back to the style bible's `voice.language`), gender from `voice.default_gender`, voice id from `voices.<language>.<gender>`. A missing gender or an unknown pair stops the run instead of guessing a voice.
4. Build the spoken segments in beat order — the hook, then every scene narration — and require at least two of them, because the plan schema needs at least two items. Each segment gets `roles.first` when it is the hook, `roles.last` when it is the final segment, `roles.default` otherwise, and the preset that role names.
5. Synthesize each segment on its own with `edge_tts.Communicate(..., rate=, pitch=, volume=, boundary="WordBoundary")` into `.tmp/narrator-voice/<project>/seg-NN.mp3`, measure it, and shift its word boundaries by the measured duration of the segments before it so a caption can never land in the wrong scene.
6. Join the parts with one ffmpeg concat pass re-encoded to `44100Hz` mono `libmp3lame` at 64k — edge-tts emits 24kHz, which the `mp3_voice` profile rejects. If the joined duration differs from the sum of the segments by more than 1s, fail instead of shipping a take that lost or repeated audio.
7. Build `captions.json` (language, gender, voice, shifted words, scene boundaries) and `narrator-voice.json` (items, constraints, narrator, segments, audio with wpm and band) and validate both **in memory** against `captions`/`plan` before writing either file, so a failure leaves no half-written output. The plan status is `WARN` when the take falls outside the catalogue's `wpm` band for its language.
8. Report `PASS narrator-voice: <voice> (<gender>, <language>) read N segments in X.Xs (…wpm, plan status …)` plus `OUTPUT` lines for the two JSON files.

**Acceptance criteria (numeric)**
- Exactly 3 output files: 1 plan JSON, 1 MP3, 1 captions JSON — all under `projects/<project>/03-voice/`.
- One voice id for the whole take, and that id appears nowhere in `scripts/narrator_voice.py`.
- A hook segment and a last segment receive different presets from a middle segment; a one-segment script receives `roles.default`.
- Word timings are monotonically non-decreasing and the last word ends no later than the take duration + 0.5s.
- The MP3 matches `mp3_voice` (mp3 container, 44100Hz, ≤2 channels, ≤120s).
- The plan passes `config/schemas/plan.json` and the captions payload passes `config/schemas/captions.json`.
- Rendering twice in a row yields the same voice, presets, segment order and timings (only `generated_at` differs).

# How to test

- `python scripts/skill_tools.py narrator-voice --self-test` → expected `PASS narrator-voice: config/voice-catalog.json loaded ...`, then the no-hardcoded-voice, resolution, delivery, schema and real-render PASS lines, ending with `PASS narrator-voice: narrator-voice self-test complete`. Without network the render line is `BLOCKED narrator-voice: ...` and the offline checks still pass.
- `PROJECT=<project> python scripts/skill_tools.py narrator-voice` → expected `PASS narrator-voice: bn-BD-... (male, bn) read N segments in X.Xs` and `OUTPUT projects/<project>/03-voice/captions.json` + `OUTPUT projects/<project>/03-voice/narrator-voice.json`.
- `python scripts/format_validator.py projects/<project>/03-voice/voiceover.mp3 mp3_voice` → expected `PASS`.
- **Listen to the take.** Play `projects/<project>/03-voice/voiceover.mp3`: the Bangla must be clear, the hook slightly quicker and the last line slower; a wrong numeral or a gender that does not match `voice.default_gender` is a FAIL, not a preference. Metrics are proxies — your ear decides.
- `python scripts/schema_validator.py plan projects/<project>/03-voice/narrator-voice.json` → expected no errors.
- Checklist: context came from project-memory; no voice id/rate/pitch in the code; no generated file lands inside a skill folder; `projects/_template/03-voice/*.json` is regenerated output and is not committed.

# Depends on / feeds into

script-writer and project-memory -> voiceover-tester, audio-mixer (and `voiceover.mp3` + `captions.json` feed the collector, scenario-designer and caption-maker exactly as `voiceover-generator` does)

# Failure handling

If a required input is missing or invalid, stop without writing a partial output, log the reason to `projects/<project>/08-final-test/error-log.jsonl` via error-log-keeper, and report the exact missing path. If `config/voice-catalog.json` has no voice for the style bible's language and gender, report both values and ask project-memory to extend the catalogue — never pick a voice id in code. If edge-tts is missing, report `BLOCKED: edge-tts` with the install line `python -m pip install edge-tts` (`pip.exe` is blocked by Application Control here; never change Windows application-control settings). If the network drops mid-take, delete the partial `voiceover.mp3` and re-run — never keep a take that only half rendered. If ffmpeg is unavailable, report `BLOCKED: ffmpeg` with the `FFMPEG_PATH` hint.
