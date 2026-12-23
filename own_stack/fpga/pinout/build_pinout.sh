#!/usr/bin/env bash
# Build the FPGA pinout test/probe bitstreams with native Linux ISE 10.1.
#   xeltek_test.v  -> 40 known socket lines with bidirectional IOBUFs, OE and pad readback
#   xeltek_probe.v -> 155 input-only balls of XC2S50E FT256 for ball->socket mapping
#
# Output: own_stack/fpga/pinout/out/<design>.BIN (Xeltek byte-bit-mirrored format,
# ready for cmd 2) plus <design>_standard.bin and ISE reports.
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
REPO_ROOT="$(cd "$HERE/../../.." && pwd)"
OUT="$HERE/out"
ISE_SETTINGS="${ISE_SETTINGS:-/home/rafal/ise101_inst/ISE/settings32.sh}"
BUILD_ROOT="${BUILD_ROOT:-/tmp/xeltek_pinout_build}"
UT="$REPO_ROOT/research/sded5-fpga/xeltek.ut"

[ -f "$ISE_SETTINGS" ] || { echo "missing ISE 10.1 settings: $ISE_SETTINGS" >&2; exit 1; }
[ -f "$UT" ] || { echo "missing $UT" >&2; exit 1; }
mkdir -p "$OUT"
rm -rf "$BUILD_ROOT"
mkdir -p "$BUILD_ROOT"

for DESIGN in xeltek_test48 xeltek_probe; do
    B="$BUILD_ROOT/$DESIGN"
    mkdir -p "$B"
    cp "$HERE/$DESIGN.v" "$HERE/$DESIGN.ucf" "$UT" "$B/"
    cat > "$B/$DESIGN.xst" <<EOF
run
-ifn $DESIGN.v
-ifmt VERILOG
-ofn $DESIGN
-ofmt NGC
-p xc2s50e-6ft256
-top $DESIGN
EOF
    (
        unset LD_ASSUME_KERNEL || true
        set +u
        source "$ISE_SETTINGS"
        set -u
        cd "$B"
        xst -ifn "$DESIGN.xst" -ofn "$DESIGN.syr"
        ngdbuild -p xc2s50e-6ft256 -uc "$DESIGN.ucf" "$DESIGN.ngc" "$DESIGN.ngd"
        map -p xc2s50e-6ft256 -cm area -pr off -k 4 -c 100 -tx off \
            -o "${DESIGN}_map.ncd" "$DESIGN.ngd" "${DESIGN}.pcf"
        par "${DESIGN}_map.ncd" "$DESIGN.ncd" "${DESIGN}.pcf"
        bitgen -f xeltek.ut "$DESIGN.ncd" "$DESIGN.bit"
    )

    cp "$B/$DESIGN.bin" "$OUT/${DESIGN}_standard.bin"
    cp "$B/$DESIGN.bit" "$OUT/$DESIGN.bit"
    cp "$B/$DESIGN.syr" "$OUT/$DESIGN.syr"
    cp "$B/${DESIGN}_map.map" "$OUT/${DESIGN}_map.map"
    cp "$B/$DESIGN.par" "$OUT/$DESIGN.par"

    python3 - "$OUT/${DESIGN}_standard.bin" "$OUT/$DESIGN.BIN" <<'PY'
import sys
from pathlib import Path
b = Path(sys.argv[1]).read_bytes()
assert len(b) == 78756, f"unexpected bitstream size {len(b)}"
assert b[:8] == bytes.fromhex('ffffffffaa995566'), b[:8].hex()
tab = bytes(int(f'{i:08b}'[::-1], 2) for i in range(256))
mb = bytes(tab[x] for x in b)
assert mb[:8] == bytes.fromhex('ffffffff5599aa66'), mb[:8].hex()
Path(sys.argv[2]).write_bytes(mb)
print('wrote', sys.argv[2], len(mb), 'bytes')
PY
    sha256sum "$OUT/$DESIGN.BIN" "$OUT/${DESIGN}_standard.bin"
done
