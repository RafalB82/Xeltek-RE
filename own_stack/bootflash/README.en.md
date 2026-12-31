# SP611S standalone boot image for AT45DB161E (EN) · [PL](README.md)

Builds a **complete replacement boot flash** for the SP6K MPU board's `AT45DB161E`
(U8, 16-Mbit SPI DataFlash, 528-byte page mode): the AT91SAM9G20 boot ROM loads our
own Stage 1 from DataFlash into internal SRAM, which then loads our `own_stack`
(Stage 2, including the LCD inscriptions and the Axel F melody) into SDRAM and
runs it — **without needing `loader.bin` or a PC to boot**.

## Boot chain

| Step | Where | Size | What it does |
|---|---|---|---|
| ROM | internal 64 KB ROM | — | Reads first 8 words via DataFlash `0x0B`; vector 6 at `0x14` gives Stage 1 size (<16 KiB); loads it into SRAM0, remaps SRAM0 to `0x0`, jumps to `0x0` |
| Stage 1 | `stage1_vectors.S` + `stage1.cpp`, linked @ `0x0` | 1088 B | **early buzzer silence** (`silence_buzzer_early`: writes `7` to `0x30040000` as the very first instruction, before PLL init), PMC/PLL (MCK ≈ 99.2 MHz), SDRAM (2× W9825G6KH-6), SPI0 on `PA0..PA3` / NPCS0, JEDEC check (`1F 26`), then reads Stage 2 via `0x0B` from packed address `0x2000` (page 8) into SDRAM `0x20000000` and jumps there |
| Stage 2 | `../fw` compiled with `-DBOOTFLASH_STANDALONE -DSPI_ENABLE_WRITE`, linked @ `0x20000000` | 18,375 B | `LowLevelInit`, MMU, SMC CS0/CS2 timings, cold-boot ISP1582 (D14) init, LCD 20×4 banner, Axel F melody, USB command loop (`0x30`/`0x31`/`0x32`, etc.) |

### Full image layout (`SP611S_OWN_BOOTFLASH_528.BIN`, 2,162,688 B)
- `0x0000..0x107F` (pages 0–7): Stage 1 + `0xFF` padding; vector 6 (`0x14`) = `1088` (`0x440`).
- `0x1080..0x5846` (pages 8–42): Stage 2 (`18,375` B, pages `0..42` written in-circuit).
- remainder: `0xFF` (erased DataFlash). OTP Security Register is **not** included.

## What appears on power-on
- LCD line 1: `Hacked by RafalB82`
- LCD line 2: `own_stack SP611S`
- LCD line 3: `Axel F: playing...` → `Axel F: OK` (46 segments, 7,113 ms, 220–587 Hz on `SPK1` via `0x30040000` bit `0x08` + TC0)
- LCD line 4: `BOOT: SPI FLASH` (or `USB ID ERROR!` if ISP1582 ID check fails)

## Build
```bash
make -C own_stack/bootflash
```
Outputs `out/own_bootflash/SP611S_OWN_BOOTFLASH_528.BIN` (SHA-256
`828ef43936eac2e91a19f99cea739d0ecfbdde07dfb69e1ce63f24f5082a9ff2`).
The default USB-loaded `own_stack/fw/fw.bin` is unaffected (compiled without
`-DBOOTFLASH_STANDALONE`, byte-identical to PR #7: `7f978578…130b`).

## Programming with XGecu T48
1. Select device **`AT45DB161E[Page528]@SOIC8`**, VCC **3.3 V**.
2. Load `out/own_bootflash/SP611S_OWN_BOOTFLASH_528.BIN` (2,162,688 B).
3. **Do not program the OTP Security Register** (one-time programmable 64 B user area,
   currently `0xFF`; the 64 B factory UID is read-only).
4. Program + verify, then reinstall U8 on `SP6K MPU BOARD` and power-cycle (Rigol CH2 12 V / 1 A).

## In-circuit programming (alternative to T48)

`tools/program_bootflash.py` writes the image over USB from a write-capable
`own_stack` running in SDRAM. Build it as a separate target so the default
`own_stack/fw/fw.bin` stays read-only and unchanged:

```bash
make -C own_stack/fw fw_write.bin
sudo env PYTHONPATH=/tmp/sp611probe/pylib python3 tools/program_bootflash.py \
  --root /tmp/sp611probe \
  --fw own_stack/fw/fw_write.bin \
  --image out/own_bootflash/SP611S_OWN_BOOTFLASH_528.BIN \
  --stock /home/rafal/xeltek_dumps/AT45DB161_sp611s_bootflash.bin
```

The script first probes `cmd 0x30` subcmd 2 (out-of-range page) to reject a
read-only firmware, then checks JEDEC `1F 26`, status (ready, unprotected,
528-byte mode), optional stock-page pre-check, and writes Stage 2 pages before
Stage 1 pages. Every page is read back with `0xD2` and the final SHA-256 covers
all written pages. Only pages containing image data (`0..n_pages-1`) are
programmed; the remaining pages are left unchanged.

### Updating a booted standalone image without T48 (self-update over USB)

This standalone Stage 2 is built with `SPI_ENABLE_WRITE` (`cmd 0x30` subcmd 2).
If it boots and enumerates USB with working commands, subsequent boot-flash
images can be written **directly to the running Stage 2 over USB** (no
`loader.bin` upload, no stock pre-check since pages are not stock anymore):

```bash
sudo env PYTHONPATH=/tmp/sp611probe/pylib python3 tools/program_bootflash.py \
  --no-boot --force --root /tmp/sp611probe \
  --fw own_stack/fw/fw_write.bin \
  --image /path/to/next_SP611S_OWN_BOOTFLASH_528.BIN
```
If a future test image breaks USB completely, recover once with T48 (stock or the
new image directly in U8).

## Status and recovery warning
- **Verified on live hardware (SP611S, 2026-12-31):**
  - **USB** — clean High-Speed enumeration (60 B descriptor, no `-61`/`-71`); `cmd 7` and the write-capable probe work,
  - **LCD** — drawing correct (`Hacked by RafalB82` / `own_stack SP611S` / Axel F status),
  - **sound** — the Axel F melody plays in full,
  - **write/self-update** — new images flashed in-circuit over USB without T48
    (`program_bootflash.py --no-boot --force`, `FINAL VERIFY OK`).
  - Also confirmed: reproducible SHA-256, vector format, Stage 1 size < 16 KiB,
    JEDEC/packed address mapping, no regression in `own_stack/fw/fw.bin`.
- If the image does not boot or USB does not enumerate, the boot ROM will **not** fall
  back to SAM-BA (it finds a valid DataFlash image), so recovery requires erasing or
  reprogramming U8 externally with T48 (desolder / SOIC-8 adapter). Keep a copy of the
  original stock dump before programming.
