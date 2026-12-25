#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")"
export ANDROID_SERIAL="${ANDROID_SERIAL:-emulator-5580}"
[[ $ANDROID_SERIAL =~ ^emulator-[0-9]+$ ]]
: "${TMPDIR:?set TMPDIR to your private test directory}"
work=$(mktemp -d "$TMPDIR/goobi-probe.XXXXXXXX")
cp PanelProbe.java "$work/"
cp ProbeManifest.xml "$work/AndroidManifest.xml"
cd "$work"
: "${ANDROID_HOME:?Android SDK needed}"
test "$(adb shell getprop ro.kernel.qemu)" = 1
JAR="$ANDROID_HOME/platforms/android-36/android.jar"
mkdir -p classes dex
javac -encoding UTF-8 --release 8 -cp "$JAR" -d classes PanelProbe.java
d8 --min-api 24 --lib "$JAR" --output dex classes/org/goobi/uitest/*.class
aapt2 link -I "$JAR" --manifest AndroidManifest.xml -o base.apk
python -c 'import zipfile; z=zipfile.ZipFile("base.apk","a",zipfile.ZIP_DEFLATED); z.write("dex/classes.dex","classes.dex");z.close()'
zipalign -f 4 base.apk aligned.apk
apksigner sign --ks "${ANDROID_USER_HOME:-$HOME/.android}/debug.keystore" --ks-pass pass:android --ks-key-alias androiddebugkey --out probe.apk aligned.apk
apksigner verify probe.apk
adb install -r probe.apk
adb shell pm list instrumentation com.grooxyxy.goobi.studio.qa