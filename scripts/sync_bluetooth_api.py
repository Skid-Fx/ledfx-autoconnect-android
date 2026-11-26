#!/usr/bin/env python3
"""Synchronize the Bluetooth devices API into cached Android distributions."""

from pathlib import Path
import py_compile
import shutil

ROOT = Path(__file__).resolve().parent.parent
SOURCES = [
    ROOT / "deps/ledfx/ledfx/api/bluetooth_devices.py",
]
DIST = (
    ROOT / ".buildozer/android/platform/"
    "build-armeabi-v7a_arm64-v8a/dists/ledfxautoconnect"
)

for source in SOURCES:
    if not source.is_file():
        raise SystemExit(f"ERROR: API source missing: {source}")

    py_compile.compile(str(source), doraise=True)
    print(f"PASS: {source.name} syntax")

for arch in ("armeabi-v7a", "arm64-v8a"):
    api_dir = (
        DIST / f"_python_bundle__{arch}"
        / "_python_bundle/site-packages/ledfx/api"
    )

    if not api_dir.is_dir():
        print(f"INFO: {arch} API cache not generated yet")
        continue

    for source in SOURCES:
        destination = api_dir / source.name

        if destination.is_file() and (
            destination.read_bytes() == source.read_bytes()
        ):
            print(f"PASS: {arch} {source.name} already current")
            continue

        shutil.copy2(source, destination)

        if destination.read_bytes() != source.read_bytes():
            raise SystemExit(
                f"ERROR: {arch} {source.name} sync failed"
            )

        print(f"PASS: {arch} {source.name} synchronized")

print("PASS: Bluetooth API synchronization completed")
