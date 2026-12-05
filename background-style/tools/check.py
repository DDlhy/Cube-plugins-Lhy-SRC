#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""Run this feature's explicit host and real-ARM checks, outside Cube CI."""

import argparse
import importlib.util
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUPERVISOR = ROOT / "vendor/chaos/supervisor"


def native_checks():
    results = []
    with tempfile.TemporaryDirectory(prefix="background-style-") as directory:
        stage = Path(directory)
        shutil.copytree(SUPERVISOR, stage / "supervisor")
        corona = stage / "supervisor/corona_vendor"
        shutil.copytree(stage / "supervisor/tests/corona", corona / "tests")
        for name in ["corona_launcher_rebind.inc", "corona_display_rebind.inc"]:
            shutil.copy2(stage / "supervisor" / name, corona / "src" / name)
        include = corona / "include"
        tests = list((corona / "tests").glob("*.c"))
        tests += [
            stage / "supervisor/tests" / name
            for name in [
                "cc_button_pixels_test.c",
                "cc_buttons_harness.c",
                "cc_buttons_interaction_harness.c",
            ]
        ]
        for source in sorted(tests):
            binary = stage / source.stem
            if source.name == "cc_buttons_harness.c":
                # This unchanged upstream fixture explicitly asserts a 500ms
                # interval; the production defaults now use 800ms. Configure
                # this fixture's interval without modifying either vendor.
                source = stage / "cc_buttons_500ms_fixture.c"
                source.write_text(
                    '#include "supervisor/blur_v2_params.h"\n'
                    "#undef BP_DEFAULTS\n"
                    "#define BP_DEFAULTS {12,70,31,75,38,500,12,100,100,100,0,0,0,0,75,100,0,0,0,0,500}\n"
                    '#include "supervisor/tests/cc_buttons_harness.c"\n'
                )
            flags = [
                "cc",
                "-std=c11",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-Wno-error=misleading-indentation",
                "-Wno-error=unused-function",
                "-fsanitize=address,undefined",
                "-fno-omit-frame-pointer",
                "-I",
                str(include),
                "-I",
                str(stage / "supervisor"),
            ]
            subprocess.run(
                [*flags, str(source), "-o", str(binary)],
                check=True,
                capture_output=True,
                text=True,
            )
            arguments = (
                [[], ["--mask"], ["--charge"]]
                if source.name == "p67_battery_harness.c"
                else [[]]
            )
            for extra in arguments:
                result = subprocess.run(
                    [str(binary), *extra], check=True, capture_output=True, text=True
                )
                results.append(
                    {
                        "test": source.stem + " ".join(extra),
                        "status": "passed",
                        "output": result.stdout.strip(),
                    }
                )
                print(source.stem, *extra, "passed", flush=True)
    return results


def feature_checks():
    results = []
    with tempfile.TemporaryDirectory(
        prefix="background-style-regression-"
    ) as directory:
        for name in ["cc_motion", "cc_sampling"]:
            binary = Path(directory) / name
            result = subprocess.run(
                [
                    "cc",
                    "-std=c11",
                    "-O1",
                    "-Wall",
                    "-Wextra",
                    "-Wno-unused-function",
                    "-Wno-misleading-indentation",
                    "-fsanitize=address,undefined",
                    "-fno-omit-frame-pointer",
                    "-I",
                    str(ROOT),
                    str(ROOT / "tests" / (name + ".c")),
                    "-o",
                    str(binary),
                ],
                capture_output=True,
                text=True,
            )
            if result.returncode:
                raise AssertionError(result.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True)
            if result.returncode:
                raise AssertionError(result.stderr)
            results.append(
                {"test": name, "status": "passed", "output": result.stdout.strip()}
            )
            print(name, "passed", flush=True)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cube-root", type=Path, required=True)
    parser.add_argument("--firmware", type=Path, required=True)
    parser.add_argument("--skip-native", action="store_true")
    parser.add_argument("--notification-resource", type=Path)
    args = parser.parse_args()
    native = [] if args.skip_native else native_checks() + feature_checks()
    spec = importlib.util.spec_from_file_location(
        "background_style_arm", ROOT / "tests/arm_check.py"
    )
    arm = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(arm)
    results = arm.check(
        args.cube_root.resolve(),
        args.firmware.resolve(),
        ROOT / "work/module.ko",
        notification_resource=args.notification_resource,
    )
    report = {
        "host_native_checks": native,
        "arm_checks": results,
        "status": "passed",
        "scope": "real feature ELF with modeled firmware/VFS/GPU APIs; ASan/UBSan native models",
        "device_validation": "not performed",
    }
    (ROOT / "dist/verification.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    print(f"Passed: {len(native)} native checks and {len(results)} ARM checks")


if __name__ == "__main__":
    main()
