"""IndicF5 voice-clone engine used by narrator-voice.

This module is imported only when ``config/style-bible.json`` asks for the
``clone`` backend. It never imports torch at module level: the main interpreter
stays free of the 5 GB clone stack, and a PC without it gets an honest error
instead of a crash.

Everything it needs comes from ``config/voice-catalog.json`` -> ``clone``:

* ``model``            - Hugging Face repo id of the IndicF5 weights
* ``sample_rate``      - what the model emits (24 kHz)
* ``seed_base``        - per-segment seed so a re-run is reproducible
* ``gap_sec``          - silence inserted between scenes
* ``references``       - emotion name -> source recording, time range and
  transcript, all cut from the creator's own voice
* ``preset_references``- fallback for a segment with no ``emotion`` field
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import time
from pathlib import Path
from typing import Any

import skill_lib as lib

SKILL = "narrator-voice"
ENGINE = "indicf5"

# The ungated mirror saved a torch.compile'd model: every transformer tensor is
# prefixed, and the repo's own loader passes the full dict with strict=False, so
# it silently loads nothing and the audio comes out as noise. Strip the prefix
# and load explicitly, then prove one tensor matches.
WEIGHT_PREFIX = "ema_model._orig_mod."
DROP_KEYS = ("mel_spec.mel_stft.mel_scale.fb", "mel_spec.mel_stft.spectrogram.window")

DEFAULT_PAD_START = 0.20
DEFAULT_PAD_END = 0.30
# A reference whose speech touches its own edge is a clipped word, and F5 is
# then told a transcript the audio does not contain - it garbles the output.
MIN_EDGE_SILENCE = 0.08
SENTENCE_END = ("\u0964", "!", "?")  # danda, bang, query

INSTALL_HINT = (
    "the clone backend needs its isolated environment: run this skill with "
    r".venv-indicf5\Scripts\python.exe (see docs/voice-clone.md)"
)


class CloneUnavailable(RuntimeError):
    """The clone stack is not installed in this interpreter."""


# --------------------------------------------------------------------------
# environment
# --------------------------------------------------------------------------
def missing_packages() -> list[str]:
    needed = ("torch", "transformers", "soundfile", "f5_tts", "safetensors")
    return [name for name in needed if importlib.util.find_spec(name) is None]


def assert_ready() -> None:
    missing = missing_packages()
    if missing:
        raise CloneUnavailable(f"missing {', '.join(missing)}; {INSTALL_HINT}")


# --------------------------------------------------------------------------
# references
# --------------------------------------------------------------------------
def reference_specs(catalog: dict[str, Any]) -> dict[str, Any]:
    block = catalog.get("clone")
    if not isinstance(block, dict):
        raise lib.SkillError(
            f"{lib.relative(lib.CONFIG_DIR / 'voice-catalog.json')} has no clone block"
        )
    references = block.get("references")
    if not isinstance(references, dict) or not references:
        raise lib.SkillError("voice-catalog.json clone.references is empty")
    return block


def _as_sentence(chunk: list[dict[str, Any]], index: int) -> dict[str, Any]:
    return {
        "index": index,
        "start": round(float(chunk[0]["start"]), 3),
        "end": round(float(chunk[-1]["end"]), 3),
        "text": " ".join(str(word["text"]).strip() for word in chunk).strip(),
    }


def load_sentences(path: Path) -> list[dict[str, Any]]:
    """Group the recording's own word timings into complete sentences.

    The word timings that produced the recording are the only honest source for
    both a reference's bounds and its transcript. Taking the bounds from a scene
    plan and the text from a script is what let an earlier version hand F5 the
    words of one sentence over the audio of another - the model then mispronounces
    and the emotion has nothing to do with the line.
    """
    if not path.is_file():
        raise lib.SkillError(
            f"reference timings not found: {lib.relative(path)}. A reference's text "
            "and bounds must come from the same word timings."
        )
    payload = json.loads(path.read_text(encoding="utf-8"))
    words = payload.get("captions") or payload.get("words")
    if not isinstance(words, list) or not words:
        raise lib.SkillError(f"{lib.relative(path)} has no word entries")

    sentences: list[dict[str, Any]] = []
    current: list[dict[str, Any]] = []
    for word in words:
        current.append(word)
        if str(word.get("text", "")).strip().endswith(SENTENCE_END):
            sentences.append(_as_sentence(current, len(sentences) + 1))
            current = []
    if current:
        sentences.append(_as_sentence(current, len(sentences) + 1))
    for sentence in sentences:
        if sentence["end"] <= sentence["start"]:
            raise lib.SkillError(
                f"sentence {sentence['index']} in {lib.relative(path)} has no duration"
            )
    return sentences


def source_duration(path: Path) -> float:
    """Length of an audio file in seconds: ffprobe first, soundfile as fallback."""
    probe = lib.ffprobe_executable()
    if probe is not None:
        result = subprocess.run(
            [str(probe), "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True,
        )
        if result.returncode == 0:
            try:
                return round(float(result.stdout.strip()), 3)
            except ValueError:
                pass
    try:
        import soundfile as sf

        info = sf.info(str(path))
        return round(info.frames / info.samplerate, 3)
    except Exception as exc:  # pragma: no cover - depends on the file format
        raise lib.SkillError(
            f"could not measure {lib.relative(path)}: {exc}. Set FFPROBE_PATH so "
            "mp3/m4a references can be measured."
        ) from exc


def reference_window(entry: dict[str, Any], name: str,
                     sentences: list[dict[str, Any]]) -> dict[str, Any]:
    """The exact audio window and transcript a reference declares, by sentence."""
    indices = entry.get("sentences")
    if not isinstance(indices, list) or not indices:
        raise lib.SkillError(
            f"clone.references.{name} must name its sentences, e.g. \"sentences\": [12]"
        )
    first, last = int(indices[0]), int(indices[-1])
    selected = [s for s in sentences if first <= s["index"] <= last]
    if len(selected) != last - first + 1:
        raise lib.SkillError(
            f"clone.references.{name} asks for sentences {first}-{last} but the "
            f"timings only have {len(selected)} of them ({len(sentences)} in total)"
        )
    pad_start = float(entry.get("pad_start_sec", DEFAULT_PAD_START))
    pad_end = float(entry.get("pad_end_sec", DEFAULT_PAD_END))
    start = max(0.0, selected[0]["start"] - pad_start)
    end = selected[-1]["end"] + pad_end

    # Padding must not reach into a neighbouring sentence, or the audio would
    # contain a word the transcript does not.
    before = [s for s in sentences if s["index"] == first - 1]
    after = [s for s in sentences if s["index"] == last + 1]
    if before and start < before[-1]["end"]:
        raise lib.SkillError(
            f"clone.references.{name}.pad_start_sec {pad_start:g}s reaches into "
            f"sentence {first - 1} (ends {before[-1]['end']:.2f}s); use less padding"
        )
    if after and end > after[0]["start"]:
        raise lib.SkillError(
            f"clone.references.{name}.pad_end_sec {pad_end:g}s reaches into sentence "
            f"{last + 1} (starts {after[0]['start']:.2f}s); use less padding"
        )

    text = " ".join(sentence["text"] for sentence in selected).strip()
    if not text:
        raise lib.SkillError(f"clone.references.{name} has no sentence text")
    return {"start": round(start, 3), "end": round(end, 3), "text": text,
            "sentences": [first, last]}


def reference_window_for(name: str, entry: dict[str, Any]) -> dict[str, Any]:
    """Resolve a reference to an audio window plus the exact words spoken in it.

    Two declared forms, both written in config/voice-catalog.json:

    * ``text``    - one clip, recorded for this reference. The text is what the
      creator read, so audio and text cannot disagree.
    * ``timings`` - a clip cut from a longer recording that has its own word
      timings; ``sentences`` names the sentences inside that file.

    A ``text`` reference whose ``source`` is missing resolves with ``end=None``
    instead of raising, so a self-test on a fresh checkout can report exactly
    which clips still have to be recorded.
    """
    if not isinstance(entry, dict):
        raise lib.SkillError(f"clone.references.{name} is not an object")
    if "source" not in entry:
        raise lib.SkillError(f"clone.references.{name} is missing 'source'")
    if "timings" in entry:
        sentences = load_sentences(lib.ROOT / str(entry["timings"]))
        return reference_window(entry, name, sentences)

    text = str(entry.get("text") or "").strip()
    if not text:
        raise lib.SkillError(
            f"clone.references.{name} needs the exact 'text' that was recorded, or "
            "a 'timings' + 'sentences' block"
        )
    source = lib.ROOT / str(entry["source"])
    start = float(entry.get("start_sec", 0.0))
    end = entry.get("end_sec")
    if end is None and source.is_file():
        end = source_duration(source)
    if end is None:
        return {"start": round(start, 3), "end": None, "text": text, "sentences": []}
    if float(end) <= start:
        raise lib.SkillError(
            f"clone.references.{name} has end {float(end):.2f}s <= start {start:.2f}s"
        )
    return {"start": round(start, 3), "end": round(float(end), 3), "text": text,
            "sentences": []}


def cut_reference(name: str, entry: dict[str, Any], window: dict[str, Any],
                  target: Path, sample_rate: int) -> Path:
    """Slice the creator's own recording - the reference is derived, never committed."""
    source = lib.ROOT / str(entry.get("source", ""))
    if not source.is_file():
        raise lib.SkillError(
            f"clone.references.{name}.source not found: {entry.get('source')!r}. "
            "The reference clip is cut from the full recording, so that file must exist."
        )
    if window["end"] <= window["start"]:
        raise lib.SkillError(f"clone.references.{name} has an empty cue window")
    target.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            str(lib.require_ffmpeg()), "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{window['start']:.3f}", "-to", f"{window['end']:.3f}",
            "-i", str(source), "-ar", str(sample_rate), "-ac", "1", str(target),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise lib.SkillError(
            f"ffmpeg could not cut reference {name}: {(result.stderr or '')[-300:]}"
        )
    return target


