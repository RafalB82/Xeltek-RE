# Plan testu na żywo — pinout 48-pin socketu SP611S/610P

**Dokument dwujęzyczny: [Polski](PLAN_TESTU_PINOUTU.md) · [English](en/PLAN_TESTU_PINOUTU.md)**

Stan: **ZREALIZOWANY (2026-12-23)** — plan zapisany 2026-12-19, wyniki na końcu
dokumentu i w `../own_stack/fpga/pinout/README.md`.

## Stan wyjściowy / ustalenia

- SP611S/610P ma **48-pinowy ZIF DIP** (manual Xeltek: 610P/611S = 48 pinów;
  6100 = 144 piny przez adaptery). Stockowe `GENERAL~.BIN` / `GENERAL_.BIN`
  obsługują skan pinów przez rejestry `0x30000000` (wybór pinu
  `XIL_SOCKET_PIN_NUM`) i `0x30000002` (stan/odczyt; 0=wyjście 0, 1=wyjście 1,
  2=wejście z pull-up/pull-down). Na żywo działa to przez own_stack `cmd 1`
  (sprawdzone dla pin 0: `write 0x30000000=0`, `write 0x30000002=state`,
  odczyt `0x30000002` bit0 = 0/1/1 dla state 0/1/2 na `GENERAL~.BIN`).
- `xeltek.v` z `research/sded5-fpga/` (projekt dla SuperPro 6100/SDED5) ma
  **40 linii socketu**: 17 addr + 16 data + 4 control (RSTIN/CE/OE/WE) +
  ID0 + LOCK + BUSY. Na 48-pin socketze pozostaje **8 linii** poza tym
  zbiorem. Trzeba też potwierdzić, że przypisanie balli XC2S50E z UCF
  (6100) odpowiada fizycznemu socketowi SP611S.
- `sded5-algo` pokazuje, że w oryginalnej architekturze występują też
  **statyczne poziomy** przez rejestry przesuwne + klucze tranzystorowe
  (`SOCKET_CLK1/2/3_DATA`, `SOCKET_Strobes`, `SOCKET_Keys_*`,
  `SOCKET_SetupPowerPins`, `SOCKET_PowerOn/Off`). Część z 8 nieznanych
  pinów może więc nie być dynamicznymi liniami FPGA.
- `own_stack` obecnie nie steruje zasilaniem gniazda ani statycznymi
  kluczami (`cmd 8/18/79/136` = no-op); `cmd 1` obsługuje zapis/odczyt
  słowa w `0x30000000..0x300000FF`.

## Rekomendacja podstawki (zamiast samych 100 kΩ do GND)

100 kΩ do GND to za słaby i jednostronny test (nie odróżnia Hi-Z od
wymuszonego 0, nie sprawdza Voh/Vol pod obciążeniem ani progów wejściowych).
Minimum:

- socket saver / przejściówka **DIP-48** wpinana w ZIF (chroni gniazdo),
- **22 kΩ** (zakres 10–47 kΩ) z każdego pinu do wspólnej szyny **BIAS**,
- BIAS przełączany zworką/przekaźnikiem **GND ↔ zewnętrzne 3,3 V**
  (zasilacz z limitem prądu, wspólna masa z programatorem),
- pady testowe / złącze 2×24 na wszystkie piny,
- opcjonalnie ruchomy rezystor obciążenia 1 kΩ / 10 kΩ testowany pojedynczo.

Dopiero potem (opcjonalnie) aktywna podstawka z MCU 3,3 V (RP2040/STM32 +
ekspandery I/O, np. 3× MCP23017) z rezystorami szeregowymi 1–10 kΩ do
automatycznego skanowania całego pinoutu, wykrywania zwarć, Hi-Z i emulacji
SRAM/EEPROM. Prawdziwa pamięć DIP (SRAM 62256/IS61LV256 lub EEPROM 28C256)
to etap końcowy — wymaga zasilania VCC (own_stack go nie włącza) i obejmuje
tylko 28–32 z 48 pinów.

## Testowy bitstream v1 — odczyt znanych 40 linii

Cel: `xeltek_test.v` (wariant `xeltek.v`) z **trójstanowymi `inout`** dla
wszystkich linii socketu, niezależnym OE per linia i odczytem rzeczywistych
padów (IOBUF). Domyślnie po konfiguracji wszystkie OE=0 (Hi-Z).

Proponowana mapa rejestrów (A_i[6:1] jak w oryginale):

| Adres | Rejestr |
|---|---|
| `0x30000010` | `OUT0` — dane `SOCKET_DATA_io[15:0]` |
| `0x30000012` | `OE0` — kierunek danych (1=drive) |
| `0x30000014` | `IN0` — odczyt padów danych |
| `0x30000016` | `OUT1` — `SOCKET_ADDR_o[15:0]` |
| `0x30000018` | `OE1` |
| `0x3000001A` | `IN1` — odczyt padów adresu |
| `0x3000001C` | `OUT2` — `{LOCK, ID0, WE, OE, CE, RSTIN, ADDR[16]}` |
| `0x3000001E` | `OE2` |
| `0x30000020` | `IN2` — odczyt 7 padów + `BUSY` |

