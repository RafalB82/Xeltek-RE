#!/usr/bin/env python3
"""Host testowy dla oficjalnego self-testu SP601sTEST / SP611S (sp601SST.usb).

Plik `sp601SST.usb` pochodzi z publicznego katalogu Xelteka (nie jest częścią repo):
  https://www.xeltek.com/software/dxwritingtool/
Odszyfrowanie obrazu do RAM/uploadu (narzędzie w repo):
  python3 tools/usb_algo.py decrypt sp601SST.usb sp601SST.dec.bin

Uruchamiany lokalnie na hoście z bezpośrednim dostępem PyUSB do programatora
(6022:5000 w trybie USB High-Speed, dev.speed == 3) — np. na Pi `usb-gateway`
po odbindowaniu z `usbip-host`.

Sekwencja:
  1. loader.bin -> cmd 0x0d @ 0x20200000 (padding 0xf800)
  2. odszyfrowany sp601SST.dec.bin -> cmd 0x0d @ 0x20000000 (padding 0x2fa00, 3 x 0xfe00)
  3. cmd 0x0f -> lista funkcji na EP2 IN (512 B) + status na EP1 IN
  4. cmd 0x0b -> blok parametrów chipInSocket (0x29c B) na EP2 OUT
  5. wybrane funkcje przez cmd 1 z ProgProcNum = 0..12 (pojedyncza funkcja, nie 0xff):
     - obsługuje żądania bitstreamu z EP1 IN (u16[0]=17 -> GENERAL_.BIN, 18 -> GENERAL~.BIN),
       wysyłane surowymi bajtami na EP2 OUT (78756 B, paczki po 512 B),
     - loguje komunikaty tekstowe (24 B ASCII od offsetu 0x10 dla pakietów cmd=9)
       oraz raportowane wartości/numery pinów (u16 na offsecie 4),
     - kończy odczyt kroku na pakiecie statusowym z EP1 IN (u16[0] o dolnym bajcie 3 lub 4).

Tryby:
  logic  - wgraj obraz, sprawdź cmd 0x0f i uruchom wybrane indeksy (domyślnie 0,1 = PinLogic, GND)
  volt   - wgraj obraz i uruchom w pętli Calibrate (6) lub Calibrate2 (7) określoną liczbę razy
           do pomiarów multimetrem (oznacza czas włączenia i wyłączenia napięć).
"""
import argparse
import os
import struct
import sys
import time

import usb.core
import usb.util

EP1O, EP1I, EP2O, EP2I = 0x01, 0x81, 0x02, 0x82
BITSTREAM_LEN = 0x133A4  # 78756 B


def hdr(c, f, a, l):
    return struct.pack("<HHII", c, f, a, l)


