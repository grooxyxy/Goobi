#!/usr/bin/env bash
# Linux, JDK 17, Android platform 35 and build-tools 35, Node and Python 3.
set -euo pipefail
cd "$(dirname "$0")/.."
export BUILD_TOOLS="${BUILD_TOOLS:-${ANDROID_HOME:?set ANDROID_HOME}/build-tools/35.0.0}"
jar="${ANDROID_JAR:-${ANDROID_HOME:?set ANDROID_HOME}/platforms/android-35/android.jar}"
keydir="${RAUT_KEYDIR:-$HOME/.raut-sign}"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
out=dist/Raut3D-0.1.0.apk
npm run build
mkdir -p "$work"/{classes,assets,dex}
cp dist/Raut3D.html "$work/assets/"
"$BUILD_TOOLS/aapt2" compile --dir android/res -o "$work/res.zip"
"$BUILD_TOOLS/aapt2" link -o "$work/base.apk" -I "$jar" --manifest android/AndroidManifest.xml -A "$work/assets" "$work/res.zip"
javac -encoding UTF-8 --release 8 -cp "$jar" -d "$work/classes" android/*.java
"$BUILD_TOOLS/d8" --min-api 26 --lib "$jar" --output "$work/dex" "$work/classes/id/goobi/raut/"*.class
python3 -c 'from sys import argv;import zipfile;z=zipfile.ZipFile(argv[1],"a",zipfile.ZIP_DEFLATED);z.write(argv[2],"classes.dex");z.close()' "$work/base.apk" "$work/dex/classes.dex"
"$BUILD_TOOLS/zipalign" -f 4 "$work/base.apk" "$work/aligned.apk"
(
  umask 077
  mkdir -p "$keydir"
  if [[ ! -e "$keydir/key.p12" ]]; then
    if [[ ! -e "$keydir/pass" ]]; then python3 -c 'import secrets,sys;open(sys.argv[1],"x").write(secrets.token_hex(24)+"\n")' "$keydir/pass"; fi
    keytool -genkeypair -alias raut -keyalg RSA -keysize 3072 -validity 10000 -dname 'CN=Raut 3D Local Build' -storetype PKCS12 -keystore "$keydir/key.p12" -storepass:file "$keydir/pass"
  fi
)
"$BUILD_TOOLS/apksigner" sign --v4-signing-enabled false --ks "$keydir/key.p12" --ks-pass "file:$keydir/pass" --out "$out" "$work/aligned.apk"
python3 tests/apk.py