def check_edges(name: str, path: Path, sample_rate: int) -> dict[str, float]:
    """Fail if the cut clips a word: the reference must breathe at both ends."""
    import soundfile as sf

    audio, rate = sf.read(str(path), dtype="float32", always_2d=False)
    if getattr(audio, "ndim", 1) > 1:
        audio = audio.mean(axis=1)
    duration = len(audio) / rate
    onset, offset = speech_bounds(audio, rate)
    head, tail = onset, duration - offset
    if head < MIN_EDGE_SILENCE or tail < MIN_EDGE_SILENCE:
        raise lib.SkillError(
            f"reference {name} is clipped: {head:.2f}s of silence before the first "
            f"word and {tail:.2f}s after the last (need {MIN_EDGE_SILENCE:.2f}s each). "
            "Widen its cues or pad in config/voice-catalog.json - F5 would otherwise be "
            "told a transcript its audio does not contain."
        )
    return {"duration": round(duration, 3), "head": round(head, 3), "tail": round(tail, 3)}


def prepare_references(catalog: dict[str, Any], work: Path,
                       needed: set[str] | None = None) -> dict[str, dict[str, Any]]:
    """Cut the reference clips the take actually uses.

    ``needed`` keeps an optional reference (an emotion no scene asks for) from
    blocking a run: only the clips that will be spoken must exist.
    """
    specs = reference_specs(catalog)
    sample_rate = int(specs.get("sample_rate", 24000))
    prepared: dict[str, dict[str, Any]] = {}
    names = sorted(needed) if needed is not None else sorted(specs["references"])
    windows = {name: reference_window_for(name, specs["references"][name])
               for name in names}
    missing = [name for name, window in windows.items() if window["end"] is None]
    if missing:
        details = "; ".join(
            f"{name} -> {specs['references'][name]['source']}" for name in missing
        )
        raise lib.SkillError(
            f"clone reference audio is not on disk: {details}. Build the clips with "
            "scripts/build_voice_references.py or record them, then re-run; the clone "
            "engine cannot work without the creator's voice."
        )
    for name, window in windows.items():
        entry = specs["references"][name]
        path = cut_reference(name, entry, window, work / "refs" / f"{name}.wav", sample_rate)
        edges = check_edges(name, path, sample_rate)
        prepared[name] = {"path": path, "text": window["text"], "window": window,
                          "edges": edges}
        where = (f"sentence {window['sentences'][0]}-{window['sentences'][1]}"
                 if window["sentences"] else "own clip")
        print(f"REF {SKILL}: {name} {where} {window['end'] - window['start']:.2f}s "
              f"({len(window['text'].split())} words, silence "
              f"{edges['head']:.2f}s / {edges['tail']:.2f}s)", flush=True)
    return prepared


