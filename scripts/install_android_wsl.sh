#!/usr/bin/env bash
set -euo pipefail

STEP="${1:-381}"
DOWNLOADS="$(wslpath -u "$(cmd.exe /C 'echo %USERPROFILE%' 2>/dev/null | tr -d '\r' | tail -n 1)")/Downloads"
ADB="$(wslpath -u "$(cmd.exe /C 'echo %LOCALAPPDATA%' 2>/dev/null | tr -d '\r' | tail -n 1)")/Android/Sdk/platform-tools/adb.exe"
LOG="$DOWNLOADS/LedFx_Step_${STEP}_Install.txt"

(
    echo "=== STEP $STEP: LEDFX WIRELESS INSTALL ==="

    test -f "$ADB" || { echo "ERROR: ADB not found"; exit 1; }

    # Select newest numbered Bluetooth UI APK.
    APK=$(find "$DOWNLOADS" -maxdepth 1 -type f \
        -name 'LedFx-AutoConnect-Bluetooth-UI-*.apk' \
        | sort -V | tail -n 1)

    test -n "$APK" && test -s "$APK" || {
        echo "ERROR: No APK found"
        exit 1
    }

    echo "APK: $(basename "$APK")"
    sha256sum "$APK"

    # Confirm that the copied APK matches the build output.
    SOURCE="bin/ledfxautoconnect-2.1.5-armeabi-v7a_arm64-v8a-debug.apk"
    if [[ -f "$SOURCE" ]]; then
        cmp -s "$SOURCE" "$APK" || {
            echo "ERROR: APK differs from current build"
            exit 1
        }
        echo "PASS: APK matches build output"
    fi

    # Find the wireless Android device.
    mapfile -t DEVICES < <(
        "$ADB" devices |
        tr -d '\r' |
        awk '$2 == "device" && $1 ~ /:/ {print $1}'
    )

    if [[ ${#DEVICES[@]} -eq 1 ]]; then
        PHONE="${DEVICES[0]}"
    elif [[ ${#DEVICES[@]} -gt 1 ]]; then
        echo "ERROR: Multiple wireless devices connected"
        exit 1
    else
        mapfile -t DEVICES < <(
            "$ADB" mdns services |
            tr -d '\r' |
            grep '_adb-tls-connect._tcp' |
            grep -oE '[0-9]+(\.[0-9]+){3}:[0-9]+' |
            sort -u
        )

        [[ ${#DEVICES[@]} -eq 1 ]] || {
            echo "ERROR: Expected one wireless phone"
            exit 1
        }

        PHONE="${DEVICES[0]}"
        "$ADB" connect "$PHONE"
    fi

    echo "PHONE: $PHONE"
    [[ "$("$ADB" -s "$PHONE" get-state | tr -d '\r')" == "device" ]] || {
        echo "ERROR: Phone not connected"
        exit 1
    }

    # Windows ADB requires a Windows-format APK path.
    WIN_APK=$(wslpath -w "$APK")

    echo "=== INSTALLING WITHOUT CLEARING APP DATA ==="
    "$ADB" -s "$PHONE" install -r "$WIN_APK"

    echo "=== VERIFYING PACKAGE ==="
    "$ADB" -s "$PHONE" shell pm path \
        com.skidfx.ledfxautoconnect |
        grep -q 'package:'

    echo "STEP $STEP SUCCESS - APK INSTALLED"

) 2>&1 | tee "$LOG"

echo "Log: $LOG"