Do zrobienia: synteza w ISE 6.3i (sprawdzić, że powstają IOBUFi, a nie same
OBUFT bez ścieżki odczytu), walidacja, test z podstawką: najpierw OE=0 i
odczyt reakcji na zewnętrzny BIAS, potem walking 1/0 na wyjściach.

## Jak sprawdzić pozostałe 8 linii socketu

### Etap A — `GENERAL~.BIN` / `GENERAL_.BIN` jako wzorzec (bez zgadywania balli)

Przez own_stack `cmd 1` przelecieć indeksy `0..47`:

- zapis `0x30000000 = i` (wybór pinu),
- `0x30000002 = 0/1/2` (wyjście 0 / wyjście 1 / wejście z pull-up lub pull-down),
- odczyt `0x30000002` bit 0.

Z podstawką pasywną/aktywną zbudować tabelę **indeks → fizyczny pin DIP** i
sprawdzić, czy wszystkie 48 pinów reaguje dynamicznie oraz które indeksy
odpowiadają liniom z `xeltek.v`. Różnica zbiorów wskaże 8 pozostałych pinów.
Jeżeli któryś pin nie reaguje na `GENERAL~`/`GENERAL_`, to najpewniej jest to
pin statyczny/zasilanie/masa/klucz tranzystorowy — do sprawdzenia analogowo
lub przez ścieżkę `SOCKET_Keys_*`.

### Etap B — jeśli brakujące 8 linii jest dynamicznych: input-scan bitstream

Bezpieczny bitstream `xeltek_probe.v`:

1. zostawić CPU bus i znane 40 linii,
2. **wszystkie pozostałe legalne I/O FT256 skonfigurować jako wejścia Hi-Z**
   (żadnych wyjść; pominąć piny dedicated/config),
3. wystawić je jako kolejne rejestry odczytu przez `A_i` (np. 8×16 bitów).

Na podstawce: wszystkie piny socketu przez 22 kΩ do GND, a kolejno wybrany
nieznany pin przez 10 kΩ podciągany zewnętrznie do 3,3 V (limit prądu).
Odczyt rejestrów skanujących: bit, który się zmienia, wskazuje dokładny
ball/pin XC2S50E podłączony do danego pinu socketu. Następnie dopisać te 8
linii do `xeltek_test.v` / docelowego bitstreamu.

Jeśli pin nie ma połączenia z żadnym skanowanym wejściem FPGA — traktować jako
statyczny/zasilanie/masa i sprawdzić ciągłość/multimetrem lub ścieżką
`SOCKET_Keys`.

## Stan sprzętu po zapisaniu planu (2026-12-19)

- Rigol DP832A: **CH1 OFF, CH2 OFF, CH3 OFF** (potwierdzone `:OUTP?`),
  CH2 po wyłączeniu: `:MEAS:ALL? = 0.0000,0.0000,0.000`; nastawy CH2
  niezmienione (12,001 V / 1,000 A). Programator odłączony od USB
  (brak `6022:5000` na Pi — zasilanie z CH2 wyłączone).
- `rigol-overlay.service` na Pi: aktywny (przywrócony po SCPI);
  `usbgw-autoatach.timer` na zimaboardzie: aktywny.


## Wynik realizacji (2026-12-23)

- Zbudowano i zweryfikowano na żywo `own_stack/fpga/pinout/xeltek_probe.BIN`
  (152 wejścia FT256): przy BIAS=3,3 V (CH1 Rigola 3,3 V/20 mA, wspólna masa
  CH1−/CH2−) 54 balli czytają 1 = 6 stałych (B6,B7,C7,C15,D8,D14) + **48 balli
  gniazda**: `A3 A4 A5 B3 B4 B5 C1 C2 C4 C5 C6 D1 D2 D3 D5 D6 D7 E1 E2 E3 E4
  E6 E7 F1 F2 F3 F4 F5 G1 G2 G3 G4 G5 H1 H2 H3 J1 J2 J3 K1 K2 K3 L1 L2 L3 M3
  N3 N5`. To **nie** 40-liniowa mapa z `research/sded5-fpga/xeltek.ucf` (tylko
  14/40 balli się zgadza).
- Zbudowano `own_stack/fpga/pinout/xeltek_test48.BIN` (48 linii w 3 bankach po
  16, OE/OUT/IN na każdej linii, bezpieczne adresy wolne od aliasu D14).
  Wszystkie 48 linie przeszły testy wzorców, walking-1, walking OE i Hi-Z.
- Pełna mapa fizycznych pinów DIP 1..48 → bank/bit → ball:
  `own_stack/fpga/pinout/sp611s_socket_pinmap.csv` (logi
  `own_stack/live/pinout/pinmap_*.log`).
- **Aliasowanie D14:** FPGA widzi `NWE` także dla zapisów D14 `0x10000000`
  (A_i=12/13,14,16,22), więc rejestry zapisywalne FPGA muszą omijać te adresy.

- **Mapa kanałów stockowego `GENERAL~` (2026-12-23):** dotykanie pinów 1..48
  do GND przy wszystkich kanałach `state=2` (BIAS=3,3 V) dało kolejność
  `CH00..CH23` dla pinów 1..24 i `CH47..CH24` dla pinów 25..48. Pełna mapa
  kanał→pin→ball: `own_stack/fpga/pinout/stock_general_channel_map.csv`.
