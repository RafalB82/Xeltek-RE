#!/usr/bin/env python3
"""In-circuit programmer for the SP611S AT45DB161E boot flash (528 B/page).

Requires our own_stack built with -DSPI_ENABLE_WRITE (cmd 0x30 subcmd 2 adds
AT45DB161E Buffer 1 page program 0x84 + Buffer 1 -> Main Memory page program
with built-in erase 0x83 + 0xD7 RDY/EPE poll; OTP commands are never issued).

Safety order: Stage 2 pages (8..42) are written and verified BEFORE Stage 1
pages (0..7), so an interruption leaves the boot ROM able to fall back to
SAM-BA USB (or lets us re-run this tool) instead of bricking Stage 1.
"""
import argparse
import hashlib
import struct
import sys
import time

from spi_flash_dump import FlashDumper, CMD_FLASH, EP1O, EP1I, EP2O, EP2I

PAGE = 528
PAGES_TOTAL = 4096
STAGE2_START_PAGE = 8   # 0x1080 / 528


def page_prefix(page):
    """0xD2 Main Memory Page Read: 2 dummy + 12 page addr (PA) + 10 dummy bits."""
    return [0xD2, (page >> 6) & 0xFF, (page << 2) & 0xFF, 0x00, 0, 0, 0, 0]


def read_page(d, page, port=0, pin=3, mode=0, scbr=32):
    data, err = d.spi_xfer(page_prefix(page), PAGE,
                           cs_port=port, cs_pin=pin, scbr=scbr, mode=mode)
    if data is None:
        raise RuntimeError(f"read page {page} failed (extra={err})")
    return data


def program_page(d, page, data528, port=0, pin=3):
    if len(data528) != PAGE:
        raise ValueError("page data must be 528 B")
    pkt = struct.pack("<HBBII", CMD_FLASH, 2, 0, page, 0)
    d.wr(EP1O, pkt, timeout=5000)
    payload = data528 + b"\x00" * (1024 - PAGE)
    d.wr(EP2O, payload[:512], timeout=10000)
    d.wr(EP2O, payload[512:1024], timeout=10000)
    st = d.rd_exact(EP1I, 64, timeout=30000)
    if st[0] != 3:
        extra = st[2] | (st[3] << 8)
        raise RuntimeError(f"program page {page} failed: status={st[0]:#x} extra={extra}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/tmp/sp611probe")
    ap.add_argument("--fw", required=True, help="own_stack fw.bin built with -DSPI_ENABLE_WRITE")
    ap.add_argument("--image", required=True, help="full 2,162,688 B boot flash image")
    ap.add_argument("--stock", default=None, help="stock backup for pre-check (first pages)")
    ap.add_argument("--force", action="store_true", help="skip stock pre-check")
    ap.add_argument("--no-boot", action="store_true", help="reuse already loaded write-enabled own_stack")
    args = ap.parse_args()

    img = open(args.image, "rb").read()
    if len(img) != PAGE * PAGES_TOTAL:
        sys.exit(f"bad image size {len(img)} (expected {PAGE * PAGES_TOTAL})")
    vec6 = struct.unpack_from("<I", img, 0x14)[0]
    n_pages = (STAGE2_START_PAGE * PAGE + vec6 + 0x2100 + PAGE - 1) // PAGE
    # Recompute exact last page from non-0xFF content
    last = len(img) - 1
    while last >= 0 and img[last] == 0xFF:
        last -= 1
    n_pages = last // PAGE + 1
    print(f"Image: {args.image} ({len(img)} B), used pages 0..{n_pages - 1}, Stage1={vec6} B", flush=True)

    d = FlashDumper(args.root, args.fw)
    if not args.no_boot:
        d.boot_own_stack()
    else:
        d.wr(EP1O, struct.pack("<H", 7), timeout=3000)
        st = d.rd_exact(EP1I, 64, timeout=5000)
        print(f"cmd 7 (reuse own_stack): {st[:8].hex()}", flush=True)
        if st[0] != 1:
            sys.exit("own_stack not responding — perform a clean power cycle and rerun")

    jid, _ = d.spi_xfer([0x9F], 8, cs_port=0, cs_pin=3, scbr=32, mode=0)
    if jid is None or not jid.startswith(b"\x1f\x26"):
        sys.exit(f"JEDEC mismatch on PA3: {jid.hex() if jid else 'None'}")
    st, _ = d.spi_xfer([0xD7], 2, cs_port=0, cs_pin=3, scbr=32, mode=0)
    print(f"JEDEC={jid.hex()} status={st.hex()}", flush=True)
    if st is None or not (st[0] & 0x80) or (st[0] & 0x02) or (st[0] & 0x01):
        sys.exit("DataFlash not ready, sector-protected or not in 528 B mode — abort")
    if len(st) > 1 and (st[1] & 0x20):
        sys.exit("DataFlash EPE error bit set — abort")

    if args.stock and not args.force:
        stock = open(args.stock, "rb").read()
        mismatch = []
        for page in range(n_pages):
            if read_page(d, page) != stock[page * PAGE:(page + 1) * PAGE]:
                mismatch.append(page)
        if mismatch:
            sys.exit(f"Stock pre-check failed on pages {mismatch[:10]} — abort (use --force only if intentional)")
        print(f"Stock pre-check OK (pages 0..{n_pages - 1} match backup)", flush=True)

    # Stage 2 first (pages 8..n_pages-1), then Stage 1 (pages 0..7)
    order = list(range(STAGE2_START_PAGE, n_pages)) + list(range(0, min(STAGE2_START_PAGE, n_pages)))
    t0 = time.monotonic()
    for page in order:
        want = img[page * PAGE:(page + 1) * PAGE]
        program_page(d, page, want)
        got = read_page(d, page)
        if got != want:
            sys.exit(f"VERIFY FAILED on page {page} — STOP (do not power-cycle)")
        if page % 8 == 0 or page == order[-1]:
            print(f"  programmed+verified page {page:3d}/{n_pages - 1} ({time.monotonic() - t0:.1f} s)", flush=True)

    # Final full readback verification of every used page
    hdr = bytearray(b"\xFF" * (n_pages * PAGE))
    for page in range(n_pages):
        hdr[page * PAGE:(page + 1) * PAGE] = read_page(d, page)
    sha = hashlib.sha256(hdr).hexdigest()
    want_sha = hashlib.sha256(img[:n_pages * PAGE]).hexdigest()
    print(f"FINAL VERIFY: {'OK' if sha == want_sha else 'MISMATCH'} ({n_pages} pages, {time.monotonic() - t0:.1f} s)", flush=True)
    print(f"  flash SHA-256: {sha}", flush=True)
    print(f"  image SHA-256: {want_sha}", flush=True)
    if sha != want_sha:
        sys.exit("FINAL VERIFY FAILED — do not power-cycle")


if __name__ == "__main__":
    main()
