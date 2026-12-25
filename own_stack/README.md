# own_stack — własny stos dla Xeltek SUPERPRO 610P/611S

**Dokument dwujęzyczny: [Polski](README.md) · [English](README.en.md)**

Stan: 2026-12-19. Zbudowane i sprawdzone na żywo na **SP611S** (USB High-Speed,
firmware ładowany przez `loader.bin`). Materiały źródłowe: publiczny projekt
`beketata/sded5-*` (Habr 430634), nasze RE `nsp61x_2026-01-29` i `docs/ANALIZA.md`.

## Zawartość

- `fw/` — własny firmware algorytmu dla AT91SAM9G20 (ARM926EJ-S), linkowany pod
  `0x20000000`, budowany `arm-none-eabi-gcc/g++` 14.2.1:
  - `startup.S` — wektory, `LowLevelInit`, kopiowanie wektorów do 0, MMU/cache,
  - `main.cpp` — PLL/SDRAM/AIC/MMU, inherit stanu D14 z `loader.bin`, **sterownik LCD 20×4**
    (HD44780 na `0x30040004` + PA16/PA17/PA18/PB25, napis startowy `Hacked by RafalB82` — patrz `../docs/LCD.md`),
  - `proto.cpp` — komendy protokołu + bit-bang XC2S50E + własne komendy brzęczyka/melodii `0x31` i `0x32`,
  - `axelf_data.cpp`, `melody_data.h` — wygenerowana przez `../tools/midi_to_c.py` tablica melodi
    (`MelodySeg {freq_hz, dur_ms}`) odtwarzana przy starcie i przez USB (`../docs/BUZZER_DZWIEK_I_MIDI.md`),
  - `common.h`, `main.h`, `linker.ld`, `Makefile`,
  - `at91lib/` — skopiowane nagłówki/struktury AT91SAM9G20, PIO i sterownik
    ISP1581/1582 z `sded5-algo` (tylko nagłówki/struktury + PIO; własna pętla
    USB jest w `proto.cpp`).
- `host/build_usb.py` — buduje `out/OWN_STACK.usb` (16 B nagłówka ASCII-hex
  `5a17c0de20261220` + XOR obrazu wg formatu ALGO6/8) oraz konwertuje
  `research/sded5-fpga/sded5.mcs` do `out/OWN_FPGA.BIN` (78756 B, z zerowym
  paddingiem).
- `host/test_stack.py` — test na żywo przez libusb na Raspberry Pi 4
  (`usb-gateway`), po `unbind usbip-host` dla `1-1.4`; wymaga High-Speed
  (`dev.speed == 3`, EP2 bulk 512 B). Nie wykonuje niekontrolowanych resetów USB.
- `host/test_own_fpga.py` — test na żywo zregenerowanego bitstreamu XC2S50E
  (`fpga/OWN_FPGA_XC2S50E.BIN`): `cmd 2` → `INIT=1 DONE=1` → test rejestrów
  `0x30000010..0x30000016` → przywrócenie stock `GENERAL~.BIN`.
- `host/test_lcd_live.py` — test na żywo sterownika LCD (2026-12-24): upload nowego
  `OWN_STACK` z LCD, `cmd 7`, `cmd 0x0f`, `cmd 2` (`GENERAL~.BIN` → `INIT+DONE`) i `cmd 1` read.
- `out/` — zbudowane artefakty:
  - `OWN_STACK.usb` — plik `.usb` (13690 B, SHA-256
    `91aaae9037d19182e22e72d74ef5fd4bba93e00851330edb60fe4da499cd5132`; wersja 2026-12-24 z LCD),
  - `OWN_STACK.decrypted.bin` — obraz ARM (13674 B, 0x356a),
  - `OWN_STACK.padded_2fa00.bin` — obraz dopełniony zerami do `0x2fa00`,
  - `OWN_FPGA.BIN` — historyczna konwersja `sded5.mcs` (69900 B, XC2S50) +
    zero-pad do 78756 B (uwaga: **to nie jest poprawny bitstream XC2S50E** —
    patrz niżej).
- `live/` — zrzuty i log z testów na żywo: `own_cmd0f.bin`, `own_cmd0c.bin`,
  `own_stack_test.log`, `own_fpga_xc2s50e_test.log`.
