#!/usr/bin/env python3
"""Compose one scene-plan entry into a moving 2.5D scene clip.

A scene plate is authored as one SVG with four depth groups (``bg-base``,
``bg-props``, ``bg-bokeh``, ``bg-vignette``). This module rasterizes each group
once, then tells FFmpeg to move them at slightly different speeds, push the
camera in by the planned amount, stand a transparent character on the floor and
apply the planned grade. The result is one silent H.264 clip that the rough cut
assembles later.

Every number comes from ``config/style-profiles/<id>.json`` or the scene plan;
nothing about speed, scale or colour is hardcoded here.

Run:
    python scripts/scene_compositor.py --self-test
    python scripts/scene_compositor.py --project video-007 --scene 3
    python scripts/scene_compositor.py --project video-007 --all
"""

from __future__ import annotations

import argparse
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import actor_animation  # noqa: E402
import ref_fullbody  # noqa: E402
import skill_lib as lib  # noqa: E402
import svg_scene_builder as builder  # noqa: E402

ROOT = lib.ROOT
SKILL = "scene-compositor"
DEFAULT_PROFILE = "explainer-limited"
LAYER_IDS = builder.LAYER_IDS
SCENERY_DIR = ROOT / "assets" / "scenes" / "scenery"
CACHE_DIR = ROOT / ".tmp" / SKILL

# A scene clip shorter than a second cannot be cut, and anything past 18 s is a
# different kind of shot, so the compositor refuses instead of guessing. The cap
# was raised from 15 s when the measured full recording put one 40-word scene
# (video-008 scene 40) at ~16 s with its cuts in real pauses.
MIN_SCENE_SEC = 1.0
MAX_SCENE_SEC = 18.0


# --------------------------------------------------------------- inputs
def load_profile(profile_id: str) -> dict[str, Any]:
    path = ROOT / "config" / "style-profiles" / f"{profile_id}.json"
    if not path.is_file():
        raise lib.SkillError(
            f"Missing style profile: {lib.relative(path)} "
            f"(config/schemas/style-profile.json documents the shape)"
        )
    profile = lib.read_json(path)
    if not isinstance(profile, dict):
        raise lib.SkillError(f"{lib.relative(path)} must hold a JSON object")
    return profile


def resolve_plate(scene_plate: str) -> Path:
    raw = str(scene_plate).strip()
    if not raw:
        raise lib.SkillError("Scene plan entry has an empty scene_plate")
    candidates = []
    if raw.lower().endswith(".svg"):
        candidates.append(Path(raw) if Path(raw).is_absolute() else ROOT / raw)
    else:
        candidates.append(SCENERY_DIR / f"{raw}.svg")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise lib.SkillError(
        f"Missing scene plate '{raw}': expected {lib.relative(candidates[0])}"
    )


def resolution_of(project: dict[str, Any], profile: dict[str, Any]) -> tuple[int, int]:
    raw = str(((project.get("video") or {}).get("resolution")) or "").strip()
    if "x" in raw:
        left, right = raw.lower().split("x", 1)
        if left.isdigit() and right.isdigit():
            return int(left), int(right)
    fmt = profile.get("format") or {}
    return int(fmt.get("width", 1080)), int(fmt.get("height", 1920))


def collect_scenes(project_dir: Path) -> dict[int, dict[str, Any]]:
    """Read the collector's script copy so an expression can be inferred."""
    collection = lib.read_json(project_dir / "05-scene" / "collection.json", required=False)
    script = (collection or {}).get("script") if isinstance(collection, dict) else None
    if not isinstance(script, dict):
        return {}
    result = {}
    for index, scene in enumerate(script.get("scenes") or [], start=1):
        if isinstance(scene, dict):
            result[int(scene.get("scene_number", index))] = scene
    return result


