#!/usr/bin/env python3
"""Odtworzenie sekwencji inicjalizacji i handshake SP610P/611S (pyusb, przez usbip).

Wymaga: urzadzenie 6022:5000 podlaczone do lokalnego systemu (np. przez usbip)
oraz uprawnien do /dev/bus/usb (sudo). NIE wywoluje USB reset.

Wazne (odkryte z SP6100.EXE, FUN_0040a211 / FUN_0040a063):
  Przed handshake'em (cmd 5/10/6) program najpierw wysyla do programatora:
  1) loader.bin         -> cmd 0x0d, addr 0x20200000, len 0xf800 (zero-padded)
  2) BINARYFILE 180     -> cmd 0x0d, addr 0x20000000, len 0x2fa00 (zero-padded)
     (zasob RT_BINARYFILE id 180 z SP6100.EXE; 37680 B, bazowy firmware)
  3) cmd 0x0f           -> odczyt 0x200 B @0x00002000 (tabela/status)
  4) cmd 7              -> 2 B {7,0}; odpowiedz 0x40 B
  5) cmd 2 + GENERAL~.BIN (78756 B) -> konfiguracja pin-drivera
  Dopiero potem handshake: cmd 5 -> cmd 10 -> cmd 6.

Uwaga: handshake wyslany do firmware fabrycznego (bez krokow 1-5) wieszal
programator - trzeba go bylo zasilic ponownie.
"""
import os
import struct
import sys
import time

import usb.core
import usb.util

ROOT = os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join(ROOT, "nsp61x_2026-01-29", "unpacked")
BIN_DIR = os.path.join(REL, "USBBIN")
LIB_DIR = os.path.join(REL, "USBLIB")
LIVE = os.path.join(ROOT, "live")

EP_DATA_OUT, EP_DATA_IN = 0x02, 0x82   # PIPE00 / PIPE01
EP_CMD_OUT, EP_CMD_IN = 0x01, 0x81    # PIPE02 / PIPE03
EP_IRQ_OUT, EP_IRQ_IN = 0x03, 0x83    # PIPE04 / PIPE05

def hdr(cmd, flag, addr, length):
    return struct.pack("<HHII", cmd, flag & 0xFFFF, addr & 0xFFFFFFFF, length & 0xFFFFFFFF)

def log(msg):
    print(msg, flush=True)