- `fpga/` — zregenerowany bitstream XC2S50E i build:
  - `OWN_FPGA_XC2S50E.BIN` — 78 756 B, format Xeltek (bity odwrócone w bajcie),
    SHA-256 `c87e52cc23094798af5657af224a0c4876294c9f9fc2b4453676907bc134d9ed`,
  - `xeltek_xc2s50e_standard.bin`, `xeltek_xc2s50e.bit`,
  - `build_ise63.sh` — odtwarzalny build (ISE 6.3i pod Wine),
  - `build_ise101.sh` + `ise101/` — build **niezmodyfikowanych** źródeł
    natywnym Linux ISE 10.1 (`OWN_FPGA_XC2S50E_ISE101.BIN`, 78 756 B,
    SHA-256 `9cc4f10aff05d129f8772de28fb64a14534b7170522704e12cd535cdb170b7be`;
    **zweryfikowany na żywo 2026-12-23**, inny hash niż 6.3i),
  - `pinout/` — `xeltek_probe` (152 wejścia FT256), `xeltek_test48` (48 linii
    gniazda, 3×16 banki OE/OUT/IN), mapy `sp611s_socket_pinmap.csv` /
    `sp611s_socket_ball2pin.csv`, mapy stockowych kanałów
    `stock_general_channel_map.csv` / `stock_general_ball2channel.csv`
    i opis aliasowania D14; `README.md` / `README.en.md` w `pinout/`,
  - `README.md` — szczegóły instalacji ISE 6.3i/Wine, ISE 10.1 Linux i build pipeline.

## Budowa

```bash
cd /home/rafal/xeltek/own_stack/fw && make
cd /home/rafal/xeltek && python3 own_stack/host/build_usb.py
```

Wgraj na Pi (albo uruchom lokalnie po skopiowaniu `own_stack/`):
```bash
scp own_stack/out/OWN_STACK.padded_2fa00.bin own_stack/out/OWN_FPGA.BIN \
    usb-gateway:/tmp/sp611probe/own_stack/out/
scp own_stack/host/test_stack.py usb-gateway:/tmp/sp611probe/own_stack/host/
ssh usb-gateway 'cd /tmp/sp611probe/own_stack && sudo env \
  PYTHONPATH=/tmp/sp611probe/pylib LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu \
  python3 host/test_stack.py'
```

## Co robi własny firmware

- **Nie wywołuje `USB_Init()`** (stockowy loader już wyenumerował D14 w
  High-Speed i ustawił adres/endpointy). Firmware zeruje tylko własne flagi
  programowe i czyści `D14_INT`; nie zmienia adresu USB ani konfiguracji
  endpointów.
- **D14 (ISP1581/1582)**: wszystkie rejestry przez dostęp 16/32-bitowy
  (`D14_WR16/RD16/WR32/RD32`; 8-bitowe zapisy na 16-bitowej magistrali EBI są
  zawodne), bez FIQ — bezpośrednie odpytywanie `D14_INT`:
  - EP1 RX = bit 12, EP2 RX = bit 14 (czyszczenie przez W1C `D14_INT`),
  - wysyłka EP1/EP2 bez blokowania na flagę TX (FIFO D14 trzyma pakiet do
    transakcji IN hosta; między pakietami EP2 jest krótkie opóźnienie).
- **MMU**: sekcje 1 MB; krytyczne jest zmapowanie `0xFFF00000` (indeks
  `0xFFF`) jako uncached device — bez tego dostęp do PIO/PMC/AIC (`0xFFFFFxxx`)
  powoduje translation fault. (Nasz pierwszy błąd: `pt[raw>>18]` zamiast
  `pt[0xFFF]`.)
- **Komendy**:
  - `0x07` → status 64 B `[0]=1` (jak stock),
  - `0x0f` → 512 B tabela tokenów w formacie `sded5-algo`
    (`Program\0Read\0Verify\0Blank_Check\0Erase\0...$\0prvbeperprv\0$\0`),
  - `0x02` → odbiór 78756 B i bit-bang XC2S50E: PIOA.7 CCLK, PIOB.6 DIN,
    PA13 PROGRAM, PA14 DONE, PC6 INIT; sekwencja jak w stock `resource180`
    (bez czekania na INIT=0 przed zwolnieniem PROGRAM; po streamie
    PA14 jako input, 2× CCLK, sprawdzenie INIT=1 i DONE=1). Status w bajtach
    2..3: bit0=INIT, bit1=DONE, bit4=CCLK; status 4 jeśli konfiguracja się nie
    udała,
  - `0x0b` / `0x0c` → blok parametrów `PROG_STRUC` (0x29c) w `_chipInSocket`
    i odczyt kontrolny 0x400 (0x29c + zera),
  - `0x05` / `0x06` → zapis/odczyt pamięci po adresie z nagłówka,
  - `0x01` z `ProgProcNum`: 1 = zapis słowa 16-bit pod `BaseAddr` (obszar
    `0x30000000..0x300000FF`), 2 = odczyt słowa (wynik w bajtach 2..3 statusu),
    14/15 = power-on/off no-op, 0 = test (status 3),
  - `0x08`, `0x12`, `0x4f`, `0x88` — bez efektów sprzętowych (status 3);
    świadomie nie ruszamy DAC/zasilania gniazda,
  - `0x31` (własna) — `<HBBII`: subcmd 0 gra ton `Buzzer_Tone(a1=freq_hz, a2=dur_ms)` na bicie
    `0x08` rejestru `0x30040000` (fala prostokątna 50%, `freq_hz=0` = pauza) i zwraca status `03`
    po zakończeniu bez danych EP2 (LCD linia 3 `T:<freq>Hz`); subcmd 1 zapisuje bajt LED,
  - `0x32` (własna) — odtwarza wbudowaną melodię (`MelodySeg` z MIDI): subcmd 0 gra segmenty
    `[a1, a1+a2)` (`a2=0` = do końca) i w `extra` statusu zwraca następny indeks lub `0xFFFF`
    po końcu; subcmd 1 zwraca liczbę segmentów w `extra`. Szczegóły: `../docs/BUZZER_DZWIEK_I_MIDI.md`.

