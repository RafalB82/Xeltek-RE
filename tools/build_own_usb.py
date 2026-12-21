#!/usr/bin/env python3
"""Buduje własny obraz urzadzenia .usb na bazie stockowego algorytmu.

Domyślnie bierze ALGO8/SYSCLK.usb, podmienia token "TEST" (zwracany przez
cmd 0x0f) na własny, nadaje nowy 16-bajtowy naglowek ASCII-hex i ponownie
szyfruje region XOR zgodnie z SP6100.EXE. Wynik jest pelnoprawnym plikiem .usb
(16 B naglowka + zaszyfrowany obraz ARM).
"""
import argparse
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import usb_algo  # noqa: E402

DEFAULT_HEADER = b"5a17c0de20261219"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default="nsp61x_2026-01-29/unpacked/USBALGO8/SYSCLK.usb")
    ap.add_argument("--out-dir", default="out/own_usb")
    ap.add_argument("--name", default="OWN_ALGO")
    ap.add_argument("--token", default="OWN!", help="nowy token w tabeli cmd0x0f (1..4 znaki ASCII)")
    ap.add_argument("--header", default=DEFAULT_HEADER.decode(), help="nowy 16-znakowy naglowek ASCII-hex")
    args = ap.parse_args()

    token = args.token.encode("ascii")
    if not (1 <= len(token) <= 4):
        raise SystemExit("--token musi miec 1..4 znaki ASCII (musi zmiescic sie w 'TEST\\0')")
    header = args.header.encode("ascii")
    if len(header) != 16 or not re.fullmatch(rb"[0-9a-fA-F]{16}", header):
        raise SystemExit("--header musi miec dokladnie 16 znakow ASCII hex")

    base = os.path.abspath(args.base)
    with open(base, "rb") as f:
        raw = f.read()
    orig_header = raw[:16]
    _, plain = usb_algo.load_usb(base)

    # "TEST\0" występuje w obrazie SYSCLK raz; nowy token + terminator + zero-pad do 5 B
    needle = b"TEST\x00"
    count = plain.count(needle)
    if count != 1:
        raise SystemExit(f"oczekiwano dokladnie jednego 'TEST\\0' w obrazie, jest {count}")
    patched = bytearray(plain)
    off = plain.find(needle)
    repl = token.ljust(4, b"\x00") + b"\x00"
    patched[off:off + 5] = repl
    patched = bytes(patched)

    out_dir = os.path.abspath(args.out_dir)
    os.makedirs(out_dir, exist_ok=True)
    usb_path = os.path.join(out_dir, args.name + ".usb")
    dec_path = os.path.join(out_dir, args.name + ".decrypted.bin")
    pad_path = os.path.join(out_dir, args.name + ".padded_2fa00.bin")

    usb_algo.save_usb(usb_path, header, patched)
    with open(dec_path, "wb") as f:
        f.write(patched)
    padded = patched + b"\x00" * (0x2fa00 - len(patched))
    with open(pad_path, "wb") as f:
        f.write(padded)

    # Weryfikacja round-trip: plik .usb musi deszyfrowac sie do patched
    hdr2, back = usb_algo.load_usb(usb_path)
    assert hdr2 == header and back == patched, "round-trip .usb nie zgadza sie"
    assert token + b"\x00" in back[off:off + 5]

    meta = {
        "base": os.path.relpath(base, os.getcwd()),
        "original_header": orig_header.decode("ascii", "replace"),
        "new_header": header.decode("ascii"),
        "xor_key": usb_algo.key_for(header).decode("ascii"),
        "patch_offset": off,
        "patch_addr": 0x20000000 + off,
        "patch_addr_hex": hex(0x20000000 + off),
        "old_token": "TEST",
        "new_token": args.token,
        "image_len": len(patched),
        "usb_file_size": os.path.getsize(usb_path),
        "sha256_usb": hashlib.sha256(open(usb_path, "rb").read()).hexdigest(),
        "sha256_dec": hashlib.sha256(patched).hexdigest(),
        "sha256_padded": hashlib.sha256(padded).hexdigest(),
    }
    with open(os.path.join(out_dir, args.name + ".manifest.json"), "w") as f:
        json.dump(meta, f, indent=2)
    with open(os.path.join(out_dir, args.name + ".README.md"), "w") as f:
        f.write(f"# {args.name} — własny obraz .usb\n\n")
        f.write(f"- baza: `{meta['base']}`\n")
        f.write(f"- nagłówek: `{meta['new_header']}` (oryg. `{meta['original_header']}`)\n")
        f.write(f"- klucz XOR: `{meta['xor_key']}`\n")
        f.write(f"- podmiana tokenu: `{meta['old_token']}` -> `{meta['new_token']}` @ `{meta['patch_addr']:#x}` (off `{off:#x}`)\n")
        f.write(f"- rozmiar obrazu: `{len(patched):#x}`, plik .usb: `{meta['usb_file_size']}` B\n")
        f.write(f"- SHA-256 `.usb`: `{meta['sha256_usb']}`\n")
        f.write("\nPliki:\n")
        f.write(f"- `{args.name}.usb` — plik do wrzucenia do katalogu `algoN/` (16 B nagłówka + XOR)\n")
        f.write(f"- `{args.name}.decrypted.bin` — odszyfrowany obraz ARM @0x20000000\n")
        f.write(f"- `{args.name}.padded_2fa00.bin` — obraz dopełniony zerami do 0x2fa00 (do bezpośredniego `cmd 0x0d`)\n")

    print(f"zapisano: {usb_path} ({os.path.getsize(usb_path)} B)")
    print(f"  header={header.decode()} key={usb_algo.key_for(header).decode()}")
    print(f"  token '{args.token}' @ {0x20000000 + off:#x} (file off {off:#x})")
    print(f"  sha256(.usb)={meta['sha256_usb']}")
    print(f"  round-trip OK, image_len={len(patched):#x}, padded={len(padded):#x}")


if __name__ == "__main__":
    main()
