# Pinout i testy FPGA gniazda 48-pin (SP611S/610P)

**Dokument dwujęzyczny: [Polski](README.md) · [English](README.en.md)**

Stan: **2026-12-23, zweryfikowane na żywo** na SP611S (XC2S50E FT256,
USB High-Speed, własny `own_stack`). Logi: `../../live/pinout/`.

## Najważniejsze ustalenia

1. **Alisaowanie D14 (ISP1581) na wspólnym EBI.** FPGA widzi `NWE` nie tylko
   dla zapisów do `0x30000000..FF`, ale też dla zapisów do kontrolera USB D14
   (`0x10000000`). `own_stack` pisze w trakcie każdej komendy USB do:
   - `D14_OFF_INT` = `0x18` → `A_i` = 12 (i 13 przy `WR32`),
   - `D14_OFF_BUFLEN` = `0x1C` → `A_i` = 14,
   - `D14_OFF_DATA` = `0x20` → `A_i` = 16,
   - `D14_OFF_EPINDEX` = `0x2C` → `A_i` = 22.

   Dlatego **rejestry zapisywalne w FPGA nie mogą mieć `A_i` ∈ {12,13,14,16,22}**
   (inaczej są nadpisywane danymi USB, np. `0x0040` = 64 na `0x1C`, `0x1000`
   na `0x18`, `0x0002` na `0x2C`). Rejestry tylko do odczytu są bezpieczne.
   Bezpieczne adresy użyte w `xeltek_test48`: `A_i` = 8, 9, 11, 15, 17, 18, 19
   (zapis/odczyt), 21, 23, 24 (odczyt padów). Mapowanie `A_i = addr[6:1]`.

2. **Właściwe 48 linii gniazda SP611S.** `xeltek_probe.BIN` konfiguruje 152
   wolne balle FT256 jako wejścia Hi-Z i udostępnia ich stan w 10 słowach
   `0x30000010..0x30000022`. Wynik:
   - BIAS=GND: 146 zer i 6 jedynek (B6, B7, C7, C15, D8, D14 — inne obwody
     płytki, nie gniazdo);
   - BIAS=3,3 V: 54 jedynki = te same 6 + **48 balli gniazda**:
     `A3 A4 A5 B3 B4 B5 C1 C2 C4 C5 C6 D1 D2 D3 D5 D6 D7 E1 E2 E3 E4 E6 E7
      F1 F2 F3 F4 F5 G1 G2 G3 G4 G5 H1 H2 H3 J1 J2 J3 K1 K2 K3 L1 L2 L3 M3 N3 N5`.
   - Z 40 balli socketowych w `research/sded5-fpga/xeltek.ucf` tylko **14**
     pokrywa się z tymi 48 (`C4 C5 D1 D5 E2 G1 G3 H2 H3 J1 J3 K3 L2 N5`);
     26 to inne piny płytki, a 34 balli gniazda nie ma w tamtym UCF. **UCF
     z `sded5` nie opisuje gniazda SP611S** — nie używać go do pinoutu.

3. **`xeltek_test48.BIN`** — 48 linii gniazda w 3 bankach po 16, każda jako
   IOBUF z OE/OUT/IN:
   - `0x10`/`0x12`: OUTA/OEA, `0x16`/`0x1E`: OUTB/OEB,
   - `0x22`/`0x24`: OUTC/OEC, `0x26`: GEN (bit0; 0 po konfiguracji = Hi-Z),
   - `0x2A`/`0x2E`/`0x30`: INA/INB/INC (odczyt padów).
   Test na żywo (BIAS=3,3 V z CH1 Rigola 3,3 V/20 mA, wspólna masa CH1−/CH2−):
   **48/48 linii przeszło** wzorce `AAAA/5555/FFFF/0000`, walking-1 na każdej
   linii, zwolnienie Hi-Z (3,3 V wygrywa) i walking OE na każdej linii.
   Log: `../../live/pinout/test_pinout48_3v3.log`.

4. **Mapa fizycznych pinów DIP-48** (pin 1..48 → bank/bit → ball) uzyskana
   przez dotykanie kolejnych pinów do GND przy BIAS=3,3 V (`map_pins.py`).
   Logi: `../../live/pinout/pinmap_monitor.log` (pin 1) i
   `../../live/pinout/pinmap_full.log` (piny 2..48). CSV:
   `sp611s_socket_pinmap.csv` i `sp611s_socket_ball2pin.csv`.

