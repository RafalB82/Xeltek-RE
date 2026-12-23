#!/usr/bin/env python3
"""Map stock GENERAL~.BIN channel indices (0..47) to DIP-48 pins.

Loads GENERAL~.BIN (internal pull-up), sets all 48 channels to state 2 (input
with pull-up), then continuously polls all channels. With fixture BIAS = 3.3 V
(CH1, common ground) all lines read 1; touching a physical pin to GND pulls
the corresponding channel to 0 and the script logs the channel index/time.

Use on the USB gateway Raspberry Pi with own_stack firmware running:
  sudo env PYTHONPATH=... SP611_ROOT=/tmp/sp611probe OWN_ROOT=/tmp/sp611probe/own_stack \
      python3 host/map_stock_channels.py --seconds 1780
"""
import argparse
import os
import sys
import time

import test_pinout as t

EP1O, EP1I = 0x01, 0x81
PIN_NUM_REG = 0x30000000
PIN_STATE_REG = 0x30000002


def fast_write(dev, addr, val):
    dev.write(EP1O, t.cmd_prog(1, 1, addr, val), timeout=2000)
    st = bytes(dev.read(EP1I, 64, timeout=2000))
    if st[0] != 3:
        raise RuntimeError(f"fast write status {st[:4].hex()}")


def fast_read(dev, addr):
    dev.write(EP1O, t.cmd_prog(1, 2, addr, 0), timeout=2000)
    st = bytes(dev.read(EP1I, 64, timeout=2000))
    if st[0] != 3:
        raise RuntimeError(f"fast read status {st[:4].hex()}")
    return st[2] | (st[3] << 8)


def scan_all(dev, n=48):
    bits = 0
    for i in range(n):
        fast_write(dev, PIN_NUM_REG, i)
        v = fast_read(dev, PIN_STATE_REG) & 1
        bits |= v << i
    return bits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bitstream", default=os.path.join(
        t.SP_ROOT, "nsp61x_2026-01-29", "unpacked", "USBLIB", "GENERAL~.BIN"))
    ap.add_argument("--channels", type=int, default=48)
    ap.add_argument("--seconds", type=float, default=1780)
    args = ap.parse_args()

    dev = t.find_device()
    try:
        t.require_own_stack(dev)
        t.load_bitstream(dev, args.bitstream)
        # all channels -> input with internal pull-up (state 2)
        for i in range(args.channels):
            fast_write(dev, PIN_NUM_REG, i)
            fast_write(dev, PIN_STATE_REG, 2)
        bits = scan_all(dev, args.channels)
        print(f"baseline (all state=2, BIAS=3.3V): {bits:012x} "
              f"(ones={bin(bits).count('1')}/{args.channels})", flush=True)
        if bits == 0:
            print("WARNING: baseline all zero (BIAS not 3.3V or pins not connected?)",
                  flush=True)
        print("Touch DIP pins 1..48 to GND in order; release between touches.",
              flush=True)
        print("Log: t=...s channel 1->0/0->1", flush=True)
        prev = bits
        t0 = time.time()
        cycles = 0
        last_hb = 0.0
        while time.time() - t0 < args.seconds:
            cur = scan_all(dev, args.channels)
            cycles += 1
            now = time.time() - t0
            if now - last_hb >= 1.0:
                print(f"hb t={now:7.3f}s cycles={cycles} bits={cur:012x}", flush=True)
                last_hb = now
            if cur != prev:
                dt = time.time() - t0
                diff = cur ^ prev
                for i in range(args.channels):
                    if diff & (1 << i):
                        print(f"t={dt:7.3f}s CH{i:02d} "
                              f"{'1->0' if (prev >> i) & 1 else '0->1'}",
                              flush=True)
                prev = cur
        print(f"done cycles={cycles}", flush=True)
    finally:
        try:
            import usb.util
            usb.util.dispose_resources(dev)
        except Exception:
            pass


if __name__ == "__main__":
    main()
