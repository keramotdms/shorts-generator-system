#!/usr/bin/env python3
"""Design a 16:9 YouTube thumbnail in the project's reference 2D style.

The long-form build reuses the reference art (flat colours, soft shading, warm
lamp light) at 1920x1080. A thumbnail is a different job: one face, one prop and
two lines of Bangla at a size that still reads on a phone. This script draws that
frame from the same cast and palette tables instead of grabbing a video frame, so
the result is deterministic and does not depend on which frame was lucky.

Input:  projects/<project>/07-edit/thumbnail.json
        projects/<project>/04-character/cast.json (optional cast overrides)
Output: projects/<project>/07-edit/thumbnail.png          (1280x720)
        projects/<project>/07-edit/thumbnail-designer.json (media-effect report)

Run:
    python scripts/thumbnail_builder.py --project video-008
    python scripts/thumbnail_builder.py --project video-008 --check
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import ref_fullbody as fb  # noqa: E402
import schema_validator  # noqa: E402
import skill_lib as lib  # noqa: E402
import svg_scene_builder as b  # noqa: E402

ROOT = lib.ROOT
SKILL = "thumbnail-designer"
FONT = ROOT / "assets" / "fonts" / "hind-siliguri" / "HindSiliguri-Bold.ttf"
MAX_TEXT_WIDTH_PCT = 0.60


def fail(message: str) -> "NoReturn":  # type: ignore[name-defined]
    print(f"FAIL {SKILL}: {message}", file=sys.stderr)
    raise SystemExit(1)


# ------------------------------------------------------------------ inputs
def config_path(project: str) -> Path:
    return ROOT / "projects" / project / "07-edit" / "thumbnail.json"


def load_config(project: str) -> dict[str, Any]:
    path = config_path(project)
    if not path.is_file():
        fail(f"missing {lib.relative(path)} (see this skill's Output section)")
    data = lib.read_json(path)
    if not isinstance(data, dict):
        fail(f"{lib.relative(path)} must hold a JSON object")
    for key in ("canvas", "lines", "cast", "palette"):
        if key not in data:
            fail(f"{lib.relative(path)} has no '{key}'")
    return data


def register_cast(project: str) -> None:
    path = ROOT / "projects" / project / "04-character" / "cast.json"
    if path.is_file():
        fb.register_cast(path)


def font_style() -> str:
    """Embed the Bangla face so Edge never falls back to a Latin-only font."""
    if not FONT.is_file():
        fail(f"missing font {lib.relative(FONT)}")
    data = base64.b64encode(FONT.read_bytes()).decode("ascii")
    return (
        "<style>\n"
        "@font-face { font-family: 'Bn'; "
        f"src: url(data:font/ttf;base64,{data}) format('truetype');\n"
        "  font-weight: 100 900;\n}\n"
        "text { font-family: 'Bn', sans-serif; }\n"
        "</style>"
    )


# ------------------------------------------------------------------- plate
def background(pal: dict[str, str], width: int, height: int) -> str:
    """A hospital corridor at night: wall, lamp pools, a hard floor line."""
    floor_y = round(height * 0.83)
    return f"""
