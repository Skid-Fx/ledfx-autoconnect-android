#!/usr/bin/env python3
"""Refresh Android WebView HTTP cache once after each APK installation."""

import argparse
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("java_file", type=Path)
args = parser.parse_args()

path = args.java_file
source = path.read_text(encoding="utf-8")

marker = "// SkidFx: refresh frontend cache after APK update."
anchor = "mWebView.getSettings().setDomStorageEnabled(true);"

injection = """
            // SkidFx: refresh frontend cache after APK update.
            // Android app data, LedFx devices, presets, and settings are preserved.
            try {
                android.content.SharedPreferences preferences =
                    getSharedPreferences("skidfx_apk_state", Context.MODE_PRIVATE);

                long installedAt = getPackageManager()
                    .getPackageInfo(getPackageName(), 0).lastUpdateTime;

                long previousInstall = preferences.getLong(
                    "last_update_time", -1L);

                if (previousInstall != installedAt) {
                    Log.i(TAG, "New APK detected: refreshing WebView HTTP cache");
                    mWebView.clearCache(true);

                    preferences.edit()
                        .putLong("last_update_time", installedAt)
                        .apply();
                }
            } catch (PackageManager.NameNotFoundException error) {
                Log.w(TAG, "Could not check APK installation timestamp", error);
            }
"""

if marker in source:
    print(f"PASS: Already patched: {path}")
elif source.count(anchor) != 1:
    raise SystemExit(f"STOP: Unexpected WebView initialization: {path}")
else:
    updated = source.replace(anchor, anchor + injection, 1)
    path.write_text(updated, encoding="utf-8")
    print(f"PASS: Version-aware cache refresh added: {path}")