# --------------------------------------------------------------- planning
def build_spec(
    scene: dict[str, Any],
    profile: dict[str, Any],
    width: int,
    height: int,
    fps: int,
    *,
    visual_prompt: str = "",
) -> dict[str, Any]:
    """Turn one plan entry into the exact numbers FFmpeg needs (pure function)."""
    start = float(scene.get("start", 0))
    end = float(scene.get("end", 0))
    duration = end - start
    if not (MIN_SCENE_SEC <= duration <= MAX_SCENE_SEC):
        raise lib.SkillError(
            f"Scene {scene.get('scene_number')} lasts {duration:.2f}s; the compositor "
            f"accepts {MIN_SCENE_SEC:g}-{MAX_SCENE_SEC:g}s (start {start}, end {end}). "
            "Fix scene-plan.json or the measured captions.json boundaries."
        )

    camera = scene.get("camera") or {}
    push_pct = float(camera.get("push_in_pct", 0))
    pan_pct = float(camera.get("pan_pct", 0))

    background = profile.get("background") or {}
    overscan_pct = float(background.get("overscan_pct", 12))
    if push_pct + pan_pct > overscan_pct:
        raise lib.SkillError(
            f"Scene {scene.get('scene_number')} asks for {push_pct + pan_pct:.1f}% camera "
            f"movement but background.overscan_pct is {overscan_pct:g}%. Raise the "
            "profile value or lower camera.push_in_pct, otherwise the frame would show "
            "an empty edge."
        )
    overscan = 1 + overscan_pct / 100

    parallax = background.get("parallax_pct") or {}
    screen_layers = set(background.get("screen_layers") or [])
    layers = []
    for layer_id in LAYER_IDS:
        extra_pct = float(parallax.get(layer_id, 0))
        screen_locked = layer_id in screen_layers
        zoom = 1.0 if screen_locked else 1 + push_pct / 100 * (1 + extra_pct / 100)
        # A screen-space layer (the vignette) must not drift with the camera at all.
        pan_used = 0.0 if screen_locked else pan_pct * (1 + extra_pct / 100)
        layers.append(
            {
                "id": layer_id,
                "zoom": zoom,
                "pan_pct": pan_used,
                "screen": screen_locked,
            }
        )

    grades = {str(item.get("id")): item for item in profile.get("grades") or []}
    grade_id = str(scene.get("grade", "")).strip()
    if grade_id not in grades:
        raise lib.SkillError(
            f"Scene {scene.get('scene_number')} asks for grade '{grade_id}', which is "
            f"not in the style profile. Known grades: {sorted(grades)}"
        )
    grade = grades[grade_id]

    motion = profile.get("character_motion") or {}
    shot_type = str(scene.get("shot_type", "medium"))
    scales = motion.get("scale_by_shot") or {}
    if shot_type not in scales:
        raise lib.SkillError(
            f"Scene {scene.get('scene_number')} uses shot_type '{shot_type}', which has "
            f"no character_motion.scale_by_shot entry. Known: {sorted(scales)}"
        )

    speaker = str(scene.get("speaker", "")).strip()
    raw_actors = scene.get("actors")
    if not isinstance(raw_actors, list):
        if not speaker:
            raise lib.SkillError(f"Scene {scene.get('scene_number')} has an empty speaker")
        raw_actors = [{"id": speaker}]
    elif not raw_actors and not speaker:
        raise lib.SkillError(
            f"Scene {scene.get('scene_number')} has no actors and no speaker"
        )

    # The cast PNG is drawn on the profile's 1920-tall reference frame, so the
    # planned scale has to be re-based on the real frame height. On a 1080x1920
    # Short this multiplier is 1.0; on 1920x1080 it keeps a figure at the same
    # fraction of the frame instead of twice its height.
    reference_height = float(motion.get("scale_reference_height", height))
    height_scale = height / reference_height if reference_height else 1.0

    description = f"{visual_prompt} {speaker}"
    inferred_expression = builder.infer_expression(description)
    inferred_pose = builder.infer_pose(description)

    actors: list[dict[str, Any]] = []
    for index, entry in enumerate(raw_actors):
        if not isinstance(entry, dict):
            raise lib.SkillError(
                f"Scene {scene.get('scene_number')} actor {index + 1} must be an object"
            )
        actor_id = str(entry.get("id") or speaker).strip()
        if not actor_id:
            raise lib.SkillError(
                f"Scene {scene.get('scene_number')} actor {index + 1} has no id"
            )
        if actor_id not in ref_fullbody.rc.CHARACTERS:
            raise lib.SkillError(
                f"Scene {scene.get('scene_number')} casts '{actor_id}', which is not a "
                f"character. Known ids: {sorted(ref_fullbody.rc.CHARACTERS)}"
            )
        outfit = str(entry.get("outfit") or "").strip()
        known_outfits = ref_fullbody.OUTFITS.get(actor_id) or {}
        if outfit and outfit not in known_outfits:
            raise lib.SkillError(
                f"Scene {scene.get('scene_number')} dresses '{actor_id}' in '{outfit}', "
                f"which is not in the cast. Known: {sorted(known_outfits)}"
            )
        if not outfit and known_outfits:
            outfit = "default" if "default" in known_outfits else sorted(known_outfits)[0]
        actor_motion = str(entry.get("motion") or "idle").strip()
        if actor_motion not in actor_animation.MOTIONS:
            raise lib.SkillError(
                f"Scene {scene.get('scene_number')} asks for motion '{actor_motion}'. "
                f"Known: {sorted(actor_animation.MOTIONS)}"
            )
        floor_pct = float(entry.get("foot_y_pct", motion.get("floor_y_pct", 0.8)))
        actor_scale = (
            float(scales[shot_type])
            * height_scale
            * float(entry.get("scale", 1))
        )
        actors.append(
            {
                "id": actor_id,
                "outfit": outfit,
                "expression": str(entry.get("expression") or inferred_expression),
                "pose": str(entry.get("pose") or inferred_pose),
                "motion": actor_motion,
                "scale": actor_scale,
                "x_pct": float(entry.get("x", 0.5)),
                "facing": str(entry.get("facing") or "right"),
                "enter": max(0.0, float(entry.get("enter", 0))),
                "exit": max(0.0, float(entry.get("exit", 0))),
                "foot_y": height * floor_pct,
                "floor_y": height * float(motion.get("floor_y_pct", 0.8)),
            }
        )

    return {
        "scene_number": int(scene.get("scene_number", 0)),
        "plate": str(scene.get("scene_plate", "")),
        "plate_kind": "svg",
        "start": start,
        "end": end,
        "duration_sec": round(duration, 3),
        # Frame counts come from the absolute timeline, not from rounding each
        # scene's length: 48 scenes rounded independently lost 3 frames on
        # video-008, which made the concatenated video shorter than the voice
        # track and let -shortest clip the last 93 ms of the recording.
        "frames": max(1, round(end * fps) - round(start * fps)),
        "width": width,
        "height": height,
        "fps": fps,
        "overscan": overscan,
        "overscan_pct": overscan_pct,
        "layers": layers,
        "actors": actors,
        "foreground": {
            "zoom": 1 + push_pct / 100 * (1 + float(parallax.get(builder.FOREGROUND_ID, 0)) / 100),
            "pan_pct": pan_pct * (1 + float(parallax.get(builder.FOREGROUND_ID, 0)) / 100),
        },
        "character": {
            "id": actors[0]["id"] if actors else speaker,
            "expression": actors[0]["expression"] if actors else "",
            "pose": actors[0]["pose"] if actors else "",
            "scale": actors[0]["scale"] if actors else 0.0,
            "bob_amp": height * float(motion.get("breathing_pct", 0)) / 100,
            "bob_period": float(motion.get("bob_period_sec", 3.2)),
            "floor_y": actors[0]["floor_y"] if actors else height * float(motion.get("floor_y_pct", 0.8)),
        },
        "grade": {
            "id": grade_id,
            "warmth": float(grade.get("warmth", 0)),
            "contrast": float(grade.get("contrast", 1)),
        },
    }


