# Analiza narzędzia diagnostycznego `Xeltek-6100N-Test.zip` pod kątem sterowania FPGA w SP611S

**Dokument dwujęzyczny: [Polski](ANALIZA_SP6K_TEST_FPGA.md) · [English](en/SP6K_TEST_FPGA_ANALYSIS.md)**

> **Aktualizacja (2026-12-24):** Do `Xeltek_test/` dostarczono już **`sp601SST.usb`** (oraz `sp600PST.usb` i
> `PrgAdapterID.exe`) z publicznego katalogu Xelteka <https://www.xeltek.com/software/dxwritingtool/>. Zgodnie z oficjalną
> listą `xsp611s.csv` to właśnie **`sp601SST.usb`** (`06-SP601sTEST`, wpis `##################66666666666TST`) jest
> właściwym self-testem dla SP611S — **został on również uruchomiony na żywo na SP611S z pozytywnym wynikiem**
> (`PinLogic`, `GND`, `PinDrv1–3` PASS + pomiary napięć). Jego pełna analiza i wyniki na żywo są w dokumencie
> [ANALIZA_SP601SST_FPGA.md](ANALIZA_SP601SST_FPGA.md). Poniższy dokument opisuje **statycznie** 144-pinowy `sp6k__st.usb`.

Data analizy: 2026-12-24. Analiza **statyczna** (odszyfrowanie obrazu ARM + deasemblerka Capstone/objdump
+ korelacja z bazą `.wrz`/`.wls` `nsp61x_2026-01-29` i publicznym źródłem `sded5-algo`).
**Samego obrazu `sp6k__st.usb` nie uruchamiano na żywej płycie SP611S** (testy live wykonano na właściwym dla SP611S `sp601SST.usb`).

## 1. Zawartość katalogu `Xeltek_test/`

Katalog zawiera 4 paczki serwisowe (cały katalog `Xeltek_test/` jest objęty `.gitignore` — narzędzia i pliki `.usb`
można pobrać publicznie ze strony Xelteka **<https://www.xeltek.com/software/dxwritingtool/>**, gdzie znajdują się m.in.
`PrgAdapterID.exe`, `sp601SST.usb`, `sp600PST.usb`, `sp6k__st.usb`, `sp5k__st.usb` oraz `sp5k__sn.usb`):

| Paczka | Pliki | Format obrazu | Dla modelu / epoki |
|---|---|---|---|
| `Xeltek-6100N-Test.zip` | `sp6k__st.usb` (45 564 B, 2023-02-11), `SP6100 Hardware Test Instructions.pdf` (3 str.) | `.usb` z nagłówkiem ASCII-hex + XOR `nsp61x` | **SP6100 / SP6K (144-pin chassis)**, podany jako test `SP6K__ST` |
| `Xeltek-SP5000-Test.zip` | `sp5k__st.usb` (37 152 B, 2009), `SuperPro 5000 Programmer Hardware Test_Customer.doc` | surowy obraz ARM bez nagłówka 16 B (`23 00 00 ea`) | starsze **SP5000** (SHA-256 `1e150d46…`) |
| `Xeltek-SP5004GP-Test.zip` | `sp5k__st.usb` (37 152 B, 2009), `5004GP HW Test Guide.doc` | identyczny plik jak wyżej (ten sam SHA-256) | starsze **SP5004GP** |
| `sp3000uTEST-Archive.zip` | `TSETUSB1.USB` (13 344 B, 2005), `readme.txt` | tekstowy hex-dump ASCII (`00000000: 2300 00ea …`), powtórzony blok nagłówka | **SP3000U** (test przez kartę CF, urządzenie `####..111...`) |

Najnowsza i jedyna paczka w formacie `.usb` zgodnym z `nsp61x` to **`Xeltek-6100N-Test.zip`**.

## 2. Procedura z PDF-a i powiązanie z bazą SP611S

PDF („SuperPro 6100 Hardware Self-test Procedure”, Xeltek Sunnyvale):
1. Plik `sp6k_st.USB` (w zipie `sp6k__st.usb`) trafia do `C:\SP6100\algo1`.
2. Wybiera się producenta `Xeltek` i urządzenie **`####..111...TST`**
   (na zrzucie: 18× `#`, 11× `1`, `TST`; pasek tytułu: `… 1000H*8 144Pins MCPU`, `Algo: SP6K__ST`).
3. W `Edit Auto` po lewej są 13 funkcji, a w prawym (docelowym) zestawie **Auto** jest 10 pozycji
   (bez `Cf Write`, `Cf Verify`, `Cf Read`):
   `TEST PinLogic`, `TEST GND`, `TEST PinDriver`, `TEST PinDrv1`, `TEST PinDrv2`, `TEST PinDrv3`,
   `Calibrate`, `Calibrate2`, `TEST FRAM`, `TEST_TYPE`.
