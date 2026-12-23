#!/usr/bin/env python3
"""Interactive physical DIP-48 pin mapping helper.

Loads xeltek_test48.BIN, puts all 48 socket lines in Hi-Z (GEN=1, OE=0) and
polls INA/INB/INC. With the fixture BIAS connected to 3.3 V (CH1) via 22 kOhm,
all lines read 1. Touching a physical socket pin to GND pulls only the
corresponding FPGA ball to 0; this script prints bank/bit and FT256 ball for
each change. Touch DIP pins in order 1..48 to build the full pin map.

Use on the USB gateway Raspberry Pi with own_stack firmware running:
  sudo env PYTHONPATH=... SP611_ROOT=/tmp/sp611probe OWN_ROOT=/tmp/sp611probe/own_stack \
      python3 host/map_pins.py [--seconds 0] [--map .../xeltek_test48_map.txt]
"""
import argparse
import os
import sys
import time

import test_pinout as t

BANKS = [
    ("A", t.REG_OUTA, t.REG_OEA, t.REG_INA),
    ("B", t.REG_OUTB, t.REG_OEB, t.REG_INB),
    ("C", t.REG_OUTC, t.REG_OEC, t.REG_INC),
]


def load_map(path):
    m = {}
    if os.path.exists(path):
        for line in open(path):
            p = line.split()
            if len(p) == 2:
                # e.g. A0 <ball>; parse bank letter and bit
                key, ball = p
                m[(key[0], int(key[1:]))] = ball
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bitstream", default=os.path.join(
        t.OWN_ROOT, "fpga", "pinout", "out", "xeltek_test48.BIN"))
    ap.add_argument("--map", default=os.path.join(
        t.OWN_ROOT, "fpga", "pinout", "xeltek_test48_map.txt"))
    ap.add_argument("--seconds", type=float, default=0,
                    help="stop after N seconds (0 = run until Ctrl-C)")
    args = ap.parse_args()

    ball = load_map(args.map)
    dev = t.find_device()
    try:
        t.require_own_stack(dev)
        t.load_bitstream(dev, args.bitstream)
        for _, ro, re, _ in BANKS:
            t.cmd1_write(dev, ro, 0)
            t.cmd1_write(dev, re, 0)
        t.cmd1_write(dev, t.REG_GEN, 1)

        def read_vals():
            return tuple(t.cmd1_read(dev, b[3]) for b in BANKS)

        prev = read_vals()
        print("baseline:", " ".join(f"IN{b[0]}={v:04x}" for b, v in zip(BANKS, prev)))
        print("Touch DIP pins 1..48 to GND in order; release between touches.")
        print("Each 1->0 transition prints bank/bit + FT256 ball.")
        t0 = time.time()
        events = 0
        while True:
            if args.seconds > 0 and time.time() - t0 > args.seconds:
                break
            cur = read_vals()
            if cur != prev:
                for (name, _, _, _), old, new in zip(BANKS, prev, cur):
                    diff = old ^ new
                    if not diff:
                        continue
                    for i in range(16):
                        if diff & (1 << i):
                            b = ball.get((name, i), "?")
                            state = (new >> i) & 1
                            print(f"t={time.time()-t0:7.3f}s {name}{i:<2d} ball={b:3s} "
                                  f"{old >> i & 1}->{state}")
                            events += 1
                sys.stdout.flush()
                prev = cur
            time.sleep(0.003)
        print("events:", events)
    finally:
        try:
            # leave all outputs Hi-Z
            t.cmd1_write(dev, t.REG_GEN, 0)
        except Exception:
            pass
        try:
            import usb.util
            usb.util.dispose_resources(dev)
        except Exception:
            pass


if __name__ == "__main__":
    main()