def character_placement(spec: dict[str, Any], bbox: dict[str, int]) -> dict[str, float]:
    """Scale the character PNG so its measured feet land on the floor line."""
    character = spec["character"]
    scale = character["scale"]
    centre_x = (bbox["x1"] + bbox["x2"]) / 2
    return {
        "scale": scale,
        "x": spec["width"] / 2 - centre_x * scale,
        "y": character["floor_y"] - bbox["y2"] * scale,
    }


# --------------------------------------------------------------- assets
def plate_layers(plate: Path, overscan_pct: float, width: int, height: int) -> dict[str, Path]:
    """Rasterize the plate's depth groups once and reuse them until it changes."""
    cache = CACHE_DIR / "layers" / f"{plate.stem}-{overscan_pct:g}"
    expected = {layer: cache / f"{plate.stem}-{layer}.png" for layer in LAYER_IDS}
    foreground = cache / f"{plate.stem}-{builder.FOREGROUND_ID}.png"
    manifest = cache / "manifest.json"
    stamp = {"mtime_ns": plate.stat().st_mtime_ns, "size": plate.stat().st_size}
    if manifest.is_file() and all(path.is_file() for path in expected.values()):
        if lib.read_json(manifest, required=False) == stamp:
            if foreground.is_file():
                expected[builder.FOREGROUND_ID] = foreground
            return expected
    # The plate changed (or was never split): drop stale layers, including a
    # foreground that a previous version of the plate may have had.
    shutil.rmtree(cache, ignore_errors=True)
    overscan = 1 + overscan_pct / 100
    layers = builder.split_layers(plate, cache, overscan=overscan)
    (layer_w, layer_h) = builder.png_size(next(iter(layers.values())))
    want = round(width * overscan), round(height * overscan)
    if (layer_w, layer_h) != want:
        raise lib.SkillError(
            f"{lib.relative(plate)} renders at {layer_w}x{layer_h}, but this video is "
            f"{width}x{height}. Re-draw the plate for the project's aspect ratio."
        )
    lib.write_json(manifest, stamp)
    return layers


