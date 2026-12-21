# XC2S50E bitstream — regeneracja z materiałów `sded5-fpga`

**Dokument dwujęzyczny: [Polski](README.md) · [English](README.en.md)**

## Status: ZROBIONE (2026-12-19)

Własny bitstream XC2S50E zbudowany z `research/sded5-fpga/xeltek.v` +
`xeltek.ucf` i **zweryfikowany na żywo** na SP611S (High-Speed):

- target: `xc2s50e-6ft256` (Spartan-IIE), ISE 6.3i pod Wine
  (`WINEPREFIX=/home/rafal/.wine-ise`, `WINEARCH=win32`, ISE w
  `C:\Xilinx` — na zimaboardzie `/home/rafal/.wine-ise/drive_c/Xilinx`),
- `OWN_FPGA_XC2S50E.BIN`: **78 756 B**, SHA-256
  `c87e52cc23094798af5657af224a0c4876294c9f9fc2b4453676907bc134d9ed`,
  początek `FF FF FF FF 55 99 AA 66` (bity odwrócone w każdym bajcie),
- `cmd 2` + `OWN_FPGA_XC2S50E.BIN`: status `03`, `info=0x0013`
  (`INIT=1 DONE=1`, ~125 ms),
- `cmd 1` na `0x30000010..0x30000016`: `addr_reg` zapis/odczyt
  `0xA55A → 0xA55A`, `0x1234 → 0x1234`; przy `enable_reg=1` (bit 7
  `0x30000016`) zapis do `0x30000010` jest ignorowany (odczyt nadal
  `0x1234`); `0x30000014` → `0x0000` (busy bit0=0),
- log: `own_stack/live/own_fpga_xc2s50e_test.log`; test:
  `own_stack/host/test_own_fpga.py`; po teście przywrócono stock
  `GENERAL~.BIN`.

Artefakty w tym katalogu:
- `OWN_FPGA_XC2S50E.BIN` — format Xeltek (bity odwrócone), do `cmd 2`,
- `xeltek_xc2s50e_standard.bin` — surowy `.bin` z bitgen (78 756 B, początek
  `FF FF FF FF AA 99 55 66`, SHA-256
  `16bfe4e2ccfc76d15c855bb16d9df669c34264ba5e67fa5083cdad278d85f394`),
- `xeltek_xc2s50e.bit` — plik `.bit` z nagłówkiem (78 828 B),
- `build_ise63.sh` — odtwarzalny build (hash `OWN_FPGA_XC2S50E.BIN` jest
  deterministyczny).

## Problem historyczny

`research/sded5-fpga/sded5.mcs` (69 900 B) jest bitstreamem **XC2S50** (559 200
bitów), podczas gdy płytka SP611S/6100 ma **XC2S50E** (630 048 bitów = 78 756 B).
`Xeltek.ipf` w repozytorium ma wpis `xc2s50`; `xeltek_summary.html` podaje
`xc2s50e-6ft256`; artykuł Habr podaje 78 756 B. Na płycie XC2S50E `sded5.mcs`
dawał `DONE=0` (test: `own_stack/live/own_stack_test.log`).

## Build (ISE 6.3i pod Wine)

ISE 6.3i (Windows, archive.org) zainstalowane w prefixie
`/home/rafal/.wine-ise` (win32); ISE 10.1 niedostępne bez konta AMD. Pełny
build:

```bash
/home/rafal/xeltek/own_stack/fpga/build_ise63.sh
```

Skrypt:
1. kopiuje `xeltek.v`, `xeltek.ucf`, `xeltek.ut` do
   `C:\build\xc2s50e` w prefixie Wine,
2. dla XST 6.3i zmienia deklaracje portów wyjściowych tylko
   (`SOCKET_ADDR_o`, `SOCKET_RSTIN/CE/OE/WE_o_n`, `SOCKET_ID0/LOCK_o_n`)
   z `inout` na `output` — XST 6.3i usuwał je jako "Inout ... is assigned but
   never used"; elektrycznie to nadal wyjścia trójstanowe (przypisania z `Z`),
3. dla `ngdbuild` 6.3i zamienia indeksy szyn w UCF z `[n]` na `<n>`
   (`A_i<1>`, `D_io<0>`, ...),
4. uruchamia `xst → ngdbuild → map → par → bitgen -f xeltek.ut`,
5. zapisuje `xeltek_xc2s50e_standard.bin` / `.bit` i tworzy
   `OWN_FPGA_XC2S50E.BIN` przez odwrócenie bitów w każdym bajcie.

Wynik: `xeltek.bin` ma dokładnie **78 756 B** i początek
`FF FF FF FF AA 99 55 66`; po mirroringu `FF FF FF FF 55 99 AA 66`.
