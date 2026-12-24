# Firmware wgrywany przez `SP6100.EXE` i własny obraz `.usb`

**Dokument dwujęzyczny: [Polski](FIRMWARE_I_USB.md) · [English](en/FIRMWARE_AND_USB.md)**

Stan: 2026-12-19, wydanie `nsp61x_2026-01-29`, sprzęt SP611S na USB High-Speed.

## 1. Co dokładnie wysyła windowsowy program

Windowsowy `SP6100.EXE` nie używa sterownika `xeusb5.sys` do ładowania firmware —
wysyła obrazy z poziomu aplikacji przez pipe'y USB (`WriteFile` / `cmd 0x0d`, `cmd 2`).

| # | Źródło w wydaniu | Plik wynikowy | Protokół | Adres / rozmiar |
|---|---|---|---|---|
| 1 | `USBBIN/loader.bin` | `01_loader.bin` | `cmd 0x0d` + dane na PIPE00 | `0x20200000`, `0xf800` po zerowym paddingu |
| 2 | `SP6100.EXE`: `RT_BINARYFILE/180` | `02_resource180_basefw.bin` (runtime `bin\TEMPBIN.bin`) | `cmd 0x0d` + dane | `0x20000000`, `0x2fa00` po paddingu |
| 3 | `USBLIB/GENERAL~.BIN` (lub inny pin-driver) | `03_pin_GENERAL~.BIN` | `cmd 2` + surowe dane | `0x133a4` B (2 zapisy: `0xc000` + `0x73a4`) |
| 4 | `USBALGOx/<algo>.usb` | `04_algo_SYSCLK_stock.usb` + `.decrypted.bin` | po deszyfracji `cmd 0x0d` + dane | `0x20000000`, `0x2fa00` po paddingu |

Wszystkie te pliki są wyekstrahowane w:
`out/windows_upload_2026-01-29/` (opis + SHA-256 w `MANIFEST.md` / `manifest.json`).
Ekstrakcja jest odtwarzalna skryptem:

```bash
python3 tools/extract_windows_firmware.py
```

Uwagi:
- `resource180` (`37680` B) to **bazowy firmware** programatora (pełny obraz ARM
  z dispatcherem komend USB). `SP6100.EXE` zapisuje go do `bin\TEMPBIN.bin`
  i wysyła pod `0x20000000`.
- `loader.bin` (`30064` B) to mały loader ARM pod `0x20200000`.
- `initbin.bin` (`35708` B) i `loader_.bin` (`4472` B) **nie są wysyłane przez
  standardową ścieżkę USB** `SP6100.EXE`; `initbin.bin` używają narzędzia
  TestSP/TTLTest/CopyCF, a `loader_.bin` występuje w kodzie obsługi karty CF.
- `.usb` to **16-bajtowy nagłówek ASCII + obraz ARM poddany XOR** (patrz `docs/ANALIZA.md` §4).
  `SP6100.EXE` sam odszyfrowuje plik i wysyła jawny obraz pod `0x20000000`
  (dopełniony zerami do `0x2fa00`).
- Pin-driver `.BIN` nie jest kodem ARM — to dane konfiguracyjne przekazywane
  przez `cmd 2` / PIPE00 do FPGA.

## 2. Własny obraz `.usb`

Zbudowany został przykładowy, w pełni funkcjonalny własny obraz:
`out/own_usb/OWN_ALGO.usb`.

Baza: `USBALGO8/SYSCLK.usb` (obraz ARM `0x8644` B, nagłówek oryg. `6b206a4616082387`).

Zmiany:
- podmiana tokenu zwracanego przez `cmd 0x0f`: `TEST` → `OWN!`
  (offset obrazu `0x7bdc`, adres ARM `0x20007bdc`, tabela wskaźników tokenów
  pod `0x20008250`),
- nadany nowy 16-znakowy nagłówek ASCII-hex: `5a17c0de20261219`
  (klucz XOR `MD5("Hash Code(61xx) is " + nagłówek).hexdigest()[:16]` =
  `c416b00f0dd03ffc`),
- ponowne zaszyfrowanie regionu XOR zgodnie z formatem `.usb`.

Pliki w `out/own_usb/`:
- `OWN_ALGO.usb` — gotowy plik `.usb` (16 B nagłówka + zaszyfrowany obraz), `34388` B,
  SHA-256 `1cd2a71e8e049ecf0719bc4385994db5f3f51aa33246be517bd2fdb9216d86c8`
