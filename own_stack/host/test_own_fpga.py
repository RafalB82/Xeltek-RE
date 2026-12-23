#!/usr/bin/env python3
"""Live test of the regenerated XC2S50E bitstream (OWN_FPGA_XC2S50E.BIN).

Assumes the programmer is already running own_stack firmware (e.g. after
test_stack.py or loader + OWN_STACK upload). Loads the XC2S50E bitstream with
cmd 2, checks INIT=1/DONE=1, exercises the xeltek.v register interface at
0x30000010..0x30000016, then restores stock GENERAL~.BIN.

Requires USB High-Speed (speed == 3, EP2 bulk maxpacket 512) and local libusb
on the USB gateway Raspberry Pi (usbip-host unbound for 1-1.4).
"""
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
OWN_XC2S50E = sys.argv[1] if len(sys.argv) > 1 else os.path.join(OWN_ROOT, "fpga", "OWN_FPGA_XC2S50E.BIN")

EP1O, EP1I, EP2O, EP2I = 0x01, 0x81, 0x02, 0x82


def hdr(c, f, a, l):
    return struct.pack("<HHII", c, f, a, l)


def cmd_prog(cmd, proc, addr, size):
    return struct.pack("<HBBII", cmd, proc, 0, addr, size)


def log(*a):
    print(*a, flush=True)


def find_device(require_high_speed=True):
    dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
    if dev is None:
        raise SystemExit("device 6022:5000 not found")
    speed = getattr(dev, "speed", None)
    log(f"device: bus={dev.bus} addr={dev.address} speed={speed} bcdUSB={dev.bcdUSB:#x}")
    if require_high_speed and speed != 3:
        raise SystemExit(f"NOT High-Speed (speed={speed}); aborting")
    try:
        cfg = dev.get_active_configuration()
    except usb.core.USBError:
        dev.set_configuration()
        time.sleep(0.1)
        cfg = dev.get_active_configuration()
    eps = []
    for itf in cfg:
        for ep in itf:
            eps.append((ep.bEndpointAddress, ep.wMaxPacketSize))
    log(" endpoints:", [f"{a:#04x}/{m}" for a, m in eps])
    if require_high_speed and dict(eps).get(EP2O, 0) != 512:
        raise SystemExit("EP2 OUT maxpacket != 512")
    usb.util.claim_interface(dev, 0)
    return dev


def wr(dev, ep, data, timeout=30000):
    n = dev.write(ep, data, timeout=timeout)
    time.sleep(0.005)
    return n


def rd_one(dev, ep, n, timeout=5000):
    return bytes(dev.read(ep, n, timeout=timeout))


def cmd1_write(dev, addr, val):
    wr(dev, EP1O, cmd_prog(1, 1, addr, val))
    st = rd_one(dev, EP1I, 64)
    assert st[0] == 3, f"cmd1 write failed: {st[:4].hex()}"


def cmd1_read(dev, addr):
    wr(dev, EP1O, cmd_prog(1, 2, addr, 0))
    st = rd_one(dev, EP1I, 64)
    assert st[0] == 3, f"cmd1 read failed: {st[:4].hex()}"
    return st[2] | (st[3] << 8)


def load_bitstream(dev, data):
    wr(dev, EP1O, hdr(2, 0, 0x20000, 0x400))
    t0 = time.time()
    wr(dev, EP2O, data[:0xc000], timeout=30000)
    wr(dev, EP2O, data[0xc000:], timeout=30000)
    st = rd_one(dev, EP1I, 64, timeout=10000)
    info = st[2] | (st[3] << 8)
    log(f"  cmd2 status={st[0]} info={info:#06x} ({(time.time()-t0)*1000:.1f} ms) "
        f"INIT={info & 1} DONE={(info >> 1) & 1}")
    return st[0], info


def main():
    dev = find_device(require_high_speed=True)
    try:
        wr(dev, EP1O, struct.pack("<H", 7))
        r7 = rd_one(dev, EP1I, 64)
        log("cmd7:", r7[:16].hex())
        assert r7[0] == 1, "own_stack firmware not responding as expected"

        own = open(OWN_XC2S50E, "rb").read()
        stock = open(STOCK_PIN, "rb").read()
        assert len(own) == 78756 and len(stock) == 78756
        assert own[:8] == bytes.fromhex("ffffffff5599aa66"), "unexpected XC2S50E header"

        log("== cmd 2 + OWN_FPGA_XC2S50E.BIN ==")
        st_code, info = load_bitstream(dev, own)
        assert st_code == 3 and (info & 3) == 3, "own XC2S50E bitstream did not configure"

        log("== cmd 1 register tests (xeltek.v: 0x30000010..0x30000016) ==")
        # enable_reg=1 at power-up (outputs Hi-Z). To access addr/data/control
        # registers, clear bit 7 at 0x30000016.
        cmd1_write(dev, 0x30000016, 0x0000)
        cmd1_write(dev, 0x30000010, 0xA55A)
        v1 = cmd1_read(dev, 0x30000010)
        log(f"  addr_reg write/read 0xA55A -> {v1:#06x}")
        assert v1 == 0xA55A, "addr_reg readback mismatch"
        cmd1_write(dev, 0x30000010, 0x1234)
        v2 = cmd1_read(dev, 0x30000010)
        log(f"  addr_reg write/read 0x1234 -> {v2:#06x}")
        assert v2 == 0x1234, "addr_reg second readback mismatch"

        # With enable_reg=1 (disabled), writes to 0x30000010 must be ignored.
        cmd1_write(dev, 0x30000016, 0x0080)
        cmd1_write(dev, 0x30000010, 0x0000)
        v3 = cmd1_read(dev, 0x30000010)
        log(f"  disabled write ignored: readback={v3:#06x} (expected 0x1234)")
        assert v3 == 0x1234, "enable_reg gating mismatch"

        # Read status/control-side path (0x30000014 returns busy input bit0).
        v4 = cmd1_read(dev, 0x30000014)
        log(f"  0x30000014 readback={v4:#06x} (busy bit0={v4 & 1})")

        log("== restore stock GENERAL~.BIN ==")
        st_code, info = load_bitstream(dev, stock)
        assert st_code == 3 and (info & 3) == 3, "stock bitstream reload failed"

        wr(dev, EP1O, struct.pack("<H", 7))
        r7 = rd_one(dev, EP1I, 64)
        assert r7[0] == 1
        log("ALL OWN_FPGA_XC2S50E TESTS PASSED")
    finally:
        try:
            usb.util.dispose_resources(dev)
        except Exception:
            pass


if __name__ == "__main__":
    main()
