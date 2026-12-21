#!/usr/bin/env python3
"""Ekstrakcja firmware'u wgrywanego przez windowsowy SP6100.EXE.

Wydanie zawiera:
  USBBIN/loader.bin                  -> cmd 0x0d @ 0x20200000, len 0xf800 (po padding)
  RT_BINARYFILE/180 w SP6100.EXE     -> bin\\TEMPBIN.bin, cmd 0x0d @ 0x20000000,
                                        len 0x2fa00 (po padding)  [baza firmware]
  USBLIB/<pin>.BIN                   -> cmd 2 + dane pin-drivera (0x133a4)
  USBALGOx/<algo>.usb                -> 16 B naglowka + XOR obraz ARM;
                                        po odszyfrowaniu cmd 0x0d @ 0x20000000,
                                        len 0x2fa00 (po padding)
"""
import argparse
import hashlib
import json
import os
import shutil
import sys

import pefile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import usb_algo  # noqa: E402


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_resource180(exe_path):
    pe = pefile.PE(exe_path)
    for e in pe.DIRECTORY_ENTRY_RESOURCE.entries:
        tname = e.name.string.rstrip(b"\0").decode("ascii", "replace") if e.name else e.id
        if tname != "BINARYFILE":
            continue
        for e2 in e.directory.entries:
            if e2.id != 180:
                continue
            for e3 in e2.directory.entries:
                if not e3.data:
                    continue
                st = e3.data.struct
                return bytes(pe.get_data(st.OffsetToData, st.Size))
    raise RuntimeError("nie znaleziono RT_BINARYFILE 180 w " + exe_path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--release", default="nsp61x_2026-01-29", help="katalog wydania (z unpacked/)")
    ap.add_argument("--out", default="out/windows_upload_2026-01-29", help="katalog wyjsciowy")
    ap.add_argument("--algo", default="USBBIN", help="(ignorowane, zostawione dla kompatybilnosci)")
    ap.add_argument("--algo-dir", default="USBALGO8")
    ap.add_argument("--algo-file", default="SYSCLK.usb")
    args = ap.parse_args()

    rel = os.path.abspath(args.release)
    unpacked = os.path.join(rel, "unpacked")
    bin_dir = os.path.join(unpacked, "USBBIN")
    lib_dir = os.path.join(unpacked, "USBLIB")
    algo_dir = os.path.join(unpacked, args.algo_dir)
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)

    items = []

    def add(src, dst, role, note=""):
        target = os.path.join(out, dst)
        shutil.copyfile(src, target)
        items.append({"file": dst, "source": os.path.relpath(src, rel), "size": os.path.getsize(target),
                      "sha256": sha256_file(target), "role": role, "note": note})

    # 1. loader
    loader_src = os.path.join(bin_dir, "loader.bin")
    add(loader_src, "01_loader.bin", "firmware upload cmd 0x0d",
        "raw obraz ARM @0x20200000; przy wysylce dopełniany zerami do 0xf800")

    # 2. base firmware = RT_BINARYFILE 180
    exe_path = os.path.join(bin_dir, "SP6100.EXE")
    basefw = extract_resource180(exe_path)
    basefw_path = os.path.join(out, "02_resource180_basefw.bin")
    with open(basefw_path, "wb") as f:
        f.write(basefw)
    items.append({"file": "02_resource180_basefw.bin", "source": "USBBIN/SP6100.EXE:RT_BINARYFILE/180",
                  "size": len(basefw), "sha256": hashlib.sha256(basefw).hexdigest(),
                  "role": "base firmware (resource 180)",
                  "note": "SP6100.EXE zapisuje go jako bin\\TEMPBIN.bin i wysyła cmd 0x0d @0x20000000, dopełniony do 0x2fa00"})

    # 3. pin-driver (nie jest kodem ARM; leci przez cmd 2)
    pin_src = os.path.join(lib_dir, "GENERAL~.BIN")
    add(pin_src, "03_pin_GENERAL~.BIN", "pin-driver / dane FPGA (cmd 2 + PIPE00)",
        "0x133a4 B; wysylane surowo jako 0xc000 + 0x73a4 po naglowku cmd 2")

    # 4. wybrany algorytm .usb + odszyfrowany obraz
    algo_src = os.path.join(algo_dir, args.algo_file)
    add(algo_src, "04_algo_SYSCLK_stock.usb", "algorithm file (.usb, zaszyfrowany XOR)",
        "16 B naglowka ASCII + obraz ARM; SP6100.EXE odszyfrowuje go przed uploadem")
    hdr, plain = usb_algo.load_usb(algo_src)
    plain_path = os.path.join(out, "04_algo_SYSCLK_stock.decrypted.bin")
    with open(plain_path, "wb") as f:
        f.write(plain)
    items.append({"file": "04_algo_SYSCLK_stock.decrypted.bin",
                  "source": f"{args.algo_dir}/{args.algo_file} (po deszyfracji)",
                  "size": len(plain), "sha256": hashlib.sha256(plain).hexdigest(),
                  "role": "algorithm firmware ARM @0x20000000",
                  "note": f"naglowek={hdr!r}, klucz={usb_algo.key_for(hdr)!r}"})

    # 5. firmware-like pliki, ktore NIE sa wgrywane przez standardowa sciezke USB SP6100.EXE
    add(os.path.join(bin_dir, "initbin.bin"), "other_initbin_not_uploaded.bin",
        "nieuzywany przez SP6100.EXE (TestSP/TTLTest/CopyCF)", "")
    add(os.path.join(bin_dir, "loader_.bin"), "other_loader__not_uploaded_usb.bin",
        "CF-card path / nie USB", "loader_.bin występuje w kodzie kopiowania na kartę CF")

    manifest = {
        "release": rel,
        "windows_exe": os.path.relpath(exe_path, rel),
        "upload_order": [
            "1) 01_loader.bin: cmd 0x0d addr=0x20200000 len=0xf800 (padding zerami)",
            "2) 02_resource180_basefw.bin: cmd 0x0d addr=0x20000000 len=0x2fa00 (padding zerami)",
            "3) 03_pin_GENERAL~.BIN: cmd 2 (header <2,0,0x20000,0x400>) + dane 0x133a4 na PIPE00",
            "4) 04_algo_SYSCLK_stock.usb (po deszyfracji): cmd 0x0d addr=0x20000000 len=0x2fa00",
        ],
        "files": items,
    }
    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    with open(os.path.join(out, "MANIFEST.md"), "w") as f:
        f.write("# Firmware wgrywany przez windowsowy SP6100.EXE\n\n")
        f.write("Źródło: `%s`\n\n" % os.path.relpath(rel, os.getcwd()))
        f.write("Kolejność wysyłki przez USB:\n\n")
        for line in manifest["upload_order"]:
            f.write("- %s\n" % line)
        f.write("\n| plik | rozmiar | SHA-256 | rola |\n|---|---:|---|---|\n")
        for it in items:
            f.write("| `%s` | %d | `%s` | %s |\n" % (it["file"], it["size"], it["sha256"], it["role"]))
        f.write("\nUwagi:\n")
        for it in items:
            if it["note"]:
                f.write("- `%s`: %s\n" % (it["file"], it["note"]))

    print("zapisano:", out)
    for it in items:
        print(f"  {it['file']:42s} {it['size']:7d} B  {it['sha256'][:16]}…")
    print("manifest:", os.path.join(out, "manifest.json"))


if __name__ == "__main__":
    main()
