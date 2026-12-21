#!/usr/bin/env bash
# Build the unmodified research/sded5-fpga/xeltek.v + xeltek.ucf for
# xc2s50e-6ft256 with native Linux ISE 10.1 (Xilinx ISE Design Suite 10.1).
#
# Requirements:
#   - native ISE 10.1 installed, by default at /home/rafal/ise101_inst/ISE
#     (from ISE_DS.tar; source of settings file can be overridden with
#     ISE_SETTINGS=/path/to/ISE/settings32.sh).
#   - 32-bit x86 runtime libraries (the ISE 10.1 Linux binaries are 32-bit).
#
# Unlike build_ise63.sh this build uses the original Verilog and UCF with no
# compatibility edits (original inout output ports and UCF [n] indices are
# accepted by ISE 10.1).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SRC="$REPO_ROOT/research/sded5-fpga"
OUT="$REPO_ROOT/own_stack/fpga/ise101"
ISE_SETTINGS="${ISE_SETTINGS:-/home/rafal/ise101_inst/ISE/settings32.sh}"
BUILD_DIR="${BUILD_DIR:-/tmp/xeltek_ise101_build}"

[ -f "$ISE_SETTINGS" ] || { echo "missing ISE 10.1 settings: $ISE_SETTINGS" >&2; exit 1; }
mkdir -p "$OUT"
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR"

# Unmodified upstream sources (research/sded5-fpga stays untouched).
cp "$SRC/xeltek.v" "$SRC/xeltek.ucf" "$SRC/xeltek.ut" "$BUILD_DIR/"

cat > "$BUILD_DIR/xeltek.xst" <<'EOF'
run
-ifn xeltek.v
-ifmt VERILOG
-ofn xeltek
-ofmt NGC
-p xc2s50e-6ft256
-top xeltek
EOF

unset LD_ASSUME_KERNEL || true
set +u
source "$ISE_SETTINGS"
set -u

cd "$BUILD_DIR"
xst -ifn xeltek.xst -ofn xeltek.syr
ngdbuild -p xc2s50e-6ft256 -uc xeltek.ucf xeltek.ngc xeltek.ngd
map -p xc2s50e-6ft256 -cm area -pr off -k 4 -c 100 -tx off -o xeltek_map.ncd xeltek.ngd xeltek.pcf
par xeltek_map.ncd xeltek.ncd xeltek.pcf
bitgen -f xeltek.ut xeltek.ncd xeltek.bit

cp xeltek.bin "$OUT/xeltek_xc2s50e_standard.bin"
cp xeltek.bit "$OUT/xeltek_xc2s50e.bit"
cp xeltek.syr "$OUT/xeltek.syr"
cp xeltek_map.map "$OUT/xeltek_map.map"
cp xeltek.par "$OUT/xeltek.par"

python3 - "$OUT/xeltek_xc2s50e_standard.bin" "$OUT/OWN_FPGA_XC2S50E_ISE101.BIN" <<'PY'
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

sha256sum "$OUT/OWN_FPGA_XC2S50E_ISE101.BIN" "$OUT/xeltek_xc2s50e_standard.bin"