def alpha_bbox(png: Path) -> dict[str, int]:
    """Measure the drawn part of a transparent PNG with FFmpeg's bbox filter."""
    cached = png.with_suffix(".bbox.json")
    if cached.is_file():
        data = lib.read_json(cached, required=False)
        if isinstance(data, dict) and {"x1", "x2", "y1", "y2"} <= set(data):
            return {key: int(data[key]) for key in ("x1", "x2", "y1", "y2")}
    ffmpeg = lib.require_ffmpeg()
    result = subprocess.run(
        [
            str(ffmpeg), "-hide_banner", "-v", "info", "-i", str(png),
            "-vf", "alphaextract,bbox", "-f", "null", "-",
        ],
        capture_output=True, text=True, check=False,
    )
    match = re.search(r"x1:(\d+)\s+x2:(\d+)\s+y1:(\d+)\s+y2:(\d+)", result.stderr)
    if not match:
        raise lib.SkillError(
            f"Could not measure the drawn area of {lib.relative(png)}: "
            f"{(result.stderr or '').strip()[-300:]}"
        )
    bbox = {key: int(value) for key, value in zip(("x1", "x2", "y1", "y2"), match.groups())}
    lib.write_json(cached, bbox)
    return bbox


def character_png(char_id: str, expression: str, pose: str) -> Path:
    """Render (once) a transparent full-frame PNG of the cast member."""
    cache = CACHE_DIR / "characters"
    png = cache / f"{char_id}-{expression}-{pose}.png"
    if not png.is_file():
        svg = builder.write_svg(
            cache / f"{char_id}-{expression}-{pose}.svg",
            ref_fullbody.frame_svg(char_id, expression, pose),
        )
        builder.svg_to_png(svg, png, transparent=True)
    if not builder.png_has_alpha(png):
        raise lib.SkillError(
            f"{lib.relative(png)} has no alpha channel, so it cannot be composited. "
            "Delete the cache and re-render it transparent."
        )
    return png


# --------------------------------------------------------------- render
def layer_filter(spec: dict[str, Any], index: int) -> str:
    """Return the filter that applies one plate layer's animated camera move."""
    layer = spec["layers"][index]
    label = f"L{index}"
    frames = spec["frames"]
    width, height = spec["width"], spec["height"]
    zoom = float(layer["zoom"])
    if layer["screen"] or (abs(zoom - 1) < 1e-9 and not layer["pan_pct"]):
        return f"[{index}:v]scale={width}:{height},setsar=1[{label}]"

    # Linear push and pan across the clip; `on` is the output frame counter.
    zoom_expr = f"1+{zoom - 1:.6f}*on/{frames}"
    pan_px = layer["pan_pct"] / 100 * width * spec["overscan"]
    x_expr = f"iw/2-(iw/zoom)/2+{pan_px:.3f}*on/{frames}"
    y_expr = "ih/2-(ih/zoom)/2"
    return (
        f"[{index}:v]zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}'"
        f":d=1:s={width}x{height}:fps={spec['fps']},setsar=1[{label}]"
    )


def grade_filter(grade: dict[str, Any]) -> str:
    warmth = float(grade["warmth"])
    contrast = float(grade["contrast"])
    return (
        f"eq=contrast={contrast:.3f}:saturation={1 + 0.06 * abs(warmth):.3f}:brightness=0.0,"
        f"colorbalance=rs={0.06 * warmth:.4f}:gs={0.02 * warmth:.4f}:bs={-0.06 * warmth:.4f}"
    )


