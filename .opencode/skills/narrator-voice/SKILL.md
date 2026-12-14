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

Turn `projects/<project>/02-script/latest_script.json`, `config/style-bible.json` and `config/voice-catalog.json` into this project's narrator take: one voice for the whole Short, one delivery per spoken segment, the joined `voiceover.mp3`, the word timings in `captions.json` and a plan that tells `voiceover-tester` what the take was supposed to be. Nothing is hardcoded — the language and the gender come from the style bible's `voice` block, the voice id and every rate/pitch/volume come from `config/voice-catalog.json`, and `scripts/narrator_voice.py` holds no voice id, rate, pitch, model id or reference path of its own (the self-test greps the file for them). The hook segment is read with `roles.first`, the last segment with `roles.last`, every other segment with `roles.default`.

Two backends render the take, chosen by `config/style-bible.json` -> `voice.backend`:

- `edge-tts` (default): the catalogue's neural voice ids, one preset per segment.
- `clone`: IndicF5 renders **the creator's own voice** from the reference clips in `config/voice-catalog.json` -> `clone.references`. Each reference is a whole slice of the creator's own recording and carries the exact transcript of that slice. Because IndicF5 copies the delivery of its reference, a scene's `emotion` field selects the reference and therefore the performance: measured medians run 125 Hz (`grief`) to 156 Hz (`neutral`), but the audible difference is the delivery, not one pitch number. A scene without an `emotion` falls back to `clone.preset_references`. Clone mode needs the isolated `.venv-indicf5` interpreter (see `docs/voice-clone.md`); the main interpreter stays free of torch.

# Input

- `projects/<project>/02-script/latest_script.json`
- `config/style-bible.json` (including `voice.backend`)
- `config/voice-catalog.json` (edge voice ids + presets, and `clone.references`)
- For the clone backend: the source recording and sentence map the references were cut from (`projects/video-008/03-voice/voice-1.wav`, `.tmp/indicf5/sentence-map.json`), plus the script the reference texts are checked against. The clips themselves are generated, not committed: `*.wav` is ignored, so `scripts/build_voice_references.py` rebuilds them on demand and writes their text into the catalogue in the same step.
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

**When `voice.backend` is `clone`, steps 5-7 become**

5. Read `clone` and resolve every scene's reference from `emotion`, else `preset_references`. References are **whole clips** in `assets/voice/<name>.wav`, cut once by `scripts/build_voice_references.py` from the creator's own recording, and each carries the exact text of its slice in the catalogue. That text is matched to the script through the sentence map; the cutter refuses a pick below 0.7 match, a clip over 12 s, or a clip whose declared text differs. Never cut a reference from `03-voice/captions.json`: its timings were measured to describe a different take. Only the clips a scene uses are required: a missing one stops the run naming it, while an unused missing name (today `cta`) is `INFO`.
6. Load IndicF5 once (`clone.model`). The ungated mirror saved a `torch.compile`d checkpoint, so every transformer tensor is prefixed `ema_model._orig_mod.` and the repo's own loader silently loads **nothing** (the audio is noise). `scripts/clone_voice.py` strips the prefix, loads with `strict=False`, and fails unless missing and unexpected are both empty and one probe tensor matches exactly. `torch.compile` is patched to identity because Windows CPU builds ship no Triton.
7. Render one wav per segment with `seed = clone.seed_base + index`, at the reference chosen by `emotion` (or `preset_references`), then stitch with `clone.gap_sec` of silence. The joined take is then fitted to the script's `total_duration_sec` with one `atempo` pass (pitch preserved, e.g. 52.85 s -> 54.00 s), and **every timing is scaled by the measured result**, so voiceover and video share one length. Encode to `44100Hz` mono mp3. Never generate the whole text in one call: one file per scene is what makes the timings exact.
8. Build word timings with `clause_captions`: split the scene at `।`, `!`, `?`, `;`, `,`, `:` and `—`, apportion the measured **speech span** of that scene (not the file, which includes silence) by character length, then do the same inside each clause. Error stays inside one clause and cannot accumulate. The recogniser (faster-whisper in `.venv-align`) exists only to prove what a reference clip says, and is **not** in the caption path.