<g id="bg">
  <defs>
    <linearGradient id="wall" x1="0" y1="0" x2="0.25" y2="1">
      <stop offset="0" stop-color="{pal['deep']}"/>
      <stop offset="0.52" stop-color="{pal['wall']}"/>
      <stop offset="1" stop-color="{pal['floor']}"/>
    </linearGradient>
    <radialGradient id="lamp-pool">
      <stop offset="0" stop-color="{pal['lamp']}" stop-opacity="0.34"/>
      <stop offset="1" stop-color="{pal['lamp']}" stop-opacity="0"/>
    </radialGradient>
    <filter id="soft" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="18"/>
    </filter>
  </defs>
  <rect width="{width}" height="{height}" fill="url(#wall)"/>
  <rect y="0" width="{width}" height="{round(height * 0.09)}" fill="#071116"/>
  <rect y="{round(height * 0.09)}" width="{width}" height="5"
        fill="{pal['wall_light']}" fill-opacity="0.35"/>
  <ellipse cx="{round(width * 0.26)}" cy="16" rx="{round(width * 0.32)}"
           ry="150" fill="url(#lamp-pool)"/>
  <ellipse cx="{round(width * 0.80)}" cy="8" rx="{round(width * 0.28)}"
           ry="130" fill="url(#lamp-pool)" opacity="0.65"/>
  <g filter="url(#soft)" opacity="0.45">
    <circle cx="{round(width * 0.70)}" cy="{round(height * 0.60)}" r="30"
            fill="{pal['lamp']}" fill-opacity="0.30"/>
    <circle cx="{round(width * 0.58)}" cy="{round(height * 0.32)}" r="14"
            fill="#FFFFFF" fill-opacity="0.16"/>
    <circle cx="{round(width * 0.44)}" cy="{round(height * 0.68)}" r="20"
            fill="{pal['lamp']}" fill-opacity="0.14"/>
    <circle cx="{round(width * 0.86)}" cy="{round(height * 0.20)}" r="22"
            fill="#8FD0D8" fill-opacity="0.12"/>
  </g>
  <rect y="{floor_y}" width="{width}" height="{height - floor_y}"
        fill="{pal['floor']}"/>
  <rect y="{floor_y}" width="{width}" height="6" fill="{pal['wall_light']}"
        fill-opacity="0.5"/>
  <rect y="{floor_y + 6}" width="{width}" height="3" fill="#000000"
        fill-opacity="0.35"/>
</g>"""


# ------------------------------------------------------------------- chest
def glow(cfg: dict[str, Any], width: int, height: int) -> str:
    """Optional warm halo behind the cast so the face pops off the plate."""
    spec = cfg.get("glow")
    if not isinstance(spec, dict):
        return ""
    cx = round(width * float(spec.get("x", 0.77)))
    cy = round(height * float(spec.get("y", 0.40)))
    radius = round(float(spec.get("radius", 0.34)) * width)
    color = str(spec.get("color", cfg["palette"]["accent"]))
    strong = float(spec.get("opacity", 0.42))
    weak = float(spec.get("edge_opacity", 0.0))
    return f"""
<g id="glow">
  <defs>
    <radialGradient id="cast-halo">
      <stop offset="0" stop-color="{color}" stop-opacity="{strong}"/>
      <stop offset="0.55" stop-color="{color}" stop-opacity="{strong * 0.42:.3f}"/>
      <stop offset="1" stop-color="{color}" stop-opacity="{weak}"/>
    </radialGradient>
  </defs>
  <ellipse cx="{cx}" cy="{cy}" rx="{radius}" ry="{round(radius * 1.12)}"
           fill="url(#cast-halo)"/>
</g>"""


def chest(pal: dict[str, str], x: int, y: int, scale: float) -> str:
    """The old wooden chest, lid open, warm light coming out of it."""
    wood, dark, gold = pal["wood"], pal["wood_dark"], pal["lamp"]
    return f"""