def actor_placement(actor: dict[str, Any], crop: dict[str, int],
                    width: int) -> dict[str, float]:
    """Map an animated loop's crop box onto the frame for one actor.

    The loop is cropped out of the 1080x1920 drawing frame, but the figure is
    still drawn at the same canvas coordinates inside that crop, so the known
    sole point (``FIGURE_CX``, ``SOLE_Y``) gives an exact anchor without
    measuring a bounding box per frame.
    """
    scale = float(actor["scale"])
    anchor_x = ref_fullbody.FIGURE_CX - crop["x"]
    if actor["facing"] == "left":
        anchor_x = crop["width"] - anchor_x
    anchor_y = ref_fullbody.SOLE_Y - crop["y"]
    return {
        "scale": scale,
        "x": float(actor["x_pct"]) * width - anchor_x * scale,
        "y": float(actor["foot_y"]) - anchor_y * scale,
    }


def build_command(
    spec: dict[str, Any],
    layers: dict[str, Path],
    actor_clips: list[dict[str, Any]],
    out: Path,
) -> list[str]:
    fps = spec["fps"]
    inputs: list[str] = []
    filters: list[str] = []
    for index, layer_id in enumerate(LAYER_IDS):
        inputs += ["-loop", "1", "-framerate", str(fps), "-i", str(layers[layer_id])]
        filters.append(layer_filter(spec, index))
    next_index = len(LAYER_IDS)

    fg_path = layers.get(builder.FOREGROUND_ID)
    fg_index = next_index
    if fg_path is not None:
        inputs += ["-loop", "1", "-framerate", str(fps), "-i", str(fg_path)]
        next_index += 1

    width, height = spec["width"], spec["height"]
    chain = "[L0]"
    for index in range(1, len(LAYER_IDS)):
        out_label = f"V{index}"
        filters.append(f"{chain}[L{index}]overlay=format=auto[{out_label}]")
        chain = f"[{out_label}]"

    for number, (actor, meta) in enumerate(zip(spec["actors"], actor_clips)):
        place = actor_placement(actor, meta["crop"], width)
        scale = place["scale"]
        duration = float(spec["duration_sec"])
        fades = []
        if actor["enter"] > 0:
            fades.append(f"fade=t=in:st=0:d={actor['enter']:.2f}:alpha=1")
        if actor["exit"] > 0:
            start = max(0.0, duration - actor["exit"])
            fades.append(f"fade=t=out:st={start:.2f}:d={actor['exit']:.2f}:alpha=1")
        prep = "hflip," if actor["facing"] == "left" else ""
        fade = ("," + ",".join(fades)) if fades else ""
        clip_label = f"A{number}"
        filters.append(
            f"[{next_index}:v]{prep}scale=iw*{scale:.4f}:ih*{scale:.4f}:flags=lanczos,"
            f"setsar=1{fade}[{clip_label}]"
        )
        out_label = f"VA{number}"
        filters.append(
            f"{chain}[{clip_label}]overlay=x={place['x']:.2f}:y={place['y']:.2f}"
            f":format=auto[{out_label}]"
        )
        chain = f"[{out_label}]"
        inputs += ["-stream_loop", "-1", "-i", str(meta["path_abs"])]
        next_index += 1

    if fg_path is not None:
        foreground = spec["foreground"]
        zoom = float(foreground["zoom"])
        pan_px = float(foreground["pan_pct"]) / 100 * width * spec["overscan"]
        if abs(zoom - 1) < 1e-9 and not pan_px:
            filters.append(f"[{fg_index}:v]scale={width}:{height},setsar=1[FG]")
        else:
            zoom_expr = f"1+{zoom - 1:.6f}*on/{spec['frames']}"
            x_expr = f"iw/2-(iw/zoom)/2+{pan_px:.3f}*on/{spec['frames']}"
            y_expr = "ih/2-(ih/zoom)/2"
            filters.append(
                f"[{fg_index}:v]zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}'"
                f":d=1:s={width}x{height}:fps={fps},setsar=1[FG]"
            )
        filters.append(f"{chain}[FG]overlay=format=auto[VF]")
        chain = "[VF]"

    filters.append(f"{chain}{grade_filter(spec['grade'])},format=yuv420p,setsar=1[v]")

    return [
        "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", ";".join(filters),
        "-map", "[v]",
        "-frames:v", str(spec["frames"]),
        "-r", str(fps),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-profile:v", "high", "-pix_fmt", "yuv420p", "-an",
        "-map_metadata", "-1",
        str(out),
    ]