| Pin DIP | Bank | Bit | Ball FT256 |
|---:|---|---:|---|
| 1 | A | 2 | A5 |
| 2 | A | 5 | B5 |
| 3 | A | 10 | C6 |
| 4 | A | 1 | A4 |
| 5 | B | 0 | D7 |
| 6 | A | 4 | B4 |
| 7 | B | 5 | E6 |
| 8 | A | 0 | A3 |
| 9 | B | 11 | F5 |
| 10 | A | 3 | B3 |
| 11 | C | 0 | G5 |
| 12 | B | 6 | E7 |
| 13 | B | 10 | F4 |
| 14 | A | 7 | C2 |
| 15 | B | 15 | G4 |
| 16 | A | 6 | C1 |
| 17 | A | 15 | D6 |
| 18 | A | 12 | D2 |
| 19 | A | 14 | D5 |
| 20 | A | 11 | D1 |
| 21 | A | 8 | C4 |
| 22 | B | 2 | E2 |
| 23 | A | 9 | C5 |
| 24 | B | 1 | E1 |
| 25 | C | 11 | L2 |
| 26 | C | 15 | N5 |
| 27 | C | 10 | L1 |
| 28 | C | 14 | N3 |
| 29 | C | 8 | K2 |
| 30 | C | 13 | M3 |
| 31 | C | 7 | K1 |
| 32 | C | 12 | L3 |
| 33 | C | 5 | J2 |
| 34 | C | 9 | K3 |
| 35 | C | 4 | J1 |
| 36 | C | 6 | J3 |
| 37 | C | 1 | H1 |
| 38 | C | 3 | H3 |
| 39 | C | 2 | H2 |
| 40 | B | 14 | G3 |
| 41 | B | 12 | G1 |
| 42 | B | 9 | F3 |
| 43 | B | 13 | G2 |
| 44 | B | 3 | E3 |
| 45 | B | 7 | F1 |
| 46 | A | 13 | D3 |
| 47 | B | 8 | F2 |
| 48 | B | 4 | E4 |

## Mapa kanałów stockowego `GENERAL~` (2026-12-23)

Przy `GENERAL~.BIN` (wszystkie kanały w stanie 2 = wejście z pull-upem,
BIAS=3,3 V, dotykanie fizycznych pinów 1..48 do GND) kolejność kanałów była
następująca (log `../../live/pinout/stock_channel_map7.log`):

- piny **1..24 → CH00..CH23** (rosnąco; pin N → CH[N−1]),
- piny **25..48 → CH47, CH46, …, CH24** (malejąco; pin 25 → CH47,
  pin 48 → CH24, czyli CH = 72 − pin).

Pełna mapa kanał→pin DIP→ball: `stock_general_channel_map.csv`
(`channel,dip_pin,bank,bit,ball`) oraz odwrotna `stock_general_ball2channel.csv`.
Przykłady: `CH00 → pin1 → A5`, `CH23 → pin24 → E1`, `CH24 → pin48 → E4`,
`CH47 → pin25 → L2`. Mapa balli została dodatkowo potwierdzona kontrolnie na
`xeltek_test48`: pin 1 → A5, pin 24 → E1, pin 25 → L2, pin 48 → E4
(log `../../live/pinout/pin_contact_check2.log`).

## Pliki

| Plik | Znaczenie |
|---|---|
| `xeltek_probe.v/.ucf`, `out/xeltek_probe.BIN` | bitstream sondujący 152 wejścia Hi-Z; `xeltek_probe_map.txt` mapuje bit→ball |
| `xeltek_test48.v/.ucf`, `out/xeltek_test48.BIN` | test 48 linii gniazda (3×16 banki); `xeltek_test48_map.txt` mapuje bank/bit→ball |
| `sp611s_socket_pinmap.csv` | `dip_pin,bank,bit,ball` |
| `sp611s_socket_ball2pin.csv` | `ball,dip_pin,bank,bit` |
| `stock_general_channel_map.csv` | `channel,dip_pin,bank,bit,ball` (mapa kanałów `GENERAL~`) |
| `stock_general_ball2channel.csv` | `ball,channel,dip_pin,bank,bit` |
| `build_pinout.sh` | budowa obu bitstreamów natywnym ISE 10.1 (bez modyfikacji UCF/źródeł) |
| `out/` | bitstreamy Xeltek (bity odwrócone w bajcie), `.bit`, raporty map/par/syr |

## Budowa

```bash
/home/rafal/xeltek/own_stack/fpga/pinout/build_pinout.sh
```

Wymaga natywnego ISE 10.1 (`/home/rafal/ise101_inst/ISE/settings32.sh`;
można nadpisać `ISE_SETTINGS`). Generuje `out/xeltek_test48.BIN` i
`out/xeltek_probe.BIN` (78 756 B, nagłówek `FF FF FF FF 55 99 AA 66`).

## Test i mapowanie na żywo

```bash
# test 48 linii (BIAS=3,3 V)
sudo env PYTHONPATH=/tmp/sp611probe/pylib SP611_ROOT=/tmp/sp611probe \
    OWN_ROOT=/tmp/sp611probe/own_stack python3 host/test_pinout.py test --bias 3v3

# skan balli (probe)
sudo env ... python3 host/test_pinout.py probe

# monitor mapowania: dotykać piny 1..48 do GND
sudo env ... python3 host/map_pins.py
```

Uwaga: `own_stack` nie steruje zasilaniem gniazda ani kluczami; BIAS 3,3 V
podaje zewnętrzny zasilacz (tu CH1 Rigola DP832 3,3 V / 20 mA z **wspólną
masą** CH1−/CH2−; bez wspólnej masy 3,3 V pływa względem FPGA). Przy 22 kΩ
maksymalny prąd wszystkich 48 linii to ~7,2 mA, poniżej limitu 20 mA.