class SelfTestHost:
    def __init__(self, sp_root):
        self.sp_root = sp_root
        self.dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
        if self.dev is None:
            raise SystemExit("Brak urządzenia 6022:5000 na USB (sprawdź zasilanie / lokalność USB)")
        print(f"Urządzenie: bus={self.dev.bus} addr={self.dev.address} speed={self.dev.speed} "
              f"bcdUSB={self.dev.bcdUSB:#x}", flush=True)
        if self.dev.speed != 3:
            raise SystemExit(f"UWAGA: programator nie jest w High-Speed (speed={self.dev.speed})! Przerwano dla bezpieczeństwa.")
        try:
            self.dev.set_configuration()
        except Exception as e:
            print(f"set_configuration: {e}", flush=True)
        usb.util.claim_interface(self.dev, 0)
        self.bs_pullup = self._read(os.path.join(sp_root, "nsp61x_2026-01-29/unpacked/USBLIB/GENERAL~.BIN"))
        self.bs_pulldown = self._read(os.path.join(sp_root, "nsp61x_2026-01-29/unpacked/USBLIB/GENERAL_.BIN"))
        assert len(self.bs_pullup) == BITSTREAM_LEN, len(self.bs_pullup)
        assert len(self.bs_pulldown) == BITSTREAM_LEN, len(self.bs_pulldown)

    @staticmethod
    def _read(path):
        with open(path, "rb") as f:
            return f.read()

    def wr(self, ep, data, timeout=30000):
        n = self.dev.write(ep, data, timeout=timeout)
        time.sleep(0.01)
        return n

    def rd(self, ep, n, timeout=5000):
        return bytes(self.dev.read(ep, n, timeout=timeout))

    def drain_ep1(self, quiet_ms=80):
        end = time.monotonic() + quiet_ms / 1000.0
        drained = 0
        while time.monotonic() < end:
            try:
                d = self.rd(EP1I, 64, timeout=50)
                drained += 1
                if drained:
                    print(f"  [drain EP1] {d[:16].hex()}", flush=True)
            except usb.core.USBError:
                pass
            time.sleep(0.01)

    def upload_image(self, addr, data, padded, chunksize):
        payload = data + b"\x00" * (padded - len(data))
        self.wr(EP1O, hdr(0x0D, 0, addr, len(payload)), timeout=5000)
        for off in range(0, len(payload), chunksize):
            self.wr(EP2O, payload[off:off + chunksize], timeout=30000)
        st = self.rd(EP1I, 64, timeout=10000)
        print(f"upload @ {addr:#x} ({len(payload)} B): status {st[:8].hex()}", flush=True)
        if st[0] != 3:
            raise SystemExit(f"Błąd statusu uploadu @ {addr:#x}: {st.hex()}")

    def setup_firmware(self, dec_path, send_params=True):
        loader = self._read(os.path.join(self.sp_root, "nsp61x_2026-01-29/unpacked/USBBIN/loader.bin"))
        print("1) Wgrywam loader.bin ...", flush=True)
        self.upload_image(0x20200000, loader, 0xF800, 0xF800)
        time.sleep(0.3)
        dec = self._read(dec_path)
        print(f"2) Wgrywam sp601SST ({len(dec)} B) ...", flush=True)
        self.upload_image(0x20000000, dec, 0x2FA00, 0xFE00)
        time.sleep(0.5)
        self.drain_ep1(150)

        print("3) cmd 0x0f (lista funkcji) ...", flush=True)
        self.wr(EP1O, hdr(0x0F, 0, 0x2000, 0x200))
        time.sleep(0.05)
        names_raw = self.rd(EP2I, 512, timeout=5000)
        st = self.rd(EP1I, 64, timeout=5000)
        print(f"   status cmd0x0f: {st[:8].hex()}", flush=True)
        print(f"   odpowiedź cmd0x0f: {names_raw.split(bytes([36, 0, 111]))[0]!r}", flush=True)
        print(f"   surowy fragment: {names_raw[:120]!r}", flush=True)

        if send_params:
            print("4) cmd 0x0b (blok parametrów 0x29c B = 0) ...", flush=True)
            self.wr(EP1O, hdr(0x0B, 0, 0, 0x29C))
            self.wr(EP2O, b"\x00" * 512)
            self.wr(EP2O, b"\x00" * (0x29C - 512))
            st = self.rd(EP1I, 64, timeout=5000)
            print(f"   status cmd0x0b: {st[:8].hex()}", flush=True)
        self.drain_ep1(100)

    def send_bitstream(self, data, tag):
        t0 = time.monotonic()
        for off in range(0, len(data), 512):
            self.wr(EP2O, data[off:off + 512], timeout=30000)
        print(f"   [{time.monotonic()-t0:.2f}s] wysłano bitstream {tag} ({len(data)} B) na EP2 OUT", flush=True)

    def run_function(self, idx, timeout_s=180):
        names = ["TEST PinLogic", "TEST GND", "TEST PinDriver", "TEST PinDrv1", "TEST PinDrv2",
                 "TEST PinDrv3", "Calibrate", "Calibrate2", "Cf Write", "Cf Verify", "Cf Read",
                 "TEST FRAM", "TEST_TYPE"]
        label = names[idx] if 0 <= idx < len(names) else str(idx)
        print(f"\n=== START cmd 1 ProgProcNum={idx} ({label}) ===", flush=True)
        self.drain_ep1(60)
        t_start = time.monotonic()
        self.wr(EP1O, hdr(0x01, idx, 0, 0), timeout=5000)

        fault_pins = []
        heartbeats = 0
        pkts = 0
        text_lines = []
        volt_active_announced = False
        deadline = t_start + timeout_s

        while time.monotonic() < deadline:
            try:
                p = self.rd(EP1I, 64, timeout=2000)
            except usb.core.USBTimeoutError:
                elapsed = time.monotonic() - t_start
                print(f"   ... czekam na EP1 IN (t={elapsed:.1f}s, odebrano {pkts} pakietów, heartbeat={heartbeats}, błędne_piny={len(fault_pins)})", flush=True)
                continue
            except usb.core.USBError as e:
                print(f"   USBError na EP1 IN: {e}", flush=True)
                time.sleep(0.05)
                continue

            pkts += 1
            w0, w1, w2 = struct.unpack_from("<HHH", p, 0)
            t_rel = time.monotonic() - t_start

            if w0 == 17:
                print(f"   [t={t_rel:.2f}s] Żądanie bitstreamu 17 (GENERAL_.BIN) — wysyłam...", flush=True)
                self.send_bitstream(self.bs_pulldown, "GENERAL_.BIN")
                continue
            if w0 == 18:
                print(f"   [t={t_rel:.2f}s] Żądanie bitstreamu 18 (GENERAL~.BIN) — wysyłam...", flush=True)
                self.send_bitstream(self.bs_pullup, "GENERAL~.BIN")
                continue

            if w0 == 9:
                if w1 & 0x40:  # komunikat tekstowy (pierwsze 24 B od offsetu 0x10, do pierwszego NUL)
                    txt = p[0x10:0x28].split(b"\x00")[0].decode("ascii", "replace")
                    print(f"   [t={t_rel:5.2f}s] TXT: {txt!r}", flush=True)
                    text_lines.append(txt)
                elif w1 & 0x80:
                    # Pakiet listy błędnych pinów: do 8 bajtów pinów w pakiecie od offsetu 0x10
                    bad = [b for b in p[0x10:0x18] if b != 0]
                    fault_pins.extend(bad)
                    print(f"   [t={t_rel:5.2f}s] !!! ZGŁOSZONE BŁĘDNE PINY (z pakietu listy): {bad} (suma dotąd: {len(fault_pins)}) !!!", flush=True)
                else:
                    # Zwykły pakiet statusowy/heartbeat (w1 = kod komunikatu, np. 0x17) — w2 to licznik pętli postępu
                    heartbeats += 1
                    if label in ("Calibrate", "Calibrate2"):
                        if not volt_active_announced:
                            print(f"   >>> [VOLTAGES ACTIVE] Napięcia ustawione na pinach — START OKNA POMIAROWEGO ({time.strftime('%H:%M:%S')}) <<<", flush=True)
                            print(f"   >>> [VOLTAGES ACTIVE] marker_pomiar={label} <<<", flush=True)
                            volt_active_announced = True
                        # pętla kalibracji liczy 0..499; co 50 pokaż progres z rzeczywistym czasem
                        if w2 % 50 == 0 or w2 == 499 or heartbeats <= 3:
                            print(f"   [t={t_rel:5.2f}s] Progres (licznik={w2}, heartbeat #{heartbeats}, czas {time.strftime('%H:%M:%S')})", flush=True)
                    else:
                        # dla testów logicznych tylko co ~40 heartbeatów, żeby nie zasypywać logu
                        if heartbeats % 40 == 0:
                            print(f"   [t={t_rel:5.2f}s] Postęp testu (heartbeat #{heartbeats}, licznik={w2}) — bez list błędnych pinów", flush=True)
                continue

            # Pakiety inne niż 9/17/18 — status końcowy komendy z dispatcher'a
            low = w0 & 0xFF
            print(f"   [t={t_rel:.2f}s] Status końcowy kroku: w0={w0:#06x} w1={w1:#06x} raw={p[:16].hex()}", flush=True)
            if low in (3, 4):
                verdict = "PASS / OK (brak zgłoszonych błędnych pinów)" if (low == 3 and not fault_pins) else f"FAIL (status={low}, liczba błędnych pinów={len(fault_pins)})"
                print(f"=== KONIEC {label} (idx={idx}): {verdict} | czas={t_rel:.1f}s | heartbeatów={heartbeats} ===", flush=True)
                if fault_pins:
                    print(f"    BŁĘDNE PINY (łącznie): {fault_pins}", flush=True)
                if volt_active_announced:
                    print(f"   >>> [VOLTAGES OFF] Koniec okna pomiarowego — napięcia wyłączone ({time.strftime('%H:%M:%S')}) <<<", flush=True)
                self.drain_ep1(150)
                return low, fault_pins, text_lines

        print(f"=== TIMEOUT po {timeout_s}s w {label}! Błędne piny do tej pory: {fault_pins[:50]} ===", flush=True)
        return None, fault_pins, text_lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["logic", "volt", "single"])
    ap.add_argument("--root", default="/tmp/sp611probe")
    ap.add_argument("--dec", default="/tmp/sp601sst_test/sp601SST.dec.bin")
    ap.add_argument("--idx", default="0,1", help="przecinkowo indeksy dla logic/single")
    ap.add_argument("--count", type=int, default=4, help="liczba powtórzeń dla volt")
    args = ap.parse_args()

    h = SelfTestHost(args.root)
    h.setup_firmware(args.dec, send_params=True)

    if args.mode == "logic" or args.mode == "single":
        for s in args.idx.split(","):
            idx = int(s.strip(), 0)
            h.run_function(idx)
    elif args.mode == "volt":
        idx = int(args.idx, 0)
        for it in range(1, args.count + 1):
            print(f"\n######## POWTÓRZENIE {it}/{args.count} (idx={idx}) — czas {time.strftime('%H:%M:%S')} ########", flush=True)
            h.run_function(idx, timeout_s=120)
            time.sleep(0.3)


if __name__ == "__main__":
    main()
