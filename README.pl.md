# Xeltek SUPERPRO 610P / 611S — reverse engineering

**Repozytorium dwujęzyczne: [English](README.md) · [Polski](README.pl.md)**

![SP611S z `own_stack` — fizyczny ekran LCD 20×4 z napisem `Hacked by RafalB82`](docs/images/sp611s_lcd_hacked.jpeg)

Notatki z reverse engineeringu, narzędzia oraz działający własny stos dla
programatora USB Xeltek SUPERPRO 610P/611S (wydanie aplikacji
`nsp61x_2026-01-29`, sprzęt SP611S, AT91SAM9G20 + ISP1582 + Xilinx XC2S50E).
Wszystko wyprowadzono ze statycznej analizy oprogramowania producenta, testów na
żywo na programatorze oraz publicznego projektu `beketata/sded5-*`.

> **Zakres i zastrzeżenie.** Repozytorium zawiera naszą własną dokumentację,
> skrypty, firmware i buildy bitstreamu. **Żadne firmware producenta, pakiety
> instalatora, bazy urządzeń ani wyekstrahowane własnościowe binaria nie są
> commitowane.** Wydania ZIP producenta (`nsp61x*`, `nsp611s*`), rozpakowane
> drzewa `USBBIN`/`USBLIB`/`USBALGO*` oraz wyekstrahowane binaria firmware
> Windows są celowo w `.gitignore`; narzędzia oczekują ich lokalnie w katalogu
> projektu. Katalogi `research/sded5-*` to submoduły wskazujące oryginalne
> publiczne repozytoria upstream. Postępowanie według tych notatek może uszkodzić
> programator lub układ w gnieździe. **Zepsujesz — zatrzymujesz obie połówki.**

---

## Co jest w repozytorium