<g id="chest" transform="translate({x} {y}) scale({scale})">
  <defs>
    <radialGradient id="chest-glow">
      <stop offset="0" stop-color="{gold}" stop-opacity="0.42"/>
      <stop offset="0.5" stop-color="{gold}" stop-opacity="0.16"/>
      <stop offset="1" stop-color="{gold}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="lid" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#5A3A23"/>
      <stop offset="1" stop-color="#8A5C36"/>
    </linearGradient>
    <linearGradient id="body-wood" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#B07A4C"/>
      <stop offset="0.35" stop-color="#95643C"/>
      <stop offset="1" stop-color="#68472C"/>
    </linearGradient>
    <clipPath id="cavity"><rect x="46" y="116" width="408" height="56"/></clipPath>
  </defs>
  <ellipse cx="250" cy="150" rx="360" ry="240" fill="url(#chest-glow)"/>
  <ellipse cx="250" cy="292" rx="250" ry="34" fill="#000000" opacity="0.45"/>
  <!-- body -->
  <path d="M36 126 L464 126 L464 272 Q464 286 450 286 L50 286 Q36 286 36 272 Z"
        fill="url(#body-wood)"/>
  <!-- lid, domed, hinged shut -->
  <path d="M36 126 L36 100 Q36 58 84 50 L416 50 Q464 58 464 100 L464 126 Z"
        fill="url(#lid)"/>
  <path d="M52 96 Q60 62 96 56 L404 56 Q444 62 450 96" fill="none"
        stroke="#D9A268" stroke-width="7" opacity="0.35"/>
  <path d="M36 100 Q36 58 84 50 L416 50 Q464 58 464 100"
        fill="none" stroke="#3A2517" stroke-width="5" opacity="0.35"/>
  <rect x="36" y="116" width="428" height="14" fill="#2E1D12" fill-opacity="0.6"/>
  <!-- brass straps over lid and body -->
  <rect x="96" y="52" width="28" height="234" fill="#E0B33C" fill-opacity="0.92"/>
  <rect x="376" y="52" width="28" height="234" fill="#E0B33C" fill-opacity="0.92"/>
  <rect x="96" y="108" width="28" height="16" fill="#8A6A1E"/>
  <rect x="376" y="108" width="28" height="16" fill="#8A6A1E"/>
  <!-- contract slipping out of the closed lid -->
  <g transform="rotate(-9 250 140)">
    <rect x="146" y="112" width="216" height="68" rx="3" fill="{pal['paper']}"/>
    <rect x="146" y="112" width="216" height="6" fill="#CFC1A0"/>
    <path d="M168 132 L332 132 M168 148 L300 148 M168 164 L268 164"
          stroke="#9C8B6B" stroke-width="4"/>
    <circle cx="330" cy="152" r="13" fill="none" stroke="{pal['danger']}"
            stroke-width="5" opacity="0.9"/>
  </g>
  <!-- hasp and a broken padlock hanging from it -->
  <rect x="216" y="116" width="68" height="46" rx="7" fill="#D8AE33"/>
  <rect x="224" y="124" width="52" height="30" rx="4" fill="#B8912A"/>
  <path d="M250 162 L250 180" stroke="#8A6A1E" stroke-width="7"/>
  <g transform="rotate(14 250 180)">
    <path d="M232 200 L232 184 Q232 168 250 168" fill="none" stroke="#C9C2B4"
          stroke-width="9" stroke-linecap="round"/>
    <rect x="224" y="196" width="52" height="46" rx="7" fill="#C9C2B4"/>
    <circle cx="250" cy="214" r="7" fill="#4A423A"/>
    <path d="M250 220 L250 230" stroke="#4A423A" stroke-width="6"/>
  </g>
  <!-- grain and a wear patch -->
  <path d="M132 238 Q250 254 368 238" fill="none" stroke="#5E3E25"
        stroke-width="5" opacity="0.45"/>
  <path d="M150 262 Q250 276 350 262" fill="none" stroke="#5E3E25"
        stroke-width="4" opacity="0.3"/>
  <ellipse cx="250" cy="128" rx="220" ry="46" fill="{pal['lamp']}"
           fill-opacity="0.13"/>
</g>"""


def documents(pal: dict[str, str], x: int, y: int, scale: float) -> str:
    """The contract papers, spilled on the floor with a red seal."""
    paper, red = pal["paper"], pal["danger"]
    return f"""
<g id="documents" transform="translate({x} {y}) scale({scale})">
  <ellipse cx="140" cy="150" rx="150" ry="32" fill="#000000" opacity="0.28"/>
  <g transform="rotate(-9)">
    <rect x="0" y="0" width="210" height="150" rx="4" fill="{paper}"/>
    <path d="M20 30 L190 30 M20 52 L160 52 M20 74 L182 74 M20 96 L120 96"
          stroke="#9C8B6B" stroke-width="5"/>
  </g>
  <g transform="translate(96 58) rotate(7)">
    <rect x="0" y="0" width="210" height="150" rx="4" fill="#F4EBD3"/>
    <path d="M20 30 L190 30 M20 52 L170 52 M20 74 L184 74 M20 96 L150 96"
          stroke="#A08F70" stroke-width="5"/>
    <circle cx="164" cy="118" r="26" fill="none" stroke="{red}" stroke-width="6"
            opacity="0.85"/>
    <path d="M152 118 L176 118" stroke="{red}" stroke-width="5" opacity="0.85"/>
  </g>
