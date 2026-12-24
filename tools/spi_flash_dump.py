#!/usr/bin/env python3
"""Bezpieczny, TYLKO-DO-ODCZYTU dumper zewnetrznego flasha SPI na SP611S.

Wymaga naszego rozszerzonego own_stack (cmd 0x30 obslugiwane przez spi_probe.cpp).
Firmware NIGDY nie generuje komend zapisu/erase, a host dodatkowo ma twarda biala
liste dozwolonych kodow operacji (READ_ONLY_OPCODES).

Uruchamiany lokalnie na hoscie z bezposrednim PyUSB do programatora (Pi usb-gateway,
USB High-Speed speed==3). Niczego nie wlacza na zasilaczu (zasilanie obsluguje osobno).

Tryby:
  snapshot - wgraj loader + own_stack i zrzut pasywny rejestrow PIO/PMC/SPI (zero pin drive)
  probe    - po snapshot: proba JEDEC ID (0x9F) na kandydatach CS SPI0 z open-drain CS
  dump     - odczyt zawartosci flasha do pliku (NOR 0x03 albo DataFlash 0xD2 po stronach)
  full     - snapshot + probe + automatyczny dump wykrytego flasha do pliku
"""
import argparse
import hashlib
import json
import os
import struct
import sys
import time

import usb.core
import usb.util

EP1O, EP1I, EP2O, EP2I = 0x01, 0x81, 0x02, 0x82
CMD_FLASH = 0x30

# Hard whitelist of read-only SPI flash opcodes accepted by this host tool.
READ_ONLY_OPCODES = {
    0x9F,  # JEDEC ID
    0x05,  # NOR Status Register 1
    0x35,  # NOR Status Register 2
    0xD7,  # Atmel DataFlash Status Register
    0x03,  # Read Array (continuous)
    0x0B,  # Fast Read (4-byte prefix with 1 dummy byte)
    0xD2,  # DataFlash Main Memory Page Read (4 dummy bytes)
}

PIO_BASE = {0: 0xFFFFF400, 1: 0xFFFFF600, 2: 0xFFFFF800}
PIO_NAMES = {0: "PIOA", 1: "PIOB", 2: "PIOC"}

# SPI0 hardware pinout on AT91SAM9G20 is fixed for MISO/MOSI/SPCK:
SPI0_CS_CANDIDATES = [
    (0, 3, "PA3 (NPCS0)"),
    (0, 16, "PC16 (NPCS2)"),
    (0, 17, "PC17 (NPCS3)"),
]


def parse_cs_list(s):
    out = []
    port_map = {"A": 0, "B": 1, "C": 2}
    for tok in s.split(","):
        tok = tok.strip().upper()
        if not tok:
            continue
        if tok[0] in port_map:
            port = port_map[tok[0]]
            pin = int(tok[1:])
        else:
            port, pin = int(tok), 0
        out.append((port, pin, f"{'ABC'[port]}{pin}"))
    return out