4. Podstawka **ZIF48 DX0001** (DIP-48), bez układów i bez innych adapterów; uruchomienie `Auto`.
5. Kalibracja napięć mierzona multimetrem względem **Pin 24 = GND**:
   - `VP1` na **Pin 1 i Pin 2** = **12,0 V ± 0,2 V**
   - `VP2` na **Pin 23, 25, 47, 48** = **5,0 V ± 0,2 V** (w logu stringi wspominają też 71,72 / 73,74 — skala 144-pin)
   - drugi krok (`Calibrate2`): `VP3` = **3,3 V** na Pin 23, 25 i `VP4` = **1,8 V** na Pin 47, 48.
6. Warunek OK: brak list numerów pinów pod każdym etapem Pin-Driver Test (nawet gdy widnieje `Operate OK!`).

### Rekord urządzenia w naszej bazie `nsp61x_2026-01-29`

W `unpacked/USBLIB/device.wrz` + `mic.wls` (`category = 4`, MIC) istnieją **trzy** testowe wpisy tej rodziny:

| Nazwa w `device.wrz` | Tag `0x03` | Tag `0x06` (piny) | Tag `0x09` (algo `.usb`) | Tag `0x0e` (pin-driver) | Tag `0x1f` |
|---|---|---|---|---|---|
| `##################11111111111TST` (off `0xA37273`) | `01-SP6KTEST` | **144** | **`SP6K__ST`** | **`general~`** | `'012'` |
| `##################66666666666TST` (off `0xA373A0`) | `06-SP601sTEST` | **48** | **`SP601SST`** | **`general~`** | `'012'` |
| `##################88888888888TST` (off `0xA373DF`) | `08-SP600pTEST` | **48** | **`SP600PST`** | **`general~`** | `'012'` |

Wnioski z bazy:
- `sp6k__st.usb` z tego zipa to **oficjalny algorytm testowy `SP6K__ST`** dla rodziny 144-pin (SP6K / SP6100),
  nie wariant dla SP601S/SP611S.
- Dla naszej klasy sprzętu (48 pinów, SP601S/SP611S) baza ma przewidziany **dedykowany** algorytm
  **`SP601SST`** (wpis `06-SP601sTEST`, 48 pinów, pin-driver `general~`) — oraz `SP600PST` dla SP600P.
- Plików `SP6K__ST.usb`, `SP601SST.usb` ani `SP600PST.usb` **brak** w standardowych archiwach
  `USBALGO6.ZIP` / `USBALGO7.ZIP` / `USBALGO8.ZIP` z wydania `nsp61x_2026-01-29` — producent rozdaje je osobno
  w paczkach serwisowych (tak jak tutaj dostarczono `SP6K__ST` pod nazwą `sp6k__st.usb`).
  W standardowym `USBALGO8` jest natomiast `sp5kST.usb` (`SP5KTEST` — test 144-pin z napięciami na Pin 1 / 25 / 48 / 24).

## 3. Format i odszyfrowanie `sp6k__st.usb`

- Rozmiar pliku: `45564` B (`0xB1FC`), w tym nagłówek 16 B i obraz ARM `45548` B (`0xB1EC`).
- Nagłówek (hash code): **`3282084d01f355c5`**
- Klucz XOR: `MD5("Hash Code(61xx) is 3282084d01f355c5")[:16]` ASCII = **`c270485714fb22ce`**
- Region XOR: standardowo od offsetu `0x110` obrazu, `0x250` bloków po 16 B co `32` B (`tools/usb_algo.py`).
- Obraz wynikowy linkowany pod **`0x20000000`** (wektor 0: `2d 00 00 ea` = `b 0x200000bc`); wektory IRQ/FIQ
  (`+0x20..+0x5c`) to `ldr pc, [pc, #…]` — to **samodzielny, pełny obraz firmware** (nie patch do `resource180`).
- SHA-256:
  - `sp6k__st.usb`: `43f3b1486d0b366d7f4a3ccac42388a40d173b2dfef0870cf78dc9f834cb84b1`
  - obraz po odszyfrowaniu (`sp6k__st.dec.bin`): `6554ba1a00e55f015e1137f5a1b6c3f4741edf261c8d00b5791a46086e9f4760`
- Obraz **nie zawiera w sobie bitstreamu FPGA** (`0x133a4` = 78 756 B byłoby większe niż cały plik) —
  bitstream pin-drivera pobiera od hosta przez USB i sam konfiguruje XC2S50E.

Pliki pośrednie z analizy: `out/sp6k_test/` (`sp6k__st.dec.bin`, `sp6k__st.asm`, kopia PDF).

## 4. Protokół USB między hostem a `sp6k__st` (interfejs uruchamiania testów)

Dispatcher USB jest w **`0x20007BA8`** (wołany w pętli głównej `0x20002AAC` → `0x200036C8` ISR/D14 +
`0x20007BA8`). Komendy przychodzą na **EP1 OUT (`0x01`)** do bufora `0x2000B84C` (`CMD_PROG`):