</g>"""


# --------------------------------------------------------------- character
def character(cfg: dict[str, Any], width: int, height: int) -> str:
    cast = cfg["cast"]
    cid = str(cast["id"])
    scale = float(cast.get("scale", 1.35))
    hx, hy = cast.get("head_center", [round(width * 0.76), round(height * 0.40)])
    # The full-body cast draws its head at (540, 476) in the 1080x1920 frame
    # (ref_fullbody.HEAD_ANCHOR shrinks it to body proportions), so anchor there.
    tx, ty = hx - 540 * scale, hy - 476.4 * scale
    anim: dict[str, Any] = {}
    if cast.get("prop"):
        anim["prop"] = str(cast["prop"])
    if cast.get("arm"):
        anim["arm_r"] = tuple(tuple(p) for p in cast["arm"])
    if cast.get("head"):
        anim["head"] = tuple(cast["head"])
    if cast.get("jaw") is not None:
        anim["jaw"] = float(cast["jaw"])
    body = fb.markup(
        cid,
        str(cast.get("expression", "neutral")),
        str(cast.get("pose", "idle")),
        anim,
        str(cast.get("outfit")) if cast.get("outfit") else None,
    )
    return (f'<g id="cast" transform="translate({tx:.2f} {ty:.2f})'
            f' scale({scale})">{body}</g>')


# ------------------------------------------------------------------- text
def text_block(cfg: dict[str, Any], width: int, height: int) -> str:
    pal = cfg["palette"]
    lines = [str(x) for x in cfg["lines"]]
    accent = int(cfg.get("accent_line", 1))
    x = round(width * 0.042)
    size = int(cfg.get("font_size", 92))
    kicker = str(cfg.get("kicker") or "")
    parts = [
        f'<text x="{x}" y="{round(height * 0.135)}" font-size="{round(size * 0.33)}"'
        f' fill="{pal["accent"]}" letter-spacing="7" font-weight="600">'
        f'{kicker}</text>',
        f'<rect x="{x}" y="{round(height * 0.158)}" width="{round(size * 1.1)}"'
        f' height="6" rx="3" fill="{pal["accent"]}"/>',
    ]
    for index, line in enumerate(lines):
        fill = pal["accent"] if index == accent else pal["text"]
        y = round(height * (0.325 + index * 0.158))
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}"'
            f' font-weight="700" paint-order="stroke" stroke="{pal["deep"]}"'
            f' stroke-width="{round(size * 0.09)}">{line}</text>'
        )
    return "\n".join(parts)


def scrim(pal: dict[str, str], width: int, height: int) -> str:
    return f"""
<defs>
  <linearGradient id="scrim" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="{pal['deep']}" stop-opacity="0.90"/>
    <stop offset="0.42" stop-color="{pal['deep']}" stop-opacity="0.72"/>
    <stop offset="0.62" stop-color="{pal['deep']}" stop-opacity="0"/>
  </linearGradient>
  <radialGradient id="vig" cx="0.52" cy="0.46" r="0.78">
    <stop offset="0.46" stop-color="{pal['deep']}" stop-opacity="0"/>
    <stop offset="0.78" stop-color="{pal['deep']}" stop-opacity="0.18"/>
    <stop offset="1" stop-color="{pal['deep']}" stop-opacity="0.55"/>
  </radialGradient>