class FlashDumper:
    def __init__(self, sp_root, own_fw_bin):
        self.sp_root = sp_root
        self.own_fw_bin = own_fw_bin
        self.dev = None
        self._open_usb()

    def _open_usb(self, booted=False):
        for attempt in range(8):
            self.dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
            if self.dev is None:
                time.sleep(0.5)
                continue
            print(f"USB: bus={self.dev.bus} addr={self.dev.address} speed={self.dev.speed} bcdUSB={self.dev.bcdUSB:#x}", flush=True)
            if self.dev.speed != 3:
                raise SystemExit(f"Programator NIE jest w USB High-Speed (speed={self.dev.speed})! Przerwano.")
            try:
                if not booted:
                    try:
                        if self.dev.get_active_configuration().bConfigurationValue != 1:
                            self.dev.set_configuration()
                    except Exception:
                        pass
                usb.util.claim_interface(self.dev, 0)
                return
            except usb.core.USBError as e:
                print(f"claim_interface retry {attempt}: {e}", flush=True)
                time.sleep(0.5)
        raise SystemExit("Nie udalo sie zclaimowac interfejsu USB")

    def wr(self, ep, data, timeout=30000):
        n = self.dev.write(ep, data, timeout=timeout)
        time.sleep(0.005)
        return n

    def rd_exact(self, ep, n, timeout=10000):
        out = bytearray()
        while len(out) < n:
            chunk = self.dev.read(ep, n - len(out), timeout=timeout)
            if not chunk:
                raise TimeoutError(f"EP {ep:#x}: przerwano (brak danych), odebrano {len(out)}/{n}")
            out.extend(bytes(chunk))
        return bytes(out)

    def upload(self, addr, data, padded, chunksize, label):
        if len(data) > padded:
            raise SystemExit(f"Obraz {label} ({len(data)} B) wiekszy niz limit {padded} B")
        payload = data + b"\x00" * (padded - len(data))
        self.wr(EP1O, struct.pack("<HHII", 0x0D, 0, addr, len(payload)), timeout=5000)
        for off in range(0, len(payload), chunksize):
            self.wr(EP2O, payload[off:off + chunksize], timeout=30000)
        st = self.rd_exact(EP1I, 64, timeout=10000)
        print(f"  upload {label} @ {addr:#x}: status {st[:8].hex()}", flush=True)
        if st[0] != 3:
            raise SystemExit(f"Blad statusu uploadu {label}: {st.hex()}")

    def boot_own_stack(self):
        loader = open(os.path.join(self.sp_root, "nsp61x_2026-01-29/unpacked/USBBIN/loader.bin"), "rb").read()
        fw = open(self.own_fw_bin, "rb").read()
        print(f"1) Wgrywam loader.bin ({len(loader)} B) ...", flush=True)
        self.upload(0x20200000, loader, 0xF800, 0xF800, "loader.bin")
        time.sleep(0.3)
        print(f"2) Wgrywam own_stack+spi_probe ({len(fw)} B) ...", flush=True)
        self.upload(0x20000000, fw, 0x2FA00, 0xFE00, "own_stack")
        time.sleep(0.8)
        self.wr(EP1O, struct.pack("<H", 7), timeout=3000)
        st7 = self.rd_exact(EP1I, 64, timeout=3000)
        print(f"   cmd 7 (sanity): {st7[:8].hex()}", flush=True)
        if st7[0] != 1:
            raise SystemExit("own_stack nie odpowiada poprawnie na cmd 7")

    def flash_cmd(self, subcmd, flags=0, a1=0, a2=0, prefix=None, ep2_read_len=512):
        pkt = struct.pack("<HBBII", CMD_FLASH, subcmd, flags, a1, a2)
        self.wr(EP1O, pkt, timeout=5000)
        if prefix:
            payload = bytes(prefix) + b"\x00" * (512 - len(prefix))
            self.wr(EP2O, payload, timeout=5000)
        try:
            data = self.rd_exact(EP2I, ep2_read_len, timeout=15000)
        except Exception as e:
            print(f"  EP2 IN blad ({e}) — odczytuje status EP1 IN i czyszcze EP2 IN...", flush=True)
            st = self.rd_exact(EP1I, 64, timeout=3000)
            print(f"  status po bledzie EP2 IN: {st[:8].hex()}", flush=True)
            for _ in range(8):
                try:
                    self.dev.read(EP2I, 512, timeout=300)
                except Exception:
                    break
            raise
        st = self.rd_exact(EP1I, 64, timeout=10000)
        extra = st[2] | (st[3] << 8)
        return st[0], extra, data

    def snapshot(self, out_path=None):
        st, extra, raw = self.flash_cmd(0, ep2_read_len=512)
        if st != 3:
            raise SystemExit(f"cmd 0x30 snapshot blad: status={st} extra={extra:#x}")
        words = struct.unpack("<128I", raw)
        wcount = words[1]
        info = decode_snapshot(words[:wcount])
        print_snapshot(info)
        if out_path:
            with open(out_path, "w") as f:
                json.dump(info, f, indent=2)
            print(f"Zapisano surowy snapshot do {out_path}", flush=True)
        return info

    def spi_xfer(self, prefix, n_read, cs_port=0, cs_pin=3, scbr=32, mode=0):
        if not prefix or prefix[0] not in READ_ONLY_OPCODES:
            raise ValueError(f"Odmowa: opcode {prefix[:1].hex()} nie jest na bialej liscie tylko do odczytu!")
        if len(prefix) > 255 or n_read > 65535:
            raise ValueError("prefix <= 255 B, n_read <= 65535")
        cs_byte = 0xFF if cs_port == 0xFF else cs_port
        a1 = (cs_byte & 0xFF) | ((cs_pin & 0xFF) << 8) | ((scbr & 0xFF) << 16) | ((mode & 3) << 24)
        a2 = (n_read & 0xFFFF) | ((len(prefix) & 0xFF) << 16)
        ep2_len = max(512, (n_read + 511) & ~511)
        st, extra, data = self.flash_cmd(1, 0, a1, a2, prefix=bytes(prefix), ep2_read_len=ep2_len)
        if st != 3:
            return None, extra
        return data[:n_read], 0

    def probe_jedec(self, candidates=None, modes=(0, 3), scbr=32):
        if candidates is None:
            candidates = SPI0_CS_CANDIDATES
        results = []
        for port, pin, label in candidates:
            for mode in modes:
                try:
                    jid, extra = self.spi_xfer([0x9F], 8, cs_port=port, cs_pin=pin, scbr=scbr, mode=mode)
                except Exception as e:
                    print(f"  CS {label} mode{mode}: wyjatek USB: {e}", flush=True)
                    raise
                if jid is None:
                    print(f"  CS {label} mode{mode}: status blad extra={extra} (np. CS przyciagniety do GND / pin chroniony)", flush=True)
                    continue
                hx = jid.hex()
                plausible = jid[0] not in (0x00, 0xFF) and not all(b == jid[0] for b in jid[:4])
                print(f"  CS {label} mode{mode}: JEDEC {hx} {'<-- KANDYDAT!' if plausible else ''}", flush=True)
                results.append({"cs_port": port, "cs_pin": pin, "label": label, "mode": mode,
                                "scbr": scbr, "jedec": hx, "plausible": plausible})
        return results