def render_scene(
    spec: dict[str, Any],
    *,
    with_character: bool = True,
    out: Path,
) -> Path:
    ffmpeg = lib.require_ffmpeg()
    plate = resolve_plate(spec["plate"])
    layers = plate_layers(
        plate, spec["overscan_pct"], spec["width"], spec["height"]
    )
    actor_clips: list[dict[str, Any]] = []
    if with_character:
        for actor in spec.get("actors") or []:
            meta = actor_animation.render_loop(
                actor["id"], actor["outfit"], actor["expression"], actor["motion"]
            )
            meta = dict(meta)
            meta["path_abs"] = ROOT / str(meta["path"])
            actor_clips.append(meta)
    lib.ensure(out)
    args = build_command(spec, layers, actor_clips, out)
    result = lib.run([str(ffmpeg), *args], check=False)
    if result.returncode != 0 or not out.is_file():
        raise lib.SkillError(
            f"FFmpeg failed for scene {spec['scene_number']}: "
            f"{(result.stderr or '').strip()[-400:]}"
        )
    return out


# --------------------------------------------------------------- checks
def frame_rgb(video: Path, seconds: float, *, width: int = 8, height: int = 8,
              x: int = 0, y: int = 0) -> tuple[int, int, int]:
    """Average one small patch of a video frame as an RGB triple."""
    ffmpeg = lib.require_ffmpeg()
    result = subprocess.run(
        [
            str(ffmpeg), "-v", "error", "-ss", f"{seconds:.3f}", "-i", str(video),
            "-frames:v", "1",
            "-vf", f"crop={width}:{height}:{x}:{y},scale=1:1,format=rgb24",
            "-f", "rawvideo", "-",
        ],
        capture_output=True, check=False,
    )
    data = result.stdout
    if len(data) < 3:
        raise lib.SkillError(
            f"Could not read a frame from {lib.relative(video)} at {seconds}s: "
            f"{result.stderr.decode('utf-8', 'replace')[-200:]}"
        )
    return data[0], data[1], data[2]


def frame_psnr(first: Path, second: Path, seconds: float) -> float:
    """Average PSNR between two clips at one timestamp; inf means identical."""
    ffmpeg = lib.require_ffmpeg()
    target = CACHE_DIR / "psnr"
    target.mkdir(parents=True, exist_ok=True)
    frames = []
    for index, video in enumerate((first, second)):
        frame = target / f"frame-{index}.png"
        subprocess.run(
            [str(ffmpeg), "-y", "-v", "error", "-ss", f"{seconds:.3f}", "-i", str(video),
             "-frames:v", "1", str(frame)],
            check=True, capture_output=True,
        )
        frames.append(frame)
    result = subprocess.run(
        [str(ffmpeg), "-hide_banner", "-i", str(frames[0]), "-i", str(frames[1]),
         "-lavfi", "psnr", "-f", "null", "-"],
        capture_output=True, text=True, check=False,
    )
    match = re.search(r"average:(\S+)", result.stderr)
    if not match:
        raise lib.SkillError(f"Could not compare frames: {result.stderr[-300:]}")
    value = match.group(1)
    return math.inf if value == "inf" else float(value)


