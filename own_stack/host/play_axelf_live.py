#!/usr/bin/env python3
"""Live test wbudowanej melodii Axel F w own_stack na Xeltek SP611S.

Wgrywa loader.bin i own_stack z wbudowana tablica Axel F (~7,1 s, pierwsza pelna fraza).
Po wgraniu own_stack samodzielnie gra melodie przy starcie, a nastepnie skrypt
odpala ja jeszcze raz przez USB komenda 0x32 (z czasomierzem).

Uruchamianie lokalne na Pi (usb-gateway) z odbindowanym usbip-host i po cyklu CH2:
  sudo env PYTHONPATH=/tmp/sp611probe/pylib LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu \
      python3 play_axelf_live.py --root /tmp/sp611probe --fw /tmp/axelf/fw.bin
"""
import argparse
import struct
import time

import usb.core
import usb.util

EP1O, EP1I, EP2O, EP2I = 0x01, 0x81, 0x02, 0x82


def hdr(c, f, a, l):
    return struct.pack("<HHII", c, f, a, l)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/tmp/sp611probe")
    ap.add_argument("--fw", default="/tmp/axelf/fw.bin")
    ap.add_argument("--no-upload", action="store_true", help="own_stack z Axel F jest juz w RAM")
    args = ap.parse_args()

    dev = None
    for attempt in range(8):
        dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
        if dev is None:
            time.sleep(0.5)
            continue
        print(f"USB: bus={dev.bus} addr={dev.address} speed={dev.speed}", flush=True)
        if dev.speed != 3:
            raise SystemExit("Programator musi byc w USB High-Speed!")
        try:
            usb.util.claim_interface(dev, 0)
            break
        except usb.core.USBError as e:
            print(f"claim retry {attempt}: {e}", flush=True)
            time.sleep(0.5)
    else:
        raise SystemExit("Nie udalo sie otworzyc USB")

    def wr(ep, data, timeout=15000):
        dev.write(ep, data, timeout=timeout)
        time.sleep(0.005)

    def rd(ep, n, timeout=15000):
        out = bytearray()
        while len(out) < n:
            c = bytes(dev.read(ep, n - len(out), timeout=timeout))
            if not c:
                raise TimeoutError(f"USB read {len(out)}/{n}")
            out.extend(c)
        return bytes(out)

    def upload(addr, data, padded, chunksize, label):
        payload = data + b"\x00" * (padded - len(data))
        wr(EP1O, hdr(0x0D, 0, addr, len(payload)), timeout=5000)
        for off in range(0, len(payload), chunksize):
            wr(EP2O, payload[off:off + chunksize], timeout=30000)
        st = rd(EP1I, 64, timeout=10000)
        print(f"upload {label}: status {st[:4].hex()}", flush=True)
        assert st[0] == 3, st.hex()

    if not args.no_upload:
        loader = open(f"{args.root}/nsp61x_2026-01-29/unpacked/USBBIN/loader.bin", "rb").read()
        fw = open(args.fw, "rb").read()
        print(f"Wgrywam loader.bin i own_stack+AxelF ({len(fw)} B)...", flush=True)
        upload(0x20200000, loader, 0xF800, 0xF800, "loader.bin")
        time.sleep(0.3)
        upload(0x20000000, fw, 0x2FA00, 0xFE00, "own_stack")
        print(">>> OWN_STACK STARTUJE I GRA AXEL F AUTONOMICZNIE (~7,1 s) — SLUCHAJ! <<<", flush=True)
        time.sleep(8.5)

    # Sanity cmd 7
    wr(EP1O, struct.pack("<H", 7))
    st7 = rd(EP1I, 64, timeout=5000)
    print(f"cmd 7 sanity: {st7[:4].hex()}", flush=True)
    assert st7[0] == 1

    # Query segment count via cmd 0x32 subcmd=1
    wr(EP1O, struct.pack("<HBBII", 0x32, 1, 0, 0, 0))
    sti = rd(EP1I, 64, timeout=5000)
    count = sti[2] | (sti[3] << 8)
    print(f"cmd 0x32 info: segments={count}, status={sti[0]}", flush=True)
    assert sti[0] == 3 and 0 < count < 1000

    time.sleep(1.5)
    print(">>> ODPALAM AXEL F PONOWNIE PRZEZ USB (cmd 0x32, pelna fraza) — SLUCHAJ! <<<", flush=True)
    t0 = time.monotonic()
    wr(EP1O, struct.pack("<HBBII", 0x32, 0, 0, 0, 0), timeout=5000)
    stp = rd(EP1I, 64, timeout=30000)
    dt = time.monotonic() - t0
    nxt = stp[2] | (stp[3] << 8)
    print(f"Odtwarzanie USB zakonczone: status={stp[0]}, next_marker=0x{nxt:04x}, czas sciany={dt:.3f} s", flush=True)
    assert stp[0] == 3 and nxt == 0xFFFF
    print("Na LCD wiersz 1: Hacked by RafalB82, wiersz 3 powinien pokazywac 'Axel F: OK'.", flush=True)


if __name__ == "__main__":
    main()