def decode_snapshot(words):
    # Sequential layout from spi_probe.cpp: magic(0), count(1), PCSR, MCKR, PLLAR, SR, MRCR, then 3x8 PIO, SPI0(7), SPI1(7), SMC(32), END
    pcsr, mckr, pllar, pmc_sr, mrcr = words[2:7]
    info = {
        "magic_hex": f"{words[0]:08x}", "words": len(words),
        "pmc_pcsr": pcsr, "pmc_mckr": mckr, "pmc_pllar": pllar, "pmc_sr": pmc_sr, "matrix_mrcr": mrcr,
        "spi0_clk_on": bool(pcsr & (1 << 12)), "spi1_clk_on": bool(pcsr & (1 << 13)),
        "pio": {},
    }
    idx = 7
    for p in range(3):
        psr, absr, osr, pdsr, odsr, mdsr, imr, ppusr = words[idx:idx + 8]
        idx += 8
        pins = []
        for pin in range(32):
            is_pio = bool((psr >> pin) & 1)
            periph_b = bool((absr >> pin) & 1)
            is_out = bool((osr >> pin) & 1)
            lvl = bool((pdsr >> pin) & 1)
            if not is_pio or is_out:
                pins.append({"pin": pin, "mode": ("GPIO" if is_pio else ("PeriphB" if periph_b else "PeriphA")),
                             "out": is_out, "level": int(lvl), "pullup": bool((ppusr >> pin) & 1)})
        info["pio"][PIO_NAMES[p]] = {
            "PSR": psr, "ABSR": absr, "OSR": osr, "PDSR": pdsr, "ODSR": odsr,
            "MDSR": mdsr, "IMR": imr, "PPUSR": ppusr, "active_pins": pins,
        }
    info["spi0_regs"] = list(words[idx:idx + 7])
    idx += 7
    info["spi1_regs"] = list(words[idx:idx + 7])
    idx += 7
    info["smc"] = list(words[idx:idx + 32])
    idx += 32
    info["end_marker"] = words[idx] if idx < len(words) else 0
    return info


