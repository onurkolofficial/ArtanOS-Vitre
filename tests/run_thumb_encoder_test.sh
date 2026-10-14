#!/bin/bash
#
# Builds and runs the thumbnail PNG encoder harness, then validates the
# output. Requires WSL (or any Linux box) with gcc + wlroots-0.18 dev
# headers; the compositor itself is not needed.
#
#   bash tests/run_thumb_encoder_test.sh
#
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
A="$HERE/../arvit"
WLR="$(ls -d /usr/include/wlroots-0.18 2>/dev/null || echo /usr/include/wlroots)"
OUT="${TMPDIR:-/tmp}/thumb_test.png"

cd "$HERE"
gcc -std=c11 -O1 -Wall -Wextra -Wno-unused-parameter \
    -DWLR_USE_UNSTABLE \
    -I"$A" -I"$WLR" -I"$A/build" \
    $(pkg-config --cflags pixman-1 2>/dev/null || true) \
    -o test_thumb test_thumb_encoder.c "$A/thumb.c" \
    -L/usr/lib/x86_64-linux-gnu -lwlroots-0.18

echo "=== calistir ==="
./test_thumb "$OUT"

echo "=== PNG dogrulama ==="
THUMB_TEST_PNG="$OUT" python3 verify_thumb_png.py
