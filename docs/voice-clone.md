# Voice cloning (IndicF5)

How `narrator-voice` renders the creator's own voice.

The channel's voice is the creator's own voice. `narrator-voice` has two backends:

| Backend | Engine | Voice comes from |
|---|---|---|
| `edge-tts` | Microsoft neural voices | `config/voice-catalog.json` → `voices` |
| `clone` | IndicF5 (AI4Bharat, MIT, 0.35B) | the creator's own recording, sliced into references |

`config/style-bible.json` → `voice.backend` chooses. Nothing about the choice lives in code.

## Why IndicF5

- Free, MIT-licensed, runs on CPU, supports Bangla.
- Zero-shot: it copies the **delivery of a reference clip**, so emotion comes from performing, not from a filter. There is no `[sad]` tag and no emotion embedding.

Measured on the five clips now on disk (median F0 over voiced frames, librosa YIN 70–320 Hz):

| Reference | Duration | Median pitch | Pitch spread |
|---|---|---|---|
| neutral | 3.42 s | 156 Hz | 61.4 |
| tense | 4.97 s | 137 Hz | 46.9 |
| angry | 10.65 s | 135 Hz | 50.2 |
| grief | 9.34 s | 125 Hz | 54.6 |
| tender | 5.12 s | 134 Hz | 54.5 |

That is why per-scene `emotion` works: the reference decides the performance. The medians overlap, so this is not a pitch ladder — `grief` sits lowest, and the rest differ in delivery (pace, attack, weight) rather than in a single number.

## The isolated environment

Everything lives in `.venv-indicf5/` (git-ignored, ~5 GB with the model cache). The main Python is never touched.

```powershell
.venv-indicf5\Scripts\python.exe -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
.venv-indicf5\Scripts\python.exe -m pip install --no-deps https://github.com/AI4Bharat/IndicF5/archive/refs/heads/main.zip
.venv-indicf5\Scripts\python.exe -m pip install "transformers==4.49.0" "numpy==1.26.4" soundfile vocos torchdiffeq x_transformer librosa matplotlib pydub tqdm jieba pypinyin safetensors
```

Notes:

- Use **AI4Bharat's** `f5_tts` code, not the mirror's copy.
- `f5_tts/model/__init__.py` imports `Trainer`, which pulls `wandb`, `datasets` and `accelerate`; that import is removed in the installed package because inference never trains.
- Weights come from the ungated mirror `Anjan9320/IndicF5` (the official `ai4bharat/IndicF5` repo is gated). ~1.4 GB, cached under `%USERPROFILE%\.cache\huggingface`.

## Running it

```powershell
$env:PROJECT="video-009"
.venv-indicf5\Scripts\python.exe scripts\skill_tools.py narrator-voice run
```

With the main Python it stops immediately:

```
FAIL narrator-voice: missing torch, transformers, ...; the clone backend needs its isolated environment ...
```

That is deliberate. Nothing is written on that path.

### Length: the script decides

The clone reads each scene at its own pace, so a 54 s script can come out at 52.8 s. The take is
therefore fitted to the script's `total_duration_sec` with a single `atempo` pass (measured
52.846 s -> 53.969 s at tempo 0.9786, pitch preserved) and every timing is scaled by the measured
result (x1.02126). The voiceover, the captions and the video then share one length; the video's
scene cuts come from the scaled spans, not from the script's per-scene estimates.

## References and emotion

Each reference is one short clip of the creator's own voice, declared in
`config/voice-catalog.json` → `clone.references` with its **file** and the **exact text that
is said in it**. Six names are declared; five clips are generated from the 7-minute
recording, and `assets/voice/README.md` holds how they were cut.

A scene gets its reference from:

1. `scenes[i].emotion` in `latest_script.json` when present, else
2. `clone.preset_references[preset]` (`hook`/`neutral`/`finale`).

An unknown emotion stops the run and lists the valid names. Today: `neutral`, `tense`,
`angry`, `grief`, `tender`, `cta`.

### The first design was mis-wired (measured)

The original design cut reference windows out of `projects/video-008/03-voice/voice-1.wav`
using `03-voice/captions.json` and the scene plan, and attached each window's text from the
script. Measured afterwards:

| Check | Result |
|---|---|
| `captions.json` total | 423.20 s |
| `voice-1.wav` / `voiceover.mp3` | 437.76 s / 423.20 s, identical audio |
| pauses ≥0.25 s in the audio | 56 |
| sentence gaps in the timings | 72 |
| pause-centre drift, first vs last | +2.6 s … +68 s |
| audio at 5.74–6.89 s ("pause" in the timings) | −12 dB speech |