def print_snapshot(info):
    print("\n=== PASYWNY SNAPSHOT (bez zmian na pinach) ===", flush=True)
    print(f"PMC_PCSR={info['pmc_pcsr']:#010x} (SPI0_clk={info['spi0_clk_on']}, SPI1_clk={info['spi1_clk_on']}) "
          f"MCKR={info['pmc_mckr']:#x} PLLAR={info['pmc_pllar']:#x}", flush=True)
    spi0_hint = {0: "SPI0_MISO", 1: "SPI0_MOSI", 2: "SPI0_SPCK", 3: "SPI0_NPCS0"}
    for name, d in info["pio"].items():
        print(f"\n{name}: PSR={d['PSR']:#010x} ABSR={d['ABSR']:#010x} OSR={d['OSR']:#010x} "
              f"PDSR={d['PDSR']:#010x} PPUSR={d['PPUSR']:#010x}", flush=True)
        rows = []
        for p in d["active_pins"]:
            hint = spi0_hint.get(p["pin"], "") if name == "PIOA" else ""
            rows.append(f"{name[3]}{p['pin']}:{p['mode']}{'OUT' if p['out'] else 'IN'}={p['level']}{('['+hint+']') if hint else ''}")
        for i in range(0, len(rows), 4):
            print("  " + "   ".join(rows[i:i + 4]), flush=True)
    s0 = info["spi0_regs"]
    print(f"\nSPI0 regs: enabled_marker={s0[0]} MR={s0[1]:#x} SR={s0[2]:#x} CSR0..3={[hex(x) for x in s0[3:]]}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/tmp/sp611probe", help="Katalog z nsp61x... na Pi")
    ap.add_argument("--fw", default="/tmp/spi_dump/fw.bin", help="Skompilowany own_stack fw.bin z spi_probe")
    ap.add_argument("--mode", default="full", choices=["snapshot", "probe", "dump", "full"])
    ap.add_argument("--cs", default=None, help="Lista CS do probowania, np. A3,C16,C17")
    ap.add_argument("--out", default="/tmp/spi_dump", help="Katalog na wyniki")
    ap.add_argument("--scbr", type=int, default=32, help="Dzielnik zegara SPI (MCK/SCBR)")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    d = FlashDumper(args.root, args.fw)
    d.boot_own_stack()

    do_snap = args.mode in ("snapshot", "full")
    do_probe = args.mode in ("probe", "full")
    if do_snap:
        snap_file = os.path.join(args.out, "pio_spi_snapshot.json")
        info = d.snapshot(snap_file)
    if do_probe:
        cands = parse_cs_list(args.cs) if args.cs else None
        print("\n=== PROBA JEDEC ID (0x9F) na SPI0 PA0/PA1/PA2 (CS open-drain) ===", flush=True)
        res = d.probe_jedec(cands, scbr=args.scbr)
        with open(os.path.join(args.out, "jedec_probe.json"), "w") as f:
            json.dump(res, f, indent=2)

    if args.mode in ("dump", "full"):
        good = [r for r in (res if do_probe else []) if r["plausible"]]
        if not good:
            print("Brak wiarygodnego JEDEC ID — zrzut pominiety. Sprawdz pio_spi_snapshot.json.", flush=True)
            return
        chosen = good[0]
        port, pin, mode, scbr = chosen["cs_port"], chosen["cs_pin"], chosen["mode"], chosen["scbr"]
        print(f"\n=== ZRZUT FLASHA z wybranego CS {chosen['label']} mode{mode} ===", flush=True)
        dump_flash(d, port, pin, mode, scbr, args.out)


# JEDEC manufacturer 0x1F (Atmel) + family bits 001 (byte1 >> 5 == 1):
# key = byte1 -> (nr_pages, standard_page_size, binary_page_size)
DATAFLASH_TABLE = {
    0x22: (512, 264, 256),
    0x23: (1024, 264, 256),
    0x24: (2048, 264, 256),
    0x25: (4096, 264, 256),
    0x26: (4096, 528, 512),
    0x27: (8192, 528, 512),
    0x28: (8192, 1056, 1024),
}


def addr_bits_for_page(ps):
    # Power of two: exact log2; non-power-of-two (e.g. 264/528): next pow2 bit count
    return (ps.bit_length() - 1) if (ps & (ps - 1)) == 0 else ps.bit_length()


