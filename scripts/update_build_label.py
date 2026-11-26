#!/usr/bin/env python3
"""Generate Android development or public release build labels."""

from datetime import datetime, timezone
from pathlib import Path
import os
import re

root = Path(__file__).resolve().parent.parent
config = root / "deps/ledfx/frontend/src/config/skidfxRelease.ts"

source = config.read_text()

versions = re.findall(
    r"export const SKIDFX_VERSION = '([^']+)'",
    source,
)

if len(versions) != 1:
    raise SystemExit("ERROR: Release version declaration not found")

version = versions[0]

if not re.fullmatch(r"\d+\.\d+\.\d+-android\.\d+", version):
    raise SystemExit("ERROR: Invalid release version")

pattern = r"export const SKIDFX_BUILD_LABEL = '[^']*'"

if len(re.findall(pattern, source)) != 1:
    raise SystemExit("ERROR: Build label declaration not found")

if os.environ.get("SKIDFX_RELEASE_BUILD") == "1":
    label = version
    mode = "public release"
else:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d.%H%M")
    label = f"{version}-dev+{stamp}"
    mode = "development"

updated = re.sub(
    pattern,
    f"export const SKIDFX_BUILD_LABEL = '{label}'",
    source,
    count=1,
)

if updated != source:
    config.write_text(updated)

print(f"PASS: Android {mode} build label: {label}")
