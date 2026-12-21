#!/usr/bin/env python3
"""Package own_stack firmware into a .usb file and convert beketata's MCS
bitstream into the 78756-byte .BIN format expected by Xeltek firmware."""
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)              # own_stack
WS = os.path.dirname(ROOT)                # /home/rafal/xeltek
sys.path.insert(0, os.path.join(WS, "tools"))
import usb_algo  # noqa: E402

HEADER = b"5a17c0de20261220"
MCS = os.path.join(WS, "research", "sded5-fpga", "sded5.mcs")
FW = os.path.join(ROOT, "fw", "fw.bin")
OUT = os.path.join(ROOT, "out")

def parse_mcs(path):
    data = bytearray()
    base = 0
    maxaddr = 0
    for line in open(path, "rb").read().splitlines():
        line = line.strip()
        if not line.startswith(b":"):
            continue
        raw = bytes.fromhex(line[1:].decode())
        n = raw[0]
        addr = (raw[1] << 8) | raw[2]
        typ = raw[3]
        if typ == 0:
            off = base + addr
            if len(data) < off + n:
                data.extend(b"\x00" * (off + n - len(data)))
            data[off:off + n] = raw[4:4 + n]
            maxaddr = max(maxaddr, off + n)
        elif typ == 2:
            base = ((raw[4] << 8) | raw[5]) << 4
        elif typ == 4:
            base = ((raw[4] << 8) | raw[5]) << 16
        elif typ == 1:
            break
    return bytes(data[:maxaddr])

def main():
    os.makedirs(OUT, exist_ok=True)
    fw = open(FW, "rb").read()
    if len(fw) > 0x2fa00:
        raise SystemExit("firmware too large")
    padded = fw + b"\x00" * (0x2fa00 - len(fw))
    usb_path = os.path.join(OUT, "OWN_STACK.usb")
    usb_algo.save_usb(usb_path, HEADER, fw)
    _, back = usb_algo.load_usb(usb_path)
    assert back == fw
    open(os.path.join(OUT, "OWN_STACK.decrypted.bin"), "wb").write(fw)
    open(os.path.join(OUT, "OWN_STACK.padded_2fa00.bin"), "wb").write(padded)

    mcs_bin = parse_mcs(MCS)
    if len(mcs_bin) > 78756:
        raise SystemExit("mcs too large")
    fpga_bin = mcs_bin + b"\x00" * (78756 - len(mcs_bin))
    open(os.path.join(OUT, "OWN_FPGA.BIN"), "wb").write(fpga_bin)

    print("firmware   :", len(fw), "bytes (0x%x)" % len(fw))
    print(".usb       :", usb_path, os.path.getsize(usb_path), "bytes")
    print("header     :", HEADER.decode(), "key:", usb_algo.key_for(HEADER).decode())
    print("sha256 .usb:", hashlib.sha256(open(usb_path, "rb").read()).hexdigest())
    print("mcs binary :", len(mcs_bin), "bytes; padded FPGA .BIN:", len(fpga_bin))

if __name__ == "__main__":
    main()
