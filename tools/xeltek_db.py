#!/usr/bin/env python3
"""Parser bazy urzadzen SUPERPRO 610P/611S: device.wrz + *.wls (TLV).

Ustalony z SP6100.EXE:
  FUN_004126b1 - indeksowanie: device.wrz -> (offset w .wls, kategoria)
  FUN_004161ff - dekodowanie 13-bajtowego rekordu w device.wrz
  FUN_00412d06 - parser TLV (2-bajtowa dlugosc w .wls, potem strumien tagow)

device.wrz:
  u32 n_manufacturers
  dla kazdego producenta:
    u8 len + nazwa
    u32 n_devices
    dla kazdego urzadzenia:
      u8 len + nazwa
      13 bajtow:
        u32 enc_offset
        u8  kategoria (0=EPROM,1=BPROM,2=DSRAM,3=PAD,4=MIC)
        u16 field_a
        u16 field_b
        u8[4] salt/key
      offset = enc_offset XOR MD5("TMD " + salt)[1:5]  (little-endian)

Plik .wls (EPROM/BPROM/DSRAM/PAD/MIC.wls):
  seria rekordow: u16 length + payload[length] (TLV)
  offset z device.wrz wskazuje na u16 length.

TLV w .wls: tag (1B) + dane; czesc tagow ma dodatkowy bajt dlugosci.
"""
import argparse
import hashlib
import os
import struct
import sys

CATEGORIES = ["EPROM", "BPROM", "DSRAM", "PAD", "MIC"]

TAG_INFO = {
    0x01: ("len+bytes", "aux blob A (do param_2 parsera)"),
    0x03: ("len+bytes", "aux blob B (do param_3 parsera)"),
    0x05: ("len+bytes", "u8 len + bytes -> dev+0xb0"),
    0x06: ("u16", "pin count A -> dev+0x60"),
    0x07: ("u16", "pin count B -> dev+0x62"),
    0x08: ("u16", "-> dev+0x64"),
    0x09: ("8 bytes", "nazwa algorytmu (.usb) -> dev+0x66"),
    0x0b: ("u8", "-> dev+0xcd"),
    0x0c: ("u8", "-> dev+0xce"),
    0x0d: ("u8", "selektor ukladu (1/2/4/8/16) -> dev+0x71"),
    0x0e: ("8 bytes", "nazwa pliku pin-driver .BIN -> dev+0x72"),
    0x0f: ("8 bytes", "pin-driver .BIN -> dev+0x994"),
    0x10: ("u8", "flaga strefy -> dev+0xd0+zone*0x5c"),
    0x11: ("u8", "flaga strefy -> dev+0xcf+zone*0x5c"),
    0x12: ("u8", "-> dev+0x7b"),
    0x13: ("len+bytes", "maska pinow (grupy 2/0, reszta 1) -> dev+0x36c"),
    0x14: ("8 bytes", "-> dev+0x360, ustawia +0x6f='1'"),
    0x15: ("4 bytes", "-> dev+0x368, ustawia +0x70='1'"),
    0x16: ("len+str", "napis -> dev+0xf59"),
    0x17: ("8 bytes", "-> dev+0x3fc (+0x404=0)"),
    0x18: ("8 bytes", "-> dev+0x7c"),
    0x19: ("4 ASCII hex", "ID/checksum 1 -> dev+0x84"),
    0x1a: ("4 ASCII hex", "ID/checksum 2 -> dev+0x88"),
    0x1c: ("9 bytes", "pominiete/reserved"),
    0x1d: ("8 bytes", "-> dev+0x8c"),
    0x1e: ("u8", "-> dev+0x930"),
    0x1f: ("len+digits", "cyfry-0 -> dev+0x81c, count dev+0x818"),
    0x20: ("u16+bytes", "blok binarny parsowany FUN_0040b4e3"),
    0x21: ("8 bytes", "pin-driver .BIN -> dev+0x99d"),
    0x22: ("8 bytes", "pin-driver .BIN -> dev+0x9a6"),
    0x23: ("8 bytes", "pin-driver .BIN -> dev+0x9af"),
    0x24: ("len+str", "tekst dzielony '/' -> dev+0xbe0 / dev+0xbf9"),
    0x25: ("u8", "-> dev+0xc12"),
    0x26: ("u8", "-> dev+0xc28"),
    0x27: ("len+bytes", "maska pinow (jak 0x13)"),
    0x28: ("len+str", "-> dev+0xc2c"),
    0x29: ("len+str", "-> dev+0xc4d"),
    0x2a: ("len+str", "-> dev+0xc6e"),
    0x2b: ("len+str", "-> dev+0xc8f"),
    0x2c: ("len+str", "-> dev+0xd00"),
    0x2d: ("len+str", "strefa 0: parsowane FUN_0040b2cd -> dev+0x94"),
    0x2e: ("len+str", "strefa 1: -> dev+0xf0"),
    0x2f: ("len+str", "strefa 2: -> dev+0x14c"),
    0x30: ("len+str", "napis -> dev+0xf9b"),
    0x31: ("len+str", "napis -> dev+0xf7a"),
}


def dec_wrz_record(raw: bytes):
    if len(raw) != 13:
        raise ValueError("rekord device.wrz musi miec 13 bajtow")
    enc = raw[0:4]
    cat = raw[4]
    field_a, field_b = struct.unpack_from("<HH", raw, 5)
    salt = raw[9:13]
    h = hashlib.md5(b"TMD " + salt).digest()
    off = struct.unpack("<I", bytes(x ^ y for x, y in zip(enc, h[1:5])))[0]
    return off, cat, field_a, field_b