| Ścieżka | Zawartość |
|---|---|
| [`docs/ANALIZA.md`](docs/ANALIZA.md) · [EN](docs/en/ANALYSIS.md) | Główny raport RE: mapa wydania, warstwa USB, protokół, format `.usb`, baza urządzeń, architektura sprzętowa (AT91SAM9G20, ISP1582, XC2S50E), własny stos i wyniki na żywo |
| [`docs/FIRMWARE_I_USB.md`](docs/FIRMWARE_I_USB.md) · [EN](docs/en/FIRMWARE_AND_USB.md) | Co wysyła `SP6100.EXE` (loader, firmware bazowy, pin-driver, `.usb`), własny obraz `.usb`, wyniki `own_stack` |
| [`docs/BUDOWA_AKTUALIZACJI.md`](docs/BUDOWA_AKTUALIZACJI.md) · [EN](docs/en/BUILDING_UPDATE.md) | Anatomia algorytmu `.usb` i lista elementów kompletnej aktualizacji (baza, algorytm, pin-driver, parametry) |
| [`docs/PLAN_TESTU_PINOUTU.md`](docs/PLAN_TESTU_PINOUTU.md) · [EN](docs/en/PINOUT_TEST_PLAN.md) | Plan pinoutu 48-pin socketu i wyniki na żywo 2026-12-23 (`xeltek_test48`, probe, alias D14 na EBI, mapa pinów DIP) |
| [`docs/ANALIZA_SP601SST_FPGA.md`](docs/ANALIZA_SP601SST_FPGA.md) · [EN](docs/en/SP601SST_FPGA_ANALYSIS.md) | Oficjalny self-test SP611S (`sp601SST.usb`): sterowanie FPGA i pin-driverem, pobieranie bitstreamów, kalibracja napięć i wyniki na żywo 2026-12-24 |
| [`docs/ANALIZA_SP6K_TEST_FPGA.md`](docs/ANALIZA_SP6K_TEST_FPGA.md) · [EN](docs/en/SP6K_TEST_FPGA_ANALYSIS.md) | Analiza 144-pinowego testu `sp6k__st.usb` (`Xeltek-6100N-Test.zip`) i porównanie z FPGA/pin-driverem SP611S |
| [`docs/SPRZET_PLYTY_FOTOGRAFIE.md`](docs/SPRZET_PLYTY_FOTOGRAFIE.md) · [EN](docs/en/HARDWARE_BOARDS_PHOTO_GUIDE.md) | **32 zdjęcia w pełnej rozdzielczości** wszystkich czterech płyt SP611S (top/bottom/detale) z indeksem oznaczeń układów, złączy i połączeń między płytami |
| [`docs/MOZLIWOSCI_ROZSZERZENIA_SP611S.md`](docs/MOZLIWOSCI_ROZSZERZENIA_SP611S.md) · [EN](docs/en/SP611S_EXTENSION_ANALYSIS.md) | Potencjalne możliwości rozszerzenia funkcjonalności SP611S (glitching napięcia/zegara, zasilanie, ewaluacja ISE 10.1) |
| [`docs/LCD.md`](docs/LCD.md) · [EN](docs/en/LCD.md) | Wyświetlacz LCD SP611S (20×4 HD44780): port `0x30040004`, piny sterujące, sekwencje i sterownik w `own_stack` |
| [`docs/BUZZER_DZWIEK_I_MIDI.md`](docs/BUZZER_DZWIEK_I_MIDI.md) · [EN](docs/en/BUZZER_SOUND_AND_MIDI.md) | Analiza dźwięku brzęczyka piezo (`0x30040000` bit `0x08`), kalibracja timera TC0 (`31/10` zamiast stockowego `31/20`), komendy tonu/melodii `0x31`/`0x32` w `own_stack` i konwerter `tools/midi_to_c.py` z przypadkiem Axel F |
| [`docs/SPI_FLASH_FRAM_AE801_PL.md`](docs/SPI_FLASH_FRAM_AE801_PL.md) · [EN](docs/en/SPI_FLASH_FRAM_AE801.md) | Mapa pamięci i ID płyty CPU (`SP6K MPU BOARD`): weryfikacja flasha `AT45DB161E` z T48 (+128 B OTP/UID), FRAM `MB85RC16` (`U9`, PA23/PA24), protokół `AE801`/`AE81` z dekompilacji rezydenta oraz narzędzie tylko-do-odczytu SPI0 (`cmd 0x30`, `tools/spi_flash_dump.py`) |
| [`own_stack/`](own_stack/README.md) · [EN](own_stack/README.en.md) | Własny firmware ARM dla programatora, host Python, pakowanie `.usb` i odbudowany bitstream XC2S50E |
| [`own_stack/fpga/`](own_stack/fpga/README.md) · [EN](own_stack/fpga/README.en.md) | Odbudowa bitstreamu XC2S50E z `sded5-fpga` w ISE 6.3i/Wine oraz natywnym ISE 10.1 (`OWN_FPGA_XC2S50E*.BIN`, oba zweryfikowane na żywo) |
| [`own_stack/fpga/pinout/`](own_stack/fpga/pinout/README.md) · [EN](own_stack/fpga/pinout/README.en.md) | Bitstreamy test/probe 48 linii gniazda, lista 48 balli SP611S, pełna mapa DIP-48 i opis aliasowania D14/USB na EBI |
| [`tools/`](tools/) | Narzędzia RE i protokołu: deszyfracja/szyfrowanie `.usb`, parser bazy, rozpakowywacze, sondy na żywo, bezpieczny helper zasilania Rigol DP832 |
| [`analysis/`](analysis/) | Wyciągi dekompilacji Ghidry i skrypty pomocnicze analizy |
| [`live/`](live/) | Przechwyty protokołu i logi testów na żywo z sesji SP611S |
| `research/sded5-*` | Submoduły: publiczne `beketata/sded5-algo`, `sded5-fpga`, `sded5-prog` (referencje upstream) |

## Kluczowe ustalenia w jednym ekranie

