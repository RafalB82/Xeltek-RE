# Potencjalne możliwości rozszerzenia funkcjonalności SP611S — FPGA, zasilanie, glitching i inne kierunki

**Dokument dwujęzyczny: [Polski](MOZLIWOSCI_ROZSZERZENIA_SP611S.md) · [English](en/SP611S_EXTENSION_ANALYSIS.md)**

Stan analizy: **2026-12-24** — analiza wykonalności oparta na naszych własnych pomiarach na żywo na SP611S
(pinout 48 balli gniazda, mapa kanałów `GENERAL~`, pomiary napięć DAC multimetrem Sanwa PC7000, działający
sterownik LCD 20×4) oraz na **praktycznych buildach ISE 10.1** (`xst → ngdbuild → map → par → trce → bitgen`)
dla docelowego FPGA **Xilinx XC2S50E-6FT256**. Jest to analiza wykonalności — **bitstreamy ewaluacyjne nie zostały
wgrywane na żywe FPGA** i żadne układy docelowe nie były glitchowane.

## 1. Cel i ogólna ocena

Pomysł: wykorzystać programator **Xeltek SP611S** (FPGA XC2S50E + tor zasilania DAC V1–V4 + macierz kluczy +
linie gniazda ZIF-48 + procesor ARM AT91SAM9G20 + LCD 20×4 + USB High-Speed) nie tylko do programowania,
lecz jako uniwersalne narzędzie diagnostyczno-pomiarowe, w szczególności do **fault injection (glitchingu
zasilania i zegara)** w celu badań nad zabezpieczeniami przed odczytem pamięci.

**Ocena ogólna:**
- **Bitstream FPGA do precyzyjnego sterowania czasem (impulsy, opóźnienia, sweep, trigger, gating zegara)
  jest wykonalny z dużym zapasem zasobów** — potwierdzone budową testowego rdzenia do pliku `.bin` w rozmiarze
  dokładnie **78 756 B** i zachowaniem się czasu przy zegarze 100 MHz.
- **Bitstream sam w sobie nie zrobi szybkiego spadku napięcia VDD:** wbudowany w SP611S tor DAC + regulatory +
  macierz kluczy steruje się z CPU programowo (mikro-/milisekundy) i jest filtrowany pojemnościami. Nadaje się do
  **nastawy napięcia statycznego** oraz **cyklowania zasilania między próbami**, ale skuteczny glitch napięciowy
  rzędu dziesiątek–setek ns wymaga zewnętrznego **obwodu crowbar (szybki MOSFET + driver bramki)** sterowanego
  pinem FPGA, z izolowanym lokalnym zasilaniem badanego układu.
- **Na SP611S występuje ograniczenie źródła zegara FPGA:** w Spartan-IIE globalne bufory zegara wymagają pinów
  GCLKIOB, a piny GCLKIOB **nie są wyprowadzone do gniazda ZIF-48** (jeden z nich to strob CPU `NWE`). Trzeba to
  rozstrzygnąć prostym testem na żywo (czy `T8/T9/C8` mają oscylator na płycie) albo architekturą liczników na
  lokalnym/pierścieniowym zegarze lub liniami opóźniającymi.

## 2. Fundament, który już mamy zweryfikowany na żywo na SP611S

1. **Wszystkie 48 linii gniazda ZIF-48 trafiają bezpośrednio na niezależne IOB FPGA XC2S50E** (mapa 48 balli
   w `own_stack/fpga/pinout/sp611s_socket_pinmap.csv`, mapa `DIP pin ↔ ball` zweryfikowana sondą).
   Własny bitstream `xeltek_test48.BIN` przeszedł live test **48/48 linii** jako pełne `IOBUF` z niezależnym
   sterowaniem wyjścia, bramką trójstanową (Hi-Z) i odczytem padów.
   - Dzięki własnemu bitstreamowi **nie jesteśmy uzależnieni od mapy kanałów stockowego `GENERAL~`** (w którym
     kanały CH24..CH47 odpowiadają pinom DIP 48..25 w odwrotnej kolejności) — w UCF przypisujemy konkretne
     funkcje dokładnie do balli żądanych pinów DIP.
