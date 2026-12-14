# Voice references

Short clips of the channel's real voice, one per emotion. `narrator-voice` uses them with
the `clone` backend (see `docs/voice-clone.md`).

They are **not** in git (`.gitignore` ignores `*.wav`). They are cut from the 7-minute
recording by `scripts/build_voice_references.py`; hand-recording is only needed for a line
the recording does not contain.

## Where the clips come from

- **Source audio:** `projects/video-008/03-voice/voice-1.wav` (437.76 s).
- **Times:** `faster-whisper` in `.venv-align` transcribes that recording once into
  `.tmp/indicf5/sentence-map.json`. The recogniser supplies **only the times**.
- **Text:** always the project script. Recognised words (Whisper writes Bangla as
  Devanagari) are matched to the script by transliteration + consonant skeleton, and a
  sentence is usable only at **match ≥ 0.7** - so the text declared next to a clip is what
  the audio actually says.
- **Edges:** each clip is cut with at least 0.10 s of silence on both sides. The engine
  refuses anything under 0.08 s, because a clipped word makes the model mispronounce the
  whole take.
- **Length:** 3–9.5 s. F5 copies the delivery of the whole clip, so longer is not better.

## Building or changing a clip

```powershell
# 1. See every usable sentence: time, duration, match, edge silence, text
.venv-indicf5\Scripts\python.exe scripts\build_voice_references.py --list

# 2. Put the chosen sentence's text into config/voice-catalog.json -> clone.references.<name>.text

# 3. Cut the chosen sentences (a range joins consecutive sentences into one clip)
.venv-indicf5\Scripts\python.exe scripts\build_voice_references.py `
  --pick neutral=31 --pick tense=33 --pick angry=39-41 --pick grief=69 --pick tender=74
```

`--dry-run` prints the cut windows without writing. The catalogue text is a promise; the
sentence map proves the audio keeps it. The cutter refuses any pick whose text differs from
the catalogue (or matches below 0.6), so a clip and its transcript cannot drift apart.

| Name | Emotion | Length | Today's sentences |
|---|---|---|---|
| `neutral.wav` | calm, measured narration | 3.42 s | 31 |
| `tense.wav` | held-in frustration, pressed | 4.97 s | 33 |
| `angry.wav` | hard, raised, the accusation | 10.65 s | 39–41 |
| `grief.wav` | low, heavy, slow | 9.34 s | 69 |
| `tender.wav` | warm, quiet | 5.12 s | 74 |
| `cta.wav` | direct, energetic, to the viewer | - | **not in the recording** |

The recording is a story, not direct address: it has no sign-off line. `cta` stays
`INFO` in the self-test, and a scene that asks for it stops with a clear error until the
creator records one 6–8 s line into `assets/voice/cta.wav` and enters the same text in the
catalogue.

## Format

`.wav` at 44.1 / 48 kHz mono is ideal; `.mp3`/`.m4a` work. Keep each clip between 2 and
10 seconds.

## Checking a clip

```powershell
.venv-indicf5\Scripts\python.exe scripts\skill_tools.py narrator-voice --self-test
```

`PASS ... clone reference clip(s) on disk` lists each clip's length. A clip that starts or
ends mid-word fails with `reference <name> is clipped` and says how much silence it found.
A missing `cta` is `INFO`, not a failure.