| Offset | Typ | Znaczenie |
|---|---|---|
| `+0` | `u16` | `Cmd` (numer komendy) |
| `+2` | `u16` | `ProgProcNum` (indeks funkcji Auto / flagi; dla `cmd 0x88` bit 0) |
| `+4` | `u32` | `BaseAddr` (adres w pamięci dla bloków danych) |
| `+8` | `u32` | `Size` (liczba bajtów dla bloków danych; krok 512 B na EP2) |

Odpowiedzi statusu: **64 B na EP1 IN (`0x81`)** przez `0x200055F0` (ISP1582: `EPINDEX` `+0x2C` = 3,
`BUFLEN` `+0x1C` = 64, dane `+0x20`); `u16[0]` = `3` (OK) lub `4` / `0xFF04` (błąd / test fail).
Dane blokowe i lista funkcji idą na **EP2 IN (`0x82`)** w paczkach po 512 B (`0x200066D0`, `EPINDEX=5`).

Obsługiwane `Cmd` (z jump-table / cmp w `0x20007BF0..0x20007C80`):
- `0x01` (1): **uruchom procedurę/test** → `0x20007780` (patrz niżej).
- `0x02` (2): **wgraj pin-driver `.BIN`** → `0x20006BBC` (odbiór `0x133A4` B z EP2 OUT + bit-bang do XC2S50E).
- `0x03`, `0x04`: funkcje pomocnicze USB (`0x20006AA8`, `0x20006950`).
- `0x05` / `0x06`: zapis/odczyt bloku pamięci (`0x20006894` / `0x200066D0`) pod `BaseAddr` o długości `Size`.
- `0x07` (7): odczyt bloku `chipInSocket+0x6C` przez `0x200056C4`.
- `0x08` (8): `SOCKET_CkeckInsertIC` (`0x20006EA0` — sprawdzanie kontaktu pinów).
- `0x0B` / `0x0C` (11/12): zapis/odczyt struktury parametrów `chipInSocket` (`*(0x2000AE2C)` → `0x2000B57C`),
  analogicznie do `cmd 0x0b/0x0c` bazowego firmware.
- `0x0D` (13): odbiór bloku kodu na EP2 i skok przez wskaźnik (`blx` z pola `BaseAddr` bufora).
- `0x0E` (14): krótka funkcja bez efektu na pinach (`0x20006890`).
- `0x0F` (15): **lista funkcji** → `0x20006798` buduje listę na stosie i wysyła na EP2 IN liczbę bajtów
  `Size` z nagłówka (dla `Size = 0x200` jedna paczka 512 B, tak jak przy `OWN_ALGO`).
  Zawartość początkowa:
  ```
  TEST PinLogic\0TEST GND\0TEST PinDriver\0TEST PinDrv1\0TEST PinDrv2\0TEST PinDrv3\0
  Calibrate\0Calibrate2\0Cf Write\0Cf Verify\0Cf Read\0TEST FRAM\0TEST_TYPE\0$\0
  oooooooopvrorpr\0$\0
  ```
  (Uwaga: reszta bufora 512 B po ostatnim `\0` to niezainicjowane bajty ze stosu.)
- `0x12` (18): sygnalizacja LED/brzęczek; `0x14` (20): inna funkcja; `0x4F` (79): tryb offline/batch;
  `0x88` (136): kontrola adaptera + `SOCKET_CkeckInsertIC`.

### Jak `cmd 1` mapuje się na funkcje (`0x20007780`)

Przed uruchomieniem testu `cmd 1` zawsze ustawia napięcie toru V4 (zasilanie stopnia wyjściowego pin-driverów):
`POWER_SetVCCs(3, x)` (`0x20008D68`), gdzie `x = chipInSocket[0x1C]*5 + 2` (gdy `byte [chipInSocket+0x1C] != 0`),
a w przeciwnym razie **`x = 0xAA` (170)**.

Następnie dla `ProgProcNum` z nagłówka `cmd 1`:
- **`ProgProcNum` w `0..12`**: wywołuje pojedynczy handler z tabeli wskaźników **`0x2000ADD0`**.
  (Kod sprawdza `< 16`, ale pozycje 13..15 w tabeli wskazują na dane tekstowe/struktury — nie wolno podawać `13..15`!)
- **`ProgProcNum == 0xFF`**: sekwencja Auto — pętla do 16 kroków po bajtach **`chipInSocket[0x5C + i]`**
  (indeksy funkcji 0..12, muszą być `< 16`), z dodatkową logiką kroków `'v'` (verify napięcia VCC)
  i literami cyklu z napisu `oooooooopvrorpr`.
- Po zakończeniu handlera (`0x20007AC8`) firmware **czyta `ldrh` z `0x30040000` i sprawdza bit 7**:
  jeśli bit 7 = 0, ustawia flagę błędu i wysyła komunikat **`Over Currrent!!!`** (string `0x2000A7A2`).
