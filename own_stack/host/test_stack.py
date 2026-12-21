#!/usr/bin/env python3
"""Live test of the own_stack for Xeltek SUPERPRO SP611S (SP610P/611S family).

Stack under test:
  * own ARM926EJ-S firmware built from the public beketata/sded5 protocol
    and our nsp61x reverse engineering (own_stack/fw),
  * own .usb packaging (own_stack/out/OWN_STACK.usb),
  * pin-driver FPGA bitstreams loaded through cmd 0x02:
      - stock GENERAL~.BIN (valid XC2S50E bitstream, 78756 B),
      - OWN_FPGA.BIN (converted beketata sded5.mcs; NOTE: that public MCS
        is a 69900-byte XC2S50 bitstream, not XC2S50E).

Requires USB High-Speed (speed == 3, EP2 bulk maxpacket 512).
Run on the USB gateway Raspberry Pi via libusb locally (unbind usbip-host).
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
LOADER = os.path.join(REL, "USBBIN", "loader.bin")
STOCK_PIN = os.path.join(REL, "USBLIB", "GENERAL~.BIN")
FW_PADDED = os.path.join(OWN_ROOT, "out", "OWN_STACK.padded_2fa00.bin")
OWN_FPGA = os.path.join(OWN_ROOT, "out", "OWN_FPGA.BIN")
LIVE = os.path.join(OWN_ROOT, "live")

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

def rd_chunks(dev, ep, total, chunk=512, per_timeout=1000, total_timeout=8.0):
    out = b""
    end = time.time() + total_timeout
    while len(out) < total and time.time() < end:
        want = min(chunk, total - len(out))
        try:
            d = bytes(dev.read(ep, want, timeout=per_timeout))
        except usb.core.USBTimeoutError:
            time.sleep(0.01)
            continue
        if d:
            out += d
            time.sleep(0.005)
    if len(out) != total:
        raise RuntimeError(f"short read {ep:#x}: {len(out)}/{total}")
    return out

def upload_image(dev, addr, chunks):
    total = sum(len(c) for c in chunks)
    log(f"upload {addr:#x} len={total:#x} chunks={len(chunks)}")
    wr(dev, EP1O, hdr(0x0d, 0, addr, total))
    for c in chunks:
        wr(dev, EP2O, c, timeout=30000)
    st = rd_one(dev, EP1I, 64, timeout=5000)
    log("  upload status:", st[:8].hex())
    if st[0] != 3:
        raise RuntimeError("upload status != 3")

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
    os.makedirs(LIVE, exist_ok=True)
    dev = find_device(require_high_speed=True)
    loader = open(LOADER, "rb").read()
    loader_pad = loader + b"\x00" * (0xf800 - len(loader))
    fw = open(FW_PADDED, "rb").read()
    assert len(fw) == 0x2fa00
    own_fpga = open(OWN_FPGA, "rb").read()
    stock_pin = open(STOCK_PIN, "rb").read()
    assert len(own_fpga) == 78756 and len(stock_pin) == 78756

    log("== 1. loader -> own_stack firmware (own_stack/out/OWN_STACK.usb) ==")
    upload_image(dev, 0x20200000, [loader_pad])
    upload_image(dev, 0x20000000, [fw[i:i + 0xfe00] for i in range(0, 0x2fa00, 0xfe00)])
    time.sleep(0.8)
    try:
        usb.util.dispose_resources(dev)
    except Exception:
        pass
    dev = None
    for attempt in range(20):
        try:
            dev = find_device(require_high_speed=True)
            break
        except SystemExit:
            if attempt == 19:
                raise
            time.sleep(0.25)

    log("== 2. cmd 7 (identify) ==")
    wr(dev, EP1O, struct.pack("<H", 7))
    r7 = rd_one(dev, EP1I, 64)
    log("  cmd7:", r7[:16].hex())
    assert r7[0] == 1

    log("== 3. cmd 0x0f (feature/token table, 512 B) ==")
    wr(dev, EP1O, hdr(0x0f, 0, 0x2000, 0x200))
    toks = rd_chunks(dev, EP2I, 0x200)
    st = rd_one(dev, EP1I, 64)
    open(os.path.join(LIVE, "own_cmd0f.bin"), "wb").write(toks)
    log("  status:", st[:4].hex(), "tokens:", repr(toks[:130]))
    assert st[0] == 3
    assert toks.startswith(b"Program\x00Read\x00Verify\x00Blank_Check\x00Erase\x00"), "unexpected token table"

    log("== 4. cmd 0x0b (write 0x29c param block) / 0x0c (read back 0x400) ==")
    param = bytes((i * 37 + 11) & 0xFF for i in range(0x29c))
    wr(dev, EP1O, hdr(0x0b, 0, 0x2000, 0x29c))
    wr(dev, EP2O, param)
    st = rd_one(dev, EP1I, 64)
    log("  cmd0b status:", st[:4].hex())
    assert st[0] == 3
    wr(dev, EP1O, hdr(0x0c, 0, 0x2000, 0x400))
    rb = rd_chunks(dev, EP2I, 0x400)
    st = rd_one(dev, EP1I, 64)
    open(os.path.join(LIVE, "own_cmd0c.bin"), "wb").write(rb)
    log("  cmd0c status:", st[:4].hex(), "first16:", rb[:16].hex())
    assert st[0] == 3 and rb[:0x29c] == param and rb[0x29c:] == b"\x00" * (0x400 - 0x29c)

    log("== 5. cmd 5 / cmd 6 (write/read 0x400 @0x20040000) ==")
    pat = bytes((i * 13 + 5) & 0xFF for i in range(0x400))
    wr(dev, EP1O, hdr(5, 0, 0x20040000, 0x400))
    wr(dev, EP2O, pat)
    st = rd_one(dev, EP1I, 64)
    assert st[0] == 3, "cmd5 fail"
    wr(dev, EP1O, hdr(6, 0, 0x20040000, 0x400))
    back = rd_chunks(dev, EP2I, 0x400)
    st = rd_one(dev, EP1I, 64)
    log("  status:", st[:4].hex(), "match:", back == pat)
    assert st[0] == 3 and back == pat

    log("== 6. cmd 2 + stock GENERAL~.BIN (valid XC2S50E bitstream) ==")
    st_code, info = load_bitstream(dev, stock_pin)
    log("  stock status:", hex(st_code), "info:", hex(info))
    assert st_code == 3 and (info & 1) and (info & 2), "stock XC2S50E bitstream should configure (INIT=1 DONE=1)"

    log("== 7. cmd 1: stock FPGA pin-driver register test (0x30000000/0x30000002) ==")
    cmd1_write(dev, 0x30000000, 0)        # select socket pin 0
    for state, want_bit in ((0, 0), (1, 1), (2, 1)):
        cmd1_write(dev, 0x30000002, state)
        time.sleep(0.01)
        val = cmd1_read(dev, 0x30000002)
        log(f"  pin0 state={state}: readback={val:#06x} bit0={val & 1} (expected {want_bit})")
        assert (val & 1) == want_bit, "FPGA pin-driver readback mismatch"

    log("== 8. cmd 2 + OWN_FPGA.BIN (public sded5.mcs -> XC2S50 69900 B, padded) ==")
    st_code, info = load_bitstream(dev, own_fpga)
    log("  own bitstream status:", hex(st_code), "info:", hex(info))
    if st_code == 3 and (info & 2):
        log("  own bitstream configured; testing 0x30000010 register readback...")
        cmd1_write(dev, 0x30000010, 0xA55A)
        val = cmd1_read(dev, 0x30000010)
        log(f"  readback 0x30000010={val:#06x}")
        assert val == 0xA55A, "own bitstream register mismatch"
    else:
        log("  previous public sded5.mcs is a 69900-byte XC2S50 bitstream and does not \
configure XC2S50E; the regenerated XC2S50E image is tested by host/test_own_fpga.py.")
        assert st_code == 4 and not (info & 2), "unexpected own bitstream outcome"

    log("== 9. reload stock GENERAL~.BIN after failed own bitstream ==")
    st_code, info = load_bitstream(dev, stock_pin)
    assert st_code == 3 and (info & 3) == 3, "stock bitstream reload failed"

    log("== 10. final cmd 7 ==")
    wr(dev, EP1O, struct.pack("<H", 7))
    r7 = rd_one(dev, EP1I, 64)
    assert r7[0] == 1
    log("ALL OWN_STACK TESTS PASSED (stock XC2S50E FPGA path; see host/test_own_fpga.py for regenerated own bitstream)")

if __name__ == "__main__":
    main()