## Wynik testu na żywo (2026-12-19, SP611S, High-Speed)

Pełny log: `live/own_stack_test.log`.

| Krok | Wynik |
|---|---|
| upload `loader.bin` + `OWN_STACK` | status `03` |
| `cmd 7` | `01 00...` |
| `cmd 0x0f` | 512 B, tokeny `Program\0Read\0Verify\0Blank_Check\0Erase\0...` (zapis `live/own_cmd0f.bin`) |
| `cmd 0x0b`/`0x0c` | zapis 0x29c i odczyt 0x400 zgodny (zapis `live/own_cmd0c.bin`) |
| `cmd 5`/`0x06` | zapis/odczyt 0x400 @`0x20040000` zgodny |
| `cmd 2` + stock `GENERAL~.BIN` (XC2S50E, 78756 B) | status `03`, `INIT=1 DONE=1`, ~124 ms |
| `cmd 1` stock FPGA: pin 0, rejestry `0x30000000`/`0x30000002` | `state 0→bit0=0`, `state 1→bit0=1`, `state 2 (pull-up input)→bit0=1` |
| `cmd 2` + `OWN_FPGA.BIN` (z `sded5.mcs`) | status `04`, `INIT=1 DONE=0` — historycznie; MCS jest XC2S50 |
| `cmd 2` + `OWN_FPGA_XC2S50E.BIN` (ISE 6.3i) | status `03`, `INIT=1 DONE=1`, ~125 ms |
| `cmd 1` own FPGA: `0x30000010..16` | `0xA55A→0xA55A`, `0x1234→0x1234`; `enable_reg=1` blokuje zapis; `0x30000014=0x0000` |
| ponowny `cmd 2` + stock `GENERAL~.BIN` | status `03`, `INIT=1 DONE=1` |
| końcowy `cmd 7` | `01` |

## Bitstream XC2S50 vs XC2S50E — rozwiązane

- Płytka SP611S/6100 ma **Xilinx XC2S50E**: 630 048 bitów konfiguracji =
  **78 756 B** (wszystkie stockowe `USBLIB/*.BIN` mają 78 756 B i konfigurują
  naszą płytkę: `INIT=1, DONE=1`).
- `research/sded5-fpga/sded5.mcs` ma **69 900 B** = 559 200 bitów = rozmiar
  **XC2S50 (non-E)**. Po przesłaniu `sded5.mcs` (nawet dopełnionego zerami do
  78 756 B) na XC2S50E: `INIT=1`, `DONE=0`, więc konfiguracja się nie kończy.
- **Rozwiązanie (2026-12-19):** zainstalowano ISE 6.3i (Windows) pod Wine
  (`WINEPREFIX=/home/rafal/.wine-ise`) i zbudowano `xeltek.v`/`xeltek.ucf` dla
  `xc2s50e-6ft256` (`fpga/build_ise63.sh`, kompatybilność: porty wyjściowe
  `inout→output`, indeksy UCF `[n]→<n>`). Powstał `OWN_FPGA_XC2S50E.BIN`
  (78 756 B, bity odwrócone), zweryfikowany na żywo: `cmd 2` → status `03`,
  `INIT=1 DONE=1`; rejestry `0x30000010..16` działają (zapis/odczyt
  `0xA55A`/`0x1234`, `enable_reg` blokuje zapis, odczyt `0x30000014=0x0000`).
- Szczegóły, log i build: `fpga/README.md`,
  `live/own_fpga_xc2s50e_test.log`, `host/test_own_fpga.py`.
  Po testach przywrócono stock `GENERAL~.BIN` jako aktualny pin-driver.