- Podczas testu komunikaty tekstowe (po 24 znaki) i listy pinów są wysyłane na żywo do hosta pakietami
  **64 B na EP1 IN** ze słowem 0 = `9` (funkcja `0x20009A24` / `0x20009B38` — stąd PC widzi w oknie logu
  „Logic Test:”, „Constant High Pin(s):” itd. oraz numery pinów).

### Tabela 13 funkcji Auto (nazwy `0x2000AD80`, handlery `0x2000ADD0`)

| Indeks | Nazwa | Handler | Co robi (skrót) |
|---|---|---|---|
| 0 | `TEST PinLogic` | `0x20000B40` | Logika pinów na indeksach **0..143**: pobiera od hosta `GENERAL_.BIN` (kod 17), ustawia state=2 i odczytuje, potem wymusza 0/1 i szuka zwarć; pobiera `GENERAL~.BIN` (kod 18); komunikaty `Constant High/Low Pin(s):`, `Pins Shorted:` |
| 1 | `TEST GND` | `0x20001184` | `Gnd Test:` — pobiera `GENERAL~.BIN` (kod 18), test przez `0x30000000/2` **oraz** bank przełączników zewnętrznych (`0x20008E04` → `0x30080004`) |
| 2 | `TEST PinDriver` | `0x20001B0C` | `PinDriver Test:` — 3 przebiegi `0x200015B0(mode)` dla `mode = 0, 1, 2` |
| 3 | `TEST PinDrv1` | `0x20001A08` | `PinDriver V1 Test:` → `0x200015B0(0)` |
| 4 | `TEST PinDrv2` | `0x20001A64` | `PinDriver V2 Test:` → `0x200015B0(1)` |
| 5 | `TEST PinDrv3` | `0x20001AB8` | `PinDriver V3 Test:` → `0x200015B0(2)` |
| 6 | `Calibrate` | `0x20001B7C` | Ustawia DAC ch0=120, ch1=50, ch2=50; przekierowuje zasilania przez macierz przełączników dla pinów (indeksy 0-based) `0,1` (Pin1,2), `22,24` (Pin23,25), `46,47` (Pin47,48), `70..73` (Pin71–74); Pin24 jako GND (`byte_2000B41A[0x17]=1`); wypisuje napięcia |
| 7 | `Calibrate2` | `0x20001DBC` | Ustawia DAC ch0=120, ch1=33 (3,3 V), ch2=18 (1,8 V); analogiczne pinoutowanie przez macierz przełączników |
| 8 | `Cf Write` | `0x2000065C` | Zapis karty CompactFlash (port `0x10080000`) — **nie** w docelowym Auto z PDF |
| 9 | `Cf Verify` | `0x20000954` | Weryfikacja karty CF — **nie** w docelowym Auto z PDF |
| 10 | `Cf Read` | `0x20000790` | Odczyt karty CF — **nie** w zaznaczonej liście Auto Fig. 2 (w liście z Fig. 2 ostatnie dwa kroki to `TEST FRAM` i `TEST_TYPE`) |
| 11 | `TEST FRAM` | `0x20002348` | Test FRAM/EEPROM po bit-bang **I²C na PIOA.20 (SDA) i PIOA.23 (SCL)** (`0xFFFFF430/434`, OER) |
| 12 | `TEST_TYPE` | `0x2000259C` | Rozpoznanie/weryfikacja typu programatora (rutyny I²C/ADC, bez rejestrów pin-drivera `0x30000000`) |

Szczegół workerów pin-drivera:
- `0x200015B0(mode)` (`PinDriver V1/V2/V3`):
  - pobiera bitstream `17` (`GENERAL_.BIN`),
  - ustawia wszystkie 144 indeksy w state=2,
  - ustawia DAC kanału `mode` (`ch = 0/1/2`) na kod `50` (w `POWER_SetVCCs` dla ch1/ch2 dochodzi `+7`, czyli 57),
  - dla kolejnych indeksów steruje **zewnętrznymi kluczami analogowymi** (`0x20008ECC(pin, 0/1)`)
    i odczytuje pin przez FPGA (`0x20009298(pin)`); dla `mode = 0, 1` pomija indeksy `>= 72` (`0x48`),
    dla `mode = 2` bada pełne `0..143` — potwierdza podział szyn V1/V2/V3 w obudowie 144-pin.

## 5. Sterowanie FPGA (XC2S50E) — sedno pytania

SP611S ma ten sam węzeł konfiguracji i magistralę EBI CS2 co analizowany kod (`AT91SAM9G20`, FPGA `XC2S50E`,
bitstream 78 756 B `0x133A4`, rejestry pin-drivera pod `0x30000000/2`). Wszystkie dostępy do pin-drivera
są **16-bitowe (`strh` / `ldrh`)** (MMU ustawia CS2 `0x30000000` jako uncached, 16-bit DBW).

