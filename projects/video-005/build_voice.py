#!/usr/bin/env python3
"""Voice + caption-timing stage for projects/video-005 (direct script; no installs).

Renders every scene narration with edge-tts (config-driven voice id), measures the
real duration of each take, joins them in scene order and writes:
  projects/video-005/03-voice/voiceover.mp3   joined narration
  projects/video-005/03-voice/voice-map.json  per-scene start/end on the timeline
  projects/video-005/03-voice/captions.json    2-5 word caption chunks (schema: captions)

Run: python projects/video-005/build_voice.py [all|synth|join|captions]
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJ = ROOT / "projects" / "video-005"
SCRIPT = PROJ / "02-script" / "latest_script.json"
VOICE_DIR = PROJ / "03-voice"
SEG_DIR = ROOT / ".tmp" / "video-005" / "voice"
CATALOG = ROOT / "config" / "voice-catalog.json"
STYLE_BIBLE = ROOT / "config" / "style-bible.json"

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")

# edge-tts throttles its free endpoint: bound every attempt and the whole run so a
# bad network day fails loudly instead of hanging (see docs/lessons.md).
MAX_ATTEMPTS = 6
BACKOFF_SECONDS = 4.0
BACKOFF_CAP_SECONDS = 30.0
CONNECT_TIMEOUT = 10
RECEIVE_TIMEOUT = 30
# A wedged socket has to be killed from outside: measured healthy takes are 4-15s
# per scene, so one attempt gets 90s wall clock and then the whole run moves on.
ATTEMPT_TIMEOUT = 90.0
VOICE_BUDGET_SECONDS = 900.0
LOG = ROOT / ".tmp" / "video-005" / "voice.log"

# caption chunking
MAX_WORDS = 5
MAX_CHARS = 26
GAP_SPLIT_SECONDS = 0.6
MIN_CHUNK_SECONDS = 0.7


# ----------------------------------------------------------------- helpers
def run(args: list[str]) -> str:
    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", cwd=ROOT)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr[-4000:] + "\n")
        raise SystemExit(f"FAIL: {' '.join(args[:6])}...")
    return proc.stdout


def duration_of(path: Path) -> float:
    out = run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", str(path)])
    return float(out.strip())


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")
    return path


def scenes() -> list[dict]:
    return read_json(SCRIPT)["scenes"]


def narrator() -> dict[str, str]:
    """Voice id / rate / pitch come from config only - never from this file."""
    bible = read_json(STYLE_BIBLE)
    catalog = read_json(CATALOG)
    lang = bible["voice"]["language"]
    gender = bible["voice"]["default_gender"]
    voice = catalog["voices"][lang][gender]
    return {
        "id": voice["id"],
        "locale": voice["locale"],
        "rate": catalog["defaults"]["rate"],
        "pitch": catalog["defaults"]["pitch"],
        "volume": catalog["defaults"]["volume"],
        "language": lang,
        "gender": gender,
    }


def say(line: str) -> None:
    """Print and append to a log: PowerShell buffers a piped stdout to the end."""
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


# ------------------------------------------------------------------ synth
def synth_scene(text: str, voice: dict, path: Path, label: str) -> list[dict]:
    """Synthesize one scene, retrying a throttled endpoint. Returns word timings."""
    import edge_tts

    async def _one() -> list[dict]:
        comm = edge_tts.Communicate(
            text, voice["id"], rate=voice["rate"], pitch=voice["pitch"],
            volume=voice["volume"], boundary="WordBoundary",
            connect_timeout=CONNECT_TIMEOUT, receive_timeout=RECEIVE_TIMEOUT,
        )
        words: list[dict] = []
        with open(path, "wb") as fh:
            async for chunk in comm.stream():
                kind = chunk.get("type")
                if kind == "audio":
                    fh.write(chunk["data"])
                elif kind == "WordBoundary":
                    start = chunk["offset"] / 1e7
                    words.append({"text": chunk["text"], "start": round(start, 3),
                                  "end": round(start + chunk["duration"] / 1e7, 3)})
        if path.stat().st_size == 0:
            raise RuntimeError("empty audio")
        return words

    deadline = time.monotonic() + VOICE_BUDGET_SECONDS
    last: BaseException | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        if time.monotonic() > deadline and attempt > 1:
            break
        began = time.monotonic()
        try:
            return asyncio.run(
                asyncio.wait_for(_one(), timeout=ATTEMPT_TIMEOUT))
        except Exception as exc:  # noqa: BLE001 - retried, then reported verbatim
            last = exc
            say(f"RETRY {label} attempt {attempt}/{MAX_ATTEMPTS} "
                f"{type(last).__name__} after {time.monotonic() - began:.1f}s")
            if attempt < MAX_ATTEMPTS and time.monotonic() < deadline:
                pause = min(BACKOFF_SECONDS * (2 ** (attempt - 1)),
                            BACKOFF_CAP_SECONDS)
                say(f"  pause {pause:.0f}s (throttled)")
                time.sleep(pause)
    budget_left = deadline - time.monotonic()
    raise SystemExit(
        f"FAIL: edge-tts gave no audio for {label} after {attempt} attempt(s) "
        f"(last: {last}; budget left {budget_left:.0f}s)"
    )


def cmd_synth() -> list[dict]:
    voice = narrator()
    say(f"VOICE {voice['id']} rate={voice['rate']} pitch={voice['pitch']} "
        f"lang={voice['language']} gender={voice['gender']}")
    SEG_DIR.mkdir(parents=True, exist_ok=True)
    state_path = SEG_DIR / "takes.json"
    done: dict[int, dict] = {}
    if state_path.is_file():
        try:
            done = {int(t["scene_number"]): t for t in
                    json.loads(state_path.read_text(encoding="utf-8"))}
        except (ValueError, KeyError, TypeError):
            done = {}

    takes: list[dict] = []
    started = time.monotonic()
    for scene in scenes():
        n = int(scene["scene_number"])
        label = f"scene {n:02d}"
        path = SEG_DIR / f"scene-{n:02d}.mp3"
        digest = hashlib.sha1(str(scene["narration"]).encode("utf-8")).hexdigest()
        cached = done.get(n)
        if (cached and cached.get("sha") == digest and path.is_file()
                and path.stat().st_size > 0):
            cached["file"] = path.name
            takes.append(cached)
            say(f"SKIP {label} cached {cached['duration_sec']:6.2f}s")
            continue
        words = synth_scene(str(scene["narration"]), voice, path, label)
        dur = duration_of(path)
        takes.append({"scene_number": n, "file": path.name, "sha": digest,
                      "duration_sec": round(dur, 3), "words": words})
        # persist after every scene so a killed run resumes instead of restarting
        state_path.write_text(json.dumps(takes, ensure_ascii=False),
                              encoding="utf-8")
        say(f"TAKE {label} {dur:6.2f}s {len(words):3d} words "
            f"(elapsed {time.monotonic() - started:5.0f}s)")
    say(f"SYNTH {len(takes)} scenes "
        f"{sum(t['duration_sec'] for t in takes):.1f}s of audio")
    return takes


def cmd_join(takes: list[dict]) -> Path:
    list_path = SEG_DIR / "concat.txt"
    list_path.write_text(
        "".join(f"file '{t['file']}'\n" for t in takes), encoding="utf-8")
    out = VOICE_DIR / "voiceover.mp3"
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    # edge-tts speaks at 24kHz: re-encode once so the join and the container both
    # land on the 48kHz the video mux expects.
    run([FFMPEG, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
         "-i", str(list_path), "-ar", "48000", "-ac", "1",
         "-c:a", "libmp3lame", "-b:a", "96k", str(out)])
    return out


def cmd_map(takes: list[dict], total: float) -> Path:
    cursor = 0.0
    rows = []
    for t in takes:
        rows.append({"scene_number": t["scene_number"],
                     "start": round(cursor, 3),
                     "end": round(cursor + t["duration_sec"], 3),
                     "duration_sec": t["duration_sec"],
                     "segment": f".tmp/video-005/voice/{t['file']}"})
        cursor += t["duration_sec"]
    data = {
        "source": "edge-tts (config/style-bible.json + config/voice-catalog.json)",
        "voice": narrator(),
        "total_duration_sec": round(total, 3),
        "audio_file": "03-voice/voiceover.mp3",
        "scenes": rows,
    }
    return write_json(VOICE_DIR / "voice-map.json", data)


# --------------------------------------------------------------- captions
def chunk_words(words: list[dict]) -> list[list[dict]]:
    """Group a scene's words into 2-5 word caption chunks."""
    chunks: list[list[dict]] = []
    cur: list[dict] = []
    for i, w in enumerate(words):
        cur.append(w)
        chars = sum(len(x["text"]) for x in cur)
        nxt_gap = (words[i + 1]["start"] - w["end"]) if i + 1 < len(words) else 99.0
        if (len(cur) >= MAX_WORDS or chars >= MAX_CHARS
                or nxt_gap > GAP_SPLIT_SECONDS or i == len(words) - 1):
            chunks.append(cur)
            cur = []
    if cur:
        if chunks:
            chunks[-1].extend(cur)
        else:
            chunks.append(cur)
    return chunks