2. **Magistrala CPU ↔ FPGA (EBI CS2, 16-bit `strh`/`ldrh` pod `0x30000000`):**
   - FPGA ma piny `A_i[6:1]`, `D_io[15:0]`, `NRD_i_n`, `NWE_i_n` (`B8` — fizycznie GCLKIOB!), `NCS2_RD_i_n`.
   - Własne rejestry zapisywalne muszą omijać adresy, przy których FPGA widzi zapisy CPU do kontrolera USB D14
     (`A_i ∈ {12,13,14,16,22}`, odpowiednio m.in. `INT 0x18`, `BUFLEN 0x1C`, `DATA 0x20`, `EPINDEX 0x2C`,
     a także obszar rejestrów D14 `0x00–0x2C`). W naszych testach i w `xeltek_test48` bezpieczne i potwierdzone
     live adresy zapisu to m.in. `A_i = {8, 9, 10, 11, 15, 17, 18, 19}` (bajty `0x10, 0x12, 0x14, 0x16, 0x1E,
     0x22, 0x24, 0x26`), a odczytowe także `A_i = 21, 23, 24` (`0x2A, 0x2E, 0x30`).
   - Zmiana parametrów z CPU po EBI (kilka słów) trwa dziesiątki µs, ale **sama sekwencja czasowa musi być
     wykonywana w logice FPGA** — opóźnienia programowe CPU przez USB są za wolne i zbyt niestabilne.
3. **Bitstream ładowany do RAM FPGA (lotny):** przez `cmd 2` lub bezpośrednio bit-bangiem ARM z obrazu `.usb`
   (PA7 CCLK, PB6 DIN, PA13 PROGRAM, PA14 DONE, PC6 INIT, 78 756 B, bity odwrócone w bajcie LSB-first).
   - Zmierzony czas konfiguracji: ok. **1,5–1,6 s** na pełny bitstream (w `sp601SST` i w `own_stack`).
   - Brak zużycia SPI flash i możliwość **dynamicznego przełączania bitstreamów** zależnie od trybu pracy
     (np. tryb: pin-driver / analizator / silnik glitcha).
4. **Tor zasilania i DAC (pomiar live z multimetrem Sanwa PC7000):**
   - Port szyny DAC/LCD: **`0x30040004`** (`strh`), kanały DAC: **`0x30040008 + 2*ch`** (`ch=0..3`: V1, V2, V3, V4),
     sterowanie stroben `PA16` (E), `PA17` (RW), `PB25` (D7_Z). W `POWER_SetVCCs` firmware dodaje `+7` do kodu
     dla kanałów 1 i 2, dla kanału 3 limit `0xC6` (198), dla 0..2 limit `0xA3` (163).
   - Macierz przełączników analogowych: porty bit-serial `0x30080000`, `0x30080002`, `0x30080004` i strob
     zatrzasków `0x30040002` (wartości `7`/`4` → `0`).
   - Zmierzone empirycznie pary (surowy kod zapisywany do DAC → zmierzone napięcie na pinie gniazda):

     | Szyna | Pin gniazda (kanał DAC) | Surowy kod DAC | Zmierzone napięcie (Sanwa PC7000) | Warunki pomiaru |
     |---|---|---|---|---|
     | V1 (`ch0`) | Pin 1 | 120 | **12,0 V** (w `Calibrate` bez `+7`) i **12,023 V** (w eksperymencie bez `+7` dla ch1/ch2) | `Calibrate` / wariant RAM |
     | V2 (`ch1`) | Pin 25 | 57 (kod wejściowy 50 + 7) | **5,1 V** | oryginalny `Calibrate` |
     | V2 (`ch1`) | Pin 25 | 40 (kod 33 + 7) | **3,78 V** | oryginalny `Calibrate2` |
     | V2 (`ch1`) | Pin 25 | 33 (bez dodawania 7) | **3,12 V** | eksperyment w RAM bez `+7` |
     | V3 (`ch2`) | Pin 48 | 57 (kod 50 + 7) | **5,1 V** | oryginalny `Calibrate` |
     | V3 (`ch2`) | Pin 48 | 25 (kod 18 + 7) | **2,3 V** | oryginalny `Calibrate2` |
     | V3 (`ch2`) | Pin 48 | 18 (bez dodawania 7) | **2,06 V** | eksperyment w RAM bez `+7` |

   - Wniosek: regulatory i DAC są sprawne i liniowo sterowalne kodem (skala ok. ~0,09–0,1 V/kod), ale wymagają
     charakteryzacji statycznej (najlepiej krzywej kalibracyjnej per kanał odczytywanej sondą ADC multimetru).
   - Szyna V4 zasila stopień wyjściowy pin-driverów (w spoczynku kod 70 w `sp601SST`, podczas testów kod 170).
   - Strony `0x30040000` (LED/brzęczyk zapis, bit 7 przy odczycie używany jako flaga prądowa) i `0x30040004`
     (współdzielony z LCD!) — pisanie po LCD jednocześnie z zapisem DAC wymaga synchronizacji programowej.
   - Szczegóły w [ANALIZA_SP601SST_FPGA.md](ANALIZA_SP601SST_FPGA.md).
