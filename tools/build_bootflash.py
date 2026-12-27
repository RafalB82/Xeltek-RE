#!/usr/bin/env python3
"""Pack our own_stack Stage 1 + Stage 2 into a full AT45DB161E boot-flash image.

Layout (528-byte page mode, 4096 pages = 2,162,688 B):
  offset 0x0000  (pages 0..7)  : Stage 1 (AT91SAM9G20 ROM boot image, < 16 KiB,
                                 vector 6 at 0x14 = Stage 1 size in bytes),
                                 padded with 0xFF to 0x1080 (8 x 528 B).
  offset 0x1080  (page 8+)     : Stage 2 (own_stack linked @ 0x20000000) plus
                                 padding to a 528-byte page boundary.
  remainder                    : 0xFF (erased DataFlash).

The boot ROM reads Stage 1 via DataFlash 0x0B, loads it to internal SRAM0,
remaps and jumps to 0x0.  Stage 1 then reads Stage 2 via 0x0B from packed
address 0x2000 (= page 8) into SDRAM 0x20000000 and jumps there.

The resulting file can be programmed directly with XGecu T48 as
``AT45DB161E[Page528]@SOIC8`` at 3.3 V (OTP Security Register is not touched).
"""
import argparse
import hashlib
import struct
import sys

PAGE_SIZE = 528
PAGES = 4096
TOTAL = PAGE_SIZE * PAGES  # 2,162,688 B
STAGE2_OFFSET = 8 * PAGE_SIZE  # 0x1080


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage1", required=True)
    ap.add_argument("--stage2", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    s1 = open(args.stage1, "rb").read()
    s2 = open(args.stage2, "rb").read()

    if len(s1) > 16384:
        sys.exit(f"Stage 1 too large for SAM9G20 SRAM0: {len(s1)} B")
    if len(s1) > STAGE2_OFFSET:
        sys.exit(f"Stage 1 exceeds 8 pages: {len(s1)} B")
    vec6 = struct.unpack_from("<I", s1, 0x14)[0]
    if vec6 != len(s1):
        sys.exit(f"Stage 1 vector 6 size mismatch: {vec6} != {len(s1)}")
    if len(s2) > TOTAL - STAGE2_OFFSET:
        sys.exit("Stage 2 does not fit in DataFlash")

    img = bytearray(b"\xFF" * TOTAL)
    img[0:len(s1)] = s1
    img[STAGE2_OFFSET:STAGE2_OFFSET + len(s2)] = s2

    with open(args.out, "wb") as f:
        f.write(img)

    sha = hashlib.sha256(img).hexdigest()
    print(f"Boot flash image : {args.out}")
    print(f"  total          : {len(img)} B ({PAGES} pages x {PAGE_SIZE} B)")
    print(f"  Stage 1        : {len(s1)} B @ 0x0000 (vector6 = {vec6})")
    print(f"  Stage 2        : {len(s2)} B @ 0x{STAGE2_OFFSET:04X} (SDRAM 0x20000000)")
    print(f"  SHA-256        : {sha}")


if __name__ == "__main__":
    main()
