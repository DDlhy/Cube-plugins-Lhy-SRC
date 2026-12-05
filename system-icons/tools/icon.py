#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Render the editable SVG and the exact Cube 90px BGRA icon."""

import io
import struct
from pathlib import Path
import resvg_py
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def generate():
    svg = ROOT / "assets/icon.svg"
    preview = resvg_py.svg_to_bytes(svg_path=str(svg), width=512, height=512)
    (ROOT / "assets/icon-preview.png").write_bytes(preview)
    image = Image.open(
        io.BytesIO(resvg_py.svg_to_bytes(svg_path=str(svg), width=90, height=90))
    ).convert("RGBA")
    for y in range(90):
        for x in range(90):
            if (2 * x - 89) ** 2 + (2 * y - 89) ** 2 > 90**2:
                r, g, b, _ = image.getpixel((x, y))
                image.putpixel((x, y), (r, g, b, 0))
    image.save(ROOT / "assets/icon-90.png")
    (ROOT / "icon.bin").write_bytes(
        b"\x19\x10\0\0" + struct.pack("<HHI", 90, 90, 360) + image.tobytes("raw", "BGRA")
    )


if __name__ == "__main__":
    generate()