5. **Własne firmware ARM w RAM (`own_stack`) i fizyczny ekran LCD 20×4:**
   - Bare-metal C++ (`arm-none-eabi-g++ 14.2.1`) pod `0x20000000`, komunikacja z hostem po USB High-Speed
     (`6022:5000`), lokalny szybki dostęp do rejestrów EBI CS2.
   - Działający sterownik LCD na `0x30040004` — **potwierdzony na fizycznym ekranie zdjęciem i wizualnie**
     (patrz [LCD.md](LCD.md)). Może pokazywać lokalnie postęp zamiatania, bieżące `delay`/`width`, liczbę
     prób i trafień, nawet gdy host PC jest odpinany.

## 3. Twarde zasoby XC2S50E i wyniki ewaluacji ISE 10.1

### 3.1. Zasoby układu (z raportów ISE 10.1 dla `xc2s50e-6ft256`)

| Zasób | Liczba / pojemność | Źródło pomiaru |
|---|---|---|
| Slices | **768** | `map` (`out of 768`) |
| LUT 4-wejściowe / przerzutniki | **1 536 LUT / 1 536 FF** | `map` |
| Pamięć LUT RAM (dystrybuowana) | realizowana jako RAM 32×1 (po 2 LUT na 32×1) | `map` (`Number used for 32x1 RAMs`) |
| Bloki Block RAM | **8 bloków `RAMB4`** (po 4 Kibit = 512 B przy szerokości 8 bit; łącznie **32 Kibit = 4 KiB**) | build testowy `RAMB4_S8`: `map` `Number of Block RAMs: 1 out of 8` |
| Bonded IOBs (paczka FT256) | **178** | `map` |
| Sieci globalnego zegara GCLK | **4** | `map` (`Number of GCLKs: ... out of 4`) |
| Piny GCLKIOB (piny zegarowe paczki) | **4**: `T9` (GCLKPAD0), `T8` (GCLKPAD1), `B8` (GCLKPAD2), `C8` (GCLKPAD3) | `partgen` → `xc2s50eft256.pkg` + kontrola `map` |
| Bloki DLL (`CLKDLL` / `CLKDLLE`) | **4** | `map` (`Number of DLLs: 1 out of 4`) — prymityw `DCM` **nie istnieje** dla `spartan2e` |

Różnice architektoniczne istotne przy projektowaniu zegara:
- Dla Spartan-IIE trzeba używać **`CLKDLL` lub `CLKDLLE`** (wyjścia `CLK0`, `CLK2X` z mnożnikiem 2×, `CLKDV`
  dzielnik np. 2.0, `CLK90/180/270`); **nie ma** dzielnika/mnożnika ułamkowego `CLKFX` (ten pojawił się dopiero
  w `DCM` Spartan-3/Virtex-II). W `ngdbuild` próba użycia `DCM` daje błąd
  `Symbol 'DCM' is not supported in target 'spartan2e'`.
- Reguła sprzętowa narzucana przez `map` (`MapLib:93`): **każdy `IBUFG` i `BUFGP` od pinu wejściowego wymaga
  fizycznego miejsca `GCLKIOB`** — zwykły pin gniazda ZIF podpięty pod zegar FSM bez wyłączenia bufora globalnego
  powoduje błąd mapowania.

### 3.2. Sprawdzenie powiązania pinów GCLKIOB z płytą SP611S

Porównanie 4 pinów GCLKIOB z 48 ballami gniazda i UCF magistrali CPU:

| Pin GCLKIOB (FT256) | Rola w FPGA | Czy na ZIF-48? | Co wiemy o połączeniu na SP611S |
|---|---|---|---|
| `T9` | GCLKPAD0 | **Nie** | Nieznane (nie wyszedł w skanie balli gniazda pod BIAS — prawdopodobnie NC, podciągnięcie lub oscylator płyty) |
| `T8` | GCLKPAD1 | **Nie** | Nieznane (jak wyżej) |
| `B8` | GCLKPAD2 | **Nie** | **Podpięty do CPU `NWE_i_n`** — to strob zapisu EBI CPU, nie okresowy zegar (bursty; nie nadaje się jako `CLKIN` do DLL) |
| `C8` | GCLKPAD3 | **Nie** | Nieznane (jak `T9`/`T8`) |