def parse_wrz(path: str):
    d = open(path, "rb").read()
    pos = 0
    nman = struct.unpack_from("<I", d, pos)[0]
    pos += 4
    out = []
    for _ in range(nman):
        ln = d[pos]
        manu = d[pos + 1:pos + 1 + ln].decode("latin1")
        pos += 1 + ln
        ndev = struct.unpack_from("<I", d, pos)[0]
        pos += 4
        for _ in range(ndev):
            ln = d[pos]
            dev = d[pos + 1:pos + 1 + ln].decode("latin1")
            pos += 1 + ln
            raw = d[pos:pos + 13]
            pos += 13
            off, cat, fa, fb = dec_wrz_record(raw)
            out.append(dict(manufacturer=manu, device=dev, offset=off, category=cat,
                            field_a=fa, field_b=fb, salt=raw[9:13].hex()))
    if pos != len(d):
        raise ValueError(f"device.wrz: zostalo {len(d)-pos} bajtow")
    return out


def parse_tlv(payload: bytes):
    tags = []
    p = 0
    while p < len(payload):
        tag = payload[p]
        p += 1
        if tag in (0x01, 0x03, 0x05, 0x13, 0x16, 0x1f, 0x27, 0x28, 0x29, 0x2a, 0x2b, 0x2c, 0x2d, 0x2e, 0x2f, 0x30, 0x31):
            ln = payload[p]
            p += 1
            val = payload[p:p + ln]
            p += ln
        elif tag in (0x06, 0x07, 0x08):
            val = payload[p:p + 2]; p += 2
        elif tag == 0x1c:
            val = payload[p:p + 9]; p += 9
        elif tag == 0x20:
            ln = struct.unpack_from("<H", payload, p)[0]
            p += 2
            val = payload[p:p + ln]; p += ln
        elif tag in (0x09, 0x0e, 0x0f, 0x14, 0x17, 0x18, 0x1d, 0x21, 0x22, 0x23):
            val = payload[p:p + 8]; p += 8
        elif tag in (0x0b, 0x0c, 0x0d, 0x10, 0x11, 0x12, 0x1e, 0x25, 0x26):
            val = payload[p:p + 1]; p += 1
        elif tag in (0x15, 0x19, 0x1a):
            val = payload[p:p + 4]; p += 4
        else:
            raise ValueError(f"nieznany tag 0x{tag:02x} na offsecie {p-1}")
        tags.append((tag, val))
    return tags


def wls_record(wls_dir: str, category: int, offset: int):
    path = os.path.join(wls_dir, CATEGORIES[category].lower() + ".wls")
    if not os.path.exists(path):
        path = os.path.join(wls_dir, CATEGORIES[category].upper() + ".WLS")
    with open(path, "rb") as f:
        f.seek(offset)
        ln = struct.unpack("<H", f.read(2))[0]
        payload = f.read(ln)
    return payload


def fmt_val(tag, val):
    if tag in (0x09, 0x0e, 0x0f, 0x21, 0x22, 0x23):
        return val.rstrip(b"\0").decode("latin1", "replace")
    if tag in (0x16, 0x24, 0x28, 0x29, 0x2a, 0x2b, 0x2c, 0x2d, 0x2e, 0x2f, 0x30, 0x31):
        return repr(val.decode("latin1", "replace"))
    if tag in (0x19, 0x1a):
        return val.decode("latin1", "replace")
    if tag in (0x06, 0x07, 0x08):
        return str(struct.unpack("<H", val)[0])
    if tag in (0x0b, 0x0c, 0x0d, 0x10, 0x11, 0x12, 0x1e, 0x25, 0x26):
        return f"0x{val[0]:02x}"
    if len(val) <= 16:
        return val.hex() + " (" + repr(val) + ")"
    return val[:16].hex() + f"... ({len(val)} B)"


def find_devices(entries, query):
    q = query.lower()
    return [e for e in entries if q in (e["manufacturer"] + "," + e["device"]).lower()]


def cmd_show(args):
    entries = parse_wrz(os.path.join(args.lib, "device.wrz"))
    matches = find_devices(entries, args.query)
    if not matches:
        raise SystemExit("nie znaleziono")
    for e in matches[: args.limit]:
        print(f"=== {e['manufacturer']},{e['device']}  cat={CATEGORIES[e['category']]} offset=0x{e['offset']:x}")
        payload = wls_record(args.lib, e["category"], e["offset"])
        print(f"    TLVE payload: {len(payload)} B")
        for tag, val in parse_tlv(payload):
            desc = TAG_INFO.get(tag, ("?", "?"))[1]
            extra = ""
            if tag in (0x0d, 0x10, 0x11, 0x12, 0x1e, 0x25, 0x26):
                extra = fmt_val(tag, val)
            elif tag in (0x06, 0x07, 0x08):
                extra = fmt_val(tag, val)
            else:
                extra = fmt_val(tag, val)
            print(f"    tag 0x{tag:02x} [{desc}]: {extra}")


def cmd_list(args):
    entries = parse_wrz(os.path.join(args.lib, "device.wrz"))
    matches = find_devices(entries, args.query) if args.query else entries
    for e in matches[: args.limit]:
        print(f"{CATEGORIES[e['category']]:5s} {e['offset']:8d} {e['manufacturer']},{e['device']}")
    print(f"-- {len(matches)} pozycji (lacznie {len(entries)})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("show"); p.add_argument("lib", help="katalog unpacked/USBLIB")
    p.add_argument("query"); p.add_argument("--limit", type=int, default=3)
    p.set_defaults(func=cmd_show)
    p = sub.add_parser("list"); p.add_argument("lib"); p.add_argument("query", nargs="?")
    p.add_argument("--limit", type=int, default=30)
    p.set_defaults(func=cmd_list)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