### 5.1. Rejestry FPGA w trybie stockowego pin-drivera (`GENERAL~` / `GENERAL_`)

Używane są wyłącznie dwa rejestry:

| Adres | Dostęp | Funkcja |
|---|---|---|
| `0x30000000` | `strh` (zapis) | **indeks kanału pin-drivera** (`0..143` w algorytmie; na SP611S fizyczne kanały gniazda to CH00..CH47) |
| `0x30000002` | `strh` (zapis) | **tryb / stan kanału**: `0` = wyjście 0, `1` = wyjście 1, `2` = wejście z podciąganiem (w `GENERAL~.BIN` pull-up ~47 kΩ, w `GENERAL_.BIN` pull-down ~12 kΩ) |
| `0x30000002` | `ldrh` (odczyt), bit 0 (`& 1`) | **wynik komparatora / stan logiczny odczytany z pinu** |

Helpery w kodzie (bardzo czytelne, nadają się do przeniesienia do własnego firmware):
- `0x20009284` — `void fpga_set_pin(u32 pin, u32 state)`:
  `strh pin → [0x30000000]`; `strh state → [0x30000002]`.
- `0x20009298` — `u32 fpga_get_pin(u32 pin)`:
  `strh pin → [0x30000000]`; `return ldrh [0x30000002] & 1`.
- `0x20009304` — `void fpga_set_input(u32 pin)`: `strh pin → [0x30000000]`; `strh 2 → [0x30000002]`.
- `0x20009340` / `0x20009240` — warianty seryjne z bufora stanów dla zakresu indeksów.

Zgadza się to w 100% z naszymi wcześniejszymi wynikami live na SP611S (`own_stack` `cmd 1` na `0x30000000/2`
z stockowym `GENERAL~.BIN`) i z publicznym `sded5-algo` (`SOCKET.cpp`, `PROGPROC.cpp`: `XIL_SOCKET_PIN_NUM` /
`XIL_SOCKET_PIN_STATE` = 0/1/2, komentarz o pull-up ~47 k w `GENERAL~` i pull-down ~12 k w `GENERAL_`).
**Uwaga:** `sp6k__st` używa wyłącznie stockowego interfejsu indeksowego `0x30000000/2` — **nie** obsługuje
mapy rejestrów `0x30000010..0x30000016` z publicznego `sded5-fpga`/`OWN_FPGA_XC2S50E*.BIN` (nasz bitstream
nie będzie sterował pinami przez ten algorytm, bo `sp6k__st` i tak przeładowuje bitstream na `GENERAL_`/`GENERAL~`).

Inicjalizacja SMC dla CS2 w kodzie startowym (`0x20003134` / `0x2000315C`):
`SMC_SETUP2` (`0xFFFFEC20`) = `0x00020002`, `SMC_PULSE2` = `0x07040704`, `SMC_CYCLE2` = `0x00070007`,
`SMC_CTRL2` z zachowaniem bitów — 16-bit EBI CS2.

### 5.2. Ładowanie bitstreamu do XC2S50E (`cmd 2` oraz pobieranie wewnętrzne)

W `sp6k__st` załadunek bitstreamu wykonuje funkcja **`0x20006BBC`** (wywoływana z case `cmd 2` oraz z wnętrza
testów przez `0x20009BC0`):

1. **Dwa źródła bitstreamu:**
   - Host wysyła komendę `cmd 2` (`u16 Cmd=2` na EP1 OUT) i następnie surowy bitstream `.BIN` na EP2 OUT (`0x02`).
   - **Samo żądanie algorytmu:** `0x20009BC0(code)` wysyła na **EP1 IN (`0x81`)** 64-bajtowy pakiet ze słowem
     `u16[0] = code` (pozostałe pola `0`), po czym od razu wchodzi w `0x20006BBC` i **czeka na surowe bajty
     bitstreamu na EP2 OUT** (nie parsuje nagłówka `cmd 2` od hosta!). `code` przyjmowane wartości:
     - **`17` (`0x11`)** → plik **`GENERAL_.BIN`** (pull-down) — wywoływane w `TEST PinLogic` i wszystkich PinDriver Test,
     - **`18` (`0x12`)** → plik **`GENERAL~.BIN`** (pull-up) — wywoływane w `TEST PinLogic` i `TEST GND`.
     (Identyczna konwencja `17`/`18` jest opisana w `sded5-algo/SOCKET.cpp` i w `PROG_USB.cpp` case `18`.)
   - Konsekwencja dla własnego hosta w Pythonie: gdy uruchomimy test z `cmd 1`, musimy nasłuchiwać pakietów
     na EP1 IN z `u16[0] ∈ {17, 18}` i odpowiadać zapisaniem **surowych 78 756 B pliku `.BIN` bezpośrednio na EP2 OUT**
     (w paczkach po 512 B High-Speed; ostatni pakiet 468 B). Bez tego test zawiśnie na odbiorze bitstreamu.