- **Sprzęt programatora:** ARM926EJ-S **Atmel AT91SAM9G20**, SDRAM pod
  `0x20000000`, kontroler USB **Philips/NXP ISP1581/ISP1582 (D14)** pod
  `0x10000000` (daje USB 2.0 High-Speed), FPGA **Xilinx XC2S50E** pod
  `0x30000000` (pin-driver). Stockowe pluginy to bare-metal obrazy ARM ładowane
  pod `0x20000000` (`loader.bin` pod `0x20200000`); pin-driver `.BIN` to
  bitstream XC2S50E (78 756 B) bit-bangowany do FPGA przez PIOA.7/PIOB.6.
- **Protokół USB:** 12-bajtowy nagłówek komendy (`cmd`, `flag`, `addr`, `len`)
  na PIPE02, dane na PIPE00/01 i 0x40-bajtowe pakiety statusu/zdarzeń na PIPE03.
  Wymaga **USB High-Speed** (`dev.speed == 3`, EP2 bulk 512 B); enumeracja
  Full-Speed daje ZLP/EPIPE i może zawiesić stockowy firmware.
- **Format `.usb`:** 16-bajtowy nagłówek ASCII-hex + obraz ARM z częściowym
  regionem XOR (`MD5("Hash Code(61xx) is " + nagłówek)[:16]`, 592 bloki po 16 B
  co 32 B od offsetu `0x110`). `SP6100.EXE` odszyfrowuje plik na PC i wysyła
  jawny obraz.
- **Baza urządzeń:** indeks `device.wrz` (416 producentów, 104 259 rekordów
  urządzeń) + rekordy TLV w `*.wls`; wpis wybiera algorytm `.usb` (tag `0x09`),
  pin-driver `.BIN` (tag `0x0e`/`0x0f`/`0x21..0x23`) oraz parametry pakowane do
  bloku `0x29c`.
- **Własny stos (`own_stack/`) zweryfikowany na żywo na SP611S High-Speed:**
  własny firmware ARM (`12 054` B) ładowany przez `loader.bin` odpowiada na
  komendy `7`, `0x0f`, `0x02`, `0x0b/0x0c`, `0x05/0x06`, `0x01`; pakowanie
  `.usb` `OWN_STACK.usb` (`5a17c0de20261220`); własny bitstream XC2S50E
  `OWN_FPGA_XC2S50E.BIN` ładuje się z `INIT=1 DONE=1`, a rejestry
  `0x30000010..16` zostały zweryfikowane (zapis/odczyt `0xA55A`, `0x1234`,
  blokada zapisu przez `enable_reg`).
- **XC2S50 vs XC2S50E:** publiczny `sded5.mcs` ma 69 900 B (XC2S50) i daje
  `DONE=0` na płytce z XC2S50E; odbudowa `xeltek.v` dla `xc2s50e-6ft256` w ISE
  6.3i daje poprawny bitstream 78 756 B (`OWN_FPGA_XC2S50E.BIN`).
- **Natywny Linux ISE 10.1:** pełne ISE Design Suite 10.1 z `ISE_DS.tar`
  zainstalowano natywnie (`/home/rafal/ise101_inst/ISE`);
  `own_stack/fpga/build_ise101.sh` buduje oryginalne `xeltek.v`/`xeltek.ucf`
  bez żadnych patchy źródła/UCF i daje
  `own_stack/fpga/ise101/OWN_FPGA_XC2S50E_ISE101.BIN` (78 756 B, SHA-256
  `9cc4f10aff05d129f8772de28fb64a14534b7170522704e12cd535cdb170b7be`),
  **zweryfikowany na żywo 2026-12-23** (`cmd 2` → `INIT=1 DONE=1`, rejestry
  `0x30000010..16` OK; log `own_stack/live/pinout/ise101_test.log`).