def cmd_captions(takes: list[dict], total: float) -> Path:
    bible = read_json(STYLE_BIBLE)
    language = bible["voice"]["language"]
    highlights = {int(s["scene_number"]): [str(h) for h in s.get("highlight_words", [])]
                   for s in scenes()}
    cursor = 0.0
    rows: list[dict] = []
    for t in takes:
        start0 = cursor
        scene_end = cursor + t["duration_sec"]
        chunks = chunk_words(t["words"])
        for ch in chunks:
            text = " ".join(w["text"] for w in ch)
            start = start0 + ch[0]["start"]
            end = start0 + ch[-1]["end"]
            if end - start < MIN_CHUNK_SECONDS and len(ch) < MAX_WORDS:
                end = min(start + MIN_CHUNK_SECONDS, scene_end)
            end = min(end, scene_end)
            if end <= start:
                continue
            row = {"text": text, "start": round(start, 3), "end": round(end, 3),
                   "scene_number": t["scene_number"],
                   "max_chars_per_line": MAX_CHARS}
            marks = [h for h in highlights.get(t["scene_number"], []) if h and h in text]
            if marks:
                row["highlight"] = marks
            rows.append(row)
        cursor = scene_end
    data = {
        "language": language,
        "total_duration_sec": round(total, 3),
        "source": "edge-tts WordBoundary timings (projects/video-005/build_voice.py)",
        "audio_file": "03-voice/voiceover.mp3",
        "captions": rows,
    }
    path = write_json(VOICE_DIR / "captions.json", data)
    say(f"CAPTIONS {len(rows)} chunks over {total:.1f}s")
    return path


# -------------------------------------------------------------------- main
def main() -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(f"=== build_voice run {time.strftime('%Y-%m-%d %H:%M:%S')}\n",
                   encoding="utf-8")
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which == "captions":
        takes = json.loads((SEG_DIR / "takes.json").read_text(encoding="utf-8"))
        cmd_captions(takes, sum(t["duration_sec"] for t in takes))
        return
    if which == "synth":
        takes = cmd_synth()
        cmd_join(takes)
        cmd_map(takes, sum(t["duration_sec"] for t in takes))
        cmd_captions(takes, sum(t["duration_sec"] for t in takes))
        return

    takes = cmd_synth()
    total = sum(t["duration_sec"] for t in takes)
    out = cmd_join(takes)
    actual = duration_of(out)
    # a concat that drops or repeats a segment would silently move every later
    # caption, so check the join against the sum of its parts
    if abs(actual - total) > 1.0:
        raise SystemExit(f"FAIL: joined {actual:.2f}s != sum of takes {total:.2f}s")
    cmd_map(takes, total)
    cmd_captions(takes, total)
    say(f"OUTPUT {out.relative_to(ROOT)}  {actual:.1f}s "
        f"({len(takes)} scenes)")


if __name__ == "__main__":
    main()