# --------------------------------------------------------------- real run
def compose(project: str, scene_number: int | None = None, *,
            all_scenes: bool = False) -> list[dict[str, Any]]:
    project_dir = ROOT / "projects" / project
    project_json = lib.read_json(project_dir / "project.json")
    plan_path = project_dir / "05-scene" / "scene-plan.json"
    plan = lib.read_json(plan_path)
    lib.validate_schema("scene-plan", plan_path)
    cast_path = project_dir / "04-character" / "cast.json"
    if cast_path.is_file():
        ref_fullbody.register_cast(cast_path)

    profile = load_profile(str(project_json.get("style_profile") or DEFAULT_PROFILE))
    width, height = resolution_of(project_json, profile)
    fps = int((profile.get("format") or {}).get("fps", 30))
    contexts = collect_scenes(project_dir)

    entries = list(plan.get("scenes") or [])
    if scene_number is not None:
        entries = [item for item in entries if int(item.get("scene_number", 0)) == scene_number]
        if not entries:
            known = [int(item.get("scene_number", 0)) for item in plan.get("scenes") or []]
            raise lib.SkillError(
                f"{lib.relative(plan_path)} has no scene {scene_number}; known scenes: {known}"
            )
    elif not all_scenes:
        raise lib.SkillError("Pass --scene N or --all")

    out_dir = lib.stage(6, "scenes")
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for entry in entries:
        number = int(entry.get("scene_number", 0))
        context = contexts.get(number) or {}
        spec = build_spec(
            entry, profile, width, height, fps,
            visual_prompt=str(context.get("visual_prompt", "")),
        )
        out = out_dir / f"scene_{number:03d}.mp4"
        render_scene(spec, out=out)
        summary = probe_clip(out)
        summary.update(
            {
                "scene_number": number,
                "plate": spec["plate"],
                "character": spec["character"]["id"],
                "expression": spec["character"]["expression"],
                "grade": spec["grade"]["id"],
                "planned_duration_sec": spec["duration_sec"],
            }
        )
        results.append(summary)
        print(
            f"OUTPUT scene {number:03d} {lib.relative(out)} "
            f"({summary['duration_sec']:.2f}s, {summary['width']}x{summary['height']})"
        )
    lib.ok(SKILL, f"{len(results)} scene clip(s) rendered", out_dir)
    return results


def probe_clip(path: Path) -> dict[str, Any]:
    ffprobe = lib.ffprobe_executable()
    if ffprobe is None:
        raise lib.SkillError("ffprobe not found (set FFPROBE_PATH)")
    result = subprocess.run(
        [
            str(ffprobe), "-v", "error",
            "-show_entries", "stream=codec_name,codec_type,width,height,r_frame_rate,pix_fmt",
            "-show_entries", "format=duration",
            "-of", "json", str(path),
        ],
        capture_output=True, text=True, check=False,
    )
    data = lib.json_loads(result.stdout or "{}")
    streams = data.get("streams") or []
    video = next((item for item in streams if item.get("codec_type") == "video"), {})
    audio = next((item for item in streams if item.get("codec_type") == "audio"), None)
    rate = str(video.get("r_frame_rate", "0/1"))
    numerator, _, denominator = rate.partition("/")
    fps = float(numerator) / float(denominator or 1) if numerator else 0.0
    return {
        "path": lib.relative(path),
        "width": int(video.get("width", 0)),
        "height": int(video.get("height", 0)),
        "fps": round(fps, 3),
        "codec": video.get("codec_name"),
        "pixel_format": video.get("pix_fmt"),
        "duration_sec": round(float((data.get("format") or {}).get("duration", 0) or 0), 3),
        "has_audio": audio is not None,
    }


