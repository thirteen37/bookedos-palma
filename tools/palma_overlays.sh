#!/bin/sh
# SPDX-License-Identifier: AGPL-3.0-only
# The Palma's own versions of the three overlays that carry device pictures (2026-11-20):
# Settings (Navigation, Bubbles, Notification cooldown, Aspect ratio, Flash notifications, every Modes
# page, the lock screen notifications pictures, the device, update, gestures and Color and motion glyphs), the LineageOS
# setup app (Navigation) and SystemUI (the device glyph). Each is built EXACTLY as the Go 7 project builds it
# (tools/a17-overlay-build.sh: the same sources, manifest, include path, debug key) with one more resource layer linked
# last, device/palma/overlays/<overlay>/res, which holds only the Palma pictures. So the Palma keeps every Go 7 styling fix
# and differs only in its device pictures. tools/palma_device_layer.py puts the three APKs into the image.
#
#   sh tools/palma_overlays.sh          regenerate the Palma pictures, then build the three APKs into downloads/palma-overlays
#   sh tools/palma_overlays.sh systemui     the same, but build only that one
#   BOOKEDOS_PALMA=palma2 sh tools/palma_overlays.sh     with device/palma2/overlays-static on top, into downloads/palma2-overlays
#
# Sources: the Go 7 project's overlays (read only) and the shared generators
# (tools/illustrations, BOOKEDOS_DEVICE=palma).
cd "$(dirname "$0")/.." || exit 1
G=downloads/shared            # the shared source (docs/BUILD.md): overlay sources (read only)
WT=${BOOKEDOS_ART:-downloads/shared}     # the shared generators with their Palma body
P=device/palma/overlays
OUT=downloads/palma-overlays; [ "${BOOKEDOS_PALMA:-}" != palma2 ] || OUT=downloads/palma2-overlays
ONLY=${1:-}
set -e

# ---- 1. the Palma pictures
rm -rf $P/settings/res $P/setupwizard/res $P/systemui/res $P/rotation/res
mkdir -p $P/settings/res $P/setupwizard/res $P/systemui/res $P/rotation/res
export BOOKEDOS_DEVICE=palma
python3 -I $WT/tools/illustrations/go7_feature_art.py $P/settings/res
python3 -I $WT/tools/illustrations/go7_nav_lottie.py $P/settings/res
python3 -I $WT/tools/illustrations/go7_glyphs.py $P/settings/res ic_smartphone=device ic_system_update=update ic_settings_gestures=gestures ic_color_and_motion=device
python3 -I $WT/tools/illustrations/palma_lock_screen_art.py $P/settings/res
for d in raw raw-night; do   # Settings' 2-button and gestural-with-navigation pictures are the same drawings (as on the Go 7)
  cp $P/settings/res/$d/lottie_system_nav_3_button.json $P/settings/res/$d/lottie_system_nav_2_button.json
  cp $P/settings/res/$d/lottie_system_nav_fully_gestural.json $P/settings/res/$d/lottie_system_nav_fully_gestural_with_nav.json
done
mkdir -p $P/settings/res/drawable-night   # Settings ships night copies of the Modes pictures that win at night: ours too
for f in $(cd $G/overlays/booxos-settings-lineage/res/drawable-night && ls modes_interstitial_*.xml); do
  cp $P/settings/res/drawable/$f $P/settings/res/drawable-night/$f
done
python3 -I $WT/tools/illustrations/go7_nav_lottie.py $P/setupwizard/res
python3 -I $WT/tools/illustrations/go7_glyphs.py $P/systemui/res ic_smartphone=device
unset BOOKEDOS_DEVICE
# hand-made Palma layer files (device/palma/overlays-static/<overlay>/res): the setup Theme preview backdrop
for o in settings setupwizard systemui rotation; do [ -d device/palma/overlays-static/$o/res ] && cp -R device/palma/overlays-static/$o/res/. $P/$o/res/; done
[ "${BOOKEDOS_PALMA:-}" != palma2 ] || cp -R device/palma2/overlays-static/rotation/res/. $P/rotation/res/

