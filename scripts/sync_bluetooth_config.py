#!/usr/bin/env python3
"""Synchronize LedFx Bluetooth configuration into Android build caches."""

from pathlib import Path
import py_compile
import shutil

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "deps/ledfx/ledfx/config.py"
DIST = (
    ROOT / ".buildozer/android/platform/"
    "build-armeabi-v7a_arm64-v8a/dists/ledfxautoconnect"
)

if not SOURCE.is_file():
    raise SystemExit("ERROR: LedFx configuration source is missing")

if 'vol.Optional("bluetooth_sensors", default=[]): list' not in SOURCE.read_text():
    raise SystemExit("ERROR: Bluetooth configuration field is missing")

py_compile.compile(str(SOURCE), doraise=True)
print("PASS: Bluetooth configuration syntax")

for arch in ("armeabi-v7a", "arm64-v8a"):
    package = (
        DIST / f"_python_bundle__{arch}"
        / "_python_bundle/site-packages/ledfx"
    )

    if not package.is_dir():
        raise SystemExit(f"ERROR: {arch} LedFx package cache missing")

    destination = package / "config.py"

    if destination.is_file() and destination.read_bytes() == SOURCE.read_bytes():
        print(f"PASS: {arch} configuration already current")
        continue

    shutil.copy2(SOURCE, destination)

    if destination.read_bytes() != SOURCE.read_bytes():
        raise SystemExit(f"ERROR: {arch} configuration verification failed")

    print(f"PASS: {arch} Bluetooth configuration synchronized")

print("PASS: Bluetooth configuration synchronization completed")