### 3.3. Ewaluacyjny silnik glitcha — zmierzone wyniki buildu i czasu

Zbudowano w ISE 10.1 (pliki robocze lokalnie w `/tmp/opencode/glitch_eval`, poza repo) dwie klasy testów:

**Wariant `glitch_clkb` — zegar z pinu GCLKIOB (`T9`) przez `IBUFG` + `CLKDLL` (`CLK2X`) + `BUFG` — PEŁNY BUILD OK:**
- Zawartość logiczna (realny, użyteczny rdzeń, nie sztuczny test):
  - 8 rejestrów konfiguracyjnych CS2 omijających aliasy D14 (`ctrl` — arm, tryb 0/1/2, polaryzacja zbocza triggera,
    `out_en`; `delay_l` 16-bit, `delay_h` 8-bit → **opóźnienie 24-bit**, `width` **16-bit**, `gap` **16-bit**,
    `sweep` — maska jittera LFSR na najmłodsze bity opóźnienia i krok zwiększania opóźnienia po próbie),
  - maszyna stanów 4-stanowa (`IDLE → DELAY → PULSE → GAP`), synchronizator zbocza zewnętrznego triggera,
    **LFSR 16-bit** do losowego przesunięcia czasu,
  - tryby: impuls crowbara (`crowbar_out`), bramkowanie zegara celu (`gated_clk_out` wycinający okresy zegara
    wejściowego z pinu), impuls sprzężony z linią resetu celu,
  - 16 linii banku C jako pełne IOBUF sterowane z CPU dla komunikacji z układem docelowym (np. UART/GPIO/SWD),
    reszta linii w Hi-Z z odczytem do rejestrów statusu, status i liczniki odczytywalne przez CPU przez CS2.

| Parametr | Wynik z ISE 10.1 |
|---|---|
| Przebieg buildu (`xst → ngdbuild → map → par → trce → bitgen`) | **Wszystkie kroki zakończone bez błędów** |
| Plik `.bin` | **78 756 B** (dokładny rozmiar formatu Xeltek, po odwróceniu bitów gotowy do `cmd 2`) |
| Zużycie LUT | **372 / 1 536 (24%)** (łącznie z route-through 392 LUT = 25%) |
| Zużycie FF | **179 / 1 536 (11%)** |
| Slices zajęte | **267 / 768 (34%)** |
| IOB zajęte | **72 / 178 (40%)** (48 gniazda + 16 D + 6 A + 3 strobe + 1 zegar) |
| DLL / sieci GCLK / GCLKIOB | 1/4 DLL, 3/4 GCLK (w tym BUFG zegara CPU), 2/4 GCLKIOB |
| Sieć zegara `sys_clk` | globalna `GCLKBUF0`, fanout 42, **skew sieci 0,057 ns**, maks. opóźnienie netto 0,401 ns |
| Constraint zegara wyprowadzony z `TIMESPEC` na `CLKIN` (`20 ns` = 50 MHz → `CLK2X` = `10 ns` = 100 MHz) | **Timing spełniony: setup slack `+0,127 ns`, hold slack `+1,657 ns`, timing score = 0 błędów** |
| Pozostałe ścieżki bez ręcznego constraintu (raport `trce -u`) | minimalny okres **11,905 ns (~84,0 MHz)** — przy produkcyjnym V1 należy jawnie objąć `TIMESPEC PERIOD` także domenę magistrali CS2 i ścieżki pad↔rejestr, żeby całość miała formalny slack |

**Wniosek z tej syntezy:** rozdzielczość sterowania czasem **10 ns / krok** (przy zegarze wewnętrznym 100 MHz)
jest osiągalna. Przy 10 ns/krok:
- opóźnienie 24-bit: krok 10 ns, zakres od 0 do ~167 ms,
- szerokość impulsu 16-bit: krok 10 ns, zakres 10 ns – ~655 µs.

### 3.4. Co się nie udało lub wymaga dopracowania (uczciwy status ewaluacji)
- **Zegar z pinu gniazda ZIF przez globalny `BUFG`:** nie działa na `LINE_A[15]` (`D6`) — XST sam wstawił `BUFGP`
  i `map` zgłosił `MapLib:93` (wymagany GCLKIOB). Próba wymuszenia `-bufg 0` w XST blokowała `BUFG` również dla
  `NWE_i_n` (`B8`), co wywołało kolizję pakowania IOB na GCLKIOB. Można to obejść projektowo (rejestry konfiguracji
  przeniesione do jednej domeny `sys_clk` z synchronicznym odczytem szyny zamiast taktowania FSM z `posedge NWE`),
  ale **nie zostało to jeszcze przetestowane do końca w `map`**.
