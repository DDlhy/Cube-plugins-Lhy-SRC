#!/usr/bin/env python3
"""Build and validate the standalone system-usage.cube for the exact .043 AP."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import zipfile
import io

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "vendor/cube"))
import elf as cube_elf  # noqa: E402
import package as cube_package  # noqa: E402
from PIL import Image  # noqa: E402
import resvg_py  # noqa: E402

AP_SHA256 = "519307675665e4866d722a8119a98589c397b614ac3294cb87bfc86de45756ec"
OTA_SHA256 = "a4ce8564778624f8287ea91015867dc1725b649fbc10f2c4fa4b6813af7bc4d9"
CUBE_REVISION = "f5751596f7c5fef6d0b051faefdfba2b68dfb292"
APIS = {
    "open": 0x0C1D0A29,
    "read": 0x0C1D129D,
    "close": 0x0C1B9E49,
    "timer_create": 0x0C587ED1,
    "timer_delete": 0x0C588129,
    "label_create": 0x0C588F31,
    "label_text": 0x0C589491,
    "style_apply": 0x0C4BF899,
    "local_style": 0x0CAC0BB1,
    "size": 0x0C588629,
    "align": 0x0C589189,
    "clear_flag": 0x0C5891B1,
    "label_wrap": 0x0C588BF9,
    "layout": 0x0C588091,
    "coords": 0x0C588769,
    "bar_create": 0x0C5880D1,
    "bar_range": 0x0C5883D9,
    "bar_value": 0x0C5890A9,
    "background": 0x0C588CB9,
    "radius": 0x0C588501,
    "add_event": 0x0C5883F1,
    "event_code": 0x0C588211,
    "event_tag": 0x0C588311,
}


def load_ap(path):
    data = Path(path).read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if zipfile.is_zipfile(path):
        if digest != OTA_SHA256:
            raise ValueError("OTA SHA-256 does not match 3.101.043")
        with zipfile.ZipFile(path) as archive:
            data = archive.read("vela_ap.bin")
    if len(data) != 13795728 or hashlib.sha256(data).hexdigest() != AP_SHA256:
        raise ValueError("AP SHA-256/size does not match Band 10 Pro 3.101.043")
    return data


def signature_header(ap, path):
    lines = [
        "/* Generated from the SHA-256-pinned .043 AP; no firmware is bundled. */",
        "#include <stdint.h>",
        "static const struct { uint32_t address; uint8_t bytes[16]; } usage_signatures[]={",
    ]
    report = {}
    for name, pointer in APIS.items():
        address = pointer & ~1
        offset = address - 0x0C0C0000
        sample = ap[offset : offset + 16]
        assert len(sample) == 16
        lines.append("{0x%08xu,{%s}}," % (address, ",".join(str(n) for n in sample)))
        report[name] = {"thumb_pointer": hex(pointer), "signature": sample.hex()}
    lines.append("};\n")
    path.write_text("\n".join(lines))
    return report


def encode_icon(output):
    # Render the editable SVG directly and encode the
    # mandatory 90x90 BGRA format, with the package's exact circular alpha mask.
    icon = Image.open(
        io.BytesIO(
            resvg_py.svg_to_bytes(
                svg_path=str(ROOT / "assets/system-usage.svg"),
                width=90,
                height=90,
                skip_system_fonts=True,
            )
        )
    ).convert("RGBA")
    pixels = bytearray()
    for y in range(90):
        for x in range(90):
            r, g, b, a = icon.getpixel((x, y))
            if (2 * x - 89) ** 2 + (2 * y - 89) ** 2 > 90**2:
                a = 0
            icon.putpixel((x, y), (r, g, b, a))
            pixels.extend((b, g, r, a))
    icon.save(output / "icon.png")
    data = bytes((0x19, 0x10, 0, 0)) + struct.pack("<HHI", 90, 90, 360) + pixels
    (output / "icon.bin").write_bytes(data)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--firmware", type=Path, required=True)
    parser.add_argument("--cubectl", type=Path, required=True)
    parser.add_argument("--zig", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--lld", type=Path)
    args = parser.parse_args()
    ap = load_ap(args.firmware)
    control = args.cubectl.resolve()
    if not control.is_file():
        parser.error(
            "--cubectl must name the verifier built from the pinned Cube revision"
        )
    work = ROOT / "work/build"
    output = args.output.resolve()
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    api_report = signature_header(ap, work / "firmware_signatures.h")
    if args.zig:
        compiler = args.zig.resolve()
    else:
        import ziglang

        compiler = Path(ziglang.__file__).parent / "zig"
    if args.lld:
        linker = args.lld.resolve()
    else:
        sysroot = subprocess.check_output(
            ["rustc", "+1.85.1", "--print", "sysroot"], text=True
        ).strip()
        host = next(
            line[6:]
            for line in subprocess.check_output(
                ["rustc", "+1.85.1", "-vV"], text=True
            ).splitlines()
            if line.startswith("host: ")
        )
        linker = Path(sysroot) / "lib/rustlib" / host / "bin/rust-lld"
    env = os.environ.copy()
    env["ZIG_GLOBAL_CACHE_DIR"] = str(ROOT / "work/zig-cache")
    objects = []
    for source in [
        *sorted((ROOT / "src").glob("*.c")),
        ROOT / "vendor/cube/entry_043.c",
    ]:
        obj = work / (source.stem + ".o")
        command = [
            str(compiler),
            "cc",
            "-target",
            "thumb-freestanding-eabi",
            "-mcpu=cortex_m33",
            "-mfloat-abi=soft",
            "-std=c11",
            "-ffreestanding",
            "-fno-builtin",
            "-fno-stack-protector",
            "-fno-unwind-tables",
            "-fno-asynchronous-unwind-tables",
            "-ffunction-sections",
            "-fdata-sections",
            "-Os",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-I",
            str(ROOT / "vendor/cube"),
            "-I",
            str(work),
            "-c",
            str(source),
            "-o",
            str(obj),
        ]
        subprocess.run(command, check=True, env=env)
        objects.append(obj)
    module = output / "module.ko"
    subprocess.run(
        [
            str(linker),
            "-flavor",
            "gnu",
            "-r",
            "--gc-sections",
            "-u",
            "module_main",
            "-u",
            "cube_module_ctor",
            "-T",
            str(ROOT / "vendor/cube/module.ld"),
            "-o",
            str(module),
            *map(str, objects),
        ],
        check=True,
    )
    module_report = cube_elf.normalize(module)
    subprocess.run([str(control), "verify-elf", str(module)], check=True)
    icon = encode_icon(output)
    package = output / "system-usage.cube"
    cube_package.build(ROOT / "manifest.json", module, icon, package)
    subprocess.run([str(control), "inspect", str(package)], check=True)
    shutil.copy2(ROOT / "manifest.json", output / "manifest.json")
    report = {
        "plugin": "system-usage",
        "version": json.loads((ROOT / "manifest.json").read_text())["version"],
        "target": cube_package.TARGET,
        "cube_revision": CUBE_REVISION,
        "chaos_revision": "b2dcd6b9315552d5becce52a2181cc322f8f9a51",
        "ap_sha256": AP_SHA256,
        "firmware_included": False,
        "package_sha256": hashlib.sha256(package.read_bytes()).hexdigest(),
        "icon_svg_sha256": hashlib.sha256(
            (ROOT / "assets/system-usage.svg").read_bytes()
        ).hexdigest(),
        "module": module_report,
        "firmware_apis": api_report,
        "validation": {
            "elf": "passed",
            "production_package_verifier": "passed",
            "device": "not performed",
        },
    }
    (output / "build-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    print("Built", package, f"({package.stat().st_size} bytes)", flush=True)


if __name__ == "__main__":
    main()
