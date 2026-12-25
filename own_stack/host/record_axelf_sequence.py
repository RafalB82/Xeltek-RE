#!/usr/bin/env python3
"""Sekwencja do nagrania wideo na Xeltek SP611S:
  odliczanie 6 s -> CH2 OFF -> 4 s przerwy -> CH2 ON -> upload loader.bin + own_stack
  (LCD 'Hacked by RafalB82' + autonomiczna melodia Axel F ~7,1 s).

Dziala na Pi (usb-gateway), wymaga zatrzymanego rigol-overlay i lokalnego dostepu PyUSB.
Korzysta z otwierania O_NONBLOCK dla /dev/usbtmc0 (jak sprawdzony rigol_cycle.py).
"""
import argparse
import errno
import os
import struct
import sys
import time

import usb.core
import usb.util

EP1O, EP1I, EP2O, EP2I = 0x01, 0x81, 0x02, 0x82
DEV_USBTMC = "/dev/usbtmc0"
CHANNEL = "CH2"


class Rigol:
    def __init__(self):
        self.fd = os.open(DEV_USBTMC, os.O_RDWR | os.O_NONBLOCK)

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            pass

    def _read(self, timeout=2.0):
        end = time.monotonic() + timeout
        buf = b""
        while time.monotonic() < end:
            try:
                c = os.read(self.fd, 4096)
                if c:
                    buf += c
                    if b"\n" in buf:
                        return buf.decode("ascii", "replace").strip()
                else:
                    time.sleep(0.02)
            except OSError as e:
                if e.errno not in (errno.EAGAIN, errno.EWOULDBLOCK, errno.EINTR, errno.ETIMEDOUT):
                    raise
                time.sleep(0.02)
        return buf.decode("ascii", "replace").strip()

    def q(self, cmd):
        os.write(self.fd, (cmd + "\n").encode("ascii"))
        time.sleep(0.25)
        return self._read()

    def w(self, cmd):
        os.write(self.fd, (cmd + "\n").encode("ascii"))
        time.sleep(0.1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/tmp/sp611probe")
    ap.add_argument("--fw", default="/tmp/video/fw.bin")
    ap.add_argument("--countdown", type=float, default=6.0)
    ap.add_argument("--off-delay", type=float, default=4.0)
    args = ap.parse_args()

    r = Rigol()
    t_base = time.monotonic()

    def log(msg):
        print(f"[T+{time.monotonic()-t_base:6.2f}s] {msg}", flush=True)

    # Upewnij sie, ze CH2 jest wlaczony przed sekwencja (po video stan off jest kontrolowany)
    st = r.q(f":OUTP? {CHANNEL}")
    log(f"Stan poczatkowy {CHANNEL}: OUTP?={st}, MEAS={r.q(':MEAS:ALL? ' + CHANNEL)}")

    log(f"START ODliczania {args.countdown:.0f} s — WLACZ NAGRYWANIE TERAZ!")
    for left in range(int(args.countdown), 0, -1):
        print(f"  {left}...", flush=True)
        time.sleep(1.0)
    # Dociagnij ewentualne ulamki do pelnych args.countdown sekund
    dt_done = time.monotonic() - t_base
    if dt_done < args.countdown:
        time.sleep(args.countdown - dt_done)

    log(">>> WYLACZAM CH2 (programator gasnie) <<<")
    r.w(f":OUTP {CHANNEL},OFF")
    t_off = time.monotonic()
    log(f"CH2 OUTP? = {r.q(':OUTP? ' + CHANNEL)}")

    # Dokladnie args.off_delay sekund OFF (z dodatkowa kontrola pradu do logu)
    while time.monotonic() - t_off < args.off_delay:
        rem = args.off_delay - (time.monotonic() - t_off)
        if rem > 1.2:
            time.sleep(min(1.0, rem - 1.0))
        else:
            time.sleep(0.05)
    log(f"Po przerwie OFF ({time.monotonic()-t_off:.2f} s): MEAS={r.q(':MEAS:ALL? ' + CHANNEL)}")

    log(">>> WLACZAM CH2 (start fabrycznego bootu Xelteka) <<<")
    r.w(f":OUTP {CHANNEL},ON")
    time.sleep(0.3)
    log(f"CH2 ON, MEAS={r.q(':MEAS:ALL? ' + CHANNEL)}")
    r.close()

    # Czekaj na enumeracje USB High-Speed
    dev = None
    for _ in range(40):
        dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
        if dev is not None:
            break
        time.sleep(0.2)
    if dev is None:
        raise SystemExit("Programator nie pojawil sie na USB po CH2 ON!")
    log(f"USB widoczne: addr={dev.address}, speed={dev.speed} (oczekiwane speed=3)")

    # Odbinduj z usbip-host na Pi, jesli automatycznie zlapal urzadzenie (stock boot obsluguje EP0 poprawnie)
    busid = None
    for path in os.listdir("/sys/bus/usb/devices"):
        try:
            if open(f"/sys/bus/usb/devices/{path}/idVendor").read().strip() == "6022" and \
               open(f"/sys/bus/usb/devices/{path}/idProduct").read().strip() == "5000":
                busid = path
        except Exception:
            pass
    if busid:
        import subprocess
        drv = "none"
        try:
            drv = os.path.basename(os.readlink(f"/sys/bus/usb/devices/{busid}/driver"))
        except OSError:
            pass
        if drv == "usbip-host":
            log(f"usbip unbind {busid} z usbip-host (przelaczenie na lokalny USB na Pi)")
            subprocess.run(["usbip", "unbind", "-b", busid], check=False)
            time.sleep(1.0)

    for attempt in range(8):
        dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
        if dev is None:
            time.sleep(0.5)
            continue
        try:
            try:
                dev.set_configuration()
            except Exception:
                pass
            usb.util.claim_interface(dev, 0)
            break
        except usb.core.USBError as e:
            log(f"claim retry {attempt}: {e}")
            time.sleep(0.5)
            dev = None
    if dev is None:
        raise SystemExit("Nie udalo sie zclaimowac USB")

    def wr(ep, data, timeout=30000):
        dev.write(ep, data, timeout=timeout)
        time.sleep(0.005)

    def upload(addr, data, padded, chunk, label):
        pay = data + b"\x00" * (padded - len(data))
        wr(EP1O, hdr(0x0D, 0, addr, len(pay)), timeout=5000)
        for off in range(0, len(pay), chunk):
            wr(EP2O, pay[off:off + chunk], timeout=30000)
        st_b = bytes(dev.read(EP1I, 64, timeout=10000))
        log(f"Upload {label} zakonczony (status {st_b[:4].hex()})")

    def hdr(c, f, a, l):
        return struct.pack("<HHII", c, f, a, l)

    loader = open(f"{args.root}/nsp61x_2026-01-29/unpacked/USBBIN/loader.bin", "rb").read()
    fw = open(args.fw, "rb").read()
    upload(0x20200000, loader, 0xF800, 0xF800, "loader.bin")
    time.sleep(0.25)
    log(">>> WGRYWAM NASZ STACK (own_stack z LCD Hacked by RafalB82 i Axel F) <<<")
    upload(0x20000000, fw, 0x2FA00, 0xFE00, "own_stack")
    log(">>> OWN_STACK DZIALA — EKRAN LCD + MELODIA AXEL F (~7,1 s) <<<")
    time.sleep(8.5)
    log("Sekwencja zakonczona. Mozesz zatrzymac nagrywanie.")


if __name__ == "__main__":
    main()
