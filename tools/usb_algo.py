#!/usr/bin/env python3
"""Obsluga plikow algorytmow .usb z SUPERPRO 610P/611S (wydanie 2026-01-29).

Format .usb (ustalony z SP6100.EXE, FUN_00409cec):
  offset 0x00 : 16 bajtow ASCII hex ("hash code") - naglowek/klucz
  offset 0x10 : obraz ARM (bazowany na 0x20000000), ladowany przez cmd 0xd
                pod adres 0x20000000 (dlugosc 0x2fa00, wyzerowany padding)

Obraz ARM jest czesciowo XOR-owany na dysku, naprzemiennymi blokami 16 B:
  klucz   = MD5("Hash Code(61xx) is " + header16).hexdigest()[:16]  (ASCII)
  region  : offset 0x110, 0x250 (592) blokow, krok 32 B, po 16 B XOR.

Operacja XOR jest szyfrowaniem/deszyfrowaniem (ta sama funkcja).
"""
import argparse
import hashlib
import struct
import sys

HDR_LEN = 16
XOR_START = 0x110
XOR_BLOCKS = 0x250
XOR_STRIDE = 0x20
XOR_BLOCK = 16


def key_for(header16: bytes) -> bytes:
    if len(header16) != HDR_LEN:
        raise ValueError("header musi miec 16 bajtow")
    return hashlib.md5(b"Hash Code(61xx) is " + header16).hexdigest()[:16].encode()


def xor_blocks(buf: bytearray, key: bytes) -> None:
    off = XOR_START
    for _ in range(XOR_BLOCKS):
        for i in range(XOR_BLOCK):
            if off + i < len(buf):
                buf[off + i] ^= key[i]
        off += XOR_STRIDE


def load_usb(path: str):
    data = open(path, "rb").read()
    if len(data) < HDR_LEN + 4:
        raise ValueError("plik za krotki")
    header = data[:HDR_LEN]
    try:
        header.decode("ascii")
    except UnicodeDecodeError:
        pass
    img = bytearray(data[HDR_LEN:])
    xor_blocks(img, key_for(header))
    return header, bytes(img)


def save_usb(path: str, header: bytes, plain_image: bytes):
    img = bytearray(plain_image)
    xor_blocks(img, key_for(header))
    with open(path, "wb") as f:
        f.write(header + img)


def cmd_info(args):
    d = open(args.file, "rb").read()
    hdr, img = load_usb(args.file)
    print(f"plik        : {args.file}")
    print(f"rozmiar     : {len(d)} B (obraz {len(img)} B, 0x{len(img):x})")
    print(f"naglowek    : {hdr.decode('ascii', 'replace')!r}")
    print(f"klucz XOR   : {key_for(hdr).decode()}")
    print(f"pierwsze 16B obrazu: {img[:16].hex(' ')}")
    # prosty test spojnosci: instrukcja ARM na poczatku obrazu
    word0 = struct.unpack_from("<I", img, 0)[0]
    if (word0 & 0x0F000000) == 0x0A000000:
        print("obraz       : ARM branch na starcie (OK)")
    else:
        print(f"obraz       : pierwsze slowo 0x{word0:08x} (nietypowe)")


def cmd_decrypt(args):
    hdr, img = load_usb(args.file)
    open(args.out, "wb").write(img)
    print(f"zapisano {args.out}: {len(img)} B (obraz ARM @0x20000000)")


def cmd_encrypt(args):
    hdr = open(args.header, "rb").read() if args.header else None
    if hdr is None:
        raise SystemExit("podaj --header (16-bajtowy plik naglowka ASCII hex)")
    save_usb(args.out, hdr, open(args.image, "rb").read())
    print(f"zapisano {args.out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("info"); p.add_argument("file"); p.set_defaults(func=cmd_info)
    p = sub.add_parser("decrypt"); p.add_argument("file"); p.add_argument("out"); p.set_defaults(func=cmd_decrypt)
    p = sub.add_parser("encrypt"); p.add_argument("image"); p.add_argument("out")
    p.add_argument("--header", help="16-bajtowy plik naglowka (ASCII hex)")
    p.set_defaults(func=cmd_encrypt)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
