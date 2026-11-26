#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

DOWNLOADS="$(wslpath -u "$(cmd.exe /C 'echo %USERPROFILE%' 2>/dev/null | tr -d '\r' | tail -n 1)")/Downloads"
LOG="$DOWNLOADS/LedFx_Project_Cleanup_Audit.txt"

(
echo "=== SKIDFX PROJECT CLEANUP AUDIT ==="
date

echo
echo "=== 1. REPOSITORY ==="
git rev-parse --show-toplevel
git branch --show-current
git log -1 --oneline

echo
echo "=== 2. GIT STATUS ==="
git status --short

echo
echo "=== 3. CHANGED FILE SUMMARY ==="
git diff --stat
git diff --cached --stat

echo
echo "=== 4. BACKUP FILE INVENTORY ==="
find . \
  -path './.git' -prune -o \
  -path './.buildozer' -prune -o \
  -path './.venv' -prune -o \
  -path './node_modules' -prune -o \
  -path './deps/ledfx/frontend/node_modules' -prune -o \
  -path './deps/ledfx/frontend/build' -prune -o \
  -type f \( \
    -name '*.bak' -o \
    -name '*.bak.*' -o \
    -name '*.step[0-9]*.bak' -o \
    -name '*.orig' -o \
    -name '*.rej' -o \
    -name '*~' \
  \) -print

echo
echo "=== 5. TEMPORARY FILE INVENTORY ==="
find . \
  -path './.git' -prune -o \
  -path './.buildozer' -prune -o \
  -path './.venv' -prune -o \
  -path './node_modules' -prune -o \
  -path './deps/ledfx/frontend/node_modules' -prune -o \
  -path './deps/ledfx/frontend/build' -prune -o \
  -type f \( \
    -name '*.tmp' -o \
    -name '*.log' -o \
    -name '*.pyc' -o \
    -name '.DS_Store' \
  \) -print | head -100

echo
echo "=== 6. UNTRACKED FILES ==="
git ls-files --others --exclude-standard

echo
echo "=== 7. TRACKED BUILD ARTIFACTS ==="
git ls-files | grep -E \
  '(^|/)(__pycache__|node_modules|build|dist|\.buildozer|\.venv)/|\.apk$|\.pyc$|\.log$|\.bak$|\.step[0-9]+\.bak$' \
  || true

echo
echo "=== 8. GIT IGNORE STATUS ==="
git check-ignore -v \
  .buildozer/ \
  .venv/ \
  bin/ \
  deps/ledfx/frontend/node_modules/ \
  deps/ledfx/frontend/build/ \
  2>/dev/null || true

echo
echo "=== 9. LARGE TRACKED FILES ==="
python3 - <<'PY'
from pathlib import Path
import subprocess

files = subprocess.check_output(
    ["git", "ls-files", "-z"]
).split(b"\0")

large = []

for item in files:
    if not item:
        continue

    path = Path(item.decode("utf-8", errors="replace"))

    if path.is_file():
        size = path.stat().st_size

        if size > 5 * 1024 * 1024:
            large.append((size, str(path)))

for size, path in sorted(large, reverse=True):
    print(f"{size / 1048576:.1f} MB  {path}")

if not large:
    print("No tracked files over 5 MB")
PY

echo
echo "=== 10. SCRIPT INVENTORY ==="
find scripts -maxdepth 1 -type f -printf '%f\n' | sort

echo
echo "=== 11. CODE QUALITY WARNINGS ==="
grep -RInE \
  'TODO|FIXME|HACK|STEP [0-9]+' \
  deps/ledfx/ledfx/api/bluetooth_devices.py \
  deps/ledfx/ledfx/core.py \
  deps/ledfx/frontend/src/pages/Devices/BluetoothSavedDevices.tsx \
  | head -100 || true

echo
echo "=== 12. GIT WHITESPACE CHECK ==="
git diff --check
git diff --cached --check

echo
echo "=== 13. VALIDATE CORE PYTHON ==="
python3 -m py_compile \
  deps/ledfx/ledfx/core.py \
  deps/ledfx/ledfx/api/bluetooth_devices.py

echo "PASS: Python syntax"

echo
echo "=== 14. REVLINK REGRESSION TESTS ==="
python3 -m unittest discover \
  -s scripts \
  -p 'test_revlink_*.py' \
  -v

echo
echo "=== 15. TYPESCRIPT VALIDATION ==="
(
  cd deps/ledfx/frontend
  ./node_modules/.bin/tsc --noEmit --pretty false
)

echo
echo "STEP 382 SUCCESS - CLEANUP AUDIT COMPLETE"

) 2>&1 | tee "$LOG"

RESULT=${PIPESTATUS[0]}

echo "Audit log: $LOG"

exit "$RESULT"