- **Oscylator pierścieniowy (ring oscillator) z `INV`:** `map` wyciął pętlę kombinacyjną i przyciął zależne
  rejestry (`MapLib:978/979`). Standardowe rozwiązanie wymaga jawnych `LUT1` z `INIT` i ograniczeń położenia
  `LOC`/`RLOC` oraz blokady scalania — **wymaga osobnego testu**, nie liczymy go jako potwierdzonego rozwiązania.
- **Lotny bitstream:** po wyłączeniu zasilania bitstream znika — w sesji live programator wymaga zasilania z
  Rigola CH2 (High-Speed USB).

## 4. Dwa kierunki realizacji glitchingu i ich wymagania sprzętowe

### 4.1. Voltage glitching (impuls na zasilaniu VDD) z crowbarem

Dlaczego nie sam DAC/macierz SP611S:
- Nastawa DAC i przełączanie macierzy kluczy wykonywane programowo przez AT91 mają czas rzędu dziesiątek–setek µs
  plus stałą czasową wyjścia regulatora (pomocniczo mierzony pomiar multimetrem stabilizował się w sekundach okna
  kalibracji — same napięcia statyczne były dobre, ale są to tory „wolnego prądu stałego”, nie szybkie impulsy).
- Kondensatory odsprzęgające przy VDD badanego układu tłumią gwałtowne zmiany VDD — sama zmiana kodu DAC w SP611S
  praktycznie nigdy nie wygeneruje czystego spadku napięcia o szerokości 50–300 ns.

Docelowa topologia z crowbarem:

```
Zasilanie SP611S (12 V CH2 Rigola) / lub osobny zasilacz 12 V
        │
        ▼
┌─────────────────────── adapter docelowy (zewnętrzna PCB) ───────────────────────┐
│  Izolowany regulator LDO / DC-DC dla CELU (np. 3,3 V lub 1,8 V, ~0,2–0,5 A)      │
│        │ VDD_TARGET (linia zasilania TYLKO układu docelowego)                    │
│        ├──────────────► do pinu VDD badanego układu                              │
│        │                    (kondensatory VDD celu odpinane / ograniczane!       │
│        │                     przez zworki lub wyciągnięcie elementów)           │
│        │                                                                        │
│        ▼                                                                        │
│   D–N-MOSFET crowbar (niski Rds_on, szybkie przełączanie, blisko pinu VDD)       │
│        S ──► GND                                                                │
│        G ◄── driver bramki (np. TC442x lub bezpośrednio dla małego Qg) ◄──┐      │
│                                                                          │      │
│  Konwertery poziomów (1,8 V / 3,3 V / 5 V) dla UART / SPI / SWD ◄──► pin celu     │
└──────────────────────────────────────────────────────────────────────────┼──────┘
                                                                            │
                          linie sygnałowe z ZIF-48 / wyjście FPGA (LINE_B[0])│
                          LINE_B[0] FPGA ──► bramka (driver)                 │
                          LINE_B[1] FPGA ──► RESET układu docelowego         │
                          LINE_A[0] FPGA ◄── sygnał triggera z układu celu   │
```

Zasady bezpieczeństwa tego układu (krytyczne!):
1. **Nie crowbarować wspólnych regulatorów V2/V3/V1 samego SP611S** — zwarcie ich z masą przez MOSFET spowoduje
   zanik zasilania CPU AT91, USB i FPGA lub wyłączenie nadmiarowe zasilacza. Crowbar musi działać na lokalnej
   szynie VDD badanego układu, odizolowanej własnym LDO na adapterze.
2. **Pin FPGA nigdy nie zwiera VDD do GND** — FPGA steruje wyłącznie bramką/driverem MOSFET-a. Linie wejściowe
   FPGA chronimy przed napięciami 5 V/12 V (rezystory szeregowe, diody lub bufor 74LVC; **wejścia Spartan-IIE nie
   są bezwarunkowo odporne na 5 V**).
3. **Narzędzie pomiarowe do strojenia:** multimetrem można nastawić tylko napięcia statyczne. Do weryfikacji
   rzeczywistego spadku VDD podczas crowbara (krawędzie ns, głębokość spadku, dzwonienie) potrzebny jest
   **oscyloskop z sondą 10×** (najlepiej ze sprężynką masy na pinach VDD/GND celu) — do ustalenia, czy mamy go do dyspozycji.