2. **Pinout bit-bangu XC2S50E** (identyczny jak w SP611S `resource180` / `own_stack`):
   - **PA13** (`0x2000`) = `PROGRAM_B` (pulsujący reset konfiguracji przed wysyłaniem),
   - **PA14** (`0x4000`) = `DONE` (konfigurowane na wejście z pull-up po zakończeniu),
   - **PC6** (`0x40` w PIOC) = **`INIT`** (przed wysyłaniem czeka aż `INIT` = 1; po zakończeniu sprawdza `INIT` — przy 0 drukuje `Config Error!` i **zapętla się bezpowrotnie** w `0x20006E20`),
   - **PA7** (`0x80` w PIOA) = **`CCLK`**,
   - **PB6** (`0x40` w PIOB) = **`DIN`** (ustawiane przed narastającym zboczem CCLK; po transmisji 2 dodatkowe impulsy CCLK),
   - dodatkowo konfiguruje PB7.
3. **Kolejność bitów:** odczytuje 16-bitowe słowa z portu danych ISP1582 (`0x10000020`, endpoint index 4 =
   EP2 OUT, długość z bufora `+0x1C`) i wysyła 16 bitów **LSB-first** — czyli bity każdego bajtu pliku `.BIN`
   w kolejności bit-mirror, dokładnie jak w `own_stack` i stockowym `cmd 2` (bez odwracania bajtów w Pythonie).
4. **Czas:** samo przesunięcie 78 756 B (630 048 bitów) jest wykonywane pętlą bit-bang na ARM; `req_libfile`
   jest wołane wielokrotnie w jednym teście (w `TEST PinLogic` co najmniej 2 przeładowania bitstreamu).

## 6. Co `sp6k__st` steruje POZA samym XC2S50E (ważne dla SP611S!)

Algorytm nie jest czystym „testem rejestrów FPGA” — obsługuje całą platformę mocy/analogów i peryferiów 6100/6K:

1. **Szyna współdzielona LCD / DAC / LED / OC pod `0x30040000` (CS2 + offset `0x40000`):**
   - `0x30040000` (`strh`): flagi LED/brzęczyka (`0x20002B68`); odczyt `ldrh` bit 7 = **flaga OK prądu/overcurrent**
     (`0x20007AC8` → `Over Currrent!!!`).
   - `0x30040004` (`strh`/`ldrh`): port danych/komend **LCD** (współdzielony z danymi DAC; przy zapisie DAC
     również `strh val → 0x30040004`).
   - `0x30040008 + 2*ch` (`strh`, ch = 0..3): rejestry/cień 4 kanałów DAC **`V1..V4`**
     (w `sded5-algo` `word_30040008[a1]`; kanały `V1,V2,V3` z mnożnikiem regulacji `×5`, `V4` = napięcie
     zasilania wyjściowych driverów I/O).
   - Sterowanie zatrzaskiem/CS LCD/DAC z pinów **PA16** (`E` latch), **PA17** (`RW`) i **PB25** (`D7` direction)
     — dokładnie jak `_PA16_LCD_E`, `_PA17_LCD_RW`, `_PB25_DAC_LCD_D7_Z` w `sded5-algo` (`main.cpp` `POWER_SetVCCs`).
   - Funkcja `0x20008D68(ch, code)` (`POWER_SetVCCs`): dla ch 0..2 limituje kod do `0xA3` (163) i dla ch1/ch2
     dodaje `+7` do zapisywanego bajtu; dla ch3 limit `0xC6` (198).
2. **Zewnętrzna macierz kluczy / przełączników analogowych (trzy niezależne rejestry przesuwne na CS2 + `0x80000`):**
   - porty danych bit-serial (1 bit na `strh` do portu): **`0x30080000`**, **`0x30080002`**, **`0x30080004`**,
   - stroboskop zatrzasków (latch): **`0x30040002`** (pisywane wartości `7`→`0` lub `4`→`0`).
   - Bufor 144-bitowy `0x2000B96C` (3 banki po ~45–72 bity wg tabeli grup `byte_2000B4AA[pin]` ∈ {0,1,2}),
     funkcja `0x20008ECC(pin, val)` ustawia bit dla danego pinu i wysyła odpowiedni łańcuch rejestrów przesuwnych;
     `0x20008E04` wysyła pełny 144-bajtowy/18-bajtowy obraz z `byte_2000B41A` do `0x30080004` + stroboskop.
   - Inicjalizacja `0x20008C78` zeruje stany tych łańcuchów i wykonuje stroby na `0x30040002`.