</defs>
<rect width="{width}" height="{height}" fill="url(#scrim)"/>"""


def vignette(width: int, height: int) -> str:
    return f'<rect width="{width}" height="{height}" fill="url(#vig)"/>'


# ------------------------------------------------------------------- build
def framed(cfg: dict[str, Any]) -> tuple[str, tuple[int, int]]:
    width, height = (int(v) for v in cfg["canvas"])
    pal = cfg["palette"]
    layers = [
        background(pal, width, height),
        scrim(pal, width, height),
        glow(cfg, width, height),
        chest(pal, round(width * 0.02), round(height * 0.60),
              float(cfg.get("chest_scale", 1.02))),
        documents(pal, round(width * 0.355), round(height * 0.745),
                  float(cfg.get("document_scale", 0.68))),
        character(cfg, width, height),
        text_block(cfg, width, height),
        vignette(width, height),
    ]
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}"'
            f' height="{height}" viewBox="0 0 {width} {height}">'
            f'{font_style()}')
    return head + "\n" + "\n".join(layers) + "\n</svg>\n", (width, height)


# ------------------------------------------------------------- verification
def png_size(path: Path) -> tuple[int, int]:
    raw = path.read_bytes()[:24]
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        fail(f"{lib.relative(path)} is not a PNG")
    return int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")


def text_width(svg_text: str, width: int, height: int, box: Path) -> int:
    """Rasterize the text alone and measure its ink, so an overflow is caught."""
    box.parent.mkdir(parents=True, exist_ok=True)
    b.write_svg(box, svg_text)
    png = box.with_suffix(".png")
    b.svg_to_png(box, png, transparent=True, width=width, height=height)
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(png), "-frames:v", "1",
         "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
        capture_output=True, check=False,
    ).stdout
    if len(raw) != width * height * 4:
        fail("could not measure the headline ink")
    right = 0
    for x in range(width - 1, -1, -1):
        column = raw[x * 4:(x + 1) * 4]
        hit = False
        for y in range(0, height, 3):
            if raw[(y * width + x) * 4 + 3] > 24:
                hit = True
                break
        if hit:
            right = x + 1
            break
    return right


# --------------------------------------------------------------------- CLI
def build(project: str, check_only: bool = False) -> dict[str, Any]:
    cfg = load_config(project)
    register_cast(project)
    svg, (width, height) = framed(cfg)
    out_dir = ROOT / "projects" / project / "07-edit"
    svg_path = out_dir / "thumbnail.svg"
    png_path = out_dir / "thumbnail.png"
    b.write_svg(svg_path, svg)
    if not check_only:
        b.svg_to_png(svg_path, png_path, width=width, height=height)
    if not png_path.is_file():
        fail(f"{lib.relative(png_path)} was not written")
    size = png_size(png_path)
    if size != (width, height):
        fail(f"PNG is {size[0]}x{size[1]}, expected {width}x{height}")

    # Headline ink must stay inside the left 60% so it never lands on the face.
    ink = text_width(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}"'
        f' height="{height}" viewBox="0 0 {width} {height}">{font_style()}'
        f'<rect width="{width}" height="{height}" fill="#000000" opacity="0"/>'
        f'{text_block(cfg, width, height)}</svg>',
        width, height, ROOT / ".tmp" / "thumbnail" / "thumbnail-text.svg",
    )
    limit = round(width * MAX_TEXT_WIDTH_PCT)
    if ink > limit:
        fail(f"headline ink reaches x={ink}px, past the {limit}px safe limit")

    report = {
        "status": "PASS",
        "skill": SKILL,
        "project": project,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "video": lib.relative(png_path),
        "duration_sec": 1.0,
        "width": width,
        "height": height,
        "has_audio": False,
        "parameters": {
            "source": lib.relative(config_path(project)),
            "lines": cfg["lines"],
            "font_size": int(cfg.get("font_size", 92)),
            "text_ink_px": ink,
            "text_safe_limit_px": limit,
            "cast": cfg["cast"]["id"],
            "sha256": hashlib.sha256(png_path.read_bytes()).hexdigest()[:16],
        },
        "summary": str(cfg.get("summary") or "Designed 16:9 thumbnail."),
    }
    schema = json.loads(
        (ROOT / "config" / "schemas" / "media-effect.json").read_text(
            encoding="utf-8"
        )
    )
    errors = schema_validator.validate(report, schema)
    if errors:
        fail("report does not match media-effect schema: " + "; ".join(errors))
    (out_dir / "thumbnail-designer.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"OUTPUT {lib.relative(png_path)}  {width}x{height}  ink {ink}px")
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default="video-008")
    parser.add_argument("--check", action="store_true",
                        help="measure an existing PNG without re-rendering")
    args = parser.parse_args(argv)
    build(args.project, args.check)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