### 4.2. Clock glitching (wycięcie lub zniekształcenie zegara) — lżejsza droga sprzętowa

- W naszym rdzeniu przetestowanym w ISE jest już tryb `gated_clk_out = target_clk & ~glitch_active`
  (zegar z pinu gniazda przechodzi przez bramkę FPGA; szerokość wycięcia liczona zegarem `sys_clk`).
- Zaleta: **bez obwodu mocy i bez usuwania kondensatorów VDD** — sterujemy tylko linią zegara celu.
- Ograniczenie: działa przede wszystkim na układach taktowanych zewnętrznym zegarem lub z wejściem XTAL pracującym
  w trybie bufora/wejścia zegara; jeśli MCU używa wewnętrznego PLL z blokadą, zniekształcenie zegara może spowodować
  utratę blokady i reset zegara zamiast wybranej instrukcji. Wtedy czysty, pojedynczy zniekształcony okres (glitch
  amplitudy/szerokości w jednym cyklu zegara z dzielnika) jest skuteczniejszy niż długie ucinanie.
- Do rozważenia w bitstreamie: rejestr opóźnienia/ szerokości liczony **w domenie samego zegara celu** (np. po
  zsynchronizowaniu licznika do zbocza zegara z pinu) — daje sztywne zliczanie cykli celu zamiast próbkowania
  zegarem FPGA.

## 5. Możliwości rozbudowy samego bitstreamu i firmware ARM

### 5.1. Silnik glitcha — funkcje do dodania ponad rdzeń ewaluacyjny

| Funkcja | Korzyść | Szacunkowe miejsce w XC2S50E |
|---|---|---|
| Podwójny impuls / sekwencja N impulsów z osobnymi opóźnieniami (np. `t1, w1, t2, w2`) | Omijanie okien sprawdzania + po sprawdzeniu; typowe przy RDP (glitch + glitch weryfikacji) | +20–40 LUT / FF — mieści się z dużym zapasem |
| Sweep w sprzęcie (`delay` i `width` inkrementowane co próbę bez zapisu rejestrów przez CPU) | Pętla poszukiwania okna biegnie z maksymalną częstotliwością zegara FPGA, bez narzutu magistrali CPU | +kilka dziesiątek LUT (liczniki i komparatory końca zakresu) |
| Trigger na sekwencji bajtów UART (detektor ramki / bajtu komendy w FPGA) | Synchronizacja z konkretną komendą programującą/odczytującą w bootloaderze | +kilka setek LUT (rx UART + automaty stanów + bufor porównania) |
| Synchronizacja licznika do zegara docelowego (`clk_target`) | Precyzyjne wystrzelenie co do N-tego cyklu zegara celu (wymaga domeny `clk_target` / przejścia zbocza — wymaga starannego CDC) | +50–100 LUT/FF; kluczowe jest ograniczenie skew (patrz §3) |
| Status + flaga `done` + rejestr wyniku próby (`hit`) zapisywany przez ARM po każdej próbie | Szybka pętla na ARM i czytelny postęp na LCD | trywialne |

### 5.2. Pętla sterowania na ARM (`own_stack` `.usb`) + UI na LCD

- ARM AT91SAM9G20 pracuje lokalnie na płycie i czyta/zapisuje rejestry CS2 przez 16-bit `strh/ldrh` — pełny cykl
  obsługi jednej próby (ustaw parametry, `arm`, odczekaj flagę `done` przez poll rejestru FPGA, wyślij komendę
  do układu po UART/SPI/SWD, odczytaj odpowiedź i zapisz wynik) może zajmować **setki µs do kilku ms** — bez
  konieczności przełączania pakietów USB na każdą próbę.
- Host PC po USB (`6022:5000` High-Speed) dostaje gotowe wyniki sweepu, listę udanych okien `(delay, width, jitter)`
  oraz wyrwany firmware/bufor danych (transfery blokowe EP2 jak w naszych `cmd 6` / `0x0c`).
- **Ekran LCD 20×4** może pokazywać na żywo postęp poszukiwania: np. wiersz 1 stały napis/baner, wiersz 2
  `D:xxxxx W:xxx`, wiersz 3 `Try:12345 Traf:4`, wiersz 4 `VDD=3.30V ARM`. Dzięki temu programator działa jak
  samodzielne urządzenie pomiarowe na biurku.

### 5.3. Inne potencjalne rozszerzenia funkcjonalności SP611S (poza glitchingiem)