- **Pinout 48-pinowego ZIF DIP i testy FPGA (na żywo 2026-12-23):**
  `own_stack/fpga/pinout/` zawiera `xeltek_probe` (152 wolne wejścia FT256;
  zidentyfikowane właściwe 48 balli gniazda), `xeltek_test48` (test 48 linii
  IOBUF z OE/OUT/IN; 48/48 linii przeszło przy BIAS=3,3 V), pełną mapę pinów
  DIP 1..48 → ball (`sp611s_socket_pinmap.csv`), mapę kanałów stockowego
  `GENERAL~` (`stock_general_channel_map.csv`: piny 1..24 → CH00..CH23,
  piny 25..48 → CH47..CH24) oraz ustalenie o aliasowaniu
  D14/USB na EBI (rejestry zapisywalne w FPGA muszą omijać `A_i` 12, 13, 14,
  16, 22). 40-liniowa mapa socketu w `research/sded5-fpga/xeltek.ucf` nie
  opisuje SP611S (tylko 14/40 balli się zgadza). Szczegóły:
  `own_stack/fpga/pinout/README.md`. `own_stack` nadal nie steruje zasilaniem
  gniazda ani statycznymi kluczami (`cmd 8/18/79/136` to no-opy).

## Własny stos — budowa i test

```bash
# firmware (arm-none-eabi-gcc/g++ 14.2.1)
cd own_stack/fw && make
# pakowanie .usb i konwersja publicznego MCS
cd ../.. && python3 own_stack/host/build_usb.py
# bitstream XC2S50E (wymaga ISE 6.3i w prefixie Wine /home/rafal/.wine-ise)
own_stack/fpga/build_ise63.sh
```

Testy na żywo działają na Raspberry Pi (`usb-gateway`) po `unbind usbip-host`
dla `1-1.4`; programator musi wyenumerować się jako High-Speed. Zasilanie jest
przełączane przez Rigol DP832 CH2 (12 V / 1 A) skryptem `tools/rigol_cycle.py` —
nigdy nie zmieniać nastaw napięcia/prądu; wyłączyć, odczekać do ~0 A i co
najmniej 2 s, potem włączyć.

## Aktualny stan sprzętu (ostatni zapis 2026-12-23, po wyłączeniu zasilania)

- Rigol DP832A: **CH1 OFF, CH2 OFF, CH3 OFF**; nastawy bez zmian (CH1
  3,300 V / 0,020 A, CH2 12,001 V / 1,000 A, CH3 5,250 V / 3,000 A);
  po wyłączeniu wszystkie pomiary 0,0000 V / 0,0000 A / 0,000 W. Wspólna
  masa CH1−/CH2− pozostaje podłączona w podstawce.
- Programator **bez zasilania** (brak `6022:5000` na USB); ulotny firmware
  `own_stack` i bitstream FPGA przepadły — następna sesja wymaga ponownego
  załadowania loadera + `OWN_STACK` + wybranego bitstreamu. `usbip-host` był
  odbindowany dla `1-1.3`; `usbgw-autoatach.timer` na zimaboardzie został
  przywrócony i jest aktywny.
- `rigol-overlay.service` na Pi: active (przywrócony po dostępach SCPI).
- **O-007 pinout zakończony:** zidentyfikowane 48 balli gniazda, pełna mapa
  DIP 1..48 w `own_stack/fpga/pinout/sp611s_socket_pinmap.csv`,
  `xeltek_test48` przeszedł 48/48 przy BIAS=3,3 V oraz zbudowana mapa kanałów
  stockowego `GENERAL~` (`stock_general_channel_map.csv`: piny 1..24 →
  CH00..CH23, piny 25..48 → CH47..CH24). Pozostało: zbudować docelowy
  pin-driver na tych 48 ballach i test z prawdziwym układem (wybór układu +
  zasilanie VCC/GND). Uwaga: zabicie klienta w trakcie komendy może zostawić
  zaległy pakiet statusu na EP1 IN — przy następnym otwarciu opróżnić/ponowić.

## Wersje językowe dokumentacji

Każdy dokument ma wersję polską i angielską (polskie nazwy plików w `docs/`, angielskie nazwy plików
odpowiedników w `docs/en/`):

