#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ -n "${ANDROID_HOME:-}" ]]; then export PATH="$ANDROID_HOME/platform-tools:$PATH"; fi
adb get-state
adb reverse --no-rebind tcp:27186 tcp:27186
cleanup() {
    adb reverse --remove tcp:27186 2>/dev/null || true
    adb shell am force-stop com.brke.usbmonitoravc || true
}
trap cleanup EXIT
/usr/bin/python3 -u monitor.py