**Acceptance criteria (numeric)**
- Exactly 3 output files: 1 plan JSON, 1 MP3, 1 captions JSON — all under `projects/<project>/03-voice/`.
- One voice id for the whole take, and that id appears nowhere in `scripts/narrator_voice.py`.
- A hook segment and a last segment receive different presets from a middle segment; a one-segment script receives `roles.default`.
- Word timings are monotonically non-decreasing and the last word ends no later than the take duration + 0.5s.
- Clone backend: the take's measured duration equals the script's `total_duration_sec` within 0.1s (one atempo fit, pitch preserved), so the voiceover and the video are the same length by construction; every scaled caption still lies inside its scaled scene span.
- Clone backend: every word of every scene appears exactly once in `captions`; each scene's first caption starts at or after that scene's measured speech start and its last caption ends at or before the measured speech end; no caption's `scene_number` can be reached by a global shift of another scene.
- The MP3 matches `mp3_voice` (mp3 container, 44100Hz, ≤2 channels, ≤120s).
- The plan passes `config/schemas/plan.json` and the captions payload passes `config/schemas/captions.json`.
- Rendering twice in a row yields the same voice, presets, segment order and timings (only `generated_at` differs).

# How to test

- `python scripts/skill_tools.py narrator-voice --self-test` → expected `PASS narrator-voice: config/voice-catalog.json loaded ...`, then the no-hardcoded-voice, resolution, delivery, schema and real-render PASS lines, ending with `PASS narrator-voice: narrator-voice self-test complete`. Without network the edge-tts render line is `BLOCKED narrator-voice: ...` and the offline checks still pass. Under `.venv-indicf5` the demo renders through the clone instead (about two minutes), so clone mode never needs edge-tts.
- `python scripts/build_voice_references.py --list` → one line per usable sentence (time, duration, match, edge silence); `PASS ... wrote <name>.wav` when a `--pick` is cut.
- `PROJECT=<project> python scripts/skill_tools.py narrator-voice` → expected `PASS narrator-voice: bn-BD-... (male, bn) read N segments in X.Xs` and `OUTPUT projects/<project>/03-voice/captions.json` + `OUTPUT projects/<project>/03-voice/narrator-voice.json`.
- Clone backend, ~25 minutes for a 60s Short on CPU: `PROJECT=<project> .venv-indicf5\Scripts\python.exe scripts/skill_tools.py narrator-voice run` → one `SCENE narrator-voice: n/N <emotion> <sec>s in <sec>s` line per scene. Budget roughly 30x real time: 58s of speech ≈ 25-30 min, a 7-minute video ≈ 3 hours.
- Clone backend, wrong interpreter: running the same command with the main Python must print `FAIL narrator-voice: missing torch, ...` and name `.venv-indicf5` — an honest failure, not a crash. Nothing is written.
- `python scripts/format_validator.py projects/<project>/03-voice/voiceover.mp3 mp3_voice` → expected `PASS`.
- **Listen to the take.** Play `projects/<project>/03-voice/voiceover.mp3`: the Bangla must be clear, the hook slightly quicker and the last line slower; a wrong numeral or a gender that does not match `voice.default_gender` is a FAIL, not a preference. Metrics are proxies — your ear decides.
- `python scripts/schema_validator.py plan projects/<project>/03-voice/narrator-voice.json` → expected no errors.
- Checklist: context came from project-memory; no voice id/rate/pitch in the code; no generated file lands inside a skill folder; `projects/_template/03-voice/*.json` is regenerated output and is not committed.

# Depends on / feeds into

script-writer and project-memory -> voiceover-tester, audio-mixer (and `voiceover.mp3` + `captions.json` feed the collector, scenario-designer and caption-maker exactly as `voiceover-generator` does)

# Failure handling

If a required input is missing or invalid, stop without writing a partial output, log the reason to `projects/<project>/08-final-test/error-log.jsonl` via error-log-keeper, and report the exact missing path. If `config/voice-catalog.json` has no voice for the style bible's language and gender, report both values and ask project-memory to extend the catalogue — never pick a voice id in code. If edge-tts is missing, report `BLOCKED: edge-tts` with the install line `python -m pip install edge-tts` (`pip.exe` is blocked by Application Control here; never change Windows application-control settings). With `voice.backend=clone`, a missing torch stack is `BLOCKED: clone stack` naming `.venv-indicf5` — never install into the main interpreter and never change Application Control to make a blocked DLL load. If a scene asks for a reference clip that is not on disk, stop and name both the clip and the scene: the clone engine must never run without the creator's voice, and an unused missing clip (today `cta`) stays `INFO`. Never invent or paraphrase a missing line, especially a CTA. If the network drops mid-take, delete the partial `voiceover.mp3` and re-run — never keep a take that only half rendered. If ffmpeg is unavailable, report `BLOCKED: ffmpeg` with the `FFMPEG_PATH` hint.
