#!/usr/bin/env bash
# Build with JDK 17, SDK 36, build-tools 34.0.0, NDK 27.3.13750724.
# Unsigned release by default. Sign with your own key, outside the source tree.
set -euo pipefail
cd "$(dirname "$0")/platform/android"
: "${ANDROID_NDK:?point ANDROID_NDK at the NDK root}"
: "${ANDROID_HOME:?point ANDROID_HOME at the SDK root}"
for f in ../../libs/Whisk3DCore/objects/Objects.cpp ../../libs/WhiskUI/LICENSE ../../thirdparty/SDL2/Android.mk; do
  test -f "$f" || { printf 'Missing %s; unpack all sources first.\n' "$f" >&2;exit 1; }
done
"$ANDROID_NDK/ndk-build" -j"${GOOBI_JOBS:-2}" -s NDK_PROJECT_PATH="$PWD" \
  APP_BUILD_SCRIPT="$PWD/jni/Android.mk" NDK_APPLICATION_MK="$PWD/jni/Application.mk" \
  APP_ABI='arm64-v8a x86_64' APP_OPTIM=release APP_CPPFLAGS='-O1 -g0' APP_CFLAGS='-O1 -g0'
mkdir -p app/src/main/jniLibs app/src/main/assets
cp -r libs/arm64-v8a libs/x86_64 app/src/main/jniLibs/
cp -r ../../res app/src/main/assets/
tasks=(:app:assembleRelease)
if [[ ${GOOBI_QA:-0} == 1 ]]; then tasks+=(:app:assembleQa); fi
"${GOOBI_GRADLE:-./gradlew}" --no-daemon --max-workers=2 -Dorg.gradle.jvmargs=-Xmx1024m -Pw3dAbis=arm64-v8a,x86_64 "${tasks[@]}" -x lintVitalRelease
printf 'Output: %s/app/distribution/android/app/outputs/apk/\n' "$PWD"