FPGA i reszta płyty pozwalają również na zupełnie inne użycia — warto wymienić jako rezerwuar pomysłów:

1. **Własne pin-drivery i generatory sekwencji bez stockowych `.BIN`:**
   - już wykazaliśmy `xeltek_test48` (48/48 linii pod kontrolą IOBUF); można zbudować własne warstwy tłumaczenia
     funkcji na piny DIP (z pełną kontrolą mapowania, bez ograniczeń indeksowania stockowego `GENERAL~`).
   - Programowe sterowanie zasilaniem statycznym dla układów o nietypowych wymaganiach (np. zasilanie VPP i VCC
     w odpowiedniej kolejności czasowej z sekwencjonowaniem na FPGA przy sterowaniu matrycą kluczy — z zachowaniem
     bezpiecznych limitów prądowych).
2. **Logic analyzer / rejestrator przebiegów 48 linii z triggerem sprzętowym:**
   - Mamy **8 bloków BRAM po 4 Kibit** (łącznie **4 KiB** pamięci blokowej) oraz wolną pamięć LUT RAM w FPGA.
   - Przy 8 kanałach można zapisać **4 096 próbek** (4 KiB = 32 Kibit / 8 = 4 096 bajtów × 8 bit → dla 8 kanałów po
     1 bicie na kanał = **4 096 próbek** dla wszystkich 8 kanałów jednocześnie!); przy 16 kanałach **2 048 próbek**;
     przy 32 kanałach **1 024 próbki** — przy częstotliwości próbkowania 50–100 MHz to okno rzędu **10–80 µs**
     wysokiej rozdzielczości na okno zdarzenia wyzwalane trigierem, z transferem bufora po CS2 do SDRAM AT91 i dalej po USB do PC.
   - Dodatkowe wejścia analizatora muszą być ograniczone prądowo (linie gniazda są przeznaczone do poziomów logiki
     — nie podawać tam 12 V bez dzielnika!).
3. **Szybkie interfejsy i mostki protokołów na FPGA:**
   - UART o wysokim baudrate, SPI master z taktowaniem sprzętowym, I²C (open-drain przez IOBUF z OE), proste automaty
     SWD/JTAG — przydatne np. do szybkiego odczytu/zapisu flash SPI lub komunikacji z bootloaderami po liniiach ZIF
     (po podpięciu adaptera z odpowiednimi poziomami napięć).
4. **Emulator pamięci EEPROM / układów pomocniczych w BRAM:**
   - 4 KiB BRAM wystarcza np. na emulację I²C EEPROM (np. klasy 24C04/24C08 do 1 KB, z zachowaniem timingów na I²C)
     lub małego SPI EEPROM (kilka setek bajtów do ~4 KiB zależnie od słów) — do testowania adapterów, emulacji
     układów w podstawce lub weryfikacji sekwencji programatora bez wymiany fizycznych układów.
5. **Narzędzie diagnostyczne adapterów i gniazda (rozwinięcie testu pinoutu):**
   - lokalna stacja pomiarowa na LCD: autotest linii gniazda (zwarcia, rozwarcia, podciągania z podstawką rezystorową),
     pomiar czasów propagacji FPGA, test kanałów DAC i napięć z wyświetlaniem wyników na ekranie programatora.

## 6. Szacunkowy nakład pracy i poziom pewności

| Etap / element | Szacunkowy nakład | Pewność oceny |
|---|---|---|
| Synteza silnika czasowego FPGA (rejestry, delay/width, LFSR, trigger, podstawowe tryby) | 1–2 dni | **Wysoka — rdzeń już przeszedł pełny build i timing w ISE 10.1** |
| Dopracowanie architektury zegara FPGA (weryfikacja `T8/T9/C8` na żywo lub pełny build z lokalnym/ring clockiem) | 0,5–2 dni | Średnia-wysoka — zależy od tego, czy na `T8/T9/C8` jest oscylator płyty; bez zegara zegara globalnego trzeba zrobić test `map` z latchami/celem sync |
| Symulacja RTL (testbench automatyczny dla sekwencji i pętli sweep) + pełne pokrycie timingiem `TIMESPEC` | 1–2 dni | Wysoka |
| Firmware ARM `.usb` (pętla prób, UART/SPI do celu, transfer wyników po USB, ekran LCD postępu) | 2–4 dni | Wysoka — mamy działający szkielet `own_stack`, LCD i host Pythona |
| Dry-run bitstreamu na pustym gnieździe / podstawce z rezystorami (pomiar impulsów z pinów) | 0,5–1 dzień | Wysoka — nasz proces uploadu i bitstreamów już działa |
| Zewnętrzny adapter crowbara (PCB, MOSFET, driver, izolowane LDO, konwertery poziomów, przełączniki odłączania C) | 1–3 dni projektu + czas wykonania | Wymaga projektu analogowego i oscyloskopu do pomiaru przebiegów |
| Realne obejście zabezpieczenia odczytu na konkretnym modelu układu | nie do ustalenia z góry | **Zależy od celu**: RDP/BOD/DCF układu, jitter triggera, ograniczenia termiczne/czasowe i możliwość odpięcia kondensatorów VDD |

