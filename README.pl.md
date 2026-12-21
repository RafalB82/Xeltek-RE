# Xeltek SUPERPRO 610P / 611S — reverse engineering

**Repozytorium dwujęzyczne: [English](README.md) · [Polski](README.pl.md)**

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
| [`docs/ANALIZA.md`](docs/ANALIZA.md) · [EN](docs/en/ANALIZA.md) | Główny raport RE: mapa wydania, warstwa USB, protokół, format `.usb`, baza urządzeń, architektura sprzętowa (AT91SAM9G20, ISP1582, XC2S50E), własny stos i wyniki na żywo |
| [`docs/FIRMWARE_I_USB.md`](docs/FIRMWARE_I_USB.md) · [EN](docs/en/FIRMWARE_I_USB.md) | Co wysyła `SP6100.EXE` (loader, firmware bazowy, pin-driver, `.usb`), własny obraz `.usb`, wyniki `own_stack` |
| [`docs/BUDOWA_AKTUALIZACJI.md`](docs/BUDOWA_AKTUALIZACJI.md) · [EN](docs/en/BUDOWA_AKTUALIZACJI.md) | Anatomia algorytmu `.usb` i lista elementów kompletnej aktualizacji (baza, algorytm, pin-driver, parametry) |
| [`docs/PLAN_TESTU_PINOUTU.md`](docs/PLAN_TESTU_PINOUTU.md) · [EN](docs/en/PLAN_TESTU_PINOUTU.md) | Plan testu pinoutu 48-pin socketu: testowy bitstream `xeltek_test.v`, podstawka pasywna 22 kΩ, strategia dla 8 linii spoza `xeltek.v` |
| [`own_stack/`](own_stack/README.md) · [EN](own_stack/README.en.md) | Własny firmware ARM dla programatora, host Python, pakowanie `.usb` i odbudowany bitstream XC2S50E |
| [`own_stack/fpga/`](own_stack/fpga/README.md) · [EN](own_stack/fpga/README.en.md) | Odbudowa bitstreamu XC2S50E z `sded5-fpga` w ISE 6.3i pod Wine (`OWN_FPGA_XC2S50E.BIN`) |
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
  bez żadnych patchy źródła/UCF i daje kandydata
  `own_stack/fpga/ise101/OWN_FPGA_XC2S50E_ISE101.BIN` (78 756 B, SHA-256
  `9cc4f10aff05d129f8772de28fb64a14534b7170522704e12cd535cdb170b7be`),
  czekającego na test na żywo (inny hash niż zweryfikowany obraz z 6.3i).
- **Otwarta praca sprzętowa:** pinout 48-pinowego ZIF DIP i 8 linii socketu
  nieobecnych w `xeltek.v`; następny krok to testowy bitstream + podstawka
  pasywna z `docs/PLAN_TESTU_PINOUTU.md`. `own_stack` nie steruje jeszcze
  zasilaniem gniazda ani statycznymi kluczami tranzystorowymi
  (`cmd 8/18/79/136` to no-opy).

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

## Aktualny stan sprzętu (ostatni zapis 2026-12-19)

- Rigol DP832A: **CH1 OFF, CH2 OFF, CH3 OFF**; nastawy CH2 bez zmian
  (12,001 V / 1,000 A). Programator bez zasilania; ulotna zawartość RAM
  (`OWN_STACK`, stock `GENERAL~.BIN`) przepadła i trzeba ją ponownie załadować.
- `rigol-overlay.service` na Pi: active; `usbgw-autoatach.timer` na
  zimaboardzie: active.
- Otwarte **O-007**: zaimplementować `xeltek_test.v`, zbudować podstawkę
  pasywną DIP-48 i zmapować pinout socketu (plan: `docs/PLAN_TESTU_PINOUTU.md`).

## Wersje językowe dokumentacji

Każdy dokument ma wersję polską i angielską:

- [`docs/ANALIZA.md`](docs/ANALIZA.md) (PL) · [`docs/en/ANALIZA.md`](docs/en/ANALIZA.md) (EN)
- [`docs/FIRMWARE_I_USB.md`](docs/FIRMWARE_I_USB.md) (PL) · [`docs/en/FIRMWARE_I_USB.md`](docs/en/FIRMWARE_I_USB.md) (EN)
- [`docs/BUDOWA_AKTUALIZACJI.md`](docs/BUDOWA_AKTUALIZACJI.md) (PL) · [`docs/en/BUDOWA_AKTUALIZACJI.md`](docs/en/BUDOWA_AKTUALIZACJI.md) (EN)
- [`docs/PLAN_TESTU_PINOUTU.md`](docs/PLAN_TESTU_PINOUTU.md) (PL) · [`docs/en/PLAN_TESTU_PINOUTU.md`](docs/en/PLAN_TESTU_PINOUTU.md) (EN)
- [`own_stack/README.md`](own_stack/README.md) (PL) · [`own_stack/README.en.md`](own_stack/README.en.md) (EN)
- [`own_stack/fpga/README.md`](own_stack/fpga/README.md) (PL) · [`own_stack/fpga/README.en.md`](own_stack/fpga/README.en.md) (EN)

Dokumenty polskie są oryginalnymi notatkami roboczymi; `docs/en/` zawiera ich
angielskie tłumaczenia.

## Licencja

MIT — patrz [`LICENSE`](LICENSE). Oprogramowanie producenta oraz publiczne
repozytoria `beketata/sded5-*` nie są tu redystrybuowane; obowiązują ich własne
licencje i prawa autorskie.
