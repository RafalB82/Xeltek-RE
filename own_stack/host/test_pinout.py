#!/usr/bin/env python3
"""Live tests for the pinout bitstreams (xeltek_test48.BIN, xeltek_probe.BIN).

Run on the USB gateway Raspberry Pi with own_stack firmware already running.
Requires High-Speed USB and the fixture BIAS (GND or 3.3 V from Rigol CH1 with
common ground CH1-/CH2-).

Modes:
  test    - load xeltek_test48.BIN, exercise OUT/OE/IN registers of all 48
            socket lines in 3 x 16-bit banks (patterns, walking-1, Hi-Z, walking OE)
            with --bias 3v3 or gnd.
  probe   - load xeltek_probe.BIN, read 152 input-only balls (10 x 16-bit words)
            and report each bit with its FT256 ball name.
  monitor - load xeltek_probe.BIN, poll and print changed balls until Ctrl-C or
            --seconds elapses.

Examples:
  sudo env PYTHONPATH=... SP611_ROOT=/tmp/sp611probe OWN_ROOT=/tmp/sp611probe/own_stack \
      python3 host/test_pinout.py test --bias 3v3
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

# xeltek_test48 register addresses (48 SP611S socket lines in 3 x 16-bit banks)
REG_OUTA = 0x30000010   # bank A output (A_i=8)
REG_OEA  = 0x30000012   # bank A output enable (A_i=9)
REG_OUTB = 0x30000016   # bank B output (A_i=11)
REG_OEB  = 0x3000001E   # bank B output enable (A_i=15)
REG_OUTC = 0x30000022   # bank C output (A_i=17)
REG_OEC  = 0x30000024   # bank C output enable (A_i=18)
REG_INA  = 0x3000002A   # bank A pads (A_i=21)
REG_INB  = 0x3000002E   # bank B pads (A_i=23)
REG_INC  = 0x30000030   # bank C pads (A_i=24)
REG_GEN  = 0x30000026   # global output enable bit0 (A_i=19)

BANKS = [
    ("A", REG_OUTA, REG_OEA, REG_INA),
    ("B", REG_OUTB, REG_OEB, REG_INB),
    ("C", REG_OUTC, REG_OEC, REG_INC),
]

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


def cmd1_read(dev, addr):
    wr(dev, EP1O, cmd_prog(1, 2, addr, 0))
    st = rd_one(dev, EP1I, 64)
    if st[0] != 3:
        raise RuntimeError(f"cmd1 read failed: {st[:4].hex()}")
    return st[2] | (st[3] << 8)


def load_bitstream(dev, path):
    data = open(path, "rb").read()
    print(f"bitstream: {path} ({len(data)} B)")
    if len(data) != 78756:
        raise SystemExit(f"unexpected bitstream size {len(data)}")
    if data[:8] != bytes.fromhex("ffffffff5599aa66"):
        raise SystemExit(f"unexpected Xeltek-header {data[:8].hex()}")
    wr(dev, EP1O, hdr(2, 0, 0x20000, 0x400))
    t0 = time.time()
    wr(dev, EP2O, data[:0xc000], timeout=30000)
    wr(dev, EP2O, data[0xc000:], timeout=30000)
    st = rd_one(dev, EP1I, 64, timeout=10000)
    info = st[2] | (st[3] << 8)
    print(f"  cmd2 status={st[0]} info={info:#06x} "
          f"({(time.time()-t0)*1000:.1f} ms) INIT={info & 1} DONE={(info >> 1) & 1}")
    if st[0] != 3 or (info & 3) != 3:
        raise SystemExit("bitstream did not configure")
    return data


def require_own_stack(dev):
    wr(dev, EP1O, struct.pack("<H", 7))
    r7 = rd_one(dev, EP1I, 64)
    print("cmd7:", r7[:16].hex())
    if r7[0] != 1 or r7[2:8] != b"\x00" * 6:
        raise SystemExit("own_stack firmware not running; upload loader + OWN_STACK first")


# ---------------------------------------------------------------- test mode

def test_xeltek_test(dev, bitstream, bias="3v3"):
    """Test all 48 socket lines of xeltek_test48 with fixture BIAS=3.3V or GND."""
    load_bitstream(dev, bitstream)
    hiz = 0xFFFF if bias == "3v3" else 0x0000
    failures = []

    def check(name, got, want):
        ok = got == want
        print(f"  {'OK ' if ok else 'BAD'} {name}: got={got:#06x} want={want:#06x}")
        if not ok:
            failures.append((name, got, want))

    def rd_in(bank):
        _, _, _, reg_in = bank
        return cmd1_read(dev, reg_in)

    print(f"== xeltek_test48, BIAS={bias} (Hi-Z external level={hiz:#06x}) ==")
    # ensure outputs are disabled (GEN=0 after config)
    for _, ro, re, _ in BANKS:
        cmd1_write(dev, ro, 0)
        cmd1_write(dev, re, 0)
    cmd1_write(dev, REG_GEN, 0)
    for b in BANKS:
        check(f"initial IN{b[0]} (gen=0,OE=0)", rd_in(b), hiz)

    cmd1_write(dev, REG_GEN, 1)
    check("GEN readback", cmd1_read(dev, REG_GEN) & 1, 1)
    for b in BANKS:
        check(f"GEN=1 OE=0 IN{b[0]}", rd_in(b), hiz)

    for bank in BANKS:
        name, ro, re, ri = bank
        print(f"== bank {name}: {name}[15:0] ==")
        cmd1_write(dev, re, 0xFFFF)
        for val in (0xAAAA, 0x5555, 0xFFFF, 0x0000):
            cmd1_write(dev, ro, val)
            time.sleep(0.005)
            check(f"{name} OUT={val:04x} OE=ffff", cmd1_read(dev, ri), val)
            check(f"{name} OUT reg readback={val:04x}", cmd1_read(dev, ro), val)
        for i in range(16):
            mask = 1 << i
            cmd1_write(dev, re, 0xFFFF)
            cmd1_write(dev, ro, mask)
            time.sleep(0.003)
            check(f"{name} walking1 bit{i}", cmd1_read(dev, ri), mask)
        # Hi-Z: drive opposite of external bias, then release OE
        cmd1_write(dev, ro, 0x0000 if bias == "3v3" else 0xFFFF)
        cmd1_write(dev, re, 0xFFFF)
        time.sleep(0.005)
        check(f"{name} drive before Hi-Z",
              cmd1_read(dev, ri), 0x0000 if bias == "3v3" else 0xFFFF)
        cmd1_write(dev, re, 0x0000)
        time.sleep(0.025)
        check(f"{name} Hi-Z release (external wins)", cmd1_read(dev, ri), hiz)
        # walking OE: output value -> opposite of bias
        outval = 0x0000 if bias == "3v3" else 0xFFFF
        for i in range(16):
            mask = 1 << i
            cmd1_write(dev, re, mask)
            cmd1_write(dev, ro, outval)
            time.sleep(0.003)
            want = (~mask & 0xFFFF) if bias == "3v3" else mask
            check(f"{name} walking OE bit{i}", cmd1_read(dev, ri), want)
        cmd1_write(dev, re, 0)
        cmd1_write(dev, ro, 0)

    # leave safe: all Hi-Z and GEN=0
    for _, ro, re, _ in BANKS:
        cmd1_write(dev, re, 0)
        cmd1_write(dev, ro, 0)
    cmd1_write(dev, REG_GEN, 0)
    print(f"  GEN readback={cmd1_read(dev, REG_GEN):#06x}")
    if failures:
        print(f"FAILURES: {len(failures)}")
        for f in failures:
            print("  ", f)
        return 1
    print("ALL XELTEK_TEST48 CHECKS PASSED")
    return 0


# --------------------------------------------------------------- probe mode

def read_probe_words(dev, nwords=10):
    return [cmd1_read(dev, 0x30000010 + 2 * k) for k in range(nwords)]


def probe_words_to_bits(words, map_path):
    balls = []
    if os.path.exists(map_path):
        for line in open(map_path):
            p = line.split()
            if len(p) >= 2:
                balls.append(p[1])
    bits = []
    for b in range(len(balls)):
        w = words[b // 16]
        bits.append((w >> (b % 16)) & 1)
    return balls, bits


def probe_mode(dev, bitstream, map_path):
    load_bitstream(dev, bitstream)
    words = read_probe_words(dev)
    print("probe words:", " ".join(f"{w:04x}" for w in words))
    balls, bits = probe_words_to_bits(words, map_path)
    if not balls:
        return 0
    zeros = [f"{i}:{balls[i]}" for i, v in enumerate(bits) if v == 0]
    ones = [f"{i}:{balls[i]}" for i, v in enumerate(bits) if v == 1]
    print(f"balls={len(balls)} zeros={len(zeros)} ones={len(ones)}")
    print("ZERO:", " ".join(zeros))
    print("ONE :", " ".join(ones))
    return 0


def monitor_mode(dev, bitstream, map_path, seconds):
    load_bitstream(dev, bitstream)
    prev = read_probe_words(dev)
    balls, bits = probe_words_to_bits(prev, map_path)
    print("initial:", " ".join(f"{w:04x}" for w in prev))
    t0 = time.time()
    count = 1
    while True:
        if seconds > 0 and time.time() - t0 > seconds:
            break
        time.sleep(0.2)
        words = read_probe_words(dev)
        if words != prev:
            _, bits2 = probe_words_to_bits(words, map_path)
            changed = [(i, balls[i] if i < len(balls) else "?", bits[i], bits2[i])
                       for i in range(len(bits2)) if bits2[i] != bits[i]]
            print(f"#{count} words=" + " ".join(f"{w:04x}" for w in words) +
                  " changed=" + " ".join(f"{b}:{balls[i]}:{a}->{c}" if i < len(balls)
                                         else f"{i}:{a}->{c}"
                                         for i, b, a, c in changed))
            prev = words
            bits = bits2
            count += 1
        try:
            pass
        except KeyboardInterrupt:
            break
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)

    pt = sub.add_parser("test")
    pt.add_argument("--bitstream",
                    default=os.path.join(OWN_ROOT, "fpga", "pinout", "out", "xeltek_test48.BIN"))
    pt.add_argument("--bias", choices=("3v3", "gnd"), default="3v3")
    pp = sub.add_parser("probe")
    pp.add_argument("--bitstream",
                    default=os.path.join(OWN_ROOT, "fpga", "pinout", "out", "xeltek_probe.BIN"))
    pp.add_argument("--map",
                    default=os.path.join(OWN_ROOT, "fpga", "pinout", "xeltek_probe_map.txt"))
    pm = sub.add_parser("monitor")
    pm.add_argument("--bitstream",
                    default=os.path.join(OWN_ROOT, "fpga", "pinout", "out", "xeltek_probe.BIN"))
    pm.add_argument("--map",
                    default=os.path.join(OWN_ROOT, "fpga", "pinout", "xeltek_probe_map.txt"))
    pm.add_argument("--seconds", type=float, default=0)

    args = ap.parse_args()
    dev = find_device()
    try:
        require_own_stack(dev)
        if args.mode == "test":
            return test_xeltek_test(dev, args.bitstream, args.bias)
        if args.mode == "probe":
            return probe_mode(dev, args.bitstream, args.map)
        return monitor_mode(dev, args.bitstream, args.map, args.seconds)
    finally:
        try:
            usb.util.dispose_resources(dev)
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
