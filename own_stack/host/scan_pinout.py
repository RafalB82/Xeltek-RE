#!/usr/bin/env python3
"""Scan the 48-pin socket interface exposed by GENERAL~.BIN / GENERAL_.BIN.

Assumes own_stack firmware is already running (loader + OWN_STACK uploaded).
Loads the given bitstream with cmd 2, then for each socket index 0..47
writes the index to 0x30000000 and selects state 0/1/2 via 0x30000002,
reading back 0x30000002 (bit 0 = pad/level).

Usage:
  sudo env PYTHONPATH=... SP611_ROOT=... OWN_ROOT=... python3 host/scan_pinout.py \
      [--bitstream PATH] [--indices 0-47] [--delay 0.01]
"""
import argparse
import os
import struct
import sys
import time

import usb.core
import usb.util

HERE = os.path.dirname(os.path.abspath(__file__))
OWN_ROOT = os.environ.get("OWN_ROOT") or os.path.dirname(HERE)
SP_ROOT = os.environ.get("SP611_ROOT") or "/tmp/sp611probe"
REL = os.path.join(SP_ROOT, "nsp61x_2026-01-29", "unpacked")
STOCK_PIN = os.path.join(REL, "USBLIB", "GENERAL~.BIN")

EP1O, EP1I, EP2O, EP2I = 0x01, 0x81, 0x02, 0x82


def hdr(c, f, a, l):
    return struct.pack("<HHII", c, f, a, l)


def cmd_prog(cmd, proc, addr, size):
    return struct.pack("<HBBII", cmd, proc, 0, addr, size)


def wr(dev, ep, data, timeout=30000):
    n = dev.write(ep, data, timeout=timeout)
    time.sleep(0.005)
    return n


def rd_one(dev, ep, n, timeout=5000):
    return bytes(dev.read(ep, n, timeout=timeout))


def find_device(require_high_speed=True):
    dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
    if dev is None:
        raise SystemExit("device 6022:5000 not found")
    speed = getattr(dev, "speed", None)
    print(f"device: bus={dev.bus} addr={dev.address} speed={speed}")
    if require_high_speed and speed != 3:
        raise SystemExit(f"NOT High-Speed (speed={speed}); aborting")
    try:
        usb.util.claim_interface(dev, 0)
    except usb.core.USBError:
        pass
    return dev


def cmd1_write(dev, addr, val):
    wr(dev, EP1O, cmd_prog(1, 1, addr, val))
    st = rd_one(dev, EP1I, 64)
    if st[0] != 3:
        raise RuntimeError(f"cmd1 write failed: {st[:4].hex()}")


def cmd1_read(dev, addr):
    wr(dev, EP1O, cmd_prog(1, 2, addr, 0))
    st = rd_one(dev, EP1I, 64)
    if st[0] != 3:
        raise RuntimeError(f"cmd1 read failed: {st[:4].hex()}")
    return st[2] | (st[3] << 8)


def load_bitstream(dev, data):
    wr(dev, EP1O, hdr(2, 0, 0x20000, 0x400))
    t0 = time.time()
    wr(dev, EP2O, data[:0xc000], timeout=30000)
    wr(dev, EP2O, data[0xc000:], timeout=30000)
    st = rd_one(dev, EP1I, 64, timeout=10000)
    info = st[2] | (st[3] << 8)
    print(f"  cmd2 status={st[0]} info={info:#06x} "
          f"({(time.time()-t0)*1000:.1f} ms) "
          f"INIT={info & 1} DONE={(info >> 1) & 1}")
    if st[0] != 3 or (info & 3) != 3:
        raise SystemExit("bitstream did not configure")
    return info


def parse_indices(s):
    out = []
    for part in s.split(","):
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bitstream", default=STOCK_PIN)
    ap.add_argument("--indices", default="0-47")
    ap.add_argument("--states", default="0,1,2")
    ap.add_argument("--delay", type=float, default=0.01)
    ap.add_argument("--no-load", action="store_true",
                    help="do not reload bitstream (scan currently configured FPGA)")
    args = ap.parse_args()

    indices = parse_indices(args.indices)
    states = [int(x) for x in args.states.split(",")]
    dev = find_device()

    # identify own_stack firmware
    wr(dev, EP1O, struct.pack("<H", 7))
    r7 = rd_one(dev, EP1I, 64)
    print("cmd7:", r7[:16].hex())
    if r7[0] != 1 or r7[2:8] != b"\x00" * 6:
        raise SystemExit("own_stack firmware not running; upload loader + OWN_STACK first")

    data = open(args.bitstream, "rb").read()
    print(f"bitstream: {args.bitstream} ({len(data)} B)")
    if not args.no_load:
        load_bitstream(dev, data)

    print("idx | " + " ".join(f"s{st}" for st in states) + " | raw")
    for i in indices:
        cmd1_write(dev, 0x30000000, i)
        vals = []
        raws = []
        for state in states:
            cmd1_write(dev, 0x30000002, state)
            time.sleep(args.delay)
            v = cmd1_read(dev, 0x30000002)
            raws.append(v)
            vals.append(v & 1)
        print(f"{i:3d} | " + "  ".join(str(v) for v in vals) + " | " +
              "/".join(f"{r:04x}" for r in raws))

    # leave socket in input state
    cmd1_write(dev, 0x30000002, 2)


if __name__ == "__main__":
    main()