def reference_for(segment: dict[str, Any], preset: str,
                  catalog: dict[str, Any]) -> str:
    """Emotion from the script wins; otherwise the catalogue maps the preset."""
    specs = reference_specs(catalog)
    emotion = str(segment.get("emotion") or "").strip().lower()
    if emotion:
        if emotion not in specs["references"]:
            raise lib.SkillError(
                f"scene {segment.get('scene_number')} asks for emotion {emotion!r}, "
                f"which is not in clone.references "
                f"({', '.join(sorted(specs['references']))})"
            )
        return emotion
    fallback = specs.get("preset_references", {})
    if preset not in fallback:
        raise lib.SkillError(
            f"clone.preset_references has no entry for preset {preset!r}"
        )
    target = str(fallback[preset])
    if target not in specs["references"]:
        raise lib.SkillError(
            f"clone.preset_references.{preset} -> {target!r} is not a reference"
        )
    return target


# --------------------------------------------------------------------------
# model
# --------------------------------------------------------------------------
def load_model(catalog: dict[str, Any]) -> Any:
    """Load IndicF5 once, with the weight prefix fixed and verified."""
    assert_ready()
    import torch

    # Windows CPU builds ship no Triton, and the repo calls torch.compile.
    torch.compile = lambda model, *args, **kwargs: model  # type: ignore[assignment]

    from transformers import AutoModel
    from transformers.utils import logging as hf_logging
    from safetensors.torch import load_file
    from huggingface_hub import snapshot_download

    hf_logging.set_verbosity_error()
    model_id = str(reference_specs(catalog)["model"])
    started = time.time()
    model = AutoModel.from_pretrained(model_id, trust_remote_code=True)
    model.config.remove_sil = False  # keep the take as generated; we place gaps ourselves

    snapshot = Path(snapshot_download(model_id))
    weights_path = snapshot / "model.safetensors"
    if not weights_path.is_file():
        raise lib.SkillError(f"{model_id} has no model.safetensors at {snapshot}")
    state = load_file(str(weights_path))
    weights = {
        key[len(WEIGHT_PREFIX):]: value
        for key, value in state.items()
        if key.startswith(WEIGHT_PREFIX)
    }
    for key in DROP_KEYS:
        weights.pop(key, None)
    if not weights:
        raise lib.SkillError(
            f"{model_id} weights carry no {WEIGHT_PREFIX!r} prefix; this engine "
            "expects the mirrored, compile-saved checkpoint"
        )
    missing, unexpected = model.ema_model.load_state_dict(weights, strict=False)
    if missing or unexpected:
        raise lib.SkillError(
            f"weight mismatch: {len(missing)} missing, {len(unexpected)} unexpected "
            f"(first missing {missing[:3]})"
        )
    probe = "transformer.transformer_blocks.0.attn.to_q.weight"
    if probe in weights:
        loaded = model.ema_model.transformer.transformer_blocks[0].attn.to_q.weight
        if not torch.allclose(loaded, weights[probe]):
            raise lib.SkillError("weights loaded but the probe tensor does not match")
    print(f"INFO {SKILL}: {model_id} loaded in {time.time() - started:.1f}s "
          f"({len(weights)} tensors, prefix fixed and verified)", flush=True)
    return model


