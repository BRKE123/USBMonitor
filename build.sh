#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
sdk="${ANDROID_HOME:-$HOME/Android/Sdk}"
bt="$sdk/build-tools/${BUILD_TOOLS:-35.0.0}"
android="$sdk/platforms/android-35/android.jar"
if [[ ! -f "$android" || ! -x "$bt/d8" ]]; then
    echo 'Install platforms;android-35 and build-tools;35.0.0 and set ANDROID_HOME.' >&2
    exit 1
fi
mkdir -p build
tmp=$(mktemp -d build/run.XXXXXXXX)
mkdir "$tmp/classes" "$tmp/dex"
javac -source 8 -target 8 -bootclasspath "$android" -d "$tmp/classes" src/com/brke/usbmonitoravc/MainActivity.java
"$bt/d8" --min-api 21 --lib "$android" --output "$tmp/dex" "$tmp"/classes/com/brke/usbmonitoravc/*.class
"$bt/aapt2" link -I "$android" --manifest AndroidManifest.xml -o "$tmp/unsigned.apk"
zip -qj "$tmp/unsigned.apk" "$tmp/dex/classes.dex"
"$bt/zipalign" -f 4 "$tmp/unsigned.apk" "$tmp/aligned.apk"

# Local testing only. Keep the key and its passphrase out of Git.
if [[ ! -e build/debug.keystore ]]; then
    python3 -c 'import secrets; print(secrets.token_hex(24))' > build/signing.local
    keytool -genkeypair -keystore build/debug.keystore -storepass:file build/signing.local \
        -alias usbmonitor -keyalg RSA -keysize 2048 -validity 10000 -dname 'CN=USB Monitor Local'
fi
"$bt/apksigner" sign --ks build/debug.keystore --ks-pass file:build/signing.local \
    --v1-signing-enabled true --out USBMonitorV2.apk "$tmp/aligned.apk"
"$bt/apksigner" verify --verbose USBMonitorV2.apk
echo "Built $PWD/USBMonitorV2.apk"