def main():
    os.makedirs(LIVE, exist_ok=True)
    dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
    if dev is None:
        raise SystemExit("brak urzadzenia 6022:5000 (najpierw usbip attach)")
    try:
        dev.set_configuration()
    except Exception as e:
        log(f"set_configuration: {e} (kontynuuje)")
    usb.util.claim_interface(dev, 0)
    log(f"urzadzenie: bus={dev.bus} addr={dev.address}")

    def wr(ep, data, timeout=20000, what=""):
        n = dev.write(ep, data, timeout=timeout)
        log(f"  -> wr {ep:#04x} {n}B {what}")
        time.sleep(0.02)

    def rd(ep, n, timeout=5000, what=""):
        try:
            d = bytes(dev.read(ep, n, timeout=timeout))
            log(f"  <- rd {ep:#04x} {len(d)}B {d[:16].hex()}{what}")
            time.sleep(0.02)
            return d
        except Exception as e:
            log(f"  <- rd {ep:#04x} ERR {type(e).__name__}: {e} {what}")
            raise

    def status(what):
        st = rd(EP_CMD_IN, 0x40, what=what)
        log(f"     status={st.hex()[:32]} status[0]={st[0]!r} {'OK' if st and st[0] == 3 else 'FAIL'}")
        if not st or st[0] != 3:
            raise SystemExit(f"status != 0x03 ({what})")
        return st

    def probe_cmd7(label):
        log(f"[?] cmd7 test ({label})")
        try:
            wr(EP_CMD_OUT, struct.pack("<H", 7))
            r = rd(EP_CMD_IN, 0x40, timeout=1500, what=f"cmd7 {label}")
            return r
        except Exception as e:
            log(f"    cmd7 FAIL: {type(e).__name__}: {e}")
            return None

    # 1. loader.bin -> 0x20200000, len 0xf800
    log("[1] loader.bin -> 0x20200000 (0xf800)")
    loader = open(os.path.join(BIN_DIR, "loader.bin"), "rb").read()
    payload = loader + b"\x00" * (0xF800 - len(loader))
    wr(EP_CMD_OUT, hdr(0x0D, 0, 0x20200000, 0xF800))
    wr(EP_DATA_OUT, payload, timeout=30000, what="loader.bin")
    status("loader.bin")
    time.sleep(0.3)
    probe_cmd7("po loader.bin")

    # 2. BINARYFILE 180 (resource180.bin) -> 0x20000000, len 0x2fa00
    log("[2] BINARYFILE 180 -> 0x20000000 (0x2fa00)")
    basefw = open(os.path.join(LIVE, "resource180.bin"), "rb").read()
    if len(basefw) > 0x2FA00:
        raise SystemExit("resource180 too large")
    basefw = basefw + b"\x00" * (0x2FA00 - len(basefw))
    wr(EP_CMD_OUT, hdr(0x0D, 0, 0x20000000, 0x2FA00))
    for i in range(0, 0x2FA00, 0xFE00):
        wr(EP_DATA_OUT, basefw[i:i + 0xFE00], timeout=30000, what=f"basefw chunk {i:#x}")
    status("basefw")
    time.sleep(0.5)
    probe_cmd7("po basefw")

    # 3. cmd 0x0f: read 0x200 @ 0x2000
    log("[3] cmd 0x0f read 0x200 @0x2000")
    wr(EP_CMD_OUT, hdr(0x0F, 0, 0x2000, 0x200))
    try:
        info = rd(EP_DATA_IN, 0x200, what="info200")
        open(os.path.join(LIVE, "info_200.bin"), "wb").write(info)
        status("cmd0f")
    except Exception as e:
        log(f"    cmd0x0f FAIL: {type(e).__name__}: {e}")
        # sprawdz czy jest jednak status/odpowiedz na EP1
        try:
            st = bytes(dev.read(EP_CMD_IN, 0x40, timeout=800))
            log(f"    status po bledzie: {st.hex()[:32]}")
            open(os.path.join(LIVE, "cmd0f_err_status.bin"), "wb").write(st)
        except Exception as e2:
            log(f"    brak statusu: {type(e2).__name__}: {e2}")
        raise SystemExit(2)

    # 4. cmd 7
    log("[4] cmd 7")
    wr(EP_CMD_OUT, struct.pack("<H", 7))
    r7 = rd(EP_CMD_IN, 0x40, what="cmd7")
    open(os.path.join(LIVE, "cmd7.bin"), "wb").write(r7)

    # 5. cmd 2 + GENERAL~.BIN
    log("[5] cmd 2 + GENERAL~.BIN")
    pin = open(os.path.join(LIB_DIR, "GENERAL~.BIN"), "rb").read()
    wr(EP_CMD_OUT, hdr(0x02, 0, 0x00020000, 0x400))
    wr(EP_DATA_OUT, pin[:0xC000], timeout=30000, what="pin 0xc000")
    wr(EP_DATA_OUT, pin[0xC000:], timeout=30000, what="pin 0x73a4")
    status("pin file")

    # 6. handshake cmd 5
    log("[6] handshake cmd 5")
    rnd = bytearray(os.urandom(0x1000))
    for i, b in enumerate(rnd):
        rnd[i] = (b | 0xC0) if (b & 0x80) else (b & 0x3F)
    open(os.path.join(LIVE, "handshake_rnd.bin"), "wb").write(bytes(rnd))
    wr(EP_CMD_OUT, hdr(5, 0, 0x20040000, 0x1000))
    wr(EP_DATA_OUT, bytes(rnd), timeout=30000, what="rand 0x1000")
    status("cmd5")
    time.sleep(0.05)

    # cmd 10
    log("[7] cmd 10")
    wr(EP_CMD_OUT, struct.pack("<H", 10))
    r10 = rd(EP_CMD_IN, 0x40, what="cmd10")
    open(os.path.join(LIVE, "cmd10.bin"), "wb").write(r10)

    # cmd 6
    log("[8] cmd 6 read 0x400 @0x20040000")
    wr(EP_CMD_OUT, hdr(6, 0, 0x20040000, 0x400))
    r6 = rd(EP_DATA_IN, 0x400, timeout=10000, what="cmd6 data")
    open(os.path.join(LIVE, "cmd6.bin"), "wb").write(r6)
    status("cmd6")
    log("GOTOWE - wszystkie odpowiedzi zapisane w live/")

if __name__ == "__main__":
    main()
