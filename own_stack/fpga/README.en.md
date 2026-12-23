# XC2S50E bitstream — regeneration from `sded5-fpga` materials

**Bilingual document: [English](README.en.md) · [Polski](README.md)**

## Status: DONE (2026-12-19)

Custom XC2S50E bitstream built from `research/sded5-fpga/xeltek.v` +
`xeltek.ucf` and **verified live** on SP611S (High-Speed):

- target: `xc2s50e-6ft256` (Spartan-IIE), ISE 6.3i under Wine
  (`WINEPREFIX=/home/rafal/.wine-ise`, `WINEARCH=win32`, ISE in
  `C:\Xilinx` — on zimaboard `/home/rafal/.wine-ise/drive_c/Xilinx`),
- `OWN_FPGA_XC2S50E.BIN`: **78 756 B**, SHA-256
  `c87e52cc23094798af5657af224a0c4876294c9f9fc2b4453676907bc134d9ed`,
  prefix `FF FF FF FF 55 99 AA 66` (bits reversed in every byte),
- `cmd 2` + `OWN_FPGA_XC2S50E.BIN`: status `03`, `info=0x0013`
  (`INIT=1 DONE=1`, ~125 ms),
- `cmd 1` on `0x30000010..0x30000016`: `addr_reg` write/read
  `0xA55A → 0xA55A`, `0x1234 → 0x1234`; with `enable_reg=1` (bit 7
  `0x30000016`) writes to `0x30000010` are ignored (read still `0x1234`);
  `0x30000014` → `0x0000` (busy bit0=0),
- log: `own_stack/live/own_fpga_xc2s50e_test.log`; test:
  `own_stack/host/test_own_fpga.py`; after the test stock `GENERAL~.BIN`
  was restored.

Artifacts in this directory:
- `OWN_FPGA_XC2S50E.BIN` — Xeltek format (bits reversed), for `cmd 2`,
- `xeltek_xc2s50e_standard.bin` — raw `.bin` from bitgen (78 756 B, prefix
  `FF FF FF FF AA 99 55 66`, SHA-256
  `16bfe4e2ccfc76d15c855bb16d9df669c34264ba5e67fa5083cdad278d85f394`),
- `xeltek_xc2s50e.bit` — `.bit` file with header (78 828 B),
- `build_ise63.sh` — reproducible build (hash of `OWN_FPGA_XC2S50E.BIN` is
  deterministic).

## Historical problem

`research/sded5-fpga/sded5.mcs` (69 900 B) is an **XC2S50** bitstream (559 200
bits), while the SP611S/6100 board has an **XC2S50E** (630 048 bits = 78 756 B).
`Xeltek.ipf` in the repository has an `xc2s50` entry; `xeltek_summary.html` says
`xc2s50e-6ft256`; the Habr article says 78 756 B. On the XC2S50E board `sded5.mcs`
gave `DONE=0` (test: `own_stack/live/own_stack_test.log`).

## Build (ISE 6.3i under Wine)

ISE 6.3i (Windows, archive.org) installed in the prefix
`/home/rafal/.wine-ise` (win32); ISE 10.1 is unavailable without an AMD account.
Full build:

```bash
/home/rafal/xeltek/own_stack/fpga/build_ise63.sh
```

Script:
1. copies `xeltek.v`, `xeltek.ucf`, `xeltek.ut` to `C:\build\xc2s50e` in the Wine
   prefix,
2. for XST 6.3i changes output-only port declarations (`SOCKET_ADDR_o`,
   `SOCKET_RSTIN/CE/OE/WE_o_n`, `SOCKET_ID0/LOCK_o_n`) from `inout` to `output` —
   XST 6.3i removed them as "Inout ... is assigned but never used"; electrically
   they are still tri-state outputs (assignments with `Z`),
3. for `ngdbuild` 6.3i replaces UCF bus indices `[n]` with `<n>` (`A_i<1>`,
   `D_io<0>`, ...),
4. runs `xst → ngdbuild → map → par → bitgen -f xeltek.ut`,
5. saves `xeltek_xc2s50e_standard.bin` / `.bit` and creates
   `OWN_FPGA_XC2S50E.BIN` by reversing bits in every byte.

Result: `xeltek.bin` is exactly **78 756 B** and starts with
`FF FF FF FF AA 99 55 66`; after mirroring `FF FF FF FF 55 99 AA 66`.

## Native Linux ISE 10.1 build (2026-12-21)

The archive `/home/rafal/xeltek/ISE_DS.tar` (6.0 GB, `ISE_DS/`) contains the
full **ISE Design Suite 10.1** with Linux and Windows installers. It was
installed natively on Debian (no Wine):

- media extracted to `/home/rafal/ise101_dvd/ISE_DS`, installed to
  `/home/rafal/ise101_inst` (8.7 GB; ISE at `/home/rafal/ise101_inst/ISE`,
  `settings32.sh`);
- Linux installer `bin/lin/_setup -batch` with
  `registration_id=11LTAJ5ZJK3PXTUBMF0C0J6C4` (public full-product ID);
  needed 32-bit libraries: `libice6:i386`, `libsm6:i386`, `libuuid1:i386`,
  `libxcursor1:i386`, `libxft2:i386`, `libxrandr2:i386`;
- ISE 10.1 Linux is 32-bit; `xst/ngdbuild/map/par/bitgen` run natively after
  `source /home/rafal/ise101_inst/ISE/settings32.sh`.

Script: `/home/rafal/xeltek/own_stack/fpga/build_ise101.sh`
(`ISE_SETTINGS`, `BUILD_DIR` can be overridden). It **does not modify**
`xeltek.v` or `xeltek.ucf` — ISE 10.1 accepts the original `inout` output
ports and UCF `[n]` indices without workarounds. Outputs in `ise101/`:

| File | Size | SHA-256 |
|---|---|---|
| `OWN_FPGA_XC2S50E_ISE101.BIN` (Xeltek format, bits reversed) | 78 756 B | `9cc4f10aff05d129f8772de28fb64a14534b7170522704e12cd535cdb170b7be` |
| `xeltek_xc2s50e_standard.bin` (raw `.bin`) | 78 756 B | `0e0302e91276398c374adcfb146ea4e66a25903cfddec508ac00db7970705db9` |
| `xeltek_xc2s50e.bit` | 78 828 B | — |
| `xeltek.syr`, `xeltek_map.map`, `xeltek.par` | reports | — |

Result: 0 errors, routing complete, bitgen DRC 0 errors/warnings,
39 slice FFs + 23 IOB FFs, 64 IOBs, 1 GCLK; 27 LUTs (Linux Map K.31) and only
the known `Xst:29` warning (no optimization effort). **Bitstream verified live
2026-12-23:** `cmd 2` → status 3, `INIT=1 DONE=1` (124.8 ms), registers
`0x30000010..16` work (log `../live/pinout/ise101_test.log`). It differs in
hash from the verified 6.3i `OWN_FPGA_XC2S50E.BIN` (`c87e52cc…`); both are
valid for XC2S50E. NOTE: Linux Map K.31 is a different build from the original
Windows Map K.39 in `research/sded5-fpga`, so the bitstream need not be
identical to the original Windows 10.1 build.

## 48-line socket pinout test (2026-12-23)

The `pinout/` subdirectory contains `xeltek_probe` (152 FT256 input scan),
`xeltek_test48` (48 SP611S socket lines, 3×16 banks with OE/OUT/IN), the DIP-48
physical pin map and the D14/EBI aliasing notes. Details:
[`pinout/README.en.md`](pinout/README.en.md).