# ---- 2. the three overlays, built as the Go 7 builds them plus the Palma layer
JAVA_HOME=${JAVA_HOME:-/Applications/Android Studio.app/Contents/jbr/Contents/Home}; export JAVA_HOME; PATH="$JAVA_HOME/bin:$PATH"
SDK=$HOME/Library/Android/sdk
AAPT2=$(ls -1 $SDK/build-tools/*/aapt2 | tail -1); ZIPALIGN=$(ls -1 $SDK/build-tools/*/zipalign | tail -1)
APKSIGNER=$(ls -1 $SDK/build-tools/*/apksigner | tail -1); JAR=$(ls -1 $SDK/platforms/android-3*/android.jar | tail -1)
KEY=$HOME/.android/debug.keystore
build() {   # $1 palma layer, $2 apk, $3 manifest, $4 base res, $5 own res ("" if none)
  [ -z "$ONLY" ] || [ "$ONLY" = "$1" ] || return 0
  B=$OUT/build-$1; rm -rf $B; mkdir -p $B
  "$AAPT2" compile --dir "$4" -o $B/res.zip
  OWN=""
  if [ -n "$5" ]; then "$AAPT2" compile --dir "$5" -o $B/own.zip; OWN="-R $B/own.zip"; fi
  "$AAPT2" compile --dir $P/$1/res -o $B/palma.zip
  "$AAPT2" link -o $B/unsigned.apk --manifest "$3" -I "$JAR" $B/res.zip --auto-add-overlay $OWN -R $B/palma.zip
  "$ZIPALIGN" -f 4 $B/unsigned.apk $B/aligned.apk
  "$APKSIGNER" sign --ks "$KEY" --ks-pass pass:android --key-pass pass:android --ks-key-alias androiddebugkey --out $OUT/$2 $B/aligned.apk
  echo "built $OUT/$2 $(shasum -a 256 $OUT/$2 | cut -c1-16)"
}
mkdir -p $OUT
build settings BooxOsSettingsOverlay.apk $G/overlays/booxos-settings/AndroidManifest.xml $G/overlays/booxos-settings/res $G/overlays/booxos-settings-lineage/res
build setupwizard BooxOsLineageSetupWizardOverlay.apk $G/overlays/booxos-lineage-setupwizard/AndroidManifest.xml $G/overlays/booxos-lineage-setupwizard/res ""
build systemui BooxOsLineageSystemUiOverlay.apk $G/overlays/booxos-lineage-systemui/AndroidManifest.xml $G/overlays/booxos-lineage-systemui/res ""
# the static framework overlay (read once, early in the boot): the shared rotation values plus the Palma's idle mode (2026-12-27)
build rotation BooxOsRotationOverlay.apk $G/overlays/booxos-rotation/AndroidManifest.xml $G/overlays/booxos-rotation/res ""
# first-start values of Android's settings: the Palma's alone, no shared source and no pictures (2026-12-27)
if [ -z "$ONLY" ] || [ "$ONLY" = defaults ]; then
  B=$OUT/build-defaults; D=device/palma/overlay-defaults; rm -rf $B; mkdir -p $B
  "$AAPT2" compile --dir $D/res -o $B/res.zip
  "$AAPT2" link -o $B/unsigned.apk --manifest $D/AndroidManifest.xml -I "$JAR" --auto-add-overlay -R $B/res.zip
  "$ZIPALIGN" -f 4 $B/unsigned.apk $B/aligned.apk
  "$APKSIGNER" sign --ks "$KEY" --ks-pass pass:android --key-pass pass:android --ks-key-alias androiddebugkey --out $OUT/BooxOsDefaultsOverlay.apk $B/aligned.apk
  echo "built $OUT/BooxOsDefaultsOverlay.apk $(shasum -a 256 $OUT/BooxOsDefaultsOverlay.apk | cut -c1-16)"
fi
