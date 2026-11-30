#!/usr/bin/env python3
"""Character studio: deterministic flat-vector rigs, motion tracks and geometry QA.

Stage 2 of the universal system. No third-party packages, no video. SVG is
written with the standard library and PNG conversion reuses the installed
Microsoft Edge headless renderer through ``scripts/svg_scene_builder.py``.

Everything comes from the character brief and ``config/style-bible.json``:
skin, hair, beard, costume and accent colours are resolved against the style
palette, and every proportion is computed from the visible body height.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import skill_lib as lib  # noqa: E402
import svg_scene_builder as builder  # noqa: E402

ROOT = lib.ROOT
STYLE_BIBLE = ROOT / "config" / "style-bible.json"
PROFILES = ROOT / "config" / "style-profiles"
CHARACTERS = ROOT / "assets" / "characters"
TMP = ROOT / ".tmp" / "character-studio"

CANVAS_W, CANVAS_H = 1080, 1920
VISIBLE_TOP = 290
VISIBLE_BOTTOM = 1770
VISIBLE_H = VISIBLE_BOTTOM - VISIBLE_TOP

BROWS = ["neutral", "raised", "furrowed", "worried", "soft"]
VISEMES = ["rest", "a", "e", "o", "u", "m"]
GESTURES = ["rest", "hand-on-chest", "point", "hold-object", "palms-open", "wipe-eye", "write"]
YAW = [-20, 0, 20]
GAZE = {"L": -1.0, "C": 0.0, "R": 1.0}

Z_ORDER = [
    "back-hair", "braid", "far-upper-arm", "far-forearm", "far-hand",
    "legs", "torso", "neck", "head", "beard", "ear-l", "ear-r",
    "eye-l", "eye-r", "brow-l", "brow-r", "nose", "mouth",
    "front-hair", "accessories",
    "near-upper-arm", "near-forearm", "prop", "near-hand",
]
REQUIRED_LAYERS = [
    "head", "eye-l", "eye-r", "brow-l", "brow-r", "mouth", "torso", "neck",
    "near-upper-arm", "near-forearm", "near-hand",
    "far-upper-arm", "far-forearm", "far-hand",
]
# Each pair must keep this drawing order: (below, above).
Z_PAIRS = [
    ("torso", "neck"), ("neck", "head"), ("head", "eye-l"), ("head", "eye-r"),
    ("head", "mouth"), ("beard", "mouth"), ("eye-l", "brow-l"), ("eye-r", "brow-r"),
    ("mouth", "front-hair"), ("front-hair", "accessories"),
    ("torso", "near-upper-arm"), ("near-upper-arm", "near-forearm"),
    ("near-forearm", "near-hand"), ("far-upper-arm", "far-forearm"),
    ("far-forearm", "far-hand"), ("head", "beard"),
]
HEAD_RATIO_RANGE = (0.20, 0.25)
MIN_BEARD_HAIR_CONTRAST = 2.0


# ---------------------------------------------------------------- colours

def hex_rgb(color: str) -> tuple[int, int, int]:
    value = color.lstrip("#")
    return tuple(int(value[index:index + 2], 16) for index in (0, 2, 4))  # type: ignore[return-value]


def rgb_hex(rgb: tuple[int, int, int]) -> str:
    return "#" + "".join(f"{max(0, min(255, round(channel))):02X}" for channel in rgb)


def mix(first: str, second: str, amount: float) -> str:
    a, b = hex_rgb(first), hex_rgb(second)
    return rgb_hex(tuple(a[i] + (b[i] - a[i]) * amount for i in range(3)))  # type: ignore[arg-type]


def luminance(color: str) -> float:
    channels = [channel / 255.0 for channel in hex_rgb(color)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first: str, second: str) -> float:
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return round((high + 0.05) / (low + 0.05), 3)


def nearest(palette: list[str], wanted: str) -> str:
    """Return the palette colour closest to ``wanted`` (data stays palette-bound)."""
    if wanted in palette:
        return wanted
    target = hex_rgb(wanted)
    return min(
        palette,
        key=lambda color: sum((a - b) ** 2 for a, b in zip(hex_rgb(color), target)),
    )


def scene_palette(style: dict[str, Any]) -> dict[str, str]:
    profiles = style.get("style_profiles", {})
    profile = profiles.get("bd-explainer", {}) if isinstance(profiles, dict) else {}
    palette = profile.get("scene_palette", {}) if isinstance(profile, dict) else {}
    if not palette:
        palette = {
            "maroon": "#742C2A", "warm_tan": "#AC7D56", "cream": "#E3DED4",
            "brown_dark": "#47211B", "night": "#141E24", "teal_grey": "#6B7A71",
        }
    return {key: str(value) for key, value in palette.items()}


# ---------------------------------------------------------------- geometry

def r(value: float) -> float:
    return round(float(value), 2)


def point(x: float, y: float) -> list[float]:
    return [r(x), r(y)]


def ik2(shoulder: list[float], target: list[float], upper: float, fore: float) -> tuple[list[float], list[float]]:
    """Two-bone IK; picks the elbow farthest from the body centreline."""
    sx, sy = shoulder
    tx, ty = target
    dx, dy = tx - sx, ty - sy
    distance = math.hypot(dx, dy) or 0.001
    reach = upper + fore - 1
    if distance > reach:
        tx, ty = sx + dx / distance * reach, sy + dy / distance * reach
        dx, dy = tx - sx, ty - sy
        distance = reach
    a = (upper * upper - fore * fore + distance * distance) / (2 * distance)
    h = math.sqrt(max(0.0, upper * upper - a * a))
    mx, my = sx + a * dx / distance, sy + a * dy / distance
    px, py = -dy / distance * h, dx / distance * h
    candidates = [(mx + px, my + py), (mx - px, my - py)]
    elbow = max(candidates, key=lambda item: abs(item[0] - CANVAS_W / 2))
    return point(*elbow), point(tx, ty)


def capsule_bbox(start: list[float], end: list[float], width: float) -> list[float]:
    pad = width / 2
    left = min(start[0], end[0]) - pad
    top = min(start[1], end[1]) - pad
    right = max(start[0], end[0]) + pad
    bottom = max(start[1], end[1]) + pad
    return [r(left), r(top), r(right - left), r(bottom - top)]


def circle_bbox(centre: list[float], radius: float) -> list[float]:
    return [r(centre[0] - radius), r(centre[1] - radius), r(radius * 2), r(radius * 2)]


def bbox_contains(box: list[float], xy: list[float]) -> bool:
    return box[0] <= xy[0] <= box[0] + box[2] and box[1] <= xy[1] <= box[1] + box[3]


def bbox_overlap(first: list[float], second: list[float]) -> float:
    left = max(first[0], second[0])
    top = max(first[1], second[1])
    right = min(first[0] + first[2], second[0] + second[2])
    bottom = min(first[1] + first[3], second[1] + second[3])
    return max(0.0, right - left) * max(0.0, bottom - top)


def _age_ratio(age: int) -> float:
    if age <= 17:
        return 0.24
    if age >= 60:
        return 0.225
    return 0.222


BUILD_FACTOR = {"slim": 1.45, "average": 1.65, "broad": 1.85}


def pose_targets(rig: dict[str, Any]) -> dict[str, Any]:
    anchors = rig["anchors"]
    sx_r, sy = anchors["shoulder-r"]
    sx_l = anchors["shoulder-l"][0]
    upper = rig["proportions"]["upper_arm"]
    fore = rig["proportions"]["forearm"]
    hip = anchors["hip"][1]
    eye_y = rig["face"]["eye_y"]
    reach = upper + fore - 10

    rest_near = point(sx_r + 34, sy + reach)
    rest_far = point(sx_l - 34, sy + reach)
    targets = {
        "rest": (rest_near, rest_far),
        "hand-on-chest": (point(608, sy + 150), rest_far),
        "point": (point(sx_r + 170, sy + 130), rest_far),
        "hold-object": (point(600, sy + 180), point(480, sy + 180)),
        "palms-open": (point(sx_r + 160, sy + 150), point(sx_l - 160, sy + 150)),
        "wipe-eye": (point(600, eye_y + 4), rest_far),
        "write": (point(sx_r + 90, hip + 70), point(470, hip + 70)),
    }
    poses: dict[str, Any] = {}
    for gesture, (near_target, far_target) in targets.items():
        near_elbow, near_wrist = ik2(anchors["shoulder-r"], near_target, upper, fore)
        far_elbow, far_wrist = ik2(anchors["shoulder-l"], far_target, upper, fore)
        poses[gesture] = {
            "near": {"shoulder": anchors["shoulder-r"], "elbow": near_elbow, "wrist": near_wrist},
            "far": {"shoulder": anchors["shoulder-l"], "elbow": far_elbow, "wrist": far_wrist},
        }
    return poses


def layer_boxes(rig: dict[str, Any], gesture: str = "rest") -> dict[str, list[float]]:
    props = rig["proportions"]
    anchors = rig["anchors"]
    face = rig["face"]
    pose = rig["poses"][gesture]
    arm_w = props["arm_width"]
    boxes: dict[str, list[float]] = {
        "head": [r(anchors["head"][0] - props["head_width"] / 2), r(VISIBLE_TOP),
                 r(props["head_width"]), r(props["head_height"])],
        "face": list(rig["face_bbox"]),
        "neck": [r(CANVAS_W / 2 - props["neck_width"] / 2), r(anchors["chin"][1] - 4),
                 r(props["neck_width"]), r(props["neck_height"] + 8)],
        "torso": [r(CANVAS_W / 2 - props["torso_width"] / 2), r(anchors["shoulder"][1]),
                  r(props["torso_width"]), r(anchors["hip"][1] - anchors["shoulder"][1])],
        "eye-l": circle_bbox(face["eye_l"], face["eye_width"]),
        "eye-r": circle_bbox(face["eye_r"], face["eye_width"]),
        "mouth": circle_bbox([CANVAS_W / 2, face["mouth_y"]], face["mouth_width"]),
    }
    for side in ("near", "far"):
        boxes[f"{side}-upper-arm"] = capsule_bbox(pose[side]["shoulder"], pose[side]["elbow"], arm_w)
        boxes[f"{side}-forearm"] = capsule_bbox(pose[side]["elbow"], pose[side]["wrist"], arm_w * 0.85)
        boxes[f"{side}-hand"] = circle_bbox(pose[side]["wrist"], props["hand_radius"])
    return boxes


# ---------------------------------------------------------------- rig build

def _hair_color(style_name: str, palette: dict[str, str]) -> str:
    text = style_name.lower()
    if any(word in text for word in ("grey", "gray", "silver")):
        return palette["teal_grey"]
    if "white" in text:
        return palette["cream"]
    if any(word in text for word in ("brown", "auburn")):
        return mix(palette["brown_dark"], palette["warm_tan"], 0.35)
    return palette["brown_dark"]


def _beard_color(facial_hair: str, palette: dict[str, str]) -> str | None:
    text = facial_hair.lower()
    if not text or text in {"none", "clean", "shaved"}:
        return None
    if "white" in text:
        return palette["cream"]
    if any(word in text for word in ("grey", "gray")):
        return mix(palette["teal_grey"], palette["cream"], 0.55)
    return mix(palette["brown_dark"], palette["warm_tan"], 0.2)


def build_rig(brief: dict[str, Any], style: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    palette = scene_palette(style)
    skin_palette = [str(c) for c in style.get("style", {}).get("skin_palette", []) if str(c).startswith("#")]
    if not skin_palette:
        skin_palette = [palette["warm_tan"]]
    appearance = brief["appearance"]
    skin = nearest(skin_palette, appearance["skin_tone"])
    skin_shadow = mix(skin, palette["brown_dark"], 0.24)
    skin_light = mix(skin, palette["cream"], 0.18)
    hair = _hair_color(appearance["hair_style"], palette)
    beard = _beard_color(appearance.get("facial_hair", ""), palette)
    costume_colors = [nearest(list(palette.values()), color) for color in brief["costume"]["colors"]]
    costume = costume_colors[0]
    accent = costume_colors[1] if len(costume_colors) > 1 else palette["warm_tan"]
    line = palette["brown_dark"]

    age = int(brief["age"])
    head_ratio = _age_ratio(age)
    head_h = round(VISIBLE_H * head_ratio)
    head_w = round(head_h * 0.80)
    chin_y = VISIBLE_TOP + head_h
    neck_h = round(head_h * 0.14)
    neck_w = round(head_w * 0.32)
    shoulder_y = chin_y + neck_h + 6
    torso_w = round(head_w * BUILD_FACTOR.get(appearance["build"], 1.65))
    hip_y = shoulder_y + round(VISIBLE_H * 0.28)
    upper = round(VISIBLE_H * 0.165)
    fore = round(VISIBLE_H * 0.155)
    arm_w = round(head_w * 0.20)
    hand_r = round(head_h * 0.105)

    eye_y = VISIBLE_TOP + round(head_h * 0.46)
    eye_w = round(head_w * 0.19)
    eye_h = round(head_h * 0.085)
    eye_dx = round(head_w * 0.20)
    mouth_y = VISIBLE_TOP + round(head_h * 0.68)
    brow_y = eye_y - round(head_h * 0.10)
    face_bbox = [
        r(CANVAS_W / 2 - head_w * 0.34), r(VISIBLE_TOP + head_h * 0.18),
        r(head_w * 0.68), r(head_h * 0.66),
    ]

    rig: dict[str, Any] = {
        "version": 1,
        "id": brief["id"],
        "name": brief["name"],
        "style_profile": brief["style_profile"],
        "brief": brief,
        "canvas": {"width": CANVAS_W, "height": CANVAS_H, "framing": "full"},
        "palette": {
            "skin": skin, "skin_shadow": skin_shadow, "skin_light": skin_light,
            "hair": hair, "beard": beard, "costume": costume, "accent": accent,
            "line": line, "cream": palette["cream"], "night": palette["night"],
            "maroon": palette["maroon"], "warm_tan": palette["warm_tan"],
            "panel": mix(palette["cream"], palette["warm_tan"], 0.22),
        },
        "proportions": {
            "visible_body_height": VISIBLE_H,
            "head_height": head_h,
            "head_width": head_w,
            "head_body_ratio": r(head_h / VISIBLE_H),
            "neck_height": neck_h,
            "neck_width": neck_w,
            "torso_width": torso_w,
            "shoulder_width": torso_w,
            "upper_arm": upper,
            "forearm": fore,
            "arm_width": arm_w,
            "hand_radius": hand_r,
            "hip_y": hip_y,
        },
        "anchors": {
            "head": point(CANVAS_W / 2, VISIBLE_TOP + head_h / 2),
            "chin": point(CANVAS_W / 2, chin_y),
            "shoulder": point(CANVAS_W / 2, shoulder_y),
            "shoulder-r": point(CANVAS_W / 2 + torso_w / 2 - arm_w * 0.60, shoulder_y + 32),
            "shoulder-l": point(CANVAS_W / 2 - torso_w / 2 + arm_w * 0.60, shoulder_y + 32),
            "hip": point(CANVAS_W / 2, hip_y),
        },
        "face": {
            "eye_y": eye_y,
            "eye_l": point(CANVAS_W / 2 - eye_dx, eye_y),
            "eye_r": point(CANVAS_W / 2 + eye_dx, eye_y),
            "eye_width": eye_w,
            "eye_height": eye_h,
            "brow_y": brow_y,
            "mouth_y": mouth_y,
            "mouth_width": round(head_w * 0.26),
            "brows": BROWS,
            "visemes": VISEMES,
        },
        "face_bbox": face_bbox,
        "z_order": list(Z_ORDER),
        "motion": {
            "fps": int(profile["format"]["fps"]),
            "default_duration_sec": 6,
        },
    }
    rig["poses"] = pose_targets(rig)
    boxes = layer_boxes(rig, "rest")
    layers = []
    for index, layer_id in enumerate(Z_ORDER):
        box = boxes.get(layer_id)
        if box is None:
            if layer_id in {"back-hair", "braid", "beard", "ear-l", "ear-r", "front-hair",
                            "brow-l", "brow-r", "nose", "accessories", "prop", "legs"}:
                box = [0, 0, 0, 0]
            else:
                box = [0, 0, 0, 0]
        layers.append({"id": layer_id, "z": index, "bbox": box})
    rig["layers"] = layers
    rig["checks"] = {
        "head_body_ratio": r(head_h / VISIBLE_H),
        "beard_hair_contrast": contrast(hair, beard) if beard else None,
        "shoulder_span": torso_w,
    }
    return rig


# ---------------------------------------------------------------- markup helpers

def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def ellipse(cx: float, cy: float, rx: float, ry: float, fill: str, **extra: Any) -> str:
    attrs = " ".join(f'{key.replace("_", "-")}="{value}"' for key, value in extra.items())
    return f'<ellipse cx="{r(cx)}" cy="{r(cy)}" rx="{r(rx)}" ry="{r(ry)}" fill="{fill}"{(" " + attrs) if attrs else ""}/>'


def circle(cx: float, cy: float, radius: float, fill: str, **extra: Any) -> str:
    attrs = " ".join(f'{key.replace("_", "-")}="{value}"' for key, value in extra.items())
    return f'<circle cx="{r(cx)}" cy="{r(cy)}" r="{r(radius)}" fill="{fill}"{(" " + attrs) if attrs else ""}/>'


def rect(x: float, y: float, width: float, height: float, radius: float, fill: str, **extra: Any) -> str:
    attrs = " ".join(f'{key.replace("_", "-")}="{value}"' for key, value in extra.items())
    return (f'<rect x="{r(x)}" y="{r(y)}" width="{r(width)}" height="{r(height)}" '
            f'rx="{r(radius)}" fill="{fill}"{(" " + attrs) if attrs else ""}/>')


def line(x1: float, y1: float, x2: float, y2: float, stroke: str, width: float, **extra: Any) -> str:
    attrs = " ".join(f'{key.replace("_", "-")}="{value}"' for key, value in extra.items())
    return (f'<line x1="{r(x1)}" y1="{r(y1)}" x2="{r(x2)}" y2="{r(y2)}" '
            f'stroke="{stroke}" stroke-width="{r(width)}" stroke-linecap="round"{(" " + attrs) if attrs else ""}/>')


def path(d: str, fill: str = "none", stroke: str | None = None, width: float = 0, **extra: Any) -> str:
    attrs = " ".join(f'{key.replace("_", "-")}="{value}"' for key, value in extra.items())
    stroke_attr = f' stroke="{stroke}" stroke-width="{r(width)}" stroke-linejoin="round" stroke-linecap="round"' if stroke else ""
    return f'<path d="{d}" fill="{fill}"{stroke_attr}{(" " + attrs) if attrs else ""}/>'


# ---------------------------------------------------------------- face

def _eye(rig: dict[str, Any], centre: list[float], gaze: str, blink: float, yaw_shift: float) -> str:
    palette = rig["palette"]
    face = rig["face"]
    eye_w = face["eye_width"]
    eye_h = face["eye_height"]
    cx, cy = centre[0] + yaw_shift, centre[1]
    if blink >= 0.5:
        return path(
            f"M{r(cx - eye_w / 2)} {r(cy)} Q{r(cx)} {r(cy + eye_h * 0.35)} {r(cx + eye_w / 2)} {r(cy)}",
            stroke=palette["line"], width=max(2, round(eye_h * 0.16)),
        )
    iris_x = cx + GAZE.get(gaze, 0.0) * eye_w * 0.30
    iris = max(2, round(eye_w * 0.28))
    pupil = max(1, round(iris * 0.5))
    parts = [
        ellipse(cx, cy, eye_w / 2, eye_h / 2, palette["cream"]),
        circle(iris_x, cy + eye_h * 0.02, iris, mix(palette["line"], palette["warm_tan"], 0.35)),
        circle(iris_x, cy + eye_h * 0.02, pupil, palette["line"]),
        circle(iris_x - iris * 0.32, cy - eye_h * 0.10, max(1.2, pupil * 0.55), palette["cream"], opacity="0.92"),
        path(f"M{r(cx - eye_w / 2)} {r(cy - eye_h * 0.30)} Q{r(cx)} {r(cy - eye_h * 0.52)} {r(cx + eye_w / 2)} {r(cy - eye_h * 0.30)}",
             stroke=palette["line"], width=max(2, round(eye_h * 0.12))),
    ]
    return "".join(parts)


def _brow(rig: dict[str, Any], centre: list[float], state: str, side: int, yaw_shift: float) -> str:
    palette = rig["palette"]
    face = rig["face"]
    length = face["eye_width"] * 1.05
    thick = max(4, round(face["eye_height"] * 0.32))
    cx = centre[0] + yaw_shift
    cy = face["brow_y"]
    lift = {"neutral": 0.0, "raised": -0.45, "furrowed": 0.20, "worried": -0.30, "soft": 0.06}[state]
    inner = {"neutral": 0.0, "raised": -0.22, "furrowed": 0.55, "worried": -0.55, "soft": 0.0}[state]
    y = cy + face["eye_height"] * lift
    x1, x2 = cx - length / 2, cx + length / 2
    y1 = y + inner * face["eye_height"] * side
    y2 = y - inner * face["eye_height"] * 0.25 * side
    return path(
        f"M{r(x1)} {r(y1)} Q{r(cx)} {r(y - thick * 0.5)} {r(x2)} {r(y2)}",
        stroke=palette["hair"], width=thick, opacity="0.92" if state == "soft" else "1",
    )


def _mouth(rig: dict[str, Any], viseme: str, yaw_shift: float) -> str:
    palette = rig["palette"]
    face = rig["face"]
    cx = CANVAS_W / 2 + yaw_shift
    cy = face["mouth_y"]
    w = face["mouth_width"]
    line_color = mix(palette["line"], palette["maroon"], 0.35)
    if viseme == "rest":
        return path(f"M{r(cx - w * 0.28)} {r(cy)} Q{r(cx)} {r(cy + 3)} {r(cx + w * 0.28)} {r(cy)}",
                    stroke=line_color, width=5)
    if viseme == "m":
        return path(f"M{r(cx - w * 0.30)} {r(cy - 2)} Q{r(cx)} {r(cy + 5)} {r(cx + w * 0.30)} {r(cy - 2)}",
                    stroke=line_color, width=6)
    if viseme == "a":
        return ellipse(cx, cy + 5, w * 0.30, w * 0.24, palette["night"], opacity="0.92")
    if viseme == "e":
        return ellipse(cx, cy + 4, w * 0.34, w * 0.12, palette["night"], opacity="0.92")
    if viseme == "o":
        return ellipse(cx, cy + 5, w * 0.19, w * 0.22, palette["night"], opacity="0.92")
    return ellipse(cx, cy + 5, w * 0.13, w * 0.22, palette["night"], opacity="0.92")


def _hair_markup(rig: dict[str, Any], layer: str, yaw_shift: float) -> str:
    palette = rig["palette"]
    props = rig["proportions"]
    face = rig["face"]
    hw, hh = props["head_width"], props["head_height"]
    cx = CANVAS_W / 2
    top = VISIBLE_TOP
    style = rig["brief"]["appearance"]["hair_style"].lower()
    hair = palette["hair"]
    if layer == "back-hair":
        if any(word in style for word in ("long", "braid")):
            return ellipse(cx, top + hh * 0.46, hw * 0.54, hh * 0.52, hair)
        if "bun" in style:
            return circle(cx, top + hh * 0.05, hw * 0.24, hair)
        if "bald" in style:
            return ""
        return ellipse(cx, top + hh * 0.42, hw * 0.50, hh * 0.46, hair)
    if layer == "braid":
        if not any(word in style for word in ("long", "braid")):
            return ""
        return path(
            f"M{r(cx - hw * 0.26)} {r(top + hh * 0.74)} "
            f"Q{r(cx - hw * 0.44)} {r(top + hh * 1.20)} {r(cx - hw * 0.30)} {r(top + hh * 1.62)} "
            f"L{r(cx - hw * 0.16)} {r(top + hh * 1.58)} "
            f"Q{r(cx - hw * 0.30)} {r(top + hh * 1.18)} {r(cx - hw * 0.12)} {r(top + hh * 0.74)} Z",
            fill=hair,
        )
    if layer == "front-hair":
        if "bald" in style:
            return circle(cx - hw * 0.44, top + hh * 0.30, hw * 0.10, hair) + circle(
                cx + hw * 0.44, top + hh * 0.30, hw * 0.10, hair)
        if "bun" in style:
            return path(
                f"M{r(cx - hw * 0.50)} {r(face['eye_y'])} "
                f"Q{r(cx - hw * 0.50)} {r(top)} {r(cx)} {r(top)} "
                f"Q{r(cx + hw * 0.50)} {r(top)} {r(cx + hw * 0.50)} {r(face['eye_y'])} "
                f"Q{r(cx + hw * 0.20)} {r(face['eye_y'] - hh * 0.10)} {r(cx)} {r(face['eye_y'] - hh * 0.12)} "
                f"Q{r(cx - hw * 0.20)} {r(face['eye_y'] - hh * 0.10)} {r(cx - hw * 0.50)} {r(face['eye_y'])} Z",
                fill=hair,
            )
        fringe = hh * (0.20 if "crop" in style else 0.14)
        return path(
            f"M{r(cx - hw * 0.50)} {r(face['eye_y'] - hh * 0.02)} "
            f"Q{r(cx - hw * 0.52)} {r(top)} {r(cx)} {r(top)} "
            f"Q{r(cx + hw * 0.52)} {r(top)} {r(cx + hw * 0.50)} {r(face['eye_y'] - hh * 0.02)} "
            f"Q{r(cx + hw * 0.30)} {r(face['eye_y'] - fringe)} {r(cx + hw * 0.06)} {r(face['eye_y'] - fringe * 0.75)} "
            f"Q{r(cx - hw * 0.20)} {r(face['eye_y'] - fringe * 1.05)} {r(cx - hw * 0.50)} {r(face['eye_y'] - hh * 0.02)} Z",
            fill=hair,
        )
    return ""


def _beard_markup(rig: dict[str, Any], yaw_shift: float) -> str:
    palette = rig["palette"]
    if not palette.get("beard"):
        return ""
    props = rig["proportions"]
    face = rig["face"]
    hw, hh = props["head_width"], props["head_height"]
    cx = CANVAS_W / 2
    style = rig["brief"]["appearance"].get("facial_hair", "").lower()
    if "mustache" in style and "beard" not in style:
        return path(
            f"M{r(cx - hw * 0.16 + yaw_shift)} {r(face['mouth_y'] - hh * 0.035)} "
            f"Q{r(cx + yaw_shift)} {r(face['mouth_y'] - hh * 0.06)} {r(cx + hw * 0.16 + yaw_shift)} {r(face['mouth_y'] - hh * 0.035)} "
            f"Q{r(cx + yaw_shift)} {r(face['mouth_y'] - hh * 0.015)} {r(cx - hw * 0.16 + yaw_shift)} {r(face['mouth_y'] - hh * 0.035)} Z",
            fill=palette["beard"],
        )
    jaw = path(
        f"M{r(cx - hw * 0.42 + yaw_shift)} {r(VISIBLE_TOP + hh * 0.56)} "
        f"Q{r(cx - hw * 0.45 + yaw_shift)} {r(VISIBLE_TOP + hh * 0.94)} {r(cx - hw * 0.24 + yaw_shift)} {r(VISIBLE_TOP + hh * 1.03)} "
        f"Q{r(cx - hw * 0.11 + yaw_shift)} {r(VISIBLE_TOP + hh * 1.09)} {r(cx + yaw_shift)} {r(VISIBLE_TOP + hh * 1.10)} "
        f"Q{r(cx + hw * 0.11 + yaw_shift)} {r(VISIBLE_TOP + hh * 1.09)} {r(cx + hw * 0.24 + yaw_shift)} {r(VISIBLE_TOP + hh * 1.03)} "
        f"Q{r(cx + hw * 0.45 + yaw_shift)} {r(VISIBLE_TOP + hh * 0.94)} {r(cx + hw * 0.42 + yaw_shift)} {r(VISIBLE_TOP + hh * 0.56)} "
        f"Q{r(cx + hw * 0.32 + yaw_shift)} {r(VISIBLE_TOP + hh * 0.74)} {r(cx + yaw_shift)} {r(VISIBLE_TOP + hh * 0.76)} "
        f"Q{r(cx - hw * 0.32 + yaw_shift)} {r(VISIBLE_TOP + hh * 0.74)} {r(cx - hw * 0.42 + yaw_shift)} {r(VISIBLE_TOP + hh * 0.56)} Z",
        fill=palette["beard"],
    )
    shade = path(
        f"M{r(cx - hw * 0.24 + yaw_shift)} {r(VISIBLE_TOP + hh * 0.98)} "
        f"Q{r(cx + yaw_shift)} {r(VISIBLE_TOP + hh * 1.10)} {r(cx + hw * 0.24 + yaw_shift)} {r(VISIBLE_TOP + hh * 0.98)} "
        f"Q{r(cx + yaw_shift)} {r(VISIBLE_TOP + hh * 1.05)} {r(cx - hw * 0.24 + yaw_shift)} {r(VISIBLE_TOP + hh * 0.98)} Z",
        fill=mix(palette["beard"], palette["line"], 0.12), opacity="0.55",
    )
    return jaw + shade


# ---------------------------------------------------------------- body layers

def _torso(rig: dict[str, Any]) -> str:
    palette = rig["palette"]
    props = rig["proportions"]
    anchors = rig["anchors"]
    top = anchors["shoulder"][1]
    hip = anchors["hip"][1]
    tw = props["torso_width"]
    cx = CANVAS_W / 2
    waist = top + (hip - top) * 0.60
    body = path(
        f"M{r(cx - tw * 0.46)} {r(top + 8)} "
        f"Q{r(cx - tw * 0.48)} {r(top + 1)} {r(cx - tw * 0.38)} {r(top)} "
        f"Q{r(cx)} {r(top - 12)} {r(cx + tw * 0.38)} {r(top)} "
        f"Q{r(cx + tw * 0.48)} {r(top + 1)} {r(cx + tw * 0.46)} {r(top + 8)} "
        f"L{r(cx + tw * 0.43)} {r(waist)} L{r(cx + tw * 0.47)} {r(hip)} "
        f"Q{r(cx)} {r(hip + 14)} {r(cx - tw * 0.47)} {r(hip)} "
        f"L{r(cx - tw * 0.43)} {r(waist)} Z",
        fill=palette["costume"],
    )
    shade = path(
        f"M{r(cx + tw * 0.30)} {r(top + 10)} L{r(cx + tw * 0.43)} {r(waist)} L{r(cx + tw * 0.47)} {r(hip)} "
        f"Q{r(cx + tw * 0.30)} {r(hip + 8)} {r(cx + tw * 0.26)} {r(hip)} L{r(cx + tw * 0.22)} {r(top + 12)} Z",
        fill=mix(palette["costume"], palette["line"], 0.14),
    )
    collar = path(
        f"M{r(cx - tw * 0.15)} {r(top + 4)} L{r(cx)} {r(top + props['neck_height'] * 0.95)} "
        f"L{r(cx + tw * 0.15)} {r(top + 4)}",
        stroke=palette["cream"], width=max(4, round(tw * 0.026)),
    )
    placket = line(cx, top + props["neck_height"] * 0.95, cx, hip - 12,
                   mix(palette["costume"], palette["line"], 0.28), 3)
    buttons = "".join(
        circle(cx, top + props["neck_height"] * 0.95 + (hip - top) * fraction,
               max(4, round(tw * 0.017)), palette["cream"])
        for fraction in (0.24, 0.46, 0.68)
    )
    hem = path(
        f"M{r(cx - tw * 0.44)} {r(hip - 26)} Q{r(cx)} {r(hip - 18)} {r(cx + tw * 0.44)} {r(hip - 26)}",
        stroke=mix(palette["costume"], palette["line"], 0.18), width=max(3, round(tw * 0.018)),
    )
    return body + shade + collar + placket + buttons + hem


def _legs(rig: dict[str, Any]) -> str:
    palette = rig["palette"]
    props = rig["proportions"]
    anchors = rig["anchors"]
    hip = anchors["hip"][1]
    leg_w = round(props["torso_width"] * 0.32)
    gap = round(props["torso_width"] * 0.05)
    colour = mix(palette["costume"], palette["line"], 0.45)
    crease = mix(colour, palette["line"], 0.22)
    knee = hip + (VISIBLE_BOTTOM - hip) * 0.48
    parts = []
    for sign in (-1, 1):
        inner = CANVAS_W / 2 + sign * gap / 2
        outer = inner + sign * leg_w
        parts.append(path(
            f"M{r(inner)} {r(hip - 14)} L{r(outer)} {r(hip - 14)} "
            f"L{r(outer - sign * leg_w * 0.05)} {r(knee)} "
            f"L{r(outer - sign * leg_w * 0.11)} {r(VISIBLE_BOTTOM - 8)} "
            f"L{r(inner + sign * leg_w * 0.05)} {r(VISIBLE_BOTTOM - 8)} "
            f"L{r(inner + sign * leg_w * 0.04)} {r(knee)} Z",
            fill=colour,
        ))
        centre = (inner + outer) / 2
        parts.append(line(centre, knee - 14, centre, knee + 6, crease, max(3, round(leg_w * 0.05))))
        parts.append(rect(centre - leg_w * 0.58, VISIBLE_BOTTOM - 30, leg_w * 1.16, 38,
                          leg_w * 0.32, palette["line"]))
    return "".join(parts)


def _neck(rig: dict[str, Any]) -> str:
    palette = rig["palette"]
    props = rig["proportions"]
    anchors = rig["anchors"]
    chin = anchors["chin"][1]
    top = chin - props["head_height"] * 0.06
    bottom = anchors["shoulder"][1] + 8
    neck = path(
        f"M{r(CANVAS_W / 2 - props['neck_width'] * 0.50)} {r(top)} "
        f"L{r(CANVAS_W / 2 + props['neck_width'] * 0.50)} {r(top)} "
        f"L{r(CANVAS_W / 2 + props['neck_width'] * 0.62)} {r(bottom)} "
        f"L{r(CANVAS_W / 2 - props['neck_width'] * 0.62)} {r(bottom)} Z",
        fill=palette["skin"],
    )
    shadow = path(
        f"M{r(CANVAS_W / 2 - props['neck_width'] * 0.50)} {r(top)} "
        f"L{r(CANVAS_W / 2 + props['neck_width'] * 0.50)} {r(top)} "
        f"L{r(CANVAS_W / 2 + props['neck_width'] * 0.54)} {r(top + props['neck_height'] * 0.55)} "
        f"L{r(CANVAS_W / 2 - props['neck_width'] * 0.54)} {r(top + props['neck_height'] * 0.55)} Z",
        fill=palette["skin_shadow"], opacity="0.55",
    )
    return neck + shadow


def _head(rig: dict[str, Any], yaw_shift: float) -> str:
    palette = rig["palette"]
    props = rig["proportions"]
    hw, hh = props["head_width"], props["head_height"]
    cx = CANVAS_W / 2
    top = VISIBLE_TOP
    shape = path(
        f"M{r(cx - hw * 0.50 + yaw_shift * 0.3)} {r(top + hh * 0.44)} "
        f"Q{r(cx - hw * 0.50 + yaw_shift * 0.3)} {r(top)} {r(cx + yaw_shift * 0.3)} {r(top)} "
        f"Q{r(cx + hw * 0.50 + yaw_shift * 0.3)} {r(top)} {r(cx + hw * 0.50 + yaw_shift * 0.3)} {r(top + hh * 0.44)} "
        f"Q{r(cx + hw * 0.46 + yaw_shift)} {r(top + hh * 0.80)} {r(cx + hw * 0.20 + yaw_shift)} {r(top + hh * 0.97)} "
        f"Q{r(cx + yaw_shift)} {r(top + hh * 1.03)} {r(cx - hw * 0.20 + yaw_shift)} {r(top + hh * 0.97)} "
        f"Q{r(cx - hw * 0.46 + yaw_shift)} {r(top + hh * 0.80)} {r(cx - hw * 0.50 + yaw_shift * 0.3)} {r(top + hh * 0.44)} Z",
        fill=palette["skin"],
    )
    jaw = path(
        f"M{r(cx - hw * 0.30 + yaw_shift)} {r(top + hh * 0.78)} "
        f"Q{r(cx + yaw_shift)} {r(top + hh * 1.04)} {r(cx + hw * 0.30 + yaw_shift)} {r(top + hh * 0.78)} "
        f"Q{r(cx + yaw_shift)} {r(top + hh * 0.90)} {r(cx - hw * 0.30 + yaw_shift)} {r(top + hh * 0.78)} Z",
        fill=palette["skin_shadow"], opacity="0.12",
    )
    return shape + jaw


def _ears(rig: dict[str, Any], side: str, yaw_shift: float) -> str:
    palette = rig["palette"]
    props = rig["proportions"]
    face = rig["face"]
    x = CANVAS_W / 2 + (props["head_width"] * 0.47 + yaw_shift) * (1 if side == "r" else -1)
    ear = ellipse(x, face["eye_y"] + props["head_height"] * 0.07,
                  props["head_width"] * 0.055, props["head_height"] * 0.075, palette["skin"])
    if side == "r":
        ear += ellipse(x, face["eye_y"] + props["head_height"] * 0.07,
                       props["head_width"] * 0.028, props["head_height"] * 0.04,
                       palette["skin_shadow"], opacity="0.45")
    return ear


def _nose(rig: dict[str, Any], yaw_shift: float) -> str:
    palette = rig["palette"]
    face = rig["face"]
    props = rig["proportions"]
    cx = CANVAS_W / 2 + yaw_shift
    y = face["mouth_y"] - props["head_height"] * 0.10
    return (path(f"M{r(cx - props['head_width'] * 0.05)} {r(y)} Q{r(cx)} {r(y + props['head_height'] * 0.03)} "
                 f"{r(cx + props['head_width'] * 0.05)} {r(y)}",
                 stroke=palette["skin_shadow"], width=max(3, round(props["head_width"] * 0.02)))
            + circle(cx - props["head_width"] * 0.035, y + props["head_height"] * 0.035,
                     max(2, props["head_width"] * 0.012), palette["skin_shadow"], opacity="0.7"))


def _arm(rig: dict[str, Any], side: str, part: str, gesture: str) -> str:
    palette = rig["palette"]
    props = rig["proportions"]
    pose = rig["poses"][gesture][side]
    arm_w = props["arm_width"] * (0.84 if side == "far" else 1.0)
    skin = palette["skin_shadow"] if side == "far" else palette["skin"]
    sleeve = palette["costume"] if side == "near" else mix(palette["costume"], palette["line"], 0.16)
    if part == "upper-arm":
        sx, sy = pose["shoulder"]
        ex, ey = pose["elbow"]
        length = math.hypot(ex - sx, ey - sy) or 1.0
        # Start inside the torso so the sleeve joins the body with no gap.
        bx, by = sx + (ex - sx) / length * 12, sy + (ey - sy) / length * 12
        edge = line(bx, by, ex, ey, mix(sleeve, palette["line"], 0.28), arm_w + 10)
        upper = line(bx, by, ex, ey, sleeve, arm_w + 5)
        cuff = line(ex - (ex - bx) * 0.10, ey - (ey - by) * 0.10, ex, ey,
                    mix(sleeve, palette["line"], 0.22), arm_w + 6)
        return edge + upper + cuff
    if part == "forearm":
        return line(*pose["elbow"], *pose["wrist"], skin, arm_w * 0.80)
    return _hand(rig, pose["wrist"], pose["elbow"], gesture, side)


def _hand(rig: dict[str, Any], wrist: list[float], elbow: list[float],
          gesture: str, side: str) -> str:
    palette = rig["palette"]
    radius = rig["proportions"]["hand_radius"]
    skin = palette["skin_shadow"] if side == "far" else palette["skin"]
    dx, dy = wrist[0] - elbow[0], wrist[1] - elbow[1]
    angle = math.degrees(math.atan2(dy, dx)) - 90 if (dx or dy) else 0.0
    parts = [rect(-radius * 0.62, -radius * 0.16, radius * 1.24, radius * 1.12, radius * 0.42, skin)]
    if gesture == "point" and side == "near":
        parts.append(rect(-radius * 0.15, radius * 0.86, radius * 0.30, radius * 1.20, radius * 0.15, skin))
    elif gesture in {"palms-open", "wipe-eye", "hold-object"}:
        for index in range(4):
            parts.append(rect(-radius * 0.50 + index * radius * 0.32, radius * 0.88,
                              radius * 0.26, radius * 0.64, radius * 0.13, skin))
    else:
        for index in range(3):
            parts.append(rect(-radius * 0.40 + index * radius * 0.34, radius * 0.90,
                              radius * 0.28, radius * 0.52, radius * 0.14, skin))
    parts.append(rect(-radius * 0.96, radius * 0.02, radius * 0.32, radius * 0.56, radius * 0.16, skin))
    return (f'<g transform="translate({r(wrist[0])} {r(wrist[1])}) rotate({r(angle)})">'
            + "".join(parts) + "</g>")


def _accessories(rig: dict[str, Any], yaw_shift: float) -> str:
    palette = rig["palette"]
    props = rig["proportions"]
    face = rig["face"]
    cx = CANVAS_W / 2 + yaw_shift
    parts = []
    accessories = [str(item).lower() for item in rig["brief"].get("accessories", [])]
    if rig["brief"]["appearance"].get("glasses") or any("glass" in item for item in accessories):
        lens_w = face["eye_width"] * 0.92
        lens_h = face["eye_height"] * 0.85
        for dx in (-face["eye_width"] * 0.62, face["eye_width"] * 0.62):
            parts.append(rect(cx + dx - lens_w / 2, face["eye_y"] - lens_h / 2, lens_w, lens_h,
                              lens_h * 0.35, "none", stroke=palette["line"], stroke_width="4"))
        parts.append(line(cx - face["eye_width"] * 0.14, face["eye_y"], cx + face["eye_width"] * 0.14,
                          face["eye_y"], palette["line"], 4))
    if any("earring" in item for item in accessories):
        for dx in (-props["head_width"] * 0.49, props["head_width"] * 0.49):
            parts.append(circle(cx + dx, face["eye_y"] + props["head_height"] * 0.13,
                                props["head_width"] * 0.035, palette["warm_tan"]))
    if any("tupi" in item or "cap" in item for item in accessories):
        hw, hh = props["head_width"], props["head_height"]
        parts.append(path(
            f"M{r(cx - hw * 0.43)} {r(VISIBLE_TOP + hh * 0.24)} "
            f"Q{r(cx - hw * 0.45)} {r(VISIBLE_TOP - hh * 0.03)} {r(cx)} {r(VISIBLE_TOP - hh * 0.03)} "
            f"Q{r(cx + hw * 0.45)} {r(VISIBLE_TOP - hh * 0.03)} {r(cx + hw * 0.43)} {r(VISIBLE_TOP + hh * 0.24)} "
            f"Q{r(cx)} {r(VISIBLE_TOP + hh * 0.16)} {r(cx - hw * 0.43)} {r(VISIBLE_TOP + hh * 0.24)} Z",
            fill=palette["accent"],
        ))
    return "".join(parts)


def _prop(rig: dict[str, Any], gesture: str) -> str:
    palette = rig["palette"]
    props = rig["proportions"]
    props_list = [str(item).lower() for item in rig["brief"].get("props", [])]
    wrist = rig["poses"][gesture]["near"]["wrist"]
    radius = props["hand_radius"]
    x, y = wrist[0] + radius * 0.2, wrist[1] - radius * 0.2
    if "tissue" in props_list and gesture in {"wipe-eye", "hold-object"}:
        return rect(x - radius * 0.6, y - radius * 1.5, radius * 1.6, radius * 1.4,
                    radius * 0.2, palette["cream"])
    if "notebook" in props_list and gesture in {"hold-object", "write"}:
        return rect(x - radius * 1.0, y - radius * 1.1, radius * 2.0, radius * 1.4,
                    radius * 0.15, palette["accent"])
    if "phone" in props_list and gesture == "hold-object":
        return rect(x - radius * 0.5, y - radius * 1.3, radius, radius * 1.6,
                    radius * 0.15, palette["night"])
    return ""


# ---------------------------------------------------------------- full render

def default_state() -> dict[str, Any]:
    return {"yaw": 0, "tilt": 0, "gaze": "C", "blink": 0.0, "brow": "neutral",
            "viseme": "rest", "gesture": "rest"}


def body_markup(rig: dict[str, Any], state: dict[str, Any], *, head_only: bool = False) -> str:
    props = rig["proportions"]
    face = rig["face"]
    yaw_shift = state["yaw"] / 20 * props["head_width"] * 0.10
    tilt = state["tilt"]
    pivot = rig["anchors"]["chin"]
    layers: dict[str, str] = {
        "back-hair": _hair_markup(rig, "back-hair", yaw_shift),
        "braid": _hair_markup(rig, "braid", yaw_shift),
        "far-upper-arm": _arm(rig, "far", "upper-arm", state["gesture"]),
        "far-forearm": _arm(rig, "far", "forearm", state["gesture"]),
        "far-hand": _arm(rig, "far", "hand", state["gesture"]),
        "legs": _legs(rig),
        "torso": _torso(rig),
        "neck": _neck(rig),
        "head": _head(rig, yaw_shift),
        "beard": _beard_markup(rig, yaw_shift),
        "ear-l": _ears(rig, "l", yaw_shift),
        "ear-r": _ears(rig, "r", yaw_shift),
        "eye-l": _eye(rig, face["eye_l"], state["gaze"], state["blink"], yaw_shift),
        "eye-r": _eye(rig, face["eye_r"], state["gaze"], state["blink"], yaw_shift),
        "brow-l": _brow(rig, face["eye_l"], state["brow"], -1, yaw_shift),
        "brow-r": _brow(rig, face["eye_r"], state["brow"], 1, yaw_shift),
        "nose": _nose(rig, yaw_shift),
        "mouth": _mouth(rig, state["viseme"], yaw_shift),
        "front-hair": _hair_markup(rig, "front-hair", yaw_shift),
        "accessories": _accessories(rig, yaw_shift),
        "near-upper-arm": _arm(rig, "near", "upper-arm", state["gesture"]),
        "near-forearm": _arm(rig, "near", "forearm", state["gesture"]),
        "prop": _prop(rig, state["gesture"]),
        "near-hand": _arm(rig, "near", "hand", state["gesture"]),
    }
    head_layers = {"back-hair", "braid", "head", "beard", "ear-l", "ear-r", "eye-l", "eye-r",
                   "brow-l", "brow-r", "nose", "mouth", "front-hair", "accessories"}
    if head_only:
        keep = head_layers | {"neck"}
    else:
        keep = set(rig["z_order"])
    out = []
    for index, layer_id in enumerate(rig["z_order"]):
        if layer_id not in keep:
            continue
        markup = layers.get(layer_id, "")
        if not markup:
            continue
        if layer_id in head_layers:
            markup = f'<g transform="rotate({r(tilt)} {r(pivot[0])} {r(pivot[1])})">{markup}</g>'
        out.append(f'<g id="layer-{layer_id}" data-layer="{layer_id}" data-z="{index}">{markup}</g>')
    return "".join(out)


def svg_document(rig: dict[str, Any], state: dict[str, Any], *, width: int = CANVAS_W,
                 height: int = CANVAS_H, background: str | None = None) -> str:
    content = (f'<rect x="0" y="0" width="{width}" height="{height}" fill="{background}"/>'
               if background else "") + body_markup(rig, state)
    return builder.wrap_svg(content, width, height)


# ---------------------------------------------------------------- contact sheet

def _label(x: float, y: float, text: str, size: int, fill: str, anchor: str = "start") -> str:
    return (f'<text x="{r(x)}" y="{r(y)}" font-family="Segoe UI, Arial, sans-serif" '
            f'font-size="{size}" fill="{fill}" text-anchor="{anchor}">{esc(text)}</text>')


def _cell(rig: dict[str, Any], state: dict[str, Any], region: tuple[float, float, float, float],
          cell_w: float, cell_h: float, px: float, py: float, clip_id: str,
          head_only: bool = False) -> str:
    """Draw one clipped cell that fits ``region`` (x, y, width, height) of the rig."""
    x0, y0, region_w, region_h = region
    scale = min(cell_w / region_w, cell_h / region_h)
    offset_x = px + (cell_w - region_w * scale) / 2
    offset_y = py + (cell_h - region_h * scale) / 2
    return (
        f'<rect x="{r(px)}" y="{r(py)}" width="{r(cell_w)}" height="{r(cell_h)}" rx="10" '
        f'fill="{rig["palette"]["panel"]}"/>'
        f'<clipPath id="{clip_id}"><rect x="{r(px)}" y="{r(py)}" '
        f'width="{r(cell_w)}" height="{r(cell_h)}" rx="10"/></clipPath>'
        f'<g clip-path="url(#{clip_id})">'
        f'<g transform="translate({r(offset_x)} {r(offset_y)}) scale({r(scale)}) '
        f'translate({r(-x0)} {r(-y0)})">{body_markup(rig, state, head_only=head_only)}</g></g>'
    )


def head_region(rig: dict[str, Any]) -> tuple[float, float, float, float]:
    hw = rig["proportions"]["head_width"]
    hh = rig["proportions"]["head_height"]
    return (CANVAS_W / 2 - hw * 0.66, VISIBLE_TOP - hh * 0.08, hw * 1.32, hh * 1.22)


def body_region() -> tuple[float, float, float, float]:
    return (CANVAS_W / 2 - 360, VISIBLE_TOP - 30, 720, VISIBLE_H + 90)


def sheet_svg(rig: dict[str, Any]) -> str:
    palette = rig["palette"]
    margin = 40
    header = 84
    head_h = 400
    body_h = 470
    gap = 54
    rows = [
        ("Yaw (head)", [{"yaw": value, "label": f"yaw {value:+d}"} for value in YAW], "head"),
        ("Gaze (head)", [{"gaze": value, "label": f"gaze {value}"} for value in ("L", "C", "R")], "head"),
        ("Brows (head)", [{"brow": value, "label": value} for value in BROWS], "head"),
        ("Visemes (head)", [{"viseme": value, "label": value} for value in VISEMES], "head"),
        ("Gestures (full body)", [{"gesture": value, "label": value} for value in GESTURES], "body"),
    ]
    height = header + 40 + sum((26 + (head_h if kind == "head" else body_h) + gap) for _, _, kind in rows) + 20
    width = 1500
    bg = palette["cream"]
    ink = palette["line"]
    maroon = palette["maroon"]
    parts = [f'<rect x="0" y="0" width="{width}" height="{height}" fill="{bg}"/>',
             f'<rect x="0" y="0" width="{width}" height="{header}" fill="{maroon}"/>',
             _label(margin, 54, f'{rig["name"]} ({rig["id"]}) - rig QA sheet', 30, palette["cream"]),
             _label(width - margin, 54, f'head/body {rig["proportions"]["head_body_ratio"]}',
                    22, palette["cream"], "end")]
    y = header + 40
    for title, cells, kind in rows:
        cell_w = (width - 2 * margin) / len(cells)
        cell_h = head_h if kind == "head" else body_h
        region = head_region(rig) if kind == "head" else body_region()
        parts.append(_label(margin, y + 16, title, 22, maroon))
        for col, cell in enumerate(cells):
            state = default_state()
            state.update({key: value for key, value in cell.items() if key != "label"})
            x = margin + col * cell_w
            clip_id = f"cell-{rig['id']}-{title.split()[0].lower()}-{col}"
            parts.append(_cell(rig, state, region, cell_w - 8, cell_h, x + 4, y + 26, clip_id,
                               head_only=kind == "head"))
            parts.append(_label(x + cell_w / 2, y + 26 + cell_h + 22, cell["label"], 18, ink, "middle"))
        y += 26 + cell_h + gap
    content = "".join(parts)
    return builder.wrap_svg(content, width, round(height))


# ---------------------------------------------------------------- rendering

def render_png(svg_text: str, png_path: Path, width: int, height: int) -> Path:
    edge = builder.edge_executable()
    if edge is None:
        raise lib.SkillError("No installed SVG-to-PNG converter found. Ask the user before installing one.")
    TMP.mkdir(parents=True, exist_ok=True)
    svg_path = TMP / f"{png_path.stem}-{width}x{height}.svg"
    builder.write_svg(svg_path, svg_text)
    profile = Path(tempfile.mkdtemp(prefix="character-studio-", dir=str(TMP)))
    png_absolute = png_path.resolve()
    lib.ensure(png_absolute)
    try:
        result = subprocess.run([
            str(edge), "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--no-first-run", "--disable-extensions", "--force-device-scale-factor=1",
            f"--user-data-dir={profile}", f"--screenshot={png_absolute}",
            f"--window-size={width},{height}", svg_path.resolve().as_uri(),
        ], capture_output=True, text=True, timeout=120)
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    if result.returncode != 0 or not png_path.is_file():
        detail = (result.stderr or result.stdout).strip()[-300:]
        raise lib.SkillError(f"SVG to PNG conversion failed: {detail}")
    size = builder.png_size(png_path)
    if size != (width, height):
        raise lib.SkillError(f"Unexpected PNG size {size}, expected {(width, height)}")
    return png_path


# ---------------------------------------------------------------- motion

def motion_track(rig: dict[str, Any], profile: dict[str, Any], duration: float = 6.0) -> dict[str, Any]:
    motion = profile["character_motion"]
    fps = int(profile["format"]["fps"])
    frames = max(1, round(duration * fps))
    yaw_list = [int(value) for value in motion["yaw_deg"]]
    yaw_window = (motion["yaw_change_sec"][0] + motion["yaw_change_sec"][1]) / 2
    blink_window = (motion["blink_sec"][0] + motion["blink_sec"][1]) / 2
    tilt_limit = float(motion["head_tilt_deg"])
    breath_limit = float(motion["breathing_pct"])
    track = []
    for index in range(frames):
        t = round(index / fps, 3)
        yaw = yaw_list[int(t // yaw_window) % len(yaw_list)]
        tilt = r(tilt_limit * math.sin(2 * math.pi * t / 4.0))
        blink = 1.0 if (t % blink_window) < (3 / fps) else 0.0
        breath = r(breath_limit * math.sin(2 * math.pi * t / 4.0))
        gaze = "C" if abs(yaw) < 1 else ("R" if yaw > 0 else "L")
        track.append({
            "frame": index, "t": t, "tilt_deg": tilt, "yaw_deg": yaw,
            "blink": blink, "gaze": gaze, "brow": "neutral", "breath_pct": breath,
        })
    return {
        "version": 1, "character": rig["id"], "fps": fps,
        "duration_sec": round(frames / fps, 3), "frames": track,
    }


# ---------------------------------------------------------------- QA

def geometry_qa(rig: dict[str, Any], gesture: str = "rest") -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    ids = [layer["id"] for layer in rig["layers"]]
    missing = [layer_id for layer_id in REQUIRED_LAYERS if layer_id not in ids]
    add("layers_present", not missing, "all required layers" if not missing else f"missing: {', '.join(missing)}")

    z_index = {layer["id"]: layer["z"] for layer in rig["layers"]}
    order_errors = [
        f"{below} must be under {above}" for below, above in Z_PAIRS
        if z_index.get(below, -1) >= z_index.get(above, -1)
    ]
    add("z_order", not order_errors, "explicit z-order" if not order_errors else "; ".join(order_errors))

    boxes = layer_boxes(rig, gesture)
    for side in ("near", "far"):
        shoulder = rig["anchors"][f"shoulder-{'r' if side == 'near' else 'l'}"]
        attached = bbox_contains(boxes[f"{side}-upper-arm"], shoulder)
        add(f"{side}_arm_attached", attached, f"shoulder {shoulder} inside upper-arm bbox")
        overlap = bbox_overlap(boxes[f"{side}-upper-arm"], boxes["torso"])
        add(f"{side}_arm_meets_torso", overlap > 0, f"upper arm/torso overlap {round(overlap, 1)} px2")

    overlaps = []
    for side in ("near", "far"):
        area = bbox_overlap(boxes[f"{side}-forearm"], boxes["face"])
        if area > 0:
            overlaps.append(f"{side} {round(area, 1)} px2")
    allowed = gesture == "wipe-eye"
    add("forearm_face_clear", allowed or not overlaps,
        f"{gesture}: " + ("wipe-eye allowed" if allowed else ("clear" if not overlaps else ", ".join(overlaps))))

    ratio = rig["proportions"]["head_body_ratio"]
    in_range = HEAD_RATIO_RANGE[0] <= ratio <= HEAD_RATIO_RANGE[1]
    add("head_body_ratio", in_range, f"{ratio} in {HEAD_RATIO_RANGE}")

    beard = rig["palette"].get("beard")
    if beard:
        value = contrast(rig["palette"]["hair"], beard)
        add("beard_hair_contrast", value >= MIN_BEARD_HAIR_CONTRAST,
            f"{rig['palette']['hair']} vs {beard} = {value} (min {MIN_BEARD_HAIR_CONTRAST})")
    else:
        add("beard_hair_contrast", True, "no beard")

    neck = rig["proportions"]
    neck_ok = (neck["neck_height"] <= neck["head_height"] * 0.22 + 1
               and neck["neck_width"] >= neck["head_width"] * 0.30 - 1)
    add("neck_proportions", neck_ok, f"{neck['neck_height']}x{neck['neck_width']} vs head {neck['head_height']}x{neck['head_width']}")

    failures = [check["name"] for check in checks if not check["ok"]]
    return {
        "character": rig["id"], "gesture": gesture,
        "status": "PASS" if not failures else "FAIL",
        "checks": checks, "failures": failures,
    }


def _digest(path: Path) -> str:
    import hashlib
    return hashlib.sha256(path.read_bytes()).hexdigest()


def qa_all(rigs: list[dict[str, Any]], *, rerender: bool = True) -> list[dict[str, Any]]:
    reports = []
    for rig in rigs:
        gesture_reports = [geometry_qa(rig, gesture) for gesture in GESTURES]
        failures = [f"{report['gesture']}:{name}" for report in gesture_reports for name in report["failures"]]
        identical = None
        if rerender:
            first_svg = svg_document(rig, default_state())
            second_svg = svg_document(rig, default_state())
            if first_svg != second_svg:
                failures.append("svg_not_deterministic")
            else:
                TMP.mkdir(parents=True, exist_ok=True)
                first = render_png(first_svg, TMP / f"{rig['id']}-qa-01.png", CANVAS_W, CANVAS_H)
                second = render_png(second_svg, TMP / f"{rig['id']}-qa-02.png", CANVAS_W, CANVAS_H)
                identical = _digest(first) == _digest(second)
                if not identical:
                    failures.append("png_not_identical")
        reports.append({
            "character": rig["id"],
            "status": "PASS" if not failures else "FAIL",
            "gestures": gesture_reports,
            "identical_rerender": identical,
            "failures": failures,
        })
    return reports


# ---------------------------------------------------------------- build

def brief_paths() -> list[Path]:
    folder = lib.stage(4, "briefs")
    return sorted(folder.glob("*.json")) if folder.is_dir() else []


def load_style_and_profile(brief: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    style = lib.read_json(STYLE_BIBLE)
    profile_path = PROFILES / f"{brief['style_profile']}.json"
    if not profile_path.is_file():
        raise lib.SkillError(f"Missing style profile: {lib.relative(profile_path)}")
    profile = lib.read_json(profile_path)
    return style, profile


def build_character(brief_path: Path, *, render: bool = True) -> dict[str, Any]:
    lib.validate_schema("character-brief", brief_path)
    brief = lib.read_json(brief_path)
    style, profile = load_style_and_profile(brief)
    rig = build_rig(brief, style, profile)
    out_dir = CHARACTERS / brief["id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    rig_path = out_dir / "rig.json"
    lib.write_json(rig_path, rig)
    svg_text = svg_document(rig, default_state())
    svg_path = builder.write_svg(out_dir / "layered.svg", svg_text)
    paths = {"rig": rig_path, "svg": svg_path}
    if render:
        preview_svg = svg_document(rig, default_state(), background=rig["palette"]["panel"])
        paths["preview"] = render_png(preview_svg, out_dir / "preview.png", CANVAS_W, CANVAS_H)
        sheet = sheet_svg(rig)
        sheet_height = int(re.search(r'height="(\d+)"', sheet.split("\n")[1]).group(1))
        paths["sheet"] = render_png(sheet, out_dir / "qa-sheet.png", 1500, sheet_height)
        paths["motion"] = lib.write_json(out_dir / "motion.json", motion_track(rig, profile))
    return {"id": brief["id"], "rig": rig, "paths": {key: lib.relative(value) for key, value in paths.items()}}


def build_all(*, render: bool = True, required: bool = False) -> list[dict[str, Any]]:
    briefs = brief_paths()
    if not briefs:
        message = f"No character briefs in {lib.relative(lib.stage(4, 'briefs'))}"
        if required:
            raise lib.SkillError(message)
        print("INFO " + message)
        return []
    results = []
    for brief_path in briefs:
        result = build_character(brief_path, render=render)
        results.append(result)
        print(f"OUTPUT {result['paths']['rig']}")
        if render:
            print(f"OUTPUT {result['paths']['preview']}")
            print(f"OUTPUT {result['paths']['sheet']}")
            print(f"OUTPUT {result['paths']['motion']}")
    return results


def write_qa_reports(rigs: list[dict[str, Any]]) -> tuple[Path, Path]:
    reports = qa_all(rigs, rerender=True)
    qa_path = lib.stage(4, "character-qa-tester.json")
    consistency_path = lib.stage(4, "consistency-guardian.json")
    lib.write_json(qa_path, {
        "version": 1, "project": lib.project_name(), "by": "geometry",
        "characters": reports,
        "status": "PASS" if all(report["status"] == "PASS" for report in reports) else "FAIL",
    })
    lib.write_json(consistency_path, {
        "version": 1, "project": lib.project_name(), "by": "geometry",
        "z_order": list(Z_ORDER),
        "characters": [
            {"character": report["character"], "identical_rerender": report["identical_rerender"],
             "status": report["status"]}
            for report in reports
        ],
        "status": "PASS" if all(report["identical_rerender"] for report in reports) else "FAIL",
    })
    return qa_path, consistency_path


# ---------------------------------------------------------------- CLI / self-test

def load_rigs() -> list[dict[str, Any]]:
    rigs = []
    for path in sorted(CHARACTERS.glob("*/rig.json")):
        rigs.append(lib.read_json(path))
    return rigs


def self_test() -> int:
    print("SELF-TEST character-studio")
    if builder.edge_executable() is None:
        print("BLOCKED character-studio: no installed SVG-to-PNG converter; ask before installing")
        return 0
    briefs = brief_paths()
    if len(briefs) < 3:
        print(f"FAIL character-studio: expected 3 briefs in {lib.relative(lib.stage(4, 'briefs'))}, found {len(briefs)}")
        return 1
    results = build_all(render=True, required=True)
    rigs = [result["rig"] for result in results]
    reports = qa_all(rigs, rerender=True)
    failures = [failure for report in reports for failure in report["failures"]]
    if failures:
        for failure in failures:
            print(f"FAIL character-studio: {failure}")
        return 1
    gestures_ok = all(len(report["gestures"]) == len(GESTURES) for report in reports)
    print(f"PASS character-studio: {len(rigs)} rigs, {len(Z_ORDER)} layers, z-order and arm joints verified")
    print(f"PASS character-studio: head/body ratios {[rig['proportions']['head_body_ratio'] for rig in rigs]}")
    print(f"PASS character-studio: {len(GESTURES)} gestures x {len(rigs)} rigs, only wipe-eye crosses the face: {gestures_ok}")
    print("PASS character-studio: PNG re-render is byte-identical for every rig")
    # Motion tracks must be deterministic and match the profile.
    profile = lib.read_json(PROFILES / "explainer-limited.json")
    for rig in rigs:
        first = motion_track(rig, profile)
        second = motion_track(rig, profile)
        assert first == second, rig["id"]
        assert first["fps"] == profile["format"]["fps"], rig["id"]
        assert first["frames"][0]["frame"] == 0, rig["id"]
    print(f"PASS character-studio: motion tracks deterministic at {profile['format']['fps']} fps")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Character studio: rigs, motion, geometry QA")
    parser.add_argument("command", nargs="?", default="build", choices=["build", "qa", "sheet", "self-test"])
    parser.add_argument("--no-render", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "self-test":
        return self_test()
    if args.command == "build":
        results = build_all(render=not args.no_render, required=True)
        print(f"PASS character-studio: {len(results)} characters built")
        return 0
    if args.command == "qa":
        rigs = load_rigs()
        if not rigs:
            print("FAIL character-studio: no rig.json files; run build first")
            return 1
        qa_path, consistency_path = write_qa_reports(rigs)
        print(f"OUTPUT {lib.relative(qa_path)}")
        print(f"OUTPUT {lib.relative(consistency_path)}")
        status = all(geometry_qa(rig)["status"] == "PASS" for rig in rigs)
        print(("PASS" if status else "FAIL") + " character-studio: geometry QA reports written")
        return 0 if status else 1
    if args.command == "sheet":
        results = build_all(render=True, required=True)
        print(f"PASS character-studio: {len(results)} QA sheets rendered")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