3. **Port CF (CompactFlash):** `0x10080000` (`+0`, `+2`, `+4`, rejestr statusu `+6` — maski bitów `0xF800`,
   np. oczekiwane wartości `0x5800`/`0x5000`; przy błędzie bitu `0x10` komunikat `Cf CARD ERROR!`).
   To wyjaśnia wcześniejszą nieznaną rolę `0x10080000` z `docs/ANALIZA.md` §8.2 — przynajmniej w tym obrazie
   jest to **interfejs karty CF**, a nie port pin-drivera FPGA.
4. **USART1 (`0xFFFB4000`)** — konfigurowany port szeregowy (debug/sesja serwisowa, `0x20003040`), nie FPGA.
5. **I²C FRAM na PA20/PA23** (patrz tabela funkcji) — nie FPGA, ale trzeba wiedzieć, że `TEST FRAM` wystawia
   sygnały na tych pinach PIOA.

### Uwaga: skutki już samego uruchomienia obrazu na SP611S (init przed USB!)

`main` (`0x20002AAC`) przed wejściem w pętlę obsługi USB wywołuje m.in. **`0x2000555C`**, które **bez żadnej
komendy hosta** robi:
- `POWER_SetVCCs(3, 90)` (`0x20005568`) — zmienia kod DAC kanału **V4** na **90** (dla porównania później testy
  ustawiają V4 na `170` ≈ nominalne napięcie driverów, a `0x20006EA0` też domyślnie `170`); jeśli tor V4 na
  SP611S działa jak na 6100, spowoduje to obniżenie napięcia zasilania stopnia wyjściowego pin-driverów,
- `0x20008C78()` (`0x2000556C`) — zapisuje i taktuje **zewnętrzną macierz przełączników** na `0x30080000/2/4`
  i robi stroby `0x30040002` oraz wpis do `0x30040002` wartości `7`/`0`.

Sam upload i skok do `sp6k__st` **nie jest** więc bezinwazyjnym „odczytem firmware”.

## 7. Ocena przydatności dla SP611S — wnioski

1. **Co jest w pełni zgodne i wartościowe do przeniesienia:**
   - Interfejs bitstreamu XC2S50E (78 756 B, PA13/PA14/PC6/PA7/PB6, LSB-first, 2 extra CCLK) jest identyczny
     ze stockowym `cmd 2` i `own_stack` — dodatkowo potwierdzony w komercyjnym firmware testowym Xelteka.
   - Protokół pin-drivera `0x30000000` (indeks `u16`) i `0x30000002` (stan `0/1/2` + odczyt bitu 0) z bitstreamami
     `GENERAL~.BIN` i `GENERAL_.BIN` jest **dokładnie tym samym interfejsem**, który zweryfikowaliśmy live na SP611S.
     Odkrycie uzupełnia wiedzę o **`GENERAL_.BIN` (kod 17, pull-down ~12 kΩ) jako pełnoprawnym komplecie z `GENERAL~.BIN`
     (kod 18, pull-up ~47 kΩ)** — używanie pull-up i pull-down na przemian pozwala odróżnić zwarcie/utrzymanie stanu
     od rzeczywistego sterowania pinu (bez zewnętrznego rezystora BIAS!).
   - Algorytmycznie wartościowe wzorce testów FPGA do implementacji we **własnym** `.usb` / `own_stack`:
     - `TEST PinLogic`: ustaw wszystkie w state=2 (pull-up/pull-down) → odczyt (wykrywa Constant High/Low);
       potem sekwencja drive 0 / drive 1 / input i porównania przejść (`Can't change Hight to LOW`, `Pins Shorted`).
     - Test V1/V2/V3 driverów z `GENERAL_.BIN`: dla danego pinu ustaw state 0, potem 2 (input) z podciąganiem
       i sprawdzaj komparator (`0x20009298`); sprzężenie z przełącznikami V1/V2/V3 nie jest na SP611S potrzebne,
       o ile testujemy na poziomie logicznym gniazda.
