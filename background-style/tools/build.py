#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Build only the standalone C feature, using Cube's production validators."""

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

from icon import build as build_icon

ROOT = Path(__file__).resolve().parents[1]
AP_SHA256 = "519307675665e4866d722a8119a98589c397b614ac3294cb87bfc86de45756ec"
OTA_SHA256 = "a4ce8564778624f8287ea91015867dc1725b649fbc10f2c4fa4b6813af7bc4d9"
TARGET = "band10pro-3.101.043"


def run(args, **kwargs):
    return subprocess.run(list(map(str, args)), cwd=ROOT, check=True, **kwargs)


def firmware(path):
    raw = path.read_bytes()
    if zipfile.is_zipfile(path):
        if hashlib.sha256(raw).hexdigest() != OTA_SHA256:
            raise ValueError("requires the exact .043 OTA")
        with zipfile.ZipFile(path) as archive:
            raw = archive.read("vela_ap.bin")
    if len(raw) != 13_795_728 or hashlib.sha256(raw).hexdigest() != AP_SHA256:
        raise ValueError("requires the exact .043 AP")
    return raw


def signatures(data, cc, includes, record):
    # Preprocess only the .043 branch; never collect another target's ABI.
    preprocessed = run(
        [*cc, *includes, "-E", "-P", ROOT / "engine.c"],
        capture_output=True,
        text=True,
    ).stdout
    for file in ["fw043.h", "vendor/cube-sdk/entry_043.c"]:
        preprocessed += (ROOT / file).read_text()
    addresses = sorted(
        {
            int(s, 16) & ~1
            for s in re.findall(r"\b(0x[0-9a-fA-F]{8})[uUlL]*\b", preprocessed)
        }
    )
    samples = []
    for address in addresses:
        if 0x0C0C0000 <= address < 0x0C0C0000 + len(data) - 16:
            offset = address - 0x0C0C0000
        elif 0x2C0C0000 <= address < 0x2C0C0000 + len(data) - 16:
            offset = address - 0x2C0C0000
        elif 0x1C000000 <= address < 0x1C080500 - 16:
            offset = address - 0x1C000000 + 0x4D440
        else:
            continue
        samples.append(
            {
                "address": address,
                "offset": offset,
                "bytes": list(data[offset : offset + 16]),
            }
        )
    if len(samples) < 50:
        raise ValueError("firmware fingerprint coverage unexpectedly small")
    serialized = (
        json.dumps(
            {"ap_sha256": AP_SHA256, "ap_size": len(data), "samples": samples},
            indent=2,
        )
        + "\n"
    )
    lines = [
        "/* SPDX-License-Identifier: AGPL-3.0-only */",
        "/* Generated from the hash-pinned .043 AP; compare before any native call. */",
        "#ifndef BACKGROUND_STYLE_SIGNATURES_H",
        "#define BACKGROUND_STYLE_SIGNATURES_H",
        "#include <stdint.h>",
        "static int firmware_matches(void) {",
        "    static const struct { uint32_t address; unsigned char bytes[16]; } samples[] = {",
    ]
    for sample in samples:
        values = ",".join(map(str, sample["bytes"]))
        lines.append(f"        {{0x{sample['address']:08x}u, {{{values}}}}},")
    lines += [
        "    };",
        "    for (unsigned i = 0; i < sizeof(samples) / sizeof(samples[0]); ++i)",
        "        for (unsigned j = 0; j < 16; ++j)",
        "            if (*(volatile unsigned char *)(uintptr_t)(samples[i].address + j) != samples[i].bytes[j]) return 0;",
        "    return 1;",
        "}",
        "#endif",
        "",
    ]
    header = "\n".join(lines)
    for path, content in [
        (ROOT / "tools/firmware-samples.json", serialized),
        (ROOT / "firmware_signatures.h", header),
    ]:
        if record:
            path.write_text(content)
        elif path.read_text() != content:
            raise ValueError(f"firmware/source fingerprints changed: {path.name}")
    return len(samples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cube-root", type=Path, required=True)
    parser.add_argument("--firmware", type=Path, required=True)
    parser.add_argument("--control", type=Path)
    parser.add_argument("--lld", type=Path)
    parser.add_argument("--record-fingerprints", action="store_true")
    args = parser.parse_args()
    cube = args.cube_root.resolve()
    data = firmware(args.firmware)
    if (cube / "sdk/c/cube_plugin.h").read_bytes() != (
        ROOT / "vendor/cube-sdk/cube_plugin.h"
    ).read_bytes():
        raise ValueError("Cube SDK differs from the vendored ABI")
    import ziglang

    zig = Path(ziglang.__file__).parent / "zig"
    cc = [
        zig,
        "cc",
        "-target",
        "thumb-freestanding-eabi",
        "-mcpu=cortex_m33",
        "-mfloat-abi=soft",
    ]
    includes = [
        "-I",
        ROOT,
        "-I",
        ROOT / "vendor/cube-sdk",
        "-I",
        ROOT / "vendor/chaos/supervisor/corona_vendor/include",
    ]
    fingerprint_count = signatures(data, cc, includes, args.record_fingerprints)
    work, dist = ROOT / "work", ROOT / "dist"
    work.mkdir(exist_ok=True)
    dist.mkdir(exist_ok=True)
    flags = [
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
    ]
    objects = []
    for source in [
        ROOT / n
        for n in [
            "main.c",
            "engine.c",
            "settings.c",
            "runtime.c",
            "vendor/cube-sdk/entry_043.c",
        ]
    ]:
        obj = work / (source.stem + ".o")
        run([*cc, *flags, *includes, "-c", source, "-o", obj])
        objects.append(obj)
    lld = args.lld
    if not lld:
        sysroot = subprocess.check_output(
            ["rustc", "--print", "sysroot"], text=True
        ).strip()
        host = next(
            line[6:]
            for line in subprocess.check_output(
                ["rustc", "-vV"], text=True
            ).splitlines()
            if line.startswith("host: ")
        )
        lld = Path(sysroot) / "lib/rustlib" / host / "bin/rust-lld"
    control = args.control
    if not control:
        run(
            [
                "cargo",
                "build",
                "--locked",
                "--manifest-path",
                cube / "Cargo.toml",
                "-p",
                "cubectl",
                "--target-dir",
                work / "cube-tools",
            ]
        )
        control = work / "cube-tools/debug/cubectl"
    module = work / "module.ko"
    run(
        [
            lld,
            "-flavor",
            "gnu",
            "-r",
            "--gc-sections",
            "-u",
            "module_main",
            "-u",
            "cube_module_ctor",
            "-T",
            cube / "tools/module.ld",
            "-o",
            module,
            *objects,
        ]
    )
    sys.path.insert(0, str(cube / "tools"))
    import elf
    import package

    stats = elf.normalize(module)
    run([control, "verify-elf", module, "--target", TARGET])
    version = json.loads((ROOT / "manifest.json").read_text())["version"]
    package_path = dist / f"background-style-{version}.cube"
    package.build(ROOT / "manifest.json", module, build_icon(), package_path)
    run([control, "inspect", package_path, "--target", TARGET])
    report = {
        "package": package_path.name,
        "target": TARGET,
        "ap_sha256": AP_SHA256,
        "firmware_input": "verified exact external AP/OTA",
        "runtime_firmware_samples": fingerprint_count,
        "package_sha256": hashlib.sha256(package_path.read_bytes()).hexdigest(),
        "package_bytes": package_path.stat().st_size,
        "module": stats,
        "production_elf_and_container_validation": "passed",
        "device_validation": "not run; target hardware required",
        "cube_revision": "656ffc493f02ed369753a13c41394b6e786eacfc",
        "chaos_revision": "b2dcd6b9315552d5becce52a2181cc322f8f9a51",
    }
    (dist / "build-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    print(
        f"Built {package_path.name}: {package_path.stat().st_size} bytes; {fingerprint_count} runtime samples"
    )


if __name__ == "__main__":
    main()