The word timings do not describe that audio: they belong to a different take of the same
script. So every emotion reference was given the words of one sentence over the audio of
another. F5 copies the **timbre** anyway — which is why the first 7-second test sounded
like the creator — but the pronunciation falls apart and the emotion has nothing to do
with the line. A `tender` window even contained **no complete sentence** at all.

### The fix: the recogniser supplies times, the script supplies text

`scripts/build_voice_references.py` cuts the clips from a sentence map produced by
`faster-whisper` (`medium`, int8, CPU) in `.venv-align`. The recogniser is never trusted
with the words:

- Whisper transcribes the 437.76 s recording in **18 s silence-split chunks** (unchunked it
  collapsed to 23 garbled words over 30 s; chunked: 25 pieces, 1105 words, 1550 s).
- Whisper writes Bangla as **Devanagari**, so recognised words are matched to the script by
  a transliteration table + consonant-skeleton Needleman–Wunsch.
- Alignment result: **773/1061 script words (73%)**, median sentence match **0.88**,
  **60/70** sentences at ≥0.60.
- A sentence is cuttable when match ≥0.7, both edges have ≥0.10 s of silence and the clip
  is 3–9.5 s. That left **22 clean standalone sentences**, enough to cover five emotions.
- The cutter writes the clip; the catalogue already declares the text for that sentence, and
  the cutter **refuses** any pick whose text differs from it (or matches below 0.6). So the
  file and its transcript still cannot drift, after the fact.

So a reference is still a whole recorded clip (never two sources glued together), but its
bounds now come from the audio itself instead of from timings that describe another take.

Two guards keep this class of bug loud instead of silent:

- A reference is a **whole recorded clip** whose text is declared next to it, so bounds
  and transcript cannot come from two different sources.
- `check_edges` refuses any clip with less than 0.08 s of silence at either end, because a
  clipped word is a transcript the audio does not contain. It flagged the very clip from
  the first successful test (0.07 s of tail silence).


## Captions are anchored per scene, not by alignment

The clone emits **one file per scene**, so each scene's real start and end are exact. `clause_captions` apportions each scene's measured speech span (silence trimmed by energy, not assumed) across its clauses by character length, then across words inside each clause. Error is bounded inside one clause and cannot accumulate along the video. `caption_layout.group_words()` then groups 2–5 words per caption exactly as before, so the burner needed no change.

The aligner is **not** in the caption path: it exists to prove what a reference clip says. Caption times come from the take that ships, which is why a mis-wired reference could garble pronunciation while every caption still landed in its own scene.

This does **not** repair `projects/video-008/03-voice/captions.json`: those timings are
wrong for the audio that shipped (see above), so any caption work that reuses them inherits
the error. video-009's captions are generated from its own rendered scenes and are not
affected.


## Cost

~30× real time on this CPU:

| Audio | Time |
|---|---|
| 7 s | 3 min |
| 51 s (9 scenes) | 25 min |
| 7 min | ~3 hours |

Treat the take as a batch job: render the voice once, at script lock. Never re-render it for a visual change. The 24 kHz model output is resampled to 44.1 kHz for the `mp3_voice` profile.

## Gotchas, all measured

- **The mirror's weights are prefixed** `ema_model._orig_mod.` and its own loader passes the dict with `strict=False`, so it loads **zero** transformer weights and emits noise. `scripts/clone_voice.py` strips the prefix, loads with `strict=False` and then *fails* unless missing and unexpected are both empty and one probe tensor matches exactly.
- **`torch.compile` needs Triton**, which the Windows CPU build lacks. It is patched to identity before the model loads.
- **Application Control blocks `scikit-learn`'s `_isfinite.pyd`**, which `transformers` imports for an unrelated helper. The import is made optional and `scikit-learn` is not installed. No Windows setting was changed.
- **torchaudio 2.11 routes `load()` through TorchCodec**, which is not installed. The reference load in `f5_tts/infer/utils_infer.py` uses `soundfile` instead.
- **The venv's stdout is cp1252** and printing Bangla raises `UnicodeEncodeError`. Set `PYTHONIOENCODING=utf-8` (the clone scripts also reconfigure stdout).

## Known limits

- **`cta` has no clip.** The 7-minute recording is story narration, not direct address, so
  it contains no sign-off line. Scenes that ask for `cta` stop with a clear error until the
  creator records 6–8 s into `assets/voice/cta.wav` (the self-test reports it as `INFO`).
- **Extra takes do not add energy.** Two seeds from a soft reference are both soft; only a different reference changes the delivery.
- **CPU only.** A GPU would cut the 30× ratio dramatically, but nothing here requires it.