2. **Czego NIE przenosić wprost na SP611S (ryzyko sprzętowe / błędne wyniki):**
   - **Sztywno wpisane 144 kanały (indeksy `0..143`)**: na SP611S pod stockowym `GENERAL~.BIN` realne kanały gniazda
     to CH00..CH47, a mapa indeks → pin DIP-48 jest nieliniowa dla drugiej połowy:
     - indeksy `0..23` → DIP piny `1..24` (`index = pin - 1`),
     - indeksy `24..47` → DIP piny **`48..25` malejąco** (`dip_pin = 72 - index`, tj. indeks/CH 24 = DIP pin 48,
       indeks/CH 47 = DIP pin 25 — wg `own_stack/fpga/pinout/stock_general_channel_map.csv`).
     Kod `sp6k__st` zakłada liniowe `indeks i ↔ Pin (i+1)` — na SP611S testy `PinLogic` / `PinDriver` będą
     raportować błędne numery pinów dla pinów 25..48 i fałszywe zwarcia między indeksami.
   - **144-pinowa topologia macierzy przełączników (`0x30080000/2/4`, strob `0x30040002`)** — same porty te są na
     platformie obecne (potwierdził to później live test `sp601SST`, który używa tych samych adresów na SP611S),
     ale `sp6k__st` ustawia w nich **pozycje macierzy dla 144 pinów** (m.in. pozycje 70–73 dla pinów 71–74, GND i
     szyny rozpisane na Pin 1,2 / 23,25 / 47,48 zamiast Pin 1 / 25 / 48 z `sp601SST`). Wykonanie `Calibrate`
     z `sp6k__st` na SP611S podłączyłoby 12 V pod złe pozycje macierzy 48-pin — dlatego na SP611S używać wyłącznie
     wariantu 48-pin `sp601SST`.
   - **Port LCD/DAC `0x30040000/4/8..E` i bit 7 overcurrent** — funkcje raportowania LCD (`0x200090D8` → `0x20002E34`
     → `strh` do `0x30040004` z pinami PA16/PA17/PB25) oraz kontrola bitu 7 z `0x30040000` są wykonywane w każdym teście.
     Jeśli na SP611S `0x30040004` nie jest tym samym portem LCD/DAC, test będzie tam pisał przypadkowe bajty;
     a kontrola overcurrent może od razu po `cmd 1` zwrócić `Over Currrent!!!` nawet przy dobrych pinach.
   - **`TEST PinDrv1/2` zmieniają napięcie toru V1/V2 przez DAC (`code=50` → surowe 50/57) i `cmd 1` zmienia V4**
     — bez potwierdzenia schematu DAC/regulatorów SP611S nie należy ich wykonywać.
3. **Rekomendacja:**
   - Do uruchomienia **kompletnego fabrycznego self-testu pod SP611S** szukać paczki zawierającej
     **`SP601SST.usb`** (dla wpisu w bazie `##################66666666666TST` = `06-SP601sTEST`, 48 pinów,
     pin-driver `general~`) — bądź równoważnego `SP601SST` z wydania dla SP611S. Ten zip zawiera tylko
     wariant 144-pin `SP6K__ST` (`sp6k__st.usb`).
   - Do **sterowania FPGA i badania 48 linii SP611S** najlepiej wykorzystać z tej analizy potwierdzone reguły
     `0x30000000/2` i **alternowanie bitstreamów `GENERAL~.BIN` (kod 18, pull-up) i `GENERAL_.BIN` (kod 17, pull-down)**
     — tę funkcjonalność można czysto zaimplementować w `own_stack` (bez ruszania `0x30040000`/`0x30080000` i bez
     przełączania DAC V1–V3). Wtedy pomiar pull-up/pull-down działa sam na logice pin-drivera XC2S50E i nie wymaga
     zewnętrznego przełączanego BIAS-u z podstawki.

## 8. Szkielet sekwencji USB dla hosta (do ewentualnego testu izolowanego — nie wykonano)

Ścieżka ładowania samego obrazu (analogiczna do `tools/probe_own_usb.py`, ale **uwaga na init `POWER_SetVCCs(3,90)`
i zapisy `0x30080000` przy starcie** — nie wykonywać na niepotwierdzonym sprzęcie bez osłony gniazda):

```python
# 1) loader.bin (30064 B) -> cmd 0x0d @ 0x20200000, padding do 0xf800 (EP2 OUT, status 64 B EP1 IN = 03)
# 2) sp6k__st.dec.bin (45548 B) dopełniony 0x00 do 0x2fa00 -> cmd 0x0d @ 0x20000000 (3 x 0xfe00 na EP2 OUT)
# 3) Tylko odczyt listy funkcji (po starcie obrazu, który wykonuje inicjalizację DAC/macierzy!):
#    EP1 OUT: struct.pack("<HHII", 0x0f, 0, 0x2000, 0x200)
#    EP2 IN (0x82): odczyt 512 B; EP1 IN (0x81): status 64 B (u16[0] == 3)
# 4) Gdyby uruchamiać pojedynczy test (np. idx=0 TEST PinLogic) — HOST MUSI obsłużyć żądania bitstreamu:
#    EP1 OUT: struct.pack("<HHII", 1, idx, 0, 0)   # idx in 0..12 (nie 0xff bez parametrów w cmd 0x0b!)
#    pętla odbioru:
#      - czytaj EP1 IN (0x81) 64 B: słowa u16:
#          word[0] == 17  -> wyślij SUROWE bajty USBLIB/GENERAL_.BIN (78756 B) na EP2 OUT (0x02, paczki 512 B)
#          word[0] == 18  -> wyślij SUROWE bajty USBLIB/GENERAL~.BIN (78756 B) na EP2 OUT (0x02, paczki 512 B)
#          word[0] == 9   -> komunikat tekstowy/log z testu (24 B tekstu itd.)
#          word[0] == 3 / 4 / 0xff04 -> końcowy status EP1 IN po zakończeniu testu
```
