#!/usr/bin/env python3
"""Synchronize and verify Vehicle modules in Android APKs."""

import marshal
import shutil
import sys
import tarfile
import types
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / (
    ".buildozer/android/platform/"
    "build-armeabi-v7a_arm64-v8a/dists/ledfxautoconnect"
)
SOURCE = ROOT / "deps/ledfx/ledfx"

MODULES = (
    "vehicle_data.py",
    "vehicle_live.py",
    "revlink_protocol.py",
    "revlink_bridge.py",
    "api/vehicle_live.py",
    "effects/vehicle_shared.py",
    "effects/vehicle_rpm.py",
    "effects/vehicle_speed.py",
    "effects/vehicle_tps.py",
)
ARCHS = ("armeabi-v7a", "arm64-v8a")


def matching_code(a, b):
    """Compare compiled instructions and nested functions/classes."""
    if not isinstance(a, types.CodeType):
        return a == b
    if not isinstance(b, types.CodeType):
        return False

    fields = (
        "co_code", "co_names", "co_varnames",
        "co_freevars", "co_cellvars", "co_flags",
        "co_argcount", "co_kwonlyargcount",
        "co_posonlyargcount", "co_stacksize",
        "co_exceptiontable"
    )
    if any(getattr(a, f) != getattr(b, f) for f in fields):
        return False
    if len(a.co_consts) != len(b.co_consts):
        return False

    return all(
        matching_code(x, y)
        for x, y in zip(a.co_consts, b.co_consts)
    )


def synchronize():
    print("=== SYNCHRONIZING ANDROID VEHICLE MODULES ===")
    for relative in MODULES:
        source = SOURCE / relative
        if not source.is_file():
            raise RuntimeError(f"Missing source: {source}")

        compile(
            source.read_bytes(),
            str(source),
            "exec",
            dont_inherit=True
        )

    for arch in ARCHS:
        stage = (
            DIST / f"_python_bundle__{arch}"
            / "_python_bundle/site-packages/ledfx"
        )

        if not stage.is_dir():
            print(
                f"INFO: {arch} cache not created yet; "
                "normal Android build will create it"
            )
            continue

        for relative in MODULES:
            source = SOURCE / relative
            target = stage / relative

            if not target.parent.is_dir():
                raise RuntimeError(
                    f"Missing cached module directory: {target.parent}"
                )

            if not target.exists() or (
                target.read_bytes() != source.read_bytes()
            ):
                shutil.copy2(source, target)

            # Force recompilation even when source appears unchanged.
            target.with_suffix(".pyc").unlink(missing_ok=True)

            if target.read_bytes() != source.read_bytes():
                raise RuntimeError(
                    f"Cache synchronization failed: {arch}/{relative}"
                )

            print(f"PASS: {arch}/{relative}")

    print("PASS: Vehicle source synchronization finished")


def verify(apk):
    print("=== VERIFYING PACKAGED VEHICLE BYTECODE ===")

    if sys.version_info[:2] != (3, 11):
        raise RuntimeError(
            "Bytecode verification requires Python 3.11; "
            f"found {sys.version_info.major}.{sys.version_info.minor}"
        )

    if not apk.is_file():
        raise RuntimeError(f"APK missing: {apk}")

    with ZipFile(apk) as package:
        bad = package.testzip()
        if bad:
            raise RuntimeError(f"APK integrity failure: {bad}")

        for arch in ARCHS:
            bundle = package.read(
                f"lib/{arch}/libpybundle.so"
            )

            with tarfile.open(
                fileobj=BytesIO(bundle), mode="r:*"
            ) as archive:
                members = archive.getmembers()

                for relative in MODULES:
                    suffix = (
                        "ledfx/" + relative[:-3] + ".pyc"
                    )
                    matches = [
                        item for item in members
                        if item.name.endswith(suffix)
                        and item.isfile()
                    ]
                    if len(matches) != 1:
                        raise RuntimeError(
                            f"{arch}/{relative}: expected "
                            f"one compiled module, found {len(matches)}"
                        )

                    handle = archive.extractfile(matches[0])
                    if handle is None:
                        raise RuntimeError(
                            f"Cannot read {arch}/{relative}"
                        )

                    data = handle.read()
                    if len(data) <= 16:
                        raise RuntimeError(
                            f"Invalid bytecode: {arch}/{relative}"
                        )

                    packaged = marshal.loads(data[16:])
                    if not isinstance(packaged, types.CodeType):
                        raise RuntimeError(
                            f"Invalid code object: {arch}/{relative}"
                        )

                    source = SOURCE / relative

                    expected = compile(
                        source.read_bytes(),
                        packaged.co_filename,
                        "exec",
                        dont_inherit=True,
                        optimize=2
                    )

                    if not matching_code(expected, packaged):
                        raise RuntimeError(
                            "STALE VEHICLE BYTECODE: "
                            f"{arch}/{relative}"
                        )

                    print(f"PASS: {arch}/{relative}")

    print("PASS: ALL 14 PACKAGED VEHICLE MODULES MATCH SOURCE")


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "sync":
        synchronize()
    elif len(sys.argv) == 3 and sys.argv[1] == "verify":
        verify(Path(sys.argv[2]))
    else:
        raise RuntimeError(
            "Usage: sync_verify_vehicle.py sync | verify <apk>"
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("VEHICLE BUILD VERIFICATION FAILED:", exc)
        sys.exit(1)