## 7. Proponowany plan wdrożenia i weryfikacji (bez ryzyka dla płyty)

1. **Krok 0 — pasywny probe zegarów GCLK (`T8/T9/C8`) i VCCO (na żywo, ~15–30 min):**
   - bitstream wejściowy (wszystkie 3 piny GCLK jako wejścia, Hi-Z, żadnych sterowań wyjść), rejestr liczący zbocza
     lub próbki oraz rejestr poziomu statycznego, odczyt przez `cmd 1` na `own_stack`.
   - Jeśli któryś z `T8/T9/C8` zlicza tysiące zboczy w stałym czasie — mamy na płycie oscylator i można podpiąć go
     pod `CLKDLL` (`CLKIN` z GCLKIOB, `CLK2X` do ok. 100 MHz) z natychmiastową globalną siecią zegarową.
   - Jeśli nic nie oscyluje — bierzemy w architekturze bazowej lokalny zegar z pinu triggera/oscylatora celu lub
     ring oscillator i testujemy go przed budową V1.
2. **Etap 1 — bitstream Glitch V1 (kod w repo przez PR):**
   - czysta struktura katalogów `own_stack/fpga/glitch/` (Verilog, UCF z mapą balli z `sp611s_socket_pinmap.csv`,
     `build_ise101.sh` tworzący bitstream 78 756 B w formacie Xeltek i standardowy `.bin` Xilinx, testbench RTL),
   - pełne constraint `PERIOD` dla każdej domeny zegarowej (żeby w `trce` nie było ścieżek bez pokrycia) oraz
     statyczne wyłączenia na rejestry configowe CS2 (łagodne zmiany, ale pomiar rzeczywisty okresu logicznego musi być czysty),
   - test dry-run z hostem na pustym gnieździe (bez crowbara i bez układów — wyjścia logiczne FPGA na linach B0..B3).
3. **Etap 2 — pętla na ARM i status na LCD (w `own_stack` przez PR):**
   - dodanie komendy sprzętowej dla sweepu w `proto.cpp` (parametry: `mode, delay_start, delay_end, delay_step,
     width_start, width_end, width_step, jitter_mask`), status na LCD (z zachowaniem wymaganego napisu
     `Hacked by RafalB82` w wybranym miejscu ekranu), test na sucho z symulatorem triggera.
4. **Etap 3 — bezpieczny adapter mocy crowbara (dopiero po pomiarach oscyloskopowych):**
   - izolowane VDD celu, omierzalne i ograniczone prądowo, sprawdzane na sztucznym obciążeniu (rezystory znamionowe),
     zanim podłączymy prawdziwy układ scalony do próby fault injection.

## 8. Podsumowanie jednym akapitem

Jako platforma sprzętowa SP611S jest zaskakująco dobrą bazą do własnych eksperymentów pomiarowych: ma już 48
bezpośrednich, indywidualnie sterowanych IOB na gnieździe ZIF (sprawdzone live), sterowalne napięcia szyn V1–V4
i macierz przełączników (zmierzone live miernikiem), dostęp do szybkiego ARM AT91SAM9G20 z bezpośrednim dostępem
do EBI CS2, własny sterownik LCD 20×4 (z potwierdzonym na ekranie napisem `Hacked by RafalB82`) oraz USB High-Speed.
Sam bitstream silnika czasowego do glitchingu generowania impulsów jest niewielki (użycie ~24% LUT i ~11% FF w
naszym teście) i osiąga 100 MHz po `CLKDLL`. Główne rzeczy do rozstrzygnięcia leżą poza samym bitstreamem: źródło
okresowego zegara odniesienia (piny GCLKIOB nie są na gnieździe ZIF) oraz konieczność zewnętrznego, izolowanego
toru crowbara z MOSFET-em do szybkiego ściągania VDD badanego układu, a także ograniczenia konkretnego układu
docelowego (jitter triggera i obwody ochrony/BOD).