# --------------------------------------------------------------------------
# speech
# --------------------------------------------------------------------------
def speech_bounds(audio: Any, sample_rate: int) -> tuple[float, float]:
    """Where the actual speech starts and ends inside one generated scene."""
    import numpy as np

    frame = max(1, int(0.02 * sample_rate))
    hop = max(1, int(0.01 * sample_rate))
    if len(audio) < frame:
        return 0.0, len(audio) / sample_rate
    frames = np.lib.stride_tricks.sliding_window_view(audio, frame)[::hop]
    energy = np.sqrt(np.mean(frames ** 2, axis=1))
    if not energy.size:
        return 0.0, len(audio) / sample_rate
    floor = max(float(energy.max()) * 0.04, 0.004)
    voiced = np.flatnonzero(energy >= floor)
    if not voiced.size:
        return 0.0, len(audio) / sample_rate
    onset = max(0.0, voiced[0] * hop / sample_rate - 0.03)
    offset = min(len(audio) / sample_rate, (voiced[-1] * hop + frame) / sample_rate + 0.05)
    return round(onset, 3), round(offset, 3)


def scale_spans(spans: list[dict[str, Any]], ratio: float) -> list[dict[str, Any]]:
    """Scale every timing field of the spans by one factor (e.g. after a tempo fit)."""
    fields = ("start_sec", "end_sec", "duration_sec", "speech_start_sec", "speech_end_sec")
    scaled: list[dict[str, Any]] = []
    for span in spans:
        copy = dict(span)
        for field in fields:
            copy[field] = round(float(span[field]) * ratio, 3)
        scaled.append(copy)
    return scaled


