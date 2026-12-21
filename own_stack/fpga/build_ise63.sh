#!/usr/bin/env bash
# Rebuild the Xeltek XC2S50E pin-driver bitstream from research/sded5-fpga
# using Xilinx ISE 6.3i installed under Wine (xc2s50e-6ft256).
#
# Requirements:
#   - WINEPREFIX (default /home/rafal/.wine-ise, WINEARCH=win32) with ISE 6.3i
#     at C:\Xilinx (or override XILINX_WIN=C:\Xilinx)
#   - xvfb-run (for Wine GUI/License calls)
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SRC="$REPO_ROOT/research/sded5-fpga"
OUT="$REPO_ROOT/own_stack/fpga"
export WINEPREFIX="${WINEPREFIX:-/home/rafal/.wine-ise}"
export WINEARCH="${WINEARCH:-win32}"
export WINEDLLOVERRIDES="${WINEDLLOVERRIDES:-mscoree,mshtml=}"
export WINEDEBUG="${WINEDEBUG:--all}"
XILINX_WIN="${XILINX_WIN:-C:\\Xilinx}"

BUILD_WIN='C:\build\xc2s50e'
BUILD_DIR="$WINEPREFIX/drive_c/build/xc2s50e"
mkdir -p "$BUILD_DIR"
rm -f "$BUILD_DIR"/xeltek.* "$BUILD_DIR"/xeltek_map.* "$BUILD_DIR"/xeltek63.ucf "$BUILD_DIR"/netlist.lst
rm -rf "$BUILD_DIR/xst"

cp "$SRC/xeltek.v" "$SRC/xeltek.ucf" "$SRC/xeltek.ut" "$BUILD_DIR/"

# ISE 6.3i XST optimizes away output-only inout ports ("assigned but never used").
# Declare output-only SOCKET_* ports as output (they are still driven through
# Z-capable continuous assignments, electrically identical).
python3 - "$BUILD_DIR/xeltek.v" <<'PY'
import sys
p=sys.argv[1]
s=open(p,'rb').read().decode('latin1')
repls=[
 ('inout     [16:0]    SOCKET_ADDR_o,','output    [16:0]    SOCKET_ADDR_o,'),
 ('inout               SOCKET_RSTIN_o_n,','output              SOCKET_RSTIN_o_n,'),
 ('inout               SOCKET_CE_o_n,','output              SOCKET_CE_o_n,'),
 ('inout               SOCKET_OE_o_n,','output              SOCKET_OE_o_n,'),
 ('inout               SOCKET_WE_o_n,','output              SOCKET_WE_o_n,'),
 ('inout               SOCKET_ID0_o_n,','output              SOCKET_ID0_o_n,'),
 ('inout               SOCKET_LOCK_o_n,','output              SOCKET_LOCK_o_n,'),
]
for a,b in repls:
    assert a in s, a
    s=s.replace(a,b)
open(p,'wb').write(s.encode('latin1'))
PY

# ngdbuild 6.3i expects UCF bus indices in angle brackets (<n>), while the
# repository UCF uses square brackets ([n]) accepted by newer ISE.
python3 - "$BUILD_DIR/xeltek.ucf" "$BUILD_DIR/xeltek63.ucf" <<'PY'
import sys
s=open(sys.argv[1]).read()
open(sys.argv[2],'w').write(s.replace('[','<').replace(']','>'))
PY

cat > "$BUILD_DIR/xeltek.xst" <<'EOF'
run
-ifn xeltek.v
-ifmt VERILOG
-ofn xeltek
-ofmt NGC
-p xc2s50e-6ft256
-top xeltek
EOF

cd "$BUILD_DIR"
run_ise() {
  xvfb-run -a -s "-screen 0 1024x768x24" wine cmd /c "cd ${BUILD_WIN} && $*"
}

run_ise xst -ifn xeltek.xst -ofn xeltek.syr
run_ise ngdbuild -p xc2s50e-6ft256 -uc xeltek63.ucf xeltek.ngc xeltek.ngd
run_ise map -p xc2s50e-6ft256 -cm area -o xeltek_map.ncd xeltek.ngd xeltek.pcf
run_ise par xeltek_map.ncd xeltek.ncd xeltek.pcf
run_ise bitgen -f xeltek.ut xeltek.ncd xeltek.bit

cp xeltek.bin "$OUT/xeltek_xc2s50e_standard.bin"
cp xeltek.bit "$OUT/xeltek_xc2s50e.bit"
python3 - "$OUT/xeltek_xc2s50e_standard.bin" "$OUT/OWN_FPGA_XC2S50E.BIN" <<'PY'
import sys
from pathlib import Path
b=Path(sys.argv[1]).read_bytes()
assert len(b)==78756, f"unexpected bitstream size {len(b)}"
assert b[:8]==bytes.fromhex('ffffffffaa995566'), b[:8].hex()
tab=bytes(int(f'{i:08b}'[::-1],2) for i in range(256))
mb=bytes(tab[x] for x in b)
assert mb[:8]==bytes.fromhex('ffffffff5599aa66'), mb[:8].hex()
Path(sys.argv[2]).write_bytes(mb)
print('wrote', sys.argv[2], len(mb), 'bytes')
PY
sha256sum "$OUT/OWN_FPGA_XC2S50E.BIN" "$OUT/xeltek_xc2s50e_standard.bin"