def dump_flash(d, port, pin, mode, scbr, out_dir, chunk=32768):
    jid, extra = d.spi_xfer([0x9F], 8, cs_port=port, cs_pin=pin, scbr=scbr, mode=mode)
    if jid is None:
        print("Nie mozna ponownie odczytac JEDEC ID (blad statusu).", flush=True)
        return None
    print(f"JEDEC ID (8 B): {jid.hex()}", flush=True)

    is_dataflash = (jid[0] == 0x1F and (jid[1] >> 5) == 1 and jid[1] in DATAFLASH_TABLE)
    if is_dataflash:
        st_raw, st_err = d.spi_xfer([0xD7], 2, cs_port=port, cs_pin=pin, scbr=scbr, mode=mode)
        if st_raw is None:
            print("Nie mozna odczytac statusu DataFlash (0xD7).", flush=True)
            return None
        s0 = st_raw[0]
        binary_ps = bool(s0 & 0x01)
        nr_pages, std_ps, bin_ps = DATAFLASH_TABLE[jid[1]]
        page_size = bin_ps if binary_ps else std_ps
        capacity = nr_pages * page_size
        b_bits = addr_bits_for_page(page_size)
        print(f"DataFlash: nr_pages={nr_pages}, binary_ps={binary_ps} -> page_size={page_size} B, "
              f"b_bits={b_bits}, status=0x{s0:02x} (RDY={bool(s0 & 0x80)}), pojemnosc={capacity} B ({capacity/1048576:.2f} MiB)", flush=True)

        # Cross-check opcode 0x03 (continuous) vs 0xD2 (page read) on page 0 and page 1
        p0_d2, _ = d.spi_xfer([0xD2, 0, 0, 0, 0, 0, 0, 0], min(page_size, 512), cs_port=port, cs_pin=pin, scbr=scbr, mode=mode)
        p0_03, _ = d.spi_xfer([0x03, 0, 0, 0], min(page_size, 512), cs_port=port, cs_pin=pin, scbr=scbr, mode=mode)
        eq0 = (p0_d2 == p0_03) if (p0_d2 is not None and p0_03 is not None) else False
        a1 = (1 << b_bits)
        p1_d2, _ = d.spi_xfer([0xD2, (a1 >> 16) & 0xFF, (a1 >> 8) & 0xFF, a1 & 0xFF, 0, 0, 0, 0], min(page_size, 512), cs_port=port, cs_pin=pin, scbr=scbr, mode=mode)
        a1_03_addr = (1 << b_bits)  # page 1 byte 0 in 24-bit field
        p1_03, _ = d.spi_xfer([0x03, (a1_03_addr >> 16) & 0xFF, (a1_03_addr >> 8) & 0xFF, a1_03_addr & 0xFF], min(page_size, 512), cs_port=port, cs_pin=pin, scbr=scbr, mode=mode)
        eq1 = (p1_d2 == p1_03) if (p1_d2 is not None and p1_03 is not None) else False
        print(f"  Kontrola krzyzowa 03h vs D2h: strona0={eq0}, strona1={eq1} (pierwsze 16 B strony0: {(p0_03 or b'')[:16].hex()})", flush=True)

        def make_prefix(off):
            pg = off // page_size
            within = off % page_size
            a = (pg << b_bits) | within
            return [0x03, (a >> 16) & 0xFF, (a >> 8) & 0xFF, a & 0xFF]
    else:
        cap_code = jid[2]
        capacity = (1 << cap_code) if 1 <= cap_code <= 25 else 4 * 1024 * 1024
        sr, _ = d.spi_xfer([0x05], 2, cs_port=port, cs_pin=pin, scbr=scbr, mode=mode)
        print(f"SPI NOR / standard: pojemnosc z kodu {cap_code:#x} = {capacity} B ({capacity/1048576:.2f} MiB), SR1={sr.hex() if sr else 'brak'}", flush=True)
        p0_03, _ = d.spi_xfer([0x03, 0, 0, 0], 32, cs_port=port, cs_pin=pin, scbr=scbr, mode=mode)
        print(f"  Poczatek pamieci (0x03 @ 0): {(p0_03 or b'')[:32].hex()}", flush=True)

        def make_prefix(off):
            return [0x03, (off >> 16) & 0xFF, (off >> 8) & 0xFF, off & 0xFF]

    fname = os.path.join(out_dir, f"flash_spi_{jid[:3].hex()}_{capacity}.bin")
    t0 = time.monotonic()
    with open(fname, "wb") as f:
        off = 0
        while off < capacity:
            n = min(chunk, capacity - off)
            data, err = d.spi_xfer(make_prefix(off), n, cs_port=port, cs_pin=pin, scbr=scbr, mode=mode)
            if data is None:
                raise SystemExit(f"Blad SPI podczas odczytu offsetu {off:#x}: extra={err}")
            f.write(data)
            off += n
            if off % (1024 * 1024) < chunk or off == capacity:
                dt = time.monotonic() - t0
                print(f"  odczytano {off}/{capacity} B ({100.0*off/capacity:.1f}%) w {dt:.1f} s", flush=True)
    sha = hashlib.sha256(open(fname, "rb").read()).hexdigest()
    print(f"ZAPISANO: {fname}\nSHA-256: {sha}", flush=True)

    # Full stream packing verification: compare D2 page reads at offsets in the saved file
    if is_dataflash:
        blob = open(fname, "rb").read()
        test_pages = sorted({1, 2, 3, 7, 16, 63, 255, nr_pages // 3, nr_pages // 2, nr_pages - 2, nr_pages - 1})
        mism = []
        for pg in test_pages:
            a = pg << b_bits
            ref, _ = d.spi_xfer([0xD2, (a >> 16) & 0xFF, (a >> 8) & 0xFF, a & 0xFF, 0, 0, 0, 0], page_size,
                                cs_port=port, cs_pin=pin, scbr=scbr, mode=mode)
            if ref != blob[pg * page_size:(pg + 1) * page_size]:
                mism.append(pg)
        print(f"Weryfikacja stron D2 vs plik ({len(test_pages)} stron rozlozonych po flashu): bledne={mism} -> {'OK 100%' if not mism else 'BLAD!'}", flush=True)
    return fname


if __name__ == "__main__":
    main()
