#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Convert the supplied icon to Cube's exact native icon profile."""

import struct
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def build():
    rgba = Image.open(ROOT / "assets/icon-original.png").convert("RGBA")
    rgba = rgba.resize((90, 90), Image.Resampling.LANCZOS)
    data = bytearray()
    for y in range(90):
        for x in range(90):
            r, g, b, a = rgba.getpixel((x, y))
            if (2 * x - 89) ** 2 + (2 * y - 89) ** 2 > 90**2:
                a = 0
            rgba.putpixel((x, y), (r, g, b, a))
            data.extend((b, g, r, a))
    rgba.save(ROOT / "assets/icon-90.png")
    icon = b"\x19\x10\0\0" + struct.pack("<HHI", 90, 90, 360) + data
    (ROOT / "icon.bin").write_bytes(icon)
    return icon


if __name__ == "__main__":
    build()
