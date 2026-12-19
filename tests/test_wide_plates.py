#!/usr/bin/env python3
"""Regression tests for the 16:9 plate library in assets/scenes/scenery/wide.

`scene_compositor.plate_layers` refuses a plate whose rasterized size does not
match the project's frame, and it parallaxes four named groups. A long-form
video is 1920x1080, so every wide plate has to be authored at that size or the
render fails halfway through a 48-scene project.

Pure Python: no FFmpeg, no Edge. The PNG header is read directly.
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
WIDE = ROOT / "assets" / "scenes" / "scenery" / "wide"
LAYERS = ("bg-base", "bg-props", "bg-bokeh", "bg-vignette")

EXPECTED = (
    "village-rain-wide",
    "tea-stall-wide",
    "study-desk-wide",
    "dhaka-lobby-wide",
    "press-room-wide",
    "living-room-wide",
    "street-night-wide",
    "ceremony-hall-wide",
    "bedroom-night-wide",
    "hospital-corridor-wide",
    "hospital-cabin-wide",
)


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()[:24]
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"{path} is not a PNG"
    return struct.unpack(">II", data[16:24])


def test_every_expected_plate_exists() -> None:
    for name in EXPECTED:
        assert (WIDE / f"{name}.svg").is_file(), f"missing {name}.svg"
        assert (WIDE / f"{name}.png").is_file(), f"missing {name}.png"


def test_viewbox_is_sixteen_by_nine() -> None:
    for name in EXPECTED:
        tree = ElementTree.parse(WIDE / f"{name}.svg")
        root = tree.getroot()
        assert root.get("viewBox") == "0 0 1920 1080", (name, root.get("viewBox"))
        assert root.get("width") == "1920", (name, root.get("width"))
        assert root.get("height") == "1080", (name, root.get("height"))


def test_raster_is_full_hd() -> None:
    for name in EXPECTED:
        assert png_size(WIDE / f"{name}.png") == (1920, 1080), name


def test_four_parallax_layers_in_order() -> None:
    for name in EXPECTED:
        root = ElementTree.parse(WIDE / f"{name}.svg").getroot()
        ids = [child.get("id") for child in root if child.tag.endswith("g")]
        assert tuple(ids[:4]) == LAYERS, (name, ids)
        assert tuple(ids[4:]) in ((), ("fg-occluders",)), (name, ids)


def test_no_plate_is_blank() -> None:
    """A plate that lost its drawing still parses, so check it has real shapes."""
    for name in EXPECTED:
        body = (WIDE / f"{name}.svg").read_text(encoding="utf-8")
        shapes = sum(
            body.count(tag)
            for tag in ("<rect", "<polygon", "<path", "<circle", "<ellipse", "<line")
        )
        assert shapes > 20, f"{name} only has {shapes} shapes"


def main() -> int:
    tests = [
        ("every wide plate exists as SVG and PNG", test_every_expected_plate_exists),
        ("each viewBox is 1920x1080", test_viewbox_is_sixteen_by_nine),
        ("each PNG is 1920x1080", test_raster_is_full_hd),
        ("each plate keeps the four parallax layers", test_four_parallax_layers_in_order),
        ("no plate is blank", test_no_plate_is_blank),
    ]
    for label, test in tests:
        test()
        print(f"PASS wide-plates: {label}")
    print(f"PASS wide-plates: {len(tests)} rules verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