# --------------------------------------------------------------- self-test
def self_test() -> int:
    print("SELF-TEST scene-compositor")
    status, detail = lib.ffmpeg_status()
    if status != "OK":
        print(f"BLOCKED {SKILL}: ffmpeg {status} - {detail}")
        return 0

    target = CACHE_DIR / "self-test"
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)

    profile = load_profile(DEFAULT_PROFILE)
    plate = SCENERY_DIR / "study-desk.svg"
    scene = {
        "scene_number": 1,
        "start": 0.0,
        "end": 2.0,
        "speaker": "ref-brother",
        "shot_type": "medium",
        "scene_plate": "assets/scenes/scenery/study-desk.svg",
        "grade": "warm-red",
        "ui_template": "hook-question",
        "cut": {"type": "hard", "soft_frames": 4},
        "camera": {"push_in_pct": 0.8, "pan_pct": 0.2},
        "motion": {"tilt_deg": 0, "yaw_deg": 0, "blink_sec": 4, "hold_frames": 10},
        "captions": {"first_index": 0, "last_index": 3, "change_sec": 1.5},
    }
    spec = build_spec(
        scene, profile, 1080, 1920, 30, visual_prompt="a smiling brother at a desk"
    )
    assert spec["frames"] == 60, spec["frames"]
    assert spec["overscan"] == 1.12, spec["overscan"]
    assert spec["character"]["expression"] == "smile", spec["character"]
    base_layer = next(item for item in spec["layers"] if item["id"] == "bg-base")
    bokeh_layer = next(item for item in spec["layers"] if item["id"] == "bg-bokeh")
    vignette = next(item for item in spec["layers"] if item["id"] == "bg-vignette")
    assert bokeh_layer["zoom"] > base_layer["zoom"], spec["layers"]
    assert bokeh_layer["pan_pct"] > base_layer["pan_pct"], spec["layers"]
    assert vignette["screen"] and vignette["zoom"] == 1.0, vignette
    print("PASS scene-compositor: deeper layers move faster, vignette stays in screen space")

    # Honest refusals: each one must name what is wrong.
    for mutate, fragment in (
        (lambda entry: entry.update({"camera": {"push_in_pct": 20, "pan_pct": 2}}), "overscan"),
        (lambda entry: entry.update({"grade": "no-such-grade"}), "no-such-grade"),
        (lambda entry: entry.update({"speaker": "ref-nobody"}), "ref-nobody"),
        (lambda entry: entry.update({"shot_type": "extreme"}), "extreme"),
        (lambda entry: entry.update({"end": 0.4}), "0.40s"),
    ):
        broken = dict(scene)
        broken["camera"] = dict(scene["camera"])
        mutate(broken)
        try:
            build_spec(broken, profile, 1080, 1920, 30)
        except lib.SkillError as exc:
            assert fragment in str(exc), (fragment, str(exc))
        else:
            raise lib.SkillError(f"build_spec accepted a bad scene ({fragment})")
    print("PASS scene-compositor: 5 invalid plans refused with the offending value named")

    flat = target / "flat.svg"
    flat.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920" '
        'viewBox="0 0 1080 1920"><rect width="1080" height="1920" fill="#123456"/></svg>',
        encoding="utf-8",
    )
    try:
        builder.split_layers(flat, target / "flat-layers")
    except lib.SkillError as exc:
        assert "bg-base" in str(exc), str(exc)
    else:
        raise lib.SkillError("split_layers accepted a plate with no depth groups")
    print("PASS scene-compositor: a plate without bg-* groups is refused")

    clip = target / "scene.mp4"
    render_scene(spec, out=clip)
    summary = probe_clip(clip)
    assert (summary["width"], summary["height"]) == (1080, 1920), summary
    assert summary["fps"] == 30, summary
    assert abs(summary["duration_sec"] - 2.0) <= 0.05, summary
    assert summary["codec"] == "h264" and summary["pixel_format"] == "yuv420p", summary
    assert not summary["has_audio"], summary
    print(
        f"PASS scene-compositor: 2.00s clip is {summary['width']}x{summary['height']} "
        f"h264/yuv420p at {summary['fps']} fps with no audio"
    )

    plain = target / "scene-no-character.mp4"
    render_scene(spec, out=plain, with_character=False)
    drawn = frame_psnr(clip, plain, 1.0)
    assert drawn < math.inf, "character overlay changed nothing"
    print(f"PASS scene-compositor: character overlay changes the frame (PSNR {drawn:.1f} dB)")

    for seconds in (0.05, 1.0, 1.95):
        for name, (x, y) in {
            "top-left": (0, 0),
            "top-right": (1072, 0),
            "bottom-left": (0, 1912),
            "bottom-right": (1072, 1912),
        }.items():
            red, green, blue = frame_rgb(clip, seconds, x=x, y=y)
            assert red + green + blue > 24, (seconds, name, red, green, blue)
    print("PASS scene-compositor: all four corners carry plate colour at 0.05s, 1.0s and 1.95s")

    print("PASS scene-compositor: self-test complete")
    return 0


# --------------------------------------------------------------- cli
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compose scene-plan entries into moving 2.5D clips."
    )
    parser.add_argument("--project", help="project folder name under projects/")
    parser.add_argument("--scene", type=int, help="scene number to render")
    parser.add_argument("--all", action="store_true", help="render every scene in the plan")
    parser.add_argument("--self-test", action="store_true", help="run the built-in checks")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.self_test:
        return self_test()
    if args.project:
        import os

        os.environ["PROJECT"] = args.project
    try:
        if args.scene is None and not args.all:
            raise lib.SkillError("Pass --scene N, --all or --self-test")
        results = compose(lib.project_name(), args.scene, all_scenes=args.all)
        print(f"rendered {len(results)} clip(s)")
        return 0
    except lib.SkillError as exc:
        print(f"FAIL {SKILL}: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
