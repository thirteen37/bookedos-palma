#!/bin/bash
# SPDX-License-Identifier: AGPL-3.0-only
# The Palma's display daemon: the shared source frozen at one commit, plus only the patches in patches/, in name order.
# Nothing else from the shared source reaches the Palma. Base since 2026-12-26: shared commit 5e4e01d (all of its display
# work up to then); before it a6f27cc (test systems 31 to 33).
#   01 buttons (left and power), ring boxes turned to the landscape panel, the camera finder's live box and dither option
#   02 no 0x700a on the Palma, key palma_y1 (off)
#   03 the camera finder in fast A2 while it moves, one clean when the camera holds still (01 had left it in slow greys)
#   04 Boox 4.2's own Regal, HD and Speed with its scrolling refresh, beside our own choices; Auto and Fast paint a scroll
#      the same way (docs/research/STOCK-REFRESH.md)
#   05 the cover: its sensor off in deep sleep (off by default now), or when an opening may not wake; the hold counts from the event
#   06 the Quick Panel's first picture at once; the robot's still picture painted after its turn
#   07 home painted once in greys, the contrast switched with the app, nothing of the Quick Panel's left to the app after it
#   08 Dark theme: the clean is one GC16 full, and a new app's first big paint is that clean (no dark-mode table here)
#   09 an opening wakes after any sleep (on by default), not a hand passing over the sensor
#   10 no suspend while an opening may wake it: a suspend starts the sensor anew, and under a closed cover it then reads open
#   11 the Palma 2 (device name palma2): the Palma rules, and its touch panel, which is upright
#   12 the Palma 2's panel flashes for every full: greys go out as partials, a full only when it is owed or after about 30 screens
#   13 the Palma 2: a pressed key and the typed line go out at once, in DU
#   14 the Palma 2: the sleep picture is drawn before Android turns the display off
#   test/run.sh checks the plain rules of the source this leaves in downloads/epdbridge-palma
#   device/palma/epdbridge/build.sh            -> downloads/epdbridge-palma/epdbridge.<sha12>
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$HERE/../../.." && pwd)"
SHARED="${BOOKEDOS_SHARED:-$ROOT/downloads/shared}"; BASE_COMMIT="${BOOKEDOS_BASE:-5e4e01d}"   # docs/BUILD.md
W="$ROOT/downloads/epdbridge-palma"; mkdir -p "$W"
for f in epdbridge.c engine.h coord.h charge_glyphs.h; do git -C "$SHARED" show "$BASE_COMMIT:tools/epdbridge/cleanbuild/$f" > "$W/$f"; done
if [ "${1:-}" != "--base" ]; then
    for p in "$HERE"/patches/*.patch; do patch -s -p1 -d "$W" < "$p"; echo "applied $(basename "$p")"; done
fi
export PATH=/opt/homebrew/bin:$PATH
docker run --rm -v "$W":/w -w /w boox-bridge-builder:1 gcc -O3 -Wall -static-pie -I/usr/include/libdrm -o epdbridge.out epdbridge.c -lpthread 2>&1 | grep -E " error|error:" || true
H=$(shasum -a 256 "$W/epdbridge.out" | cut -c1-12)
mv "$W/epdbridge.out" "$W/epdbridge.$H"; echo "$W/epdbridge.$H"