def render(segments: list[dict[str, Any]], delivery: list[dict[str, str]],
           catalog: dict[str, Any], work: Path) -> dict[str, Any]:
    """Generate one wav per segment and stitch them with configurable gaps."""
    assert_ready()
    import numpy as np
    import soundfile as sf

    specs = reference_specs(catalog)
    sample_rate = int(specs.get("sample_rate", 24000))
    gap = float(specs.get("gap_sec", 0.35))
    seed_base = int(specs.get("seed_base", 4000))
    work.mkdir(parents=True, exist_ok=True)

    references = prepare_references(
        catalog, work,
        {reference_for(segment, plan["preset"], catalog)
         for segment, plan in zip(segments, delivery)},
    )
    model = load_model(catalog)

    parts: list[Any] = []
    spans: list[dict[str, Any]] = []
    cursor = 0.0
    for index, (segment, plan) in enumerate(zip(segments, delivery)):
        name = reference_for(segment, plan["preset"], catalog)
        reference = references[name]
        seed = seed_base + index
        started = time.time()
        audio = model(
            str(segment["text"]),
            ref_audio_path=str(reference["path"]),
            ref_text=reference["text"],
        )
        elapsed = time.time() - started
        if audio.dtype != np.float32:
            audio = audio.astype(np.float32) / 32768.0
        audio = np.ascontiguousarray(audio, dtype=np.float32)
        path = work / f"scene-{index:02d}-{name}.wav"
        sf.write(str(path), audio, sample_rate)
        duration = round(len(audio) / sample_rate, 3)
        onset, offset = speech_bounds(audio, sample_rate)
        spans.append({
            "scene_number": segment["scene_number"],
            "label": segment["label"],
            "text": segment["text"],
            "role": plan["role"],
            "preset": plan["preset"],
            "emotion": name,
            "reference": name,
            "seed": seed,
            "start_sec": round(cursor, 3),
            "end_sec": round(cursor + duration, 3),
            "duration_sec": duration,
            "speech_start_sec": round(cursor + onset, 3),
            "speech_end_sec": round(cursor + offset, 3),
            "generated_sec": round(elapsed, 1),
            "file": path.name,
        })
        print(f"SCENE {SKILL}: {index + 1}/{len(segments)} {name} "
              f"{duration:.2f}s in {elapsed:.0f}s", flush=True)
        parts.append(audio)
        cursor += duration
        if index < len(segments) - 1:
            parts.append(np.zeros(int(gap * sample_rate), dtype=np.float32))
            cursor += gap

    combined = np.concatenate(parts) if parts else np.zeros(1, dtype=np.float32)
    total = round(len(combined) / sample_rate, 3)
    wav_path = work / "voiceover-clone.wav"
    sf.write(str(wav_path), combined, sample_rate)
    return {"wav": wav_path, "sample_rate": sample_rate, "total": total, "spans": spans}