- `OWN_ALGO.decrypted.bin` — odszyfrowany obraz ARM (`0x8644` B)
- `OWN_ALGO.padded_2fa00.bin` — obraz dopełniony zerami do `0x2fa00` (do bezpośredniego
  `cmd 0x0d` w testach na żywo)
- `OWN_ALGO.manifest.json` / `OWN_ALGO.README.md` — metadane i suma kontrolna

Build:

```bash
python3 tools/build_own_usb.py \
  --base nsp61x_2026-01-29/unpacked/USBALGO8/SYSCLK.usb \
  --name OWN_ALGO --token 'OWN!' --header 5a17c0de20261219
```

### Test na żywo

Na SP611S (USB High-Speed, `dev.speed == 3`) wykonano:
1. `loader.bin` → `0x20200000`,
2. `OWN_ALGO.padded_2fa00.bin` → `0x20000000` (3× `0xfe00`),
3. `cmd 0x0f` → 512 B: początek `4f 57 4e 21 00 24 00 6f 00 24 00...`
   = `"OWN!\0$\0o\0$\0..."` (zamiast `"TEST\0..."`),
4. status `03`, `cmd 7` → `01` (urządzenie żyje).

Zapis odpowiedzi: `live/cmd0f_own_usb.bin`.
Skrypt testowy: `tools/probe_own_usb.py`.

### Użycie w aktualizacji / wydaniu

- Sam plik `OWN_ALGO.usb` można wrzucić do katalogu `USBALGO6/7/8`
  (lub podmienić istniejący `<algo>.usb`) i wskazać jego nazwę w TLV tag `0x09`
  rekordu urządzenia w `.wls`.
- `SP6100.EXE` odszyfruje plik na podstawie jego 16-bajtowego nagłówka, więc nowy
  nagłówek jest akceptowany bez zmian w EXE.
- Przy pakowaniu z powrotem do kontenerów `USB*.DAT` potrzebne jest odtworzenie
  formatu kontenera (narzędzie `tools/dat_unpack.py` / odwrotna operacja).
- Zmiana firmware bazowego (`resource180`) wymaga podmiany zasobu
  `RT_BINARYFILE/180` w PE `SP6100.EXE` (lub dystrybucji własnego klienta);
  algorytm `.usb` można natomiast podmieniać niezależnie jako plik danych.

## 3. Własny stos `own_stack` (2026-12-19)

- Źródła: `own_stack/fw/`, host: `own_stack/host/`, dokumentacja: `own_stack/README.md`.
- Zbudowany firmware: 12 054 B pierwotnie (2026-12-19); **13 674 B (`0x356a`) po dodaniu sterownika LCD 20×4
  (2026-12-24, patrz `docs/LCD.md`)**, linkowany pod `0x20000000`.
- `.usb`: `own_stack/out/OWN_STACK.usb` (nagłówek `5a17c0de20261220`, klucz
  XOR `12566024b2e12f0a`, rozmiar 13 690 B, SHA-256 aktualnego buildu z LCD
  `91aaae9037d19182e22e72d74ef5fd4bba93e00851330edb60fe4da499cd5132`).
- Test na żywo (SP611S High-Speed): `loader.bin` → `OWN_STACK` → `cmd 7`,
  `cmd 0x0f` (512 B tabela tokenów), `cmd 0x0b/0x0c`, `cmd 5/0x06`,
  `cmd 2` + stock `GENERAL~.BIN` (`INIT=1 DONE=1`), `cmd 1` (odczyt/zapis
  rejestrów FPGA `0x30000000/2` — pin 0 state 0/1/2 zwraca bit0 0/1/1).
- `cmd 2` + `OWN_FPGA.BIN` (z `sded5.mcs` 69 900 B) daje `INIT=1 DONE=0`:
  publiczny MCS jest dla XC2S50, a płyta ma XC2S50E (78 756 B).
- Zregenerowany bitstream XC2S50E (`own_stack/fpga/OWN_FPGA_XC2S50E.BIN`;
  ISE 6.3i pod Wine, target `xc2s50e-6ft256`): `cmd 2` → status `03`,
  `INIT=1 DONE=1`; `cmd 1` na `0x30000010..16` działa (`0xA55A→0xA55A`,
  `0x1234→0x1234`, `enable_reg=1` blokuje zapis; `0x30000014=0x0000`).
  Log: `own_stack/live/own_fpga_xc2s50e_test.log`; patrz
  `own_stack/fpga/README.md` i `docs/ANALIZA.md` §10.
- Log: `own_stack/live/own_stack_test.log`; zrzuty `own_stack/live/own_cmd0f.bin`,
  `own_stack/live/own_cmd0c.bin`.