- [`docs/ANALIZA.md`](docs/ANALIZA.md) (PL) · [`docs/en/ANALYSIS.md`](docs/en/ANALYSIS.md) (EN)
- [`docs/FIRMWARE_I_USB.md`](docs/FIRMWARE_I_USB.md) (PL) · [`docs/en/FIRMWARE_AND_USB.md`](docs/en/FIRMWARE_AND_USB.md) (EN)
- [`docs/BUDOWA_AKTUALIZACJI.md`](docs/BUDOWA_AKTUALIZACJI.md) (PL) · [`docs/en/BUILDING_UPDATE.md`](docs/en/BUILDING_UPDATE.md) (EN)
- [`docs/PLAN_TESTU_PINOUTU.md`](docs/PLAN_TESTU_PINOUTU.md) (PL) · [`docs/en/PINOUT_TEST_PLAN.md`](docs/en/PINOUT_TEST_PLAN.md) (EN)
- [`docs/ANALIZA_SP601SST_FPGA.md`](docs/ANALIZA_SP601SST_FPGA.md) (PL) · [`docs/en/SP601SST_FPGA_ANALYSIS.md`](docs/en/SP601SST_FPGA_ANALYSIS.md) (EN)
- [`docs/ANALIZA_SP6K_TEST_FPGA.md`](docs/ANALIZA_SP6K_TEST_FPGA.md) (PL) · [`docs/en/SP6K_TEST_FPGA_ANALYSIS.md`](docs/en/SP6K_TEST_FPGA_ANALYSIS.md) (EN)
- [`docs/SPRZET_PLYTY_FOTOGRAFIE.md`](docs/SPRZET_PLYTY_FOTOGRAFIE.md) (PL) · [`docs/en/HARDWARE_BOARDS_PHOTO_GUIDE.md`](docs/en/HARDWARE_BOARDS_PHOTO_GUIDE.md) (EN)
- [`docs/MOZLIWOSCI_ROZSZERZENIA_SP611S.md`](docs/MOZLIWOSCI_ROZSZERZENIA_SP611S.md) (PL) · [`docs/en/SP611S_EXTENSION_ANALYSIS.md`](docs/en/SP611S_EXTENSION_ANALYSIS.md) (EN)
- [`docs/LCD.md`](docs/LCD.md) (PL) · [`docs/en/LCD.md`](docs/en/LCD.md) (EN)
- [`docs/BUZZER_DZWIEK_I_MIDI.md`](docs/BUZZER_DZWIEK_I_MIDI.md) (PL) · [`docs/en/BUZZER_SOUND_AND_MIDI.md`](docs/en/BUZZER_SOUND_AND_MIDI.md) (EN)
- [`docs/SPI_FLASH_FRAM_AE801_PL.md`](docs/SPI_FLASH_FRAM_AE801_PL.md) (PL) · [`docs/en/SPI_FLASH_FRAM_AE801.md`](docs/en/SPI_FLASH_FRAM_AE801.md) (EN)
- [`own_stack/README.md`](own_stack/README.md) (PL) · [`own_stack/README.en.md`](own_stack/README.en.md) (EN)
- [`own_stack/fpga/README.md`](own_stack/fpga/README.md) (PL) · [`own_stack/fpga/README.en.md`](own_stack/fpga/README.en.md) (EN)
- [`own_stack/fpga/pinout/README.md`](own_stack/fpga/pinout/README.md) (PL) · [`own_stack/fpga/pinout/README.en.md`](own_stack/fpga/pinout/README.en.md) (EN)

Dokumenty polskie są oryginalnymi notatkami roboczymi; `docs/en/` zawiera ich
angielskie tłumaczenia.

## Licencja

MIT — patrz [`LICENSE`](LICENSE). Oprogramowanie producenta oraz publiczne
repozytoria `beketata/sded5-*` nie są tu redystrybuowane; obowiązują ich własne
licencje i prawa autorskie.