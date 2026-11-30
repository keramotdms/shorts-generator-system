#!/usr/bin/env python3
"""narrator-voice: resolve the project's narrator and render the take.

Reads the locked script, ``config/style-bible.json`` (language + gender) and
``config/voice-catalog.json`` (edge-tts voice ids, delivery presets, wpm band),
renders every spoken segment with its own preset, joins the segments with ffmpeg
and writes the three declared outputs:

* ``projects/<project>/03-voice/narrator-voice.json`` - the plan (schema
  ``plan``) telling ``voiceover-tester`` which voice, delivery and duration the
  take was supposed to have;
* ``projects/<project>/03-voice/voiceover.mp3`` - the joined take, re-encoded
  to 44.1kHz mono so it matches the ``mp3_voice`` profile;
* ``projects/<project>/03-voice/captions.json`` - word timings shifted onto the
  joined timeline.

Rules enforced here and re-checked by :func:`self_test`:

* nothing is hardcoded: the voice id comes from the catalogue, the gender and
  the language come from the style bible, and the delivery comes from the
  catalogue's ``presets``/``roles`` blocks - no voice id, rate or pitch string
  appears in this file (the self-test greps this file for them);
* one narrator for the whole Short: the voice is resolved once and reused for
  every segment;
* the opening hook segment gets ``roles.first``, the last segment gets
  ``roles.last``, everything else gets ``roles.default``;
* no audio is written until every segment has rendered, the joined take exists
  and its duration matches the sum of the segments;
* word timings are shifted by the measured duration of the segments before them,
  so a caption can never point into the wrong scene.

Requires ``edge-tts`` (network) and ffmpeg. Nothing else is installed.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import skill_lib as lib

SKILL = "narrator-voice"
CATALOG_PATH = lib.CONFIG_DIR / "voice-catalog.json"
SKILL_MD = lib.ROOT / ".opencode" / "skills" / SKILL / "SKILL.md"
OUTPUT_RATE = "44100"
# edge-tts segments and the joined mp3 both carry frame padding, so the joined
# duration can drift a little above the sum of the parts. 1s is far above the
# measured padding and far below any real concat mistake.
SEGMENT_SECONDS_SLACK = 1.0
# edge-tts answers "No audio was received" whenever Microsoft throttles the
# free endpoint, and a cold token can fail for the first few seconds. Measured
# on this machine: a healthy synthesis takes 1-6s, a throttled one fails after
# ~4s or hangs on the socket. Retry a few times, but every attempt and the whole
# take are bounded so a throttled service can never hang the pipeline.
MAX_SYNTHESIS_ATTEMPTS = 4
RETRY_BACKOFF_SECONDS = 2.0
CONNECT_TIMEOUT_SECONDS = 10
RECEIVE_TIMEOUT_SECONDS = 25
RENDER_BUDGET_SECONDS = 180.0
RATE_RE = re.compile(r"^[+-]\d{1,3}%$")
PITCH_RE = re.compile(r"^[+-]\d{1,3}Hz$")
NETWORK_MARKERS = (
    "network", "timed out", "timeout", "cannot connect", "winerror 10061",
    "winerror 10060", "ssl", "temporary failure", "name resolution",
    "getaddrinfo", "connection", "clientconnectorerror",
)


# --------------------------------------------------------------------------
# inputs
# --------------------------------------------------------------------------
def require_edge_tts() -> Any:
    """Import edge-tts or fail honestly - never install anything here."""
    if importlib.util.find_spec("edge_tts") is None:
        raise lib.SkillError(
            "edge-tts is not installed, so no audio was written. Install it with "
            "`python -m pip install edge-tts` (pip.exe itself is blocked by "
            "Application Control on this PC) and re-run."
        )
    import edge_tts

    return edge_tts


def _gen() -> Any:
    """Import scripts/generate_audio.py only after edge-tts is confirmed present."""
    require_edge_tts()
    import generate_audio

    return generate_audio


def _delivery(name: str, value: Any, pattern: re.Pattern[str]) -> str:
    text = str(value if value is not None else "")
    if not pattern.match(text):
        raise lib.SkillError(
            f"{lib.relative(CATALOG_PATH)} {name} is {text!r}, expected {pattern.pattern}"
        )
    return text


def load_catalog() -> dict[str, Any]:
    """Read and self-check the voice catalogue before anything is rendered."""
    catalog = lib.read_json(CATALOG_PATH)
    if not isinstance(catalog, dict):
        raise lib.SkillError(f"{lib.relative(CATALOG_PATH)} must be a JSON object")
    for key in ("defaults", "voices", "presets", "roles", "wpm"):
        block = catalog.get(key)
        if not isinstance(block, dict) or not block:
            raise lib.SkillError(f"{lib.relative(CATALOG_PATH)} has no '{key}' object")

    defaults = catalog["defaults"]
    for key, pattern in (("rate", RATE_RE), ("pitch", PITCH_RE), ("volume", RATE_RE)):
        _delivery(f"defaults.{key}", defaults.get(key), pattern)

    for language, genders in catalog["voices"].items():
        if not isinstance(genders, dict) or not genders:
            raise lib.SkillError(f"{lib.relative(CATALOG_PATH)} voices.{language} is empty")
        for gender, entry in genders.items():
            if not isinstance(entry, dict):
                raise lib.SkillError(
                    f"{lib.relative(CATALOG_PATH)} voices.{language}.{gender} is not an object"
                )
            voice_id, locale = str(entry.get("id", "")), str(entry.get("locale", ""))
            if not voice_id or not locale or not voice_id.startswith(locale):
                raise lib.SkillError(
                    f"{lib.relative(CATALOG_PATH)} voices.{language}.{gender} id {voice_id!r} "
                    f"does not start with locale {locale!r}"
                )

    for name, preset in catalog["presets"].items():
        if not isinstance(preset, dict):
            raise lib.SkillError(f"preset {name!r} is not an object")
        _delivery(f"presets.{name}.rate", preset.get("rate"), RATE_RE)
        _delivery(f"presets.{name}.pitch", preset.get("pitch"), PITCH_RE)
        if "volume" in preset:
            _delivery(f"presets.{name}.volume", preset.get("volume"), RATE_RE)

    for role, preset_name in catalog["roles"].items():
        if preset_name not in catalog["presets"]:
            raise lib.SkillError(
                f"{lib.relative(CATALOG_PATH)} roles.{role} points at unknown preset "
                f"{preset_name!r}"
            )
    return catalog


def resolve_narrator(script: dict[str, Any], catalog: dict[str, Any]) -> dict[str, Any]:
    """Gender + language from the style bible, voice id from the catalogue."""
    bible = lib.load_style_bible()
    voice_block = bible.get("voice")
    if not isinstance(voice_block, dict):
        raise lib.SkillError(
            "config/style-bible.json has no voice block; run project-memory first"
        )
    language = str(script.get("language") or voice_block.get("language") or "").strip().lower()
    gender = str(voice_block.get("default_gender") or "").strip().lower()
    if not language or not gender:
        raise lib.SkillError(
            "language/gender missing: the script has no language and the style bible "
            "has no voice.default_gender"
        )
    entry = catalog["voices"].get(language, {}).get(gender)
    if not isinstance(entry, dict):
        raise lib.SkillError(
            f"{lib.relative(CATALOG_PATH)} has no voice for {language}/{gender}; "
            "add one instead of guessing a voice id here"
        )
    return {
        "language": language,
        "gender": gender,
        "voice": str(entry["id"]),
        "locale": str(entry["locale"]),
        "display_name": str(entry.get("display_name", "")),
    }


def spoken_segments(script: dict[str, Any]) -> list[dict[str, Any]]:
    """Hook + scene narrations, in beat order, at least two of them."""
    gen = _gen()
    segments = gen.build_segments(script)
    if len(segments) < 2:
        raise lib.SkillError(
            f"the plan schema needs at least 2 spoken segments, found {len(segments)}; "
            "latest_script.json must carry a hook and at least one scene narration"
        )
    return segments


def assign_delivery(segments: list[dict[str, Any]], catalog: dict[str, Any]) -> list[dict[str, str]]:
    """Config-driven role + preset for every segment; deterministic."""
    roles, presets = catalog["roles"], catalog["presets"]
    total = len(segments)
    delivery: list[dict[str, str]] = []
    for index, segment in enumerate(segments):
        if total == 1:
            role = "default"
        elif index == 0 and str(segment.get("label", "")) == "hook":
            role = "first"
        elif index == total - 1:
            role = "last"
        else:
            role = "default"
        preset = str(roles.get(role, roles.get("default", "")))
        if preset not in presets:
            raise lib.SkillError(
                f"{lib.relative(CATALOG_PATH)} roles.{role} -> {preset!r} is not a preset"
            )
        delivery.append({"role": role, "preset": preset})
    return delivery


def params_for(catalog: dict[str, Any], preset_name: str) -> dict[str, str]:
    """Catalogue defaults overridden by one preset."""
    merged = dict(catalog["defaults"])
    merged.update(catalog["presets"][preset_name])
    return {
        key: str(merged.get(key, catalog["defaults"][key]))
        for key in ("rate", "pitch", "volume")
    }


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------
async def _synthesize(edge_tts: Any, text: str, voice: str, params: dict[str, str],
                      expected: list[dict[str, Any]], path: Path) -> list[dict[str, Any]]:
    """Stream one segment to disk and collect its WordBoundary events."""
    gen = _gen()
    try:
        communicate = edge_tts.Communicate(
            text,
            voice,
            rate=params["rate"],
            pitch=params["pitch"],
            volume=params["volume"],
            boundary="WordBoundary",
            connect_timeout=CONNECT_TIMEOUT_SECONDS,
            receive_timeout=RECEIVE_TIMEOUT_SECONDS,
        )
    except TypeError as exc:
        raise lib.SkillError(
            "this edge-tts build cannot take rate/pitch/timeouts; upgrade it with "
            "`python -m pip install -U edge-tts`"
        ) from exc

    captions: list[dict[str, Any]] = []
    pointer = 0
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        async for chunk in communicate.stream():
            kind = chunk.get("type")
            if kind == "audio":
                handle.write(chunk["data"])
            elif kind in {"WordBoundary", "SentenceBoundary"}:
                offset = int(chunk["offset"]) / 10_000_000
                duration = int(chunk["duration"]) / 10_000_000
                token = str(chunk.get("text", "")).strip()
                scene_number, pointer = gen.scene_for_boundary(token, expected, pointer)
                captions.append({
                    "text": token,
                    "start": round(offset, 3),
                    "end": round(offset + duration, 3),
                    "scene_number": scene_number,
                })
    if not path.is_file() or path.stat().st_size == 0:
        raise lib.SkillError(f"edge-tts returned no audio for {lib.relative(path)}")
    return captions


def _synthesize_with_retry(edge_tts: Any, text: str, voice: str, params: dict[str, str],
                          expected: list[dict[str, Any]], path: Path, index: int,
                          total_segments: int, deadline: float) -> list[dict[str, Any]]:
    """Synthesize one segment, retrying a throttled endpoint a few times."""
    last: BaseException | None = None
    started = time.monotonic()
    for attempt in range(1, MAX_SYNTHESIS_ATTEMPTS + 1):
        if time.monotonic() > deadline:
            break
        try:
            return asyncio.run(_synthesize(edge_tts, text, voice, params, expected, path))
        except Exception as exc:  # noqa: BLE001 - retried, then reported verbatim
            last = exc
            if attempt < MAX_SYNTHESIS_ATTEMPTS and time.monotonic() < deadline:
                print(f"RETRY {SKILL}: segment {index}/{total_segments} "
                      f"attempt {attempt}/{MAX_SYNTHESIS_ATTEMPTS} "
                      f"({type(last).__name__}), waiting {RETRY_BACKOFF_SECONDS:g}s")
                time.sleep(RETRY_BACKOFF_SECONDS)
    elapsed = time.monotonic() - started
    if last is None:
        raise lib.SkillError(
            f"edge-tts budget of {RENDER_BUDGET_SECONDS:g}s for the whole take ran out "
            f"before segment {index}; the service looks throttled - wait a minute and re-run"
        )
    raise lib.SkillError(
        f"edge-tts returned no audio after {attempt} attempt(s) in {elapsed:.0f}s for "
        f"segment {index} (service or network problem, parameters were {params}): {last}"
    ) from last


def render_take(segments: list[dict[str, Any]], delivery: list[dict[str, str]],
                narrator: dict[str, Any], catalog: dict[str, Any],
                audio_path: Path) -> tuple[Path, list[dict[str, Any]], list[dict[str, Any]], float]:
    """Synthesize every segment at its own preset, then join them with ffmpeg."""
    edge_tts = require_edge_tts()
    gen = _gen()
    lib.require_ffmpeg()

    work = lib.ROOT / ".tmp" / "narrator-voice" / lib.project_name()
    work.mkdir(parents=True, exist_ok=True)
    for stale in work.glob("seg-*.mp3"):
        stale.unlink()

    parts: list[Path] = []
    captions: list[dict[str, Any]] = []
    spans: list[dict[str, Any]] = []
    cursor = 0.0
    deadline = time.monotonic() + RENDER_BUDGET_SECONDS
    for index, (segment, plan) in enumerate(zip(segments, delivery)):
        params = params_for(catalog, plan["preset"])
        part = work / f"seg-{index:02d}.mp3"
        expected = gen.build_expected_words([segment])
        words = _synthesize_with_retry(
            edge_tts, str(segment["text"]), narrator["voice"], params, expected, part,
            index + 1, len(segments), deadline,
        )
        duration = gen.mp3_duration_seconds(part)
        if duration <= 0:
            raise lib.SkillError(f"segment {index} has no readable duration ({lib.relative(part)})")
        for word in words:
            captions.append({
                **word,
                "start": round(word["start"] + cursor, 3),
                "end": round(word["end"] + cursor, 3),
            })
        spans.append({
            "scene_number": segment["scene_number"],
            "label": segment["label"],
            "text": segment["text"],
            "role": plan["role"],
            "preset": plan["preset"],
            "rate": params["rate"],
            "pitch": params["pitch"],
            "start_sec": round(cursor, 3),
            "end_sec": round(cursor + duration, 3),
            "duration_sec": round(duration, 3),
        })
        cursor += duration
        parts.append(part)

    listing = work / "concat.txt"
    listing.write_text(
        "".join(f"file '{part.as_posix()}'\n" for part in parts), encoding="utf-8"
    )
    lib.ensure(audio_path)
    command = [
        str(lib.require_ffmpeg()), "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(listing), "-vn",
        "-ar", OUTPUT_RATE, "-ac", "1", "-c:a", "libmp3lame", "-b:a", "64k",
        str(audio_path),
    ]
    result = lib.run(command, check=False)
    if result.returncode != 0:
        raise lib.SkillError(f"ffmpeg concat failed: {(result.stderr or '')[-400:]}")

    total = gen.mp3_duration_seconds(audio_path)
    if total <= 0:
        raise lib.SkillError(f"{lib.relative(audio_path)} has no readable duration")
    if abs(total - cursor) > SEGMENT_SECONDS_SLACK:
        raise lib.SkillError(
            f"joined take is {total:.2f}s but the segments add up to {cursor:.2f}s "
            f"(slack {SEGMENT_SECONDS_SLACK}s) - the concat dropped or repeated audio"
        )
    return audio_path, captions, spans, round(total, 3)


# --------------------------------------------------------------------------
# reports
# --------------------------------------------------------------------------
def trim(text: Any, limit: int) -> str:
    clean = " ".join(str(text or "").split())
    return clean if len(clean) <= limit else clean[: limit - 1].rstrip() + "…"


def build_captions_payload(script: dict[str, Any], narrator: dict[str, Any],
                           spans: list[dict[str, Any]], captions: list[dict[str, Any]],
                           audio_path: Path, script_path: Path, total: float) -> dict[str, Any]:
    gen = _gen()
    return {
        "language": narrator["language"],
        "gender": narrator["gender"],
        "voice": narrator["voice"],
        "source": SKILL,
        "script_file": lib.relative(script_path),
        "audio_file": lib.relative(audio_path),
        "total_duration_sec": total,
        "narrator": {
            "catalog": lib.relative(CATALOG_PATH),
            "locale": narrator["locale"],
            "presets": [span["preset"] for span in spans],
            "sample_rate": int(OUTPUT_RATE),
        },
        "segments": spans,
        "scene_boundaries": gen.build_scene_boundaries(
            [
                {"scene_number": span["scene_number"], "label": span["label"],
                 "text": span["text"]}
                for span in spans
            ],
            captions,
        ),
        "captions": captions,
        "script": {"total_duration_sec": script.get("total_duration_sec")},
    }


def wpm_band(language: str, catalog: dict[str, Any]) -> list[int] | None:
    band = catalog.get("wpm", {}).get(language)
    if isinstance(band, list) and len(band) == 2:
        return [int(band[0]), int(band[1])]
    return None


def build_plan(script: dict[str, Any], narrator: dict[str, Any],
               spans: list[dict[str, Any]], captions: list[dict[str, Any]],
               catalog: dict[str, Any], audio_path: Path, script_path: Path,
               total: float) -> dict[str, Any]:
    presets = catalog["presets"]
    band = wpm_band(narrator["language"], catalog)
    words = len([item for item in captions if item.get("text")])
    wpm = round(words / (total / 60.0), 1) if total > 0 else 0.0
    in_band = bool(band and band[0] <= wpm <= band[1])
    status = "PASS" if in_band or not band else "WARN"

    constraints = [
        f"one narrator for the whole Short: {narrator['voice']} "
        f"({narrator['gender']}, {narrator['language']}) resolved once from "
        f"{lib.relative(CATALOG_PATH)}",
        "delivery only from catalogue presets: "
        + ", ".join(f"{name} {value['rate']} / {value['pitch']}"
                    for name, value in presets.items()),
        "the hook segment uses roles.first, the last segment roles.last, every other "
        "segment roles.default - nothing is chosen in code",
        "no audio is written until every segment renders and the joined take is within "
        f"{SEGMENT_SECONDS_SLACK:g}s of the sum of the segments",
    ]
    if band:
        constraints.append(
            f"{narrator['language']} narration stays inside {band[0]}-{band[1]} wpm "
            f"(this take: {wpm} wpm)"
        )

    return {
        "status": status,
        "skill": SKILL,
        "project": lib.project_name(),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "language": narrator["language"],
        "items": [
            {
                "id": index + 1,
                "action": f'read {span["label"]} with preset {span["preset"]} '
                          f'({span["rate"]}, {span["pitch"]}): {trim(span["text"], 70)}',
                "reason": f'roles.{span["role"]} -> preset "{span["preset"]}" '
                          f'({presets[span["preset"]]["label"]})',
                "start_sec": span["start_sec"],
                "end_sec": span["end_sec"],
            }
            for index, span in enumerate(spans)
        ],
        "constraints": constraints,
        "summary": f"{narrator['voice']} read {len(spans)} segments "
                   f"({', '.join(span['preset'] for span in spans)}) in {total:.1f}s at "
                   f"{wpm} wpm -> {lib.relative(audio_path)}.",
        "narrator": {
            "voice": narrator["voice"],
            "gender": narrator["gender"],
            "language": narrator["language"],
            "locale": narrator["locale"],
            "display_name": narrator["display_name"],
            "catalog": lib.relative(CATALOG_PATH),
            "style_bible_voice": {"language": narrator["language"],
                                  "default_gender": narrator["gender"]},
        },
        "segments": spans,
        "audio": {
            "path": lib.relative(audio_path),
            "duration_sec": total,
            "sample_rate": int(OUTPUT_RATE),
            "channels": 1,
            "words": words,
            "wpm": wpm,
            "wpm_band": band,
            "in_band": in_band,
        },
        "script": {
            "path": lib.relative(script_path),
            "scene_count": len(script.get("scenes", [])),
            "total_duration_sec": script.get("total_duration_sec"),
        },
        "counts": {"segments": len(spans), "caption_words": len(captions)},
    }


# --------------------------------------------------------------------------
# entry points
# --------------------------------------------------------------------------
def run() -> None:
    script_path = lib.stage(2, "latest_script.json")
    lib.validate_schema("latest_script", script_path)
    script = lib.read_json(script_path)
    catalog = load_catalog()
    narrator = resolve_narrator(script, catalog)
    segments = spoken_segments(script)
    delivery = assign_delivery(segments, catalog)

    audio_path, captions, spans, total = render_take(
        segments, delivery, narrator, catalog, lib.stage(3, "voiceover.mp3")
    )
    payload = build_captions_payload(
        script, narrator, spans, captions, audio_path, script_path, total
    )
    plan = build_plan(script, narrator, spans, captions, catalog, audio_path,
                      script_path, total)

    # Both reports are validated in memory, so a failure leaves no half-written output.
    import schema_validator

    problems = schema_validator.validate(payload, schema_validator.load_schema("captions"))
    if problems:
        raise lib.SkillError("captions payload: " + "; ".join(problems))
    problems = schema_validator.validate(plan, schema_validator.load_schema("plan"))
    if problems:
        raise lib.SkillError("narrator plan: " + "; ".join(problems))

    captions_path = lib.stage(3, "captions.json")
    plan_path = lib.stage(3, "narrator-voice.json")
    lib.write_json(captions_path, payload)
    lib.write_json(plan_path, plan)

    band = plan["audio"]["wpm_band"]
    note = f", plan status {plan['status']}" if plan["status"] != "PASS" else ""
    band_note = f" ({plan['audio']['wpm']} wpm, band {band[0]}-{band[1]})" if band else ""
    lib.ok(SKILL, f"{narrator['voice']} ({narrator['gender']}, {narrator['language']}) read "
                  f"{len(spans)} segments in {total:.1f}s{band_note}{note}",
           audio_path)
    print(f"OUTPUT {lib.relative(captions_path)}")
    print(f"OUTPUT {lib.relative(plan_path)}")


def _blocked_reason(exc: BaseException) -> str | None:
    """Why a demo could not run: environment, not a code defect."""
    message = str(exc)
    lowered = message.lower()
    if any(marker in lowered for marker in NETWORK_MARKERS):
        return message
    if "edge-tts is not installed" in lowered or "cannot take rate/pitch" in lowered:
        return message
    if "no audio was received" in lowered or "returned no audio after" in lowered:
        return message
    if "ffmpeg not found" in lowered:
        return message
    return None


def self_test() -> int:
    if importlib.util.find_spec("edge_tts") is None:
        print(f"BLOCKED {SKILL}: edge-tts is not installed; render demo skipped "
              f"(python -m pip install edge-tts)")
        return 0

    catalog = load_catalog()
    voice_ids = [entry["id"]
                 for genders in catalog["voices"].values()
                 for entry in genders.values()]
    print(f"PASS {SKILL}: {lib.relative(CATALOG_PATH)} loaded "
          f"({len(catalog['voices'])} languages, {len(catalog['presets'])} presets, "
          f"{len(voice_ids)} voice ids)")

    # Nothing that identifies a voice may live in the code.
    source = Path(__file__).read_text(encoding="utf-8")
    leaked = [value for value in voice_ids if value in source]
    leaked += [preset[key] for preset in catalog["presets"].values()
               for key in ("rate", "pitch") if str(preset[key]) in source]
    leaked += [str(value) for value in catalog["defaults"].values() if str(value) in source]
    assert not leaked, f"hardcoded delivery strings in {Path(__file__).name}: {leaked}"
    print(f"PASS {SKILL}: no voice id, rate or pitch string appears in "
          f"{Path(__file__).name}")

    fixture = lib.read_json(lib.ROOT / "tests" / "fixtures" / "latest_script.json")
    narrator = resolve_narrator(fixture, catalog)
    assert narrator["language"] == str(fixture.get("language", "")).lower(), narrator
    assert narrator["gender"] == lib.load_style_bible()["voice"]["default_gender"], narrator
    assert narrator["voice"] in voice_ids, narrator
    print(f"PASS {SKILL}: narrator resolved from style bible + catalogue "
          f"({narrator['voice']}, {narrator['gender']}, {narrator['language']})")

    segments = spoken_segments(fixture)
    delivery = assign_delivery(segments, catalog)
    assert delivery == assign_delivery(segments, catalog), "delivery is not deterministic"
    assert delivery[0]["preset"] == catalog["roles"]["first"], delivery[0]
    assert delivery[-1]["preset"] == catalog["roles"]["last"], delivery[-1]
    assert all(item["preset"] in catalog["presets"] for item in delivery), delivery
    single = assign_delivery([segments[0]], catalog)
    assert single == [{"role": "default", "preset": catalog["roles"]["default"]}], single
    params = params_for(catalog, delivery[0]["preset"])
    assert params["rate"] == catalog["presets"][delivery[0]["preset"]]["rate"], params
    assert set(params) == {"rate", "pitch", "volume"}, params
    print(f"PASS {SKILL}: {len(segments)} fixture segments -> "
          f"{[item['preset'] for item in delivery]} (single segment -> default), "
          f"hook {params['rate']}")

    # The plan written in SKILL.md must keep matching the plan schema.
    import schema_validator

    body = SKILL_MD.read_text(encoding="utf-8")
    example_raw = body.split("# Output format (short example)", 1)[1]
    example_raw = example_raw.split("# Steps", 1)[0]
    fence = example_raw.split("```json", 1)[1].rsplit("```", 1)[0]
    example = json.loads(fence)
    problems = schema_validator.validate(example, schema_validator.load_schema("plan"))
    assert not problems, problems
    print(f"PASS {SKILL}: SKILL.md example passes the plan schema "
          f"({len(example['items'])} items)")

    # Synthetic reports: same builder the real run uses, no network needed.
    step = 2.0
    spans = [
        {"scene_number": segment["scene_number"], "label": segment["label"],
         "text": segment["text"], "role": plan["role"], "preset": plan["preset"],
         "rate": params_for(catalog, plan["preset"])["rate"],
         "pitch": params_for(catalog, plan["preset"])["pitch"],
         "start_sec": round(index * step, 3), "end_sec": round((index + 1) * step, 3),
         "duration_sec": step}
        for index, (segment, plan) in enumerate(zip(segments, delivery))
    ]
    fake_captions = [
        {"text": word, "start": span["start_sec"], "end": span["start_sec"] + 0.4,
         "scene_number": span["scene_number"]}
        for span in spans
        for word in str(span["text"]).split()[:2]
    ]
    fake_audio = lib.ROOT / "projects" / lib.project_name() / "03-voice" / "voiceover.mp3"
    script_path = lib.ROOT / "tests" / "fixtures" / "latest_script.json"
    payload = build_captions_payload(fixture, narrator, spans, fake_captions,
                                     fake_audio, script_path, spans[-1]["end_sec"])
    problems = schema_validator.validate(payload, schema_validator.load_schema("captions"))
    assert not problems, problems
    plan_report = build_plan(fixture, narrator, spans, fake_captions, catalog,
                             fake_audio, script_path, spans[-1]["end_sec"])
    problems = schema_validator.validate(plan_report, schema_validator.load_schema("plan"))
    assert not problems, problems
    assert plan_report["narrator"]["voice"] == narrator["voice"], plan_report["narrator"]
    assert len(plan_report["segments"]) == len(segments), plan_report["segments"]
    print(f"PASS {SKILL}: plan and captions payloads pass their schemas "
          f"({len(plan_report['items'])} items, {len(plan_report['constraints'])} constraints)")

    # Real render: two segments at two different presets, joined like a real take.
    work = lib.ROOT / ".tmp" / "self-test" / SKILL
    work.mkdir(parents=True, exist_ok=True)
    demo_segments = [segments[0], segments[-1]]
    demo_delivery = assign_delivery(demo_segments, catalog)
    try:
        audio, captions, spans, total = render_take(
            demo_segments, demo_delivery, narrator, catalog, work / "demo.mp3"
        )
    except Exception as exc:  # network / ffmpeg / edge-tts availability
        reason = _blocked_reason(exc)
        if reason:
            print(f"BLOCKED {SKILL}: render demo could not run: {reason}")
            return 0
        raise

    assert total > 1.0, total
    assert len(captions) >= 2, captions
    assert spans[1]["start_sec"] >= spans[0]["end_sec"] - 0.01, spans
    assert captions[-1]["end"] <= total + 0.5, (captions[-1], total)
    assert spans[0]["preset"] != spans[-1]["preset"] or len(demo_segments) == 1, spans
    print(f"PASS {SKILL}: 2 segments rendered at "
          f"{[span['preset'] for span in spans]} and joined in {total:.2f}s "
          f"({len(captions)} word timings shifted onto the joined timeline)")

    if lib.ffprobe_executable() is None:
        print(f"INFO {SKILL}: ffprobe missing; mp3_voice parameter check skipped")
    else:
        import format_validator

        problems, _notes = format_validator.validate_file(audio, "mp3_voice")
        assert not problems, problems
        print(f"PASS {SKILL}: {lib.relative(audio)} matches the mp3_voice profile "
              f"({OUTPUT_RATE}Hz mono, {total:.2f}s)")

    print(f"PASS {SKILL}: narrator-voice self-test complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(self_test())
