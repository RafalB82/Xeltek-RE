#!/usr/bin/env python3
"""Live check of own_stack LCD support on SP611S.

Uploads loader.bin and own_stack (with LCD driver and 'Hacked by RafalB82' banner),
verifies USB commands (cmd 7, cmd 0x0f), loads stock GENERAL~.BIN via cmd 2
(which updates LCD line 3 to 'FPGA INIT+DONE OK') and runs one cmd 1 FPGA read
(updating LCD line 3 to 'cmd1: FPGA read').

Run locally on the Pi with programmer attached locally (unbound from usbip-host):
  sudo env PYTHONPATH=/tmp/sp611probe/pylib LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu \
      python3 test_lcd_live.py --root /tmp/sp611probe --img-dir /tmp/lcd_own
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
    ap.add_argument("--img-dir", default="/tmp/lcd_own")
    args = ap.parse_args()

    dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
    assert dev is not None, "brak programatora 6022:5000"
    print(f"dev bus={dev.bus} addr={dev.address} speed={dev.speed} bcdUSB={dev.bcdUSB:#x}", flush=True)
    assert dev.speed == 3, "programator musi byc w USB High-Speed"
    for attempt in range(5):
        try:
            try:
                dev.set_configuration()
            except Exception:
                pass
            usb.util.claim_interface(dev, 0)
            break
        except usb.core.USBError as e:
            print(f"claim retry {attempt}: {e}", flush=True)
            time.sleep(0.5)
            dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
    else:
        raise SystemExit("Nie udalo sie otworzyc interfejsu USB")

    def wr(ep, data, timeout=30000):
        n = dev.write(ep, data, timeout=timeout)
        time.sleep(0.01)
        return n

    def rd(ep, n, timeout=8000):
        return bytes(dev.read(ep, n, timeout=timeout))

    def upload(addr, data, padded, chunksize, label):
        payload = data + b"\x00" * (padded - len(data))
        wr(EP1O, hdr(0x0D, 0, addr, len(payload)), timeout=5000)
        for off in range(0, len(payload), chunksize):
            wr(EP2O, payload[off:off + chunksize])
        st = rd(EP1I, 64, timeout=10000)
        print(f"upload {label} @ {addr:#x}: status {st[:8].hex()}", flush=True)
        assert st[0] == 3, st.hex()

    loader = open(f"{args.root}/nsp61x_2026-01-29/unpacked/USBBIN/loader.bin", "rb").read()
    img = open(f"{args.img_dir}/OWN_STACK.decrypted.bin", "rb").read()
    print(f"own_stack size: {len(img)} B", flush=True)
    upload(0x20200000, loader, 0xF800, 0xF800, "loader.bin")
    time.sleep(0.3)
    upload(0x20000000, img, 0x2FA00, 0xFE00, "OWN_STACK (LCD)")
    print("Czekam 2 s na LCD_Init() i napis na ekranie LCD...", flush=True)
    time.sleep(2.0)

    # cmd 7 -> own_stack odsyla 64 B z p[0]=1 na EP1 IN
    wr(EP1O, struct.pack("<H", 7), timeout=3000)
    st7 = rd(EP1I, 64, timeout=3000)
    print(f"cmd 7 status: {st7[:8].hex()} (oczekiwane p[0]=1)", flush=True)

    # cmd 0x0f -> feature names na EP2 IN (512 B) + status na EP1 IN
    wr(EP1O, hdr(0x0F, 0, 0x2000, 0x200), timeout=3000)
    names = rd(EP2I, 512, timeout=3000)
    stf = rd(EP1I, 64, timeout=3000)
    print(f"cmd 0x0f: status {stf[:4].hex()}, tokens={names.split(bytes([0]))[:4]}", flush=True)

    # cmd 2 + stock GENERAL~.BIN -> testuje zmiane linii 3 LCD i ladowanie FPGA
    bs = open(f"{args.root}/nsp61x_2026-01-29/unpacked/USBLIB/GENERAL~.BIN", "rb").read()
    wr(EP1O, hdr(2, 0, 0x20000, 0x400), timeout=3000)
    for off in range(0, len(bs), 512):
        wr(EP2O, bs[off:off + 512])
    st2 = rd(EP1I, 64, timeout=20000)
    extra = st2[2] | (st2[3] << 8)
    print(f"cmd 2 (GENERAL~.BIN): status={st2[0]} extra={extra:#06x} (INIT={extra&1} DONE={(extra>>1)&1})", flush=True)

    # cmd 1 proc=2 (odczyt rejestru FPGA 0x30000002) -> zmienia linie 3 LCD na 'cmd1: FPGA read'
    wr(EP1O, hdr(1, 2, 0x30000002, 0), timeout=3000)
    stc1 = rd(EP1I, 64, timeout=5000)
    print(f"cmd 1 read 0x30000002: status={stc1[:6].hex()}", flush=True)

    print("\n== EKRAN LCD POWINIEN TERAZ POKAZYWAC ==", flush=True)
    print("Wiersz 1: Hacked by RafalB82", flush=True)
    print("Wiersz 2: own_stack SP611S", flush=True)
    print("Wiersz 3: cmd1: FPGA read", flush=True)
    print("Wiersz 4: 20x4 HD44780", flush=True)
    print("Programator zostaje WŁĄCZONY do wizualnego potwierdzenia LCD.", flush=True)


if __name__ == "__main__":
    main()
