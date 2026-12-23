#!/usr/bin/env python3
"""Measure Rigol CH2 current while driving all 48 socket channels 0/1/Hi-Z.

Assumes:
  - own_stack firmware already running on the programmer,
  - Rigol DP832 CH2 powers the programmer (read-only, never changes settings),
  - rigol-overlay.service is stopped (direct /dev/usbtmc0 access),
  - run as root on the USB gateway Raspberry Pi.

The fixture (22 kOhm per pin, common BIAS switchable GND/3.3 V) gives:
  * all pins output 0: current rises only if BIAS = 3.3 V,
  * all pins output 1: current rises only if BIAS = GND,
  * Hi-Z (state 2) baseline.
"""
import argparse
import errno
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


class Rigol:
    def __init__(self, path="/dev/usbtmc0"):
        self.fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            pass

    def query(self, cmd, timeout=2.0):
        os.write(self.fd, (cmd + "\n").encode("ascii"))
        time.sleep(0.25)
        end = time.monotonic() + timeout
        buf = b""
        while time.monotonic() < end:
            try:
                chunk = os.read(self.fd, 4096)
                if chunk:
                    buf += chunk
                    if b"\n" in buf:
                        return buf.decode("ascii", "replace").strip()
                else:
                    time.sleep(0.02)
            except OSError as e:
                if e.errno not in (errno.EAGAIN, errno.EWOULDBLOCK, errno.EINTR, errno.ETIMEDOUT):
                    raise
                time.sleep(0.02)
        return buf.decode("ascii", "replace").strip() or None

    def state(self):
        return self.query(":OUTP? CH2")

    def meas_all(self):
        r = self.query(":MEAS:ALL? CH2")
        if not r:
            return None
        try:
            v = [float(x.strip()) for x in r.split(",")]
        except ValueError:
            return {"raw": r}
        return {"raw": r, "volt": v[0], "curr": v[1], "pow": v[2]}

    def meas_curr(self):
        r = self.query(":MEAS:CURR? CH2")
        if not r:
            return None
        try:
            return float(r.split(",")[0].strip())
        except ValueError:
            return None


def find_device():
    dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
    if dev is None:
        raise SystemExit("device 6022:5000 not found")
    speed = getattr(dev, "speed", None)
    print(f"device: bus={dev.bus} addr={dev.address} speed={speed}")
    if speed != 3:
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


def load_bitstream(dev, data):
    wr(dev, EP1O, hdr(2, 0, 0x20000, 0x400))
    wr(dev, EP2O, data[:0xc000], timeout=30000)
    wr(dev, EP2O, data[0xc000:], timeout=30000)
    st = rd_one(dev, EP1I, 64, timeout=10000)
    info = st[2] | (st[3] << 8)
    print(f"cmd2 status={st[0]} info={info:#06x} INIT={info & 1} DONE={(info >> 1) & 1}")
    if st[0] != 3 or (info & 3) != 3:
        raise SystemExit("bitstream did not configure")


def set_all(dev, state, n=48):
    for i in range(n):
        cmd1_write(dev, 0x30000000, i)
        cmd1_write(dev, 0x30000002, state)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bitstream", default=STOCK_PIN)
    ap.add_argument("--pins", type=int, default=48)
    ap.add_argument("--settle", type=float, default=0.5)
    args = ap.parse_args()

    dev = find_device()
    wr(dev, EP1O, struct.pack("<H", 7))
    r7 = rd_one(dev, EP1I, 64)
    print("cmd7:", r7[:16].hex())
    if r7[0] != 1 or r7[2:8] != b"\x00" * 6:
        raise SystemExit("own_stack firmware not running; upload loader + OWN_STACK first")

    data = open(args.bitstream, "rb").read()
    print(f"bitstream: {args.bitstream} ({len(data)} B)")
    load_bitstream(dev, data)

    rg = Rigol()
    try:
        print("Rigol :OUTP? CH2 =", rg.state())
        if rg.state() != "ON":
            raise SystemExit("Rigol CH2 is not ON; aborting")
        m = rg.meas_all()
        print("initial :MEAS:ALL? CH2 =", m["raw"] if m else None)
        if not m or "curr" not in m:
            raise SystemExit("cannot read Rigol current; aborting")
        base = m["curr"]

        results = {}
        for name, state in (("input", 2), ("out0", 0), ("out1", 1), ("input_end", 2)):
            set_all(dev, state, args.pins)
            time.sleep(args.settle)
            m = rg.meas_all()
            cur = m["curr"]
            results[name] = cur
            print(f"{name:9s} state={state}: I={cur:.4f} A  dI={(cur - base) * 1000:+.2f} mA  "
                  f"({m['raw']})")

        print("summary:")
        print(f"  out0 - input = {(results['out0'] - results['input']) * 1000:+.2f} mA "
              f"(>0 => BIAS=3.3V, ~0 => BIAS=GND/disconnected)")
        print(f"  out1 - input = {(results['out1'] - results['input']) * 1000:+.2f} mA "
              f"(>0 => BIAS=GND, ~0 => BIAS=3.3V/disconnected)")
        print(f"  expected 22k per pin: 3.3V/22k = {3.3 / 22000 * 1000:.3f} mA/pin, "
              f"{args.pins} pins = {args.pins * 3.3 / 22000 * 1000:.2f} mA")
    finally:
        rg.close()
        # leave all channels in input (Hi-Z) state
        try:
            set_all(dev, 2, args.pins)
        except Exception:
            pass
        try:
            usb.util.dispose_resources(dev)
        except Exception:
            pass


if __name__ == "__main__":
    main()
