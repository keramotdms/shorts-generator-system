"""Build the clone's reference clips from a long recording that has been aligned.

The recording is transcribed once (``.tmp/indicf5/align.py``) and the heard words are
matched to the script's words (``.tmp/indicf5/match.py``), which yields one verified
span per sentence. This script turns a chosen sentence into a reference clip:

* the cut points are taken from real silence around the sentence, not from padding,
* a clip must keep at least ``MIN_EDGE_SILENCE`` of silence at both edges,
* the sentence's script text must equal the text declared for that reference.

So the audio a clip contains and the transcript the clone is told are the same words,
and a run stops instead of producing a garbled take.

    .venv-indicf5\\Scripts\\python.exe scripts/build_voice_references.py --list
    .venv-indicf5\\Scripts\\python.exe scripts/build_voice_references.py \\
        --pick neutral=8 --pick tense=40 --pick angry=41 \\
        --pick grief=45 --pick tender=69 --pick cta=72
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import clone_voice  # noqa: E402
import skill_lib as lib  # noqa: E402

SKILL = "narrator-voice"
SAMPLE_RATE = 24000
# 0.08s is what clone_voice.check_edges enforces; aim comfortably higher.
TARGET_EDGE = 0.15
SEARCH = 0.9


def load_audio(path: Path, sample_rate: int = SAMPLE_RATE) -> "Any":
    """Decode and resample through ffmpeg, so no hand-written resampler is involved."""
    import soundfile as sf

    if path.suffix.lower() == ".wav":
        info = sf.info(str(path))
        if info.samplerate == sample_rate and info.channels == 1:
            audio, _ = sf.read(str(path), dtype="float32", always_2d=False)
            return audio

    target = path.with_suffix(f".{sample_rate // 1000}k.tmp.wav")
    subprocess.run(
        [str(lib.require_ffmpeg()), "-y", "-hide_banner", "-loglevel", "error",
         "-i", str(path), "-vn", "-ar", str(sample_rate), "-ac", "1",
         "-c:a", "pcm_s16le", str(target)],
        check=True,
    )
    audio, _ = sf.read(str(target), dtype="float32", always_2d=False)
    target.unlink(missing_ok=True)
    return audio


def envelope(audio: "Any", sample_rate: int, step: float = 0.01) -> "Any":
    import numpy as np

    hop = max(1, int(step * sample_rate))
    usable = len(audio) // hop * hop
    if usable == 0:
        return np.array([0.0])
    blocks = audio[:usable].reshape(-1, hop)
    return 20 * np.log10(np.maximum(np.sqrt((blocks ** 2).mean(axis=1)), 1e-9))


def silence_midpoint(db: "Any", start: float, end: float,
                     floor: float) -> float | None:
    """Middle of the longest quiet run inside [start, end], or None."""
    import numpy as np

    step = 0.01
    low = max(0, int(start / step))
    high = min(len(db), int(end / step))
    if high <= low:
        return None
    quiet = db[low:high] < floor
    best = (0, -1)
    index = 0
    while index < len(quiet):
        if not quiet[index]:
            index += 1
            continue
        run_start = index
        while index < len(quiet) and quiet[index]:
            index += 1
        if index - run_start > best[1] - best[0]:
            best = (run_start, index)
    if best[1] <= best[0]:
        return None
    return round((low + (best[0] + best[1]) / 2) * step, 3)


def plan_clip(db: "Any", duration: float, start: float, end: float) -> dict[str, float]:
    """Choose head/tail cut points inside the real silence around a sentence.

    the search runs 0.9s either side and takes the middle of the longest quiet run,
    so a sentence whose neighbour was recognised with no gap still finds the pause
    between them - and if there is no pause at all, the measured silence comes out
    short and the sentence is rejected instead of being cut mid-word.
    ``check_edges`` is the final judge.
    """
    floor = float(db.mean() - 12.0)
    head = silence_midpoint(db, max(0.0, start - SEARCH), start, floor)
    tail = silence_midpoint(db, end, min(duration, end + SEARCH), floor)
    head = start - TARGET_EDGE if head is None else head
    tail = end + TARGET_EDGE if tail is None else tail
    head = max(0.0, min(head, start - 0.04))
    tail = min(duration, max(tail, end + 0.04))
    return {
        "head": round(head, 3),
        "tail": round(tail, 3),
        "head_silence": round(start - head, 3),
        "tail_silence": round(tail - end, 3),
        "duration": round(tail - head, 3),
    }


def measure(audio: "Any", sample_rate: int) -> dict[str, float]:
    import librosa
    import numpy as np

    f0 = librosa.yin(audio, fmin=70, fmax=320, sr=sample_rate)
    voiced = f0[np.isfinite(f0)]
    return {
        "f0": int(round(float(np.median(voiced)))) if voiced.size else 0,
        "f0_std": round(float(np.std(voiced)), 1) if voiced.size else 0.0,
        "dbfs": round(float(20 * np.log10(max(float(np.abs(audio).max()), 1e-9))), 1),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--map", default=".tmp/indicf5/sentence-map.json")
    parser.add_argument("--recording", default="projects/video-008/03-voice/voice-1.wav")
    parser.add_argument("--catalog", default="config/voice-catalog.json")
    parser.add_argument("--pick", action="append", default=[],
                        help="emotion=sentence_number, repeatable")
    parser.add_argument("--list", action="store_true", help="show every sentence and stop")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    payload = json.loads((lib.ROOT / args.map).read_text(encoding="utf-8"))
    sentences = {int(row["index"]): row for row in payload["sentences"]}
    catalog = json.loads((lib.ROOT / args.catalog).read_text(encoding="utf-8"))
    references = catalog["clone"]["references"]

    audio = load_audio(lib.ROOT / args.recording)
    db = envelope(audio, SAMPLE_RATE)
    duration = len(audio) / SAMPLE_RATE
    plans = {number: plan_clip(db, duration, float(row["start"]), float(row["end"]))
             for number, row in sentences.items()}

    if args.list:
        print(f"{'#':>3} {'sc':>3} {'start':>7} {'clip':>5} {'head':>5} {'tail':>5} "
              f"{'ok':>2} {'match':>5} {'c/s':>5}  text")
        for number, row in sorted(sentences.items()):
            plan = plans[number]
            span = float(row["end"]) - float(row["start"])
            chars = len("".join(str(row["text"]).split()))
            ok = (plan["head_silence"] >= 0.12 and plan["tail_silence"] >= 0.12
                  and 3.0 <= plan["duration"] <= 9.5
                  and float(row["match_fraction"]) >= 0.7)
            print(f"{number:3d} {int(row['scene']):3d} {float(row['start']):7.2f} "
                  f"{plan['duration']:5.2f} {plan['head_silence']:5.2f} "
                  f"{plan['tail_silence']:5.2f} {'OK' if ok else '--':>2} "
                  f"{float(row['match_fraction']):5.2f} {chars / max(span, 0.01):5.1f}  "
                  f"{row['text'][:52]}")
        ready = [n for n in sorted(plans) if plans[n]["head_silence"] >= 0.12
                 and plans[n]["tail_silence"] >= 0.12 and 3.0 <= plans[n]["duration"] <= 9.5
                 and float(sentences[n]["match_fraction"]) >= 0.7]
        print(f"\n{len(ready)} sentences are clean standalone clips (>=0.12s silence each "
              f"side, 3-9.5s, match >=0.7): {ready}")
        return 0

    picks: dict[str, list[int]] = {}
    for item in args.pick:
        name, _, numbers = item.partition("=")
        pieces = numbers.split("-")
        if len(pieces) == 1:
            picks[name.strip()] = [int(pieces[0])]
        else:
            picks[name.strip()] = list(range(int(pieces[0]), int(pieces[1]) + 1))

    unknown = sorted(set(picks) - set(references))
    if unknown:
        raise lib.SkillError(
            f"--pick {unknown} not in {lib.relative(lib.ROOT / args.catalog)} -> clone.references "
            f"({sorted(references)})"
        )

    rows = []
    for name, numbers in sorted(picks.items()):
        missing = [n for n in numbers if n not in sentences]
        if missing:
            raise lib.SkillError(
                f"--pick {name}={numbers[0]}-{numbers[-1] if len(numbers) > 1 else numbers[0]}: "
                f"no sentence {missing} in {args.map}"
            )
        chosen = [sentences[n] for n in numbers]
        weak = [(int(r["index"]), float(r["match_fraction"])) for r in chosen
                if float(r["match_fraction"]) < 0.6]
        if weak:
            raise lib.SkillError(
                f"{name}: sentence(s) {weak} matched too few words for their bounds to be "
                "trustworthy - pick a sentence marked OK by --list"
            )
        start = float(chosen[0]["start"])
        end = float(chosen[-1]["end"])
        text = " ".join(str(r["text"]).strip() for r in chosen)
        plan = plan_clip(db, duration, start, end)
        match = min(float(r["match_fraction"]) for r in chosen)
        if plan["head_silence"] < 0.10 or plan["tail_silence"] < 0.10:
            raise lib.SkillError(
                f"{name}: sentence {numbers[0]}-{numbers[-1]} has only "
                f"{plan['head_silence']:.2f}s / {plan['tail_silence']:.2f}s of silence "
                "around it - it runs into its neighbour, so a clip would be cut mid-word. "
                "Pick a span marked OK by --list."
            )
        if plan["duration"] > 12.0:
            raise lib.SkillError(
                f"{name}: sentences {numbers[0]}-{numbers[-1]} would make a "
                f"{plan['duration']:.1f}s clip; F5 copies the whole delivery, keep it "
                "under 12s"
            )
        head, tail = plan["head"], plan["tail"]
        clip = audio[int(head * SAMPLE_RATE):int(tail * SAMPLE_RATE)]

        target = lib.ROOT / str(references[name]["source"])
        declared = str(references[name]["text"]).strip()
        actual = text
        if _normalise(declared) != _normalise(actual):
            raise lib.SkillError(
                f"{name}: sentence {numbers[0]}-{numbers[-1]} reads {actual!r} but the "
                f"catalogue declares {declared!r}. They must be the same words or the "
                "clone is taught a lie."
            )
        if not args.dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            save(clip, target)
            edges = clone_voice.check_edges(name, target, SAMPLE_RATE)
        else:
            edges = {"head": plan["head_silence"], "tail": plan["tail_silence"]}
        stats = measure(clip, SAMPLE_RATE)
        label = str(numbers[0]) if len(numbers) == 1 else f"{numbers[0]}-{numbers[-1]}"
        rows.append({
            "name": name, "sentence": label, "source": str(target),
            "start": round(head, 2), "end": round(tail, 2),
            "duration": round((tail - head), 2), "match": match,
            "silence_head": edges.get("head", 0.0), "silence_tail": edges.get("tail", 0.0),
            **stats,
        })

    print(f"\n{'ref':8s} {'sent':>4} {'from':>7} {'to':>7} {'dur':>5} {'match':>5} "
          f"{'silence':>9} {'f0':>4} {'std':>5} {'peak':>6}")
    for row in rows:
        print(f"{row['name']:8s} {row['sentence']:>4s} {row['start']:7.2f} {row['end']:7.2f} "
              f"{row['duration']:5.2f} {row['match']:5.2f} "
              f"{row['silence_head']:4.2f}/{row['silence_tail']:<4.2f} "
              f"{row['f0']:4d} {row['f0_std']:5.1f} {row['dbfs']:6.1f}")
    if args.dry_run:
        print("\ndry run: nothing written")
    else:
        missing = sorted(set(references) - set(picks))
        print(f"\n{len(rows)} clip(s) written to assets/voice/"
              + (f"; still missing: {missing}" if missing else ""))
    return 0


def _normalise(text: str) -> str:
    keep = [c for c in text if c.isalnum()]
    return "".join(keep)


def save(audio: "Any", path: Path) -> None:
    import soundfile as sf

    sf.write(str(path), audio, SAMPLE_RATE, subtype="PCM_16")
    print(f"REF {SKILL}: wrote {lib.relative(path)} ({len(audio) / SAMPLE_RATE:.2f}s)")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except lib.SkillError as error:
        print(f"FAIL {SKILL}: {error}")
        raise SystemExit(1) from error
