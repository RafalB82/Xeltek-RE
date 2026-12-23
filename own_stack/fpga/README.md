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
`/home/rafal/.wine-ise` (win32). Pełny build:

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

## Build natywnym Linux ISE 10.1 (2026-12-21)

W archiwum `/home/rafal/xeltek/ISE_DS.tar` (6,0 GB, `ISE_DS/`) jest pełne
**ISE Design Suite 10.1** z instalatorem Linux i Windows. Zainstalowano je
natywnie na Debianie (bez Wine):

- media rozpakowane do `/home/rafal/ise101_dvd/ISE_DS`,
  instalacja do `/home/rafal/ise101_inst` (8,7 GB; ISE w
  `/home/rafal/ise101_inst/ISE`, `settings32.sh`);
- instalator Linux `bin/lin/_setup -batch` z rejestracją
  `registration_id=11LTAJ5ZJK3PXTUBMF0C0J6C4` (publiczny pełny ID);
  wymagał 32-bitowych bibliotek: `libice6:i386`, `libsm6:i386`,
  `libuuid1:i386`, `libxcursor1:i386`, `libxft2:i386`, `libxrandr2:i386`;
- ISE 10.1 Linux jest 32-bitowe; `xst/ngdbuild/map/par/bitgen` działają
  natywnie po `source /home/rafal/ise101_inst/ISE/settings32.sh`.

Skrypt: `/home/rafal/xeltek/own_stack/fpga/build_ise101.sh`
(`ISE_SETTINGS`, `BUILD_DIR` można nadpisać). **Nie modyfikuje** `xeltek.v`
ani `xeltek.ucf` — ISE 10.1 przyjmuje oryginalne `inout` na portach
wyjściowych i indeksy UCF `[n]` bez żadnych obejść. Wyniki w `ise101/`:

| Plik | Rozmiar | SHA-256 |
|---|---|---|
| `OWN_FPGA_XC2S50E_ISE101.BIN` (format Xeltek, bity odwrócone) | 78 756 B | `9cc4f10aff05d129f8772de28fb64a14534b7170522704e12cd535cdb170b7be` |
| `xeltek_xc2s50e_standard.bin` (surowe `.bin`) | 78 756 B | `0e0302e91276398c374adcfb146ea4e66a25903cfddec508ac00db7970705db9` |
| `xeltek_xc2s50e.bit` | 78 828 B | — |
| `xeltek.syr`, `xeltek_map.map`, `xeltek.par` | raporty | — |

Wynik: 0 błędów, routing kompletny, DRC bitgen 0 błędów/ostrzeżeń,
39 slice FF + 23 IOB FF, 64 IOB, 1 GCLK; 27 LUT (Linux Map K.31) oraz tylko
znane ostrzeżenie `Xst:29` (brak optimization effort). **Bitstream
zweryfikowany na żywo 2026-12-23:** `cmd 2` → status 3, `INIT=1 DONE=1`
(124,8 ms), rejestry `0x30000010..16` działają (log
`../live/pinout/ise101_test.log`). Różni się hashem od zweryfikowanego
`OWN_FPGA_XC2S50E.BIN` z 6.3i (`c87e52cc…`); oba są poprawne dla XC2S50E.
UWAGA: Linux Map K.31 to inny build niż oryginalny Windows Map K.39 z
`research/sded5-fpga`, więc bitstream nie musi być identyczny z oryginalnym
buildem Windows 10.1.

## Test pinoutu 48 linii (2026-12-23)

Podkatalog `pinout/` zawiera `xeltek_probe` (skan 152 wejść FT256), `xeltek_test48`
(48 linii gniazda SP611S, banki 3×16 z OE/OUT/IN), mapę fizycznych pinów DIP-48
oraz opis aliasowania D14 na EBI. Szczegóły: [`pinout/README.md`](pinout/README.md).
