#!/usr/bin/env python3
"""Rozpakowuje kontenery USB*.DAT z instalatora Xeltek SUPERPRO 610P/611S.

Format wpisu (po 4-bajtowym naglowku kontenera):
  nazwa_pliku + b'\\0' | u32 rozmiar_z_paddingiem | u32 nieznane (CRC/hash?)
  | dane pliku + zerowy padding do rozmiar_size
"""
import os
import struct
import sys


def unpack(dat_path, out_dir):
    data = open(dat_path, "rb").read()
    pos = 4
    n = 0
    while pos < len(data):
        end = data.find(b"\0", pos, pos + 256)
        if end < 0:
            raise ValueError(f"brak nazwy pliku pod offsetem {pos:#x}")
        name = data[pos:end].decode("latin1")
        padded_len, _meta = struct.unpack_from("<II", data, end + 1)
        d0 = end + 9
        blob = data[d0:d0 + padded_len]
        op = os.path.join(out_dir, name)
        os.makedirs(os.path.dirname(op) or out_dir, exist_ok=True)
        with open(op, "wb") as f:
            f.write(blob)
        pos = d0 + padded_len
        n += 1
    return n


def main():
    if len(sys.argv) != 2:
        print(f"uzycie: {sys.argv[0]} <katalog_wydania_z_USB*.ZIP/DAT> [katalog_wyjsciowy]")
        sys.exit(1)
    src = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(src, "unpacked")
    for comp in ["USBBIN", "USBLIB", "USBALGO6", "USBALGO7", "USBALGO8"]:
        dat = os.path.join(src, comp + ".DAT")
        if not os.path.exists(dat):
            print(f"pomijam {comp} (brak {dat})")
            continue
        count = unpack(dat, os.path.join(out, comp))
        print(f"{comp}: {count} plikow -> {os.path.join(out, comp)}")


if __name__ == "__main__":
    main()
