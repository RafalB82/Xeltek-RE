#!/usr/bin/env python3
"""Live test brzęczyka (beeper) SP611S z wlasnego own_stack (cmd 0x31).

Sterowanie sprzetowe (z RE rezydentnego firmware SP611S ze zrzutu SPI flash):
  - rejestr LED/buzzer 0x30040000 (16-bit strh), bit 0x08 (bit 3) = brzeczyk,
  - ton = fala prostokatna o wypelnieniu 50% na bicie 0x08 (pozostale bity LED zachowane),
  - pomiar czasu na sprzetowym Timer Counter 0 (TC0, port 1:1 jak w stocku).

Uruchom na Pi lokalnie z podlaczonym programatorem (usbip-host odbindowany na Pi),
przed wgraniem po cyklu zasilania CH2 (czysty boot rezydentny):
  sudo env PYTHONPATH=/tmp/sp611probe/pylib LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu \
      python3 test_buzzer_live.py --root /tmp/sp611probe --fw /tmp/buzz/fw.bin
"""
import argparse
import struct
import time

import usb.core
import usb.util

EP1O, EP1I, EP2O, EP2I = 0x01, 0x81, 0x02, 0x82


def hdr(c, f, a, l):
    return struct.pack("<HHII", c, f, a, l)


def tone_pkt(freq_hz, dur_ms):
    return struct.pack("<HBBII", 0x31, 0, 0, freq_hz, dur_ms)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/tmp/sp611probe")
    ap.add_argument("--fw", default="/tmp/buzz/fw.bin")
    ap.add_argument("--skip-upload", action="store_true",
                    help="Nie wgrywaj loadera/fw (own_stack z buzzerem juz w RAM)")
    args = ap.parse_args()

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

    def wr(ep, data, timeout=10000):
        dev.write(ep, data, timeout=timeout)
        time.sleep(0.005)

    def rd(ep, n, timeout=10000):
        out = bytearray()
        while len(out) < n:
            c = bytes(dev.read(ep, n - len(out), timeout=timeout))
            if not c:
                raise TimeoutError(f"USB read {len(out)}/{n}")
            out.extend(c)
        return bytes(out)

    def upload(addr, data, padded, chunksize, label):
        payload = data + b"\x00" * (padded - len(data))
        wr(EP1O, hdr(0x0D, 0, addr, len(payload)))
        for off in range(0, len(payload), chunksize):
            wr(EP2O, payload[off:off + chunksize], timeout=30000)
        st = rd(EP1I, 64)
        print(f"upload {label}: status {st[:4].hex()}", flush=True)
        assert st[0] == 3, st.hex()

    def play(freq_hz, dur_ms):
        wr(EP1O, tone_pkt(freq_hz, dur_ms), timeout=15000)
        st = rd(EP1I, 64, timeout=15000)
        if st[0] != 3:
            raise SystemExit(f"Blad cmd 0x31: status {st[:8].hex()}")

    if not args.skip_upload:
        loader = open(f"{args.root}/nsp61x_2026-01-29/unpacked/USBBIN/loader.bin", "rb").read()
        fw = open(args.fw, "rb").read()
        print(f"\nWgrywam loader.bin + own_stack buzzer ({len(fw)} B)...", flush=True)
        upload(0x20200000, loader, 0xF800, 0xF800, "loader.bin")
        time.sleep(0.3)
        upload(0x20000000, fw, 0x2FA00, 0xFE00, "own_stack")
        print(">>> OWN_STACK STARTUJE I GRA AUTONOMICZNIE FRAZE AXEL F (~7,1 s) — ODCZEKAJ DO KONCA <<<", flush=True)
        time.sleep(8.5)

    wr(EP1O, struct.pack("<H", 7))
    st7 = rd(EP1I, 64)
    print(f"cmd 7 sanity: {st7[:4].hex()}", flush=True)

    time.sleep(2.0)
    print("\n[1/3] Dwa podwojne sygnaly stockowe (niskie ~1,6 kHz i wysokie ~3,3 kHz) — do porownania z piskiem przy starcie...", flush=True)
    # Stock adapter-status style: half_us~200 -> ~1.55 kHz (duty differs slightly); test both pitches
    play(1600, 120)
    time.sleep(0.5)
    play(1600, 120)
    time.sleep(0.8)
    play(3200, 100)
    time.sleep(0.3)
    play(3200, 100)

    time.sleep(1.5)
    print("[2/3] Skala muzyczna C5 -> C6 (rosnace tony 523 Hz do 1047 Hz)...", flush=True)
    for note_hz in [523, 587, 659, 698, 784, 880, 988, 1047]:
        play(note_hz, 140)
        play(0, 35)  # krotki rest / cisza miedzy nutami

    time.sleep(1.5)
    print("[3/3] Melodia testowa: Fur Elise (motyw otwierajacy)...", flush=True)
    melody = [
        (659, 150), (622, 150), (659, 150), (622, 150), (659, 150),
        (494, 150), (587, 150), (523, 150), (440, 350),
    ]
    for f, d in melody:
        play(f, d)
        play(0, 40)

    print("\nKoniec sekwencji testowej. Na LCD wiersz 3 powinien pokazywac 'T:0Hz' (ostatni segment to pauza).", flush=True)


if __name__ == "__main__":
    main()
