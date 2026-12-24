# Analiza `sp601SST.usb` (i pozostałych plików z `Xeltek_test/`) — sterowanie FPGA i kalibracja w SP611S

**Dokument dwujęzyczny: [Polski](ANALIZA_SP601SST_FPGA.md) · [English](en/SP601SST_FPGA_ANALYSIS.md)**

Data: 2026-12-24. Analiza statyczna (odszyfrowanie `.usb` + deasemblerka ARM + `SP6100.EXE`, `device.wrz`/`mic.wls`,
`xsp611s.csv`) **oraz test na żywej płycie SP611S** (wyniki: sekcja 6 — `PinLogic`, `GND`, `PinDrv1–3` oraz pomiary
kalibracyjne napięć multimetrem).

## 1. Najważniejszy wniosek: to właściwy self-test dla SP611S

`sp601SST.usb` jest **oficjalnym algorytmem hardware self-test dla SP611S** (w odróżnieniu od `sp6k__st.usb`, który był dla 144-pin SP6100/SP6K). Potwierdzają to niezależnie trzy miejsca w naszej własnej paczce `nsp61x_2026-01-29`:

1. **Oficjalna lista obsługiwanych urządzeń `xsp611s.csv`** zawiera dokładnie:
   `XELTEK,##################66666666666TST,`
   (oraz `222…UP`, `333…MCU`, `SP5KTEST-LOG`, `SYSTEM-CLK-TEST`; **nie** ma `111…TST` i **nie** ma `888…TST`).
2. **Rekord w bazie `device.wrz` + `mic.wls`** (`category=4` MIC, offset `0xA373A0`) dla `##################66666666666TST`:
   - tag `0x03` = `'06-SP601sTEST'`
   - tag `0x06` = **48 pinów**
   - tag `0x09` (algo `.usb`) = **`SP601SST`** (plik z katalogu może mieć zapis małymi literami `sp601SST.usb` — host Windows dopasowuje bez względu na wielkość)
   - tag `0x0e` (pin-driver `.BIN`) = **`general~`**
   - tag `0x1f` (domyślna sekwencja Auto) = `'012'` → indeksy `0, 1, 2` (PinLogic, GND, PinDriver), chyba że użytkownik edytuje Auto w GUI.
3. Dla porównania **`xsp610p.csv`** (model SP610P) zawiera **`##################88888888888TST`** = `08-SP600pTEST`
   → algo **`SP600PST`** — czyli drugi nowy plik z folderu (`sp600PST.usb`) jest dla **SP610P**, nie dla SP611S.

## 2. Pliki w `Xeltek_test/` — stan po dodaniu nowych plików

> **Źródło plików / pobieranie (pliki producenta, poza repo):** katalog `Xeltek_test/` (wraz z `PrgAdapterID.exe`,
> `sp601SST.usb`, `sp600PST.usb`, `sp6k__st.usb`) jest objęty `.gitignore`. Pliki można pobrać publicznie ze strony
> Xelteka **<https://www.xeltek.com/software/dxwritingtool/>** — jest to otwarty katalog (DX Writing Tool / narzędzie
> adapterowe Xeltek), w którym dostępne są bezpośrednio: `PrgAdapterID.exe` (~2,1 MB), `sp601SST.usb` (~42 K),
> `sp600PST.usb` (~39 K), `sp6k__st.usb` (~44 K), `sp5k__st.usb` (~39 K) oraz `sp5k__sn.usb` (~38 K, dodatkowy plik,
> którego nie ma lokalnie w `Xeltek_test/`).

| Plik | Rozmiar | Format / nagłówek `.usb` | Klucz XOR | Dla modelu |
|---|---|---|---|---|
| **`sp601SST.usb`** | **43 072 B** | nagłówek `4e6822c74f06383e` | `54b8e60e803ac466` | **SP611S** (48 pin, wpis `666…TST`) |
| `sp600PST.usb` | 39 644 B | nagłówek `6f102d6f44604bd9` | `742b5db4e2c468f7` | **SP610P** (48 pin, wpis `888…TST`) |
| `sp6k__st.usb` | 45 564 B | nagłówek `3282084d01f355c5` | `c270485714fb22ce` | SP6100 / SP6K 144-pin (`111…TST`) |
| `PrgAdapterID.exe` | 2 199 552 B | aplikacja Windows MFC („Adapter ID”) | — | test ID adapterów (DX0001 / AE80) + kontakt pinów |

SHA-256:
- `sp601SST.usb`: `1c395a57a6c1958d2403d1ad52c80e8c7fc26ca8796184b4aad1847e08d8a055`
- obraz ARM po odszyfrowaniu (43 056 B = `0xA830` B, pod `0x20000000`): `a715d0ad4ea75f845c8f1e5bd74774d58983f2e40c479bfce548272299707b83`
- `sp600PST.usb`: `4bbc07e423a3b7476c1d871887498434c582864a9caf59a14c0f9cfff68d4473` (obraz 39 628 B = `0x9ACC` B, SHA-256 `f94d68519aab93320a0124981891fa590a9b2ba646a0c70a195e43aacc3b3312`)

Odszyfrowanie tym samym `tools/usb_algo.py` (region XOR od `0x110`, 0x250 bloków 16 B co 32 B).
Pliki wynikowe analizy: `out/sp601s_test/` (`sp601SST.dec.bin`, `sp601SST.asm`, `sp600PST.dec.bin`).

`sp600PST` w skrócie (dla odróżnienia): 8 funkcji (`TEST PinLogic`, `TEST GND`, `TEST PinDriver`, `TEST PinDrv1`,
`TEST PinDrv2`, `Calibrate`, `Calibrate1`, `Calibrate2`, litery cyklu `ooooooopro`), tylko 2 szyny V1/V2
(brak `PinDrv3`), stringi napięciowe `12V(V1) : Pin1`, `5V(V2) : Pin48`, `GND : Pin24` oraz `5V(V1) : Pin1`,
`1.8V(V2) : Pin48` — płytka SP600P/SP610P ma prostszy układ zasilania niż SP601S/SP611S.

`PrgAdapterID.exe` w skrócie: narzędzie **Adapter ID** (ochrona HASP/dongle w stringach), ładuje `\bin\loader.bin`,
`\bin\initbin.bin` (ma też wbudowany obraz ARM w sekcji `.data`, offset pliku ok. `0x1D2000`, ze stringami
`Pin Check Error!`, `Config Error!`), pin-drivery `GENERAL~` i `GENERAL_` oraz identyfikatory adapterów
`DX0001`, `AE80DISP`, `AE80_N`, `AE80_N(ADP_BOARD`. Służy do identyfikacji/pin-checku **adapterów gniazdowych**
(DX0001 i adaptery AE80), a nie do fabrycznego self-testu samego programatora `SP601sTEST`.

## 3. Funkcje i protokół USB `sp601SST.usb`

Dispatcher USB: **`0x2000884C`** (pętla główna `main` `0x200024F4` → `0x2000884C`), bufor komendy `CMD_PROG`
pod **`0x2000AF64`** na **EP1 OUT (`0x01`)**:
`u16 Cmd` (+0), `u16 ProgProcNum` (+2), `u32 BaseAddr` (+4), `u32 Size` (+8).
- Statusy 64 B na **EP1 IN (`0x81`)** przez `0x200065C0` (`u16[0]` = 3 OK / 4 błąd / `0xFF04`).
- Dane blokowe i lista funkcji na **EP2 IN (`0x82`)** paczkami po 512 B (`0x2000767C`).
- Komendy `Cmd`: `1` (uruchom procedurę → `0x200083F8`), `2` (wgraj bitstream `.BIN` → `0x20007B68`),
  `3`/`4`, `5`/`6` (blok R/W RAM pod `BaseAddr`/`Size`), `7` (status z `chipInSocket+0x6C`), `8`
  (`SOCKET_CkeckInsertIC` → `0x20007E4C`), `0x0B`/`0x0C` (blok parametrów `chipInSocket` z RAM; przy `cmd 0x0b`
  ustawia `BaseAddr` na `chipInSocket`), `0x0D` (transfer kodu + skok), `0x0E`, `0x0F` (15 → lista funkcji na EP2 IN,
  `0x20007744`), `0x12`, `0x14`, `0x4F` (79), `0x88` (136 → kontrola adaptera + `SOCKET_CkeckInsertIC`).

### Lista 13 funkcji (nazwy `0x2000A3C8`, handlery `0x2000A418`)

Odpowiedź `cmd 0x0f` z `Size=0x200` (512 B na EP2 IN):
`TEST PinLogic\0TEST GND\0TEST PinDriver\0TEST PinDrv1\0TEST PinDrv2\0TEST PinDrv3\0Calibrate\0Calibrate2\0Cf Write\0Cf Verify\0Cf Read\0TEST FRAM\0TEST_TYPE\0$\0oooooooopvrorpr\0$\0` (+ reszta stosu).

| Indeks | Nazwa | Handler (`0x…`) | Uwagi |
|---|---|---|---|
| 0 | `TEST PinLogic` | `2000060C` | Pobiera `GENERAL_.BIN` (kod 17), potem `GENERAL~.BIN` (kod 18); odczyty/logika i zwarć; błędne piny zgłasza jako `indeks+1` |
| 1 | `TEST GND` | `20000CA0` | `Gnd Test:` — pobiera `GENERAL~.BIN` (kod 18), test pinów + macierz przełączników (GND) |
| 2 | `TEST PinDriver` | `20001708` | 3 przebiegi workera `0x200010F0` dla `mode = 0, 1, 2` (V1, V2, V3) |
| 3 | `TEST PinDrv1` | `2000160C` | `PinDriver V1 Test:` → `0x200010F0(0)` |
| 4 | `TEST PinDrv2` | `20001660` | `PinDriver V2 Test:` → `0x200010F0(1)` |
| 5 | `TEST PinDrv3` | `200016B4` | `PinDriver V3 Test:` → `0x200010F0(2)` |
| 6 | `Calibrate` | `20001778` | **12 V na Pin 1**, **5 V na Pin 25**, **5 V na Pin 48**, **Pin 24 = GND** (szczegóły niżej); ~500 kroków pomiaru/progresu |
| 7 | `Calibrate2` | `200018F4` | **12 V na Pin 1**, **3,3 V na Pin 25**, **1,8 V na Pin 48**, **Pin 24 = GND** |
| 8–10 | `Cf Write` / `Cf Verify` / `Cf Read` | `200001D4` / `200004AC` / `20000300` | Karta CompactFlash (`0x10080000`); w typowym Auto z PDF nie są wybierane |
| 11 | `TEST FRAM` | `20001D98` | FRAM po I²C bit-bang (PIOA) |
| 12 | `TEST_TYPE` | `20001FEC` | Rozpoznanie/typ programatora |

### Wywoływanie przez `cmd 1` (`0x200083F8`)

- Na początku ustawia V4 (zasilanie driverów I/O) przez `POWER_SetVCCs(3, x)` (`0x20002D60`):
  `x = chipInSocket[0x1C]*5 + 2` jeśli `chipInSocket[0x1C] != 0`, w przeciwnym razie **`170` (`0xAA`)**.
- `ProgProcNum` = `0..12` uruchamia pojedynczy handler z `0x2000A418`. Kod dopuszcza wartości `< 16`,
  ale pozycje 13–15 nie są handlerami — **używać tylko 0..12**.
- `ProgProcNum` = `0xFF` uruchamia sekwencję Auto z bajtów **`chipInSocket[0x5C + i]`** (`i=0..15`, indeksy `<16`).
- Po każdym teście sprawdza bit 7 `ldrh` z **`0x30040000`** (`0x20008744`) — gdy 0, zgłasza `Over Currrent!!!`.
- **Automatyczne czyszczenie na koniec każdego `cmd 1`** (`0x2000878C..0x200087BC`):
  - reset łańcuchów macierzy (`0x20002C70`),
  - **`POWER_SetVCCs(0, 0)`, `(1, 0)`, `(2, 0)` — gasi V1, V2, V3 do zera**,
  - `POWER_SetVCCs(3, 70)` — przywraca V4 na stan spoczynkowy **70**.
  To bardzo dobra wiadomość bezpieczeństwa: po zakończeniu testu szyny napięciowe są wyłączane przez samo firmware.

### Podgląd postępu i błędów na EP1 IN

Funkcja `0x20003A7C(wartosc)` wysyła 64-bajtowy pakiet statusowy na EP1 IN z `u16` na offsecie 0 = `9` oraz
polem `u16` na offsecie 4 (`[+4]`) = `wartosc` (np. kolejny numer pinu do wypisania pod wierszem testu albo licznik progresu `0..499`).
Komunikaty tekstowe (po 24 znaki) idą przez `0x20003B90` (kopiuje string do bufora i woła `0x20003A7C(0)` z flagą `0x40`).

## 4. Sterowanie FPGA (XC2S50E) — konkretne adresy i procedury

### 4.1. Interfejs pin-drivera (`GENERAL~` / `GENERAL_`) — identyczny jak w SP611S

Wszystkie dostępy 16-bitowe (`strh`/`ldrh`):
- **`0x30000000`** = indeks kanału (`strh`),
- **`0x30000002`** = tryb kanału (`strh`): **`0`** = wyjście 0, **`1`** = wyjście 1, **`2`** = wejście z podciąganiem
  (pull-up w `GENERAL~`, pull-down w `GENERAL_`); **odczyt `ldrh` i `& 1`** = poziom logiczny z pinu.

Helpery w obrazie:
- `fpga_set_pin` = **`0x200032DC(pin, state)`**
- `fpga_get_pin` = **`0x200032F0(pin)`** → zwraca bit 0
- `fpga_set_input` = **`0x2000335C(pin)`** (state = 2)
- `0x20003298` — zapis serii stanów z bufora dla zakresu indeksów.

Zakres pętli:
- przygotowawcze pętle często przebiegają po `0..143` (`0x90`) i ustawiają stan 2 lub 0 na rejestrze `0x30000000`
  (dla indeksów `>=48` w SP611S nie ma kontaktów gniazda; `GENERAL~` przyjmuje indeks i steruje wewnętrznym łańcuchem),
- **pomiary, maski pinów i listy błędów działają wyłącznie na 48 pinach `0..47` (`0x30`)**, a raportowany numer pinu
  to `indeks + 1` (`1..48`).

**Uwaga do mapy indeks↔DIP na SP611S:** w naszym live-pomiarze z `own_stack` + `GENERAL~.BIN` indeks/CH `24..47`
odczytywał fizyczne piny DIP `48..25` (`dip_pin = 72 - index` dla `index` 24..47, wg
`own_stack/fpga/pinout/stock_general_channel_map.csv`). `sp601SST` raportuje `index+1`. Sam test na kanale jest
spójny (ten sam indeks jest sterowany i odczytywany), ale **przy ewentualnym raporcie błędu dla pinów 25..48 warto
przeliczyć numer z logu przez tę mapę** (a potem ewentualnie zweryfikować sondą na żywo).

Worker PinDriver (`0x200010F0(mode)`):
- pobiera `GENERAL_.BIN` (kod 17), ustawia wszystkie kanały w state=2,
- ustawia DAC kanału `ch = mode` (0, 1 lub 2) kodem `50`,
- dla dozwolonych pinów `0..47` steruje zewnętrznym przełącznikiem macierzy (`0x20002FA0(pin, 0)`), odczytuje
  `fpga_get_pin(pin)` (`0x200032F0`) i po przejściu sterowania `0/1` wykrywa utracone stany/zwarcia; dla `mode = 2` (V3)
  z pominięciem wybranych indeksów z tabeli wykluczeń (piny niepodłączone do szyny V3 na obudowie 48-pin).

### 4.2. Bitstream — pobieranie od hosta i bit-bang

- Funkcja `req_libfile` = **`0x20003C18(code)`**: buduje 64-bajtowy pakiet na **EP1 IN** ze słowem `u16` na offsecie 0 = `code`
  (`code` = **17** lub **18**; offset 2 = `0`), wysyła go przez `0x200065C0` i **od razu** woła `0x20007B68`
  (`USB_LibFile_Receive`), czyli **oczekuje na surowy bitstream na EP2 OUT** bez nagłówka `cmd 2`.
- Kody i pliki zweryfikowane bezpośrednio w Windowsowym `SP6100.EXE` (`FUN_004275F0` @ `0x004275F0`):
  - **17 (`0x11`)** → plik **`GENERAL_.BIN`** (case `0x42764C`, push `"GENERAL_"`),
  - **18 (`0x12`)** → plik **`GENERAL~.BIN`** (case `0x427662`, push `"GENERAL~"`),
  - oba są wysyłane przez `FUN_004274C2` na EP2 (`PIPE00`) w **dwóch surowych kawałkach `0xC000` + `0x73A4` B**
    (razem `0x133A4` = 78 756 B, **bez nagłówka `cmd 2`**),
  - kody `30..33` (`0x1E..0x21`) pobierają bitstreamy z tagów `.wls` `0x0F` / `0x21` / `0x22` / `0x23` z fallbackiem do `GENERAL~`.
- `GENERAL~.BIN` i `GENERAL_.BIN` z `nsp61x_2026-01-29/unpacked/USBLIB/` różnią się tylko **183 bajtami** (konfiguracja
  podciągania) — mapowanie kanałów w obu plikach jest identyczne.
- Pinout bit-bang XC2S50E w `sp601SST` (`0x20007B68`) — **identyczny jak w SP611S**:
  **PA13** PROGRAM, **PA14** DONE, **PC6** INIT, **PA7** CCLK, **PB6** DIN (plus PB7); słowa 16-bit odczytywane z portu
  danych ISP1582 (`0x10000020`, EP2 OUT = endpoint index 4) i przesuwane LSB-first; po bitach 2 dodatkowe CCLK; weryfikacja `INIT`
  (przy błędzie `Config Error!` i nieskończona pętla).

### 4.3. Napięcia, DAC i macierz przełączników — teraz już dla 48-pinowej płytki SP601S/SP611S

W przeciwieństwie do 144-pinowego `sp6k__st`, ten obraz jest napisany pod **płytę z 48-pinową macierzą zasilania**
(również z łańcuchami na `0x30080000/2/4` i strobem `0x30040002` — te rejestry fizycznie występują w tej platformie):

- DAC (`POWER_SetVCCs` = `0x20002D60`): zapisuje bajt do `0x30040004` oraz do rejestru kanału
  **`0x30040008 + 2*ch`** (`ch = 0..3`), przy pinach sterujących **PA16, PA17, PB25** (wspólna szyna DAC/LCD).
  Zależność napięcia od kodu (wynika z kodów i progów):
  - **V1 (`ch0`)**: `V1 ≈ kod/10` V → `kod=120` (`0x78`) daje **12 V** (brak `+7` dla ch0).
  - **V2 (`ch1`) i V3 (`ch2`)**: do zapisywanego bajtu dodawane jest `+7`; `V ≈ (kod+7)/10 - 0,7` V:
    `kod=50` → 57 → **5,0 V**; `kod=33` → 40 → **3,3 V**; `kod=18` → 25 → **1,8 V**.
  - **V4 (`ch3`)**: napięcie zasilania driverów I/O (limit kodu `0xC6`=198); spoczynek = **70** (`0x46`), podczas `cmd 1` domyślnie **170** (`0xAA`).
  - Limit ochronny dla ch 0..2: kod > 163 (`0xA3`) zaświeca flagę ostrzegawczą/LED.
- Macierz przełączników zasilania/masy:
  - `0x20002DFC` — wysyła **48 bajtów** tablicy `byte_2000AA5E[47..0]` na **`0x30080004`** (tu ustawia się m.in. bit 23 dla **Pin 24 = GND**),
  - `0x20002FA0(pos, val)` — ustawia/czyści pojedynczy bit klucza dla pozycji `pos` w łańcuchach
    `0x30080000`, `0x30080002` i wykonuje stroboskop zatrzasku na **`0x30040002`** (`7`→`0` lub `4`→`0`),
  - bank wyboru dla pozycji `pos` jest w tablicy `byte_2000AAEE[pos]` (0..2).

### Napięcia kalibracyjne `Calibrate` / `Calibrate2` dla SP611S (z kodu)

Oba testy ustawiają `byte_2000AA5E[0x17]=1` (pozycja 23 = **Pin 24 = GND**) i pozycje macierzy:

| Pin gniazda DIP-48 | Pozycja w macierzy (`pos` 0-based) | Bank w `byte_2000AAEE` | Szyna DAC | `Calibrate` (krok 1) | `Calibrate2` (krok 2) |
|---|---|---|---|---|---|
| **Pin 1** | `0` | `0` | **V1 (`ch0`)** | **12 V** (kod 120) | **12 V** (kod 120) |
| **Pin 25** | `24` (`0x18`) | `2` | V2 (`ch1`) — potwierdzone na żywo | **5 V** (kod 50) | **3,3 V** (kod 33) |
| **Pin 48** | `47` (`0x2F`) | `1` | V3 (`ch2`) — potwierdzone na żywo | **5 V** (kod 50) | **1,8 V** (kod 18) |
| **Pin 24** | bit 23 w łańcuchu GND | — | GND | **GND** | **GND** |

(Przy `Calibrate`: ch0=120, ch1=50, ch2=50; przy `Calibrate2`: ch0=120, ch1=33 → 3,3 V, ch2=18 → 1,8 V.
Napisy drukowane na ekranie/logu to dokładnie: `12V : Pin1`, `5V : Pin25`, `5V : Pin48`, `GND: Pin24` oraz
`12V : Pin1`, `3.3V : Pin25`, `1.8V : Pin48`, `GND : Pin24`.)

**Uwaga dla hosta własnego:** po ustawieniu napięć oba handlery wykonują **pętlę 500 iteracji z opóźnieniem ~60 ms
i wysyłką pakietu `0x20003A7C(i)` na EP1 IN** (`0x20001888..0x200018B4`) — czyli **~30 sekund utrzymywania napięcia
na pinach do pomiaru multimetrem i wysyłania ~500 pakietów 64 B na EP1 IN**. Jeśli host nie będzie odbierał EP1 IN
w tym czasie, bufor endpointu się zapełni i firmware zatrzyma się w oczekiwaniu na wysłanie kolejnego pakietu.

### Inicjalizacja przy starcie obrazu

Przed pętlą USB (`0x2000652C` wołane z `main`) `sp601SST` wykonuje:
- `POWER_SetVCCs(3, 70)` (V4 = kod 70, nie 90 jak w `sp6k__st`),
- inicjalizację macierzy `0x20002C70` (wyzerowanie stanów łańcuchów `0x30080000/2/4`, strob `7`→`0` na `0x30040002`),
- konfigurację USB D14 / LCD / flag.

Czyli ten obraz — w przeciwieństwie do 144-pinowego `sp6k__st` — jest przeznaczony dla sprzętu 48-pin z wpisu
`06-SP601sTEST` i obsługuje właściwe dla niego napięcia, pin GND i szyny V1/V2/V3/V4.

## 5. Jak uruchomić na SP611S (procedura sprawdzona na żywo 2026-12-24)

Dwa możliwe scenariusze (oba wymagają włączenia zasilania i USB High-Speed):

**A. Przez Windowsowy `SP6100.EXE` (najprościej, zgodnie z procedurą producenta):**
- skopiować `sp601SST.usb` jako plik `SP601SST.usb` do katalogu `USBALGO6/7/8` (lub `algo1` według wersji instalatora)
  w instalacji SP611S,
- wybrać producenta `XELTEK`, urządzenie `##################66666666666TST` (`06-SP601sTEST`),
- włożyć adapter **DX0001 (ZIF48)**, bez układu scalonego,
- w `Edit Auto` ustawić listę: `TEST PinLogic`, `TEST GND`, `TEST PinDriver`, `TEST PinDrv1..3`, `Calibrate`, `Calibrate2`
  (ewentualnie `TEST FRAM`, `TEST_TYPE`), uruchomić `Auto` i mierzyć multimetrem **Pin 1 = 12 V**, **Pin 25 = 5 V / 3,3 V**,
  **Pin 48 = 5 V / 1,8 V** względem **Pin 24 (GND)** w czasie pomiarów kalibracyjnych.

**B. Przez własnego hosta Pythona na Linuksie (PyUSB na Pi / usbip):**
1. `loader.bin` → `cmd 0x0d` @ `0x20200000` (padding `0xf800`); status EP1 IN = `03`.
2. `sp601SST.dec.bin` (już odszyfrowany) dopaddingiem zerami do `0x2fa00` → `cmd 0x0d` @ `0x20000000`
   (3 zapisy po `0xfe00` B na EP2 OUT); status `03`. Po tym skoku startuje init (V4=70, zerowanie macierzy).
3. Odczyt listy funkcji: `EP1 OUT` pakiet `struct.pack("<HHII", 0x0f, 0, 0x2000, 0x200)` → odczyt **512 B z EP2 IN (`0x82`)**
   + status 64 B z EP1 IN.
4. Opcjonalnie `cmd 0x0b` z blokiem parametrów `0x29c` B (np. skopiowany z bazy lub wypełniony tak, by pola używane przez
   `sp601SST` były bezpieczne — w szczególności `byte [+0x1C]=0` daje V4=170, a w `cmd 1` `ProgProcNum` traktowany jako
   pojedynczy indeks gdy `!= 0xFF`). Przy pojedynczym `cmd 1` z `ProgProcNum` 0..12 blok parametrów `chipInSocket`
   i tak jest czytany w `cmd 1` (pola `+0x1C`, `+0x1B`, `+6` itd.), więc warto wysłać wyzerowany blok `0x29c` B przez
   `cmd 0x0b` przed `cmd 1`.
5. Wysyłka `EP1 OUT`: `struct.pack("<HHII", 1, idx, 0, 0)` (`idx` 0..12; unikać 13..15 i 0xFF).
   Pętla nasłuchu na **EP1 IN (`0x81`)** (pakiety 64 B):
   - gdy `u16` pod offsetem 0 == **17**: natychmiast wysłać **78 756 B `USBLIB/GENERAL_.BIN` surowo na EP2 OUT (`0x02`)**
     (np. `0xC000` + `0x73A4` lub paczki 512 B),
   - gdy `u16` pod offsetem 0 == **18**: wysłać surowo **`USBLIB/GENERAL~.BIN`** (78 756 B) na EP2 OUT,
   - gdy `u16` pod offsetem 0 == **9**: logować tekst (24 B znajdują się w pakiecie — bufor tekstowy kopiowany od offsetu
     bajtowego `0x10`) oraz numery pinów z pola `u16` na offsetcie 4,
   - na końcu przyjść z EP1 IN status końcowy (`u16[0]` = `3` OK, `4` / `0xFF04` błąd).
   **Nie zabijać klienta w trakcie odczytu** (znana z projektu pułapka: zaległy pakiet na EP1 IN). Opróżnić EP1 IN po testach.
6. Bezpieczeństwo przed testem: podstawka gniazda bez układu, prąd zasilacza 12 V z limitem (`CH2` Rigola jak dotychczas
   12 V/1 A — przy testach napięć warto pilnować zużycia), po teście sprawdzić z multimetrem brak napięć na pinach
   (firmware sam zeruje V1–V3 i czyści macierz na końcu `cmd 1`, ale po prostu odłączenie USB / restart zasilania
   przywraca czysty stan).

## 6. Test na żywo na SP611S (2026-12-24) — wykonany i zweryfikowany

Wykonano na realnym **SP611S** (USB High-Speed `speed=3`, `bcdUSB=0x0200`) sterownikiem z linuksowej Pi (`usb-gateway`)
przez PyUSB: **`tools/sp601sst_selftest.py`**. W podstawce ZIF-48 gniazdo **puste** (bez rezystorów, bez układów).
Parametry `chipInSocket` przesłane jako wyzerowany blok `0x29c` B przez `cmd 0x0b`.

Uwagi operacyjne ustalone na żywo:
- Programator na Pi był automatycznie eksportowany przez udev do `usbip-host`, a timer `usbgw-autoatach.timer`
  na zimaboardzie natychmiast go importował przez USB/IP. Do czystych testów lokalnych PyUSB na Pi trzeba:
  (1) odpić urządzenie na zimaboardzie (`usbgw detach`), (2) zatrzymać czasowo `usbgw-autoatach.timer` na zimaboardzie,
  (3) na Pi zrobić `usbip unbind -b 1-1.3` — wtedy `driver=none`, `speed=480`. Po sesji wszystkie usługi przywrócono.
- Pełne załadowanie `loader.bin` + `sp601SST` wymaga **świeżego startu programatora** (cykl zasilania CH2 Rigola).
  Gdy `.usb` już działa, wysłanie `cmd 0x0d` z `loader.bin` powoduje pobranie kodu i skok pod `BaseAddr` bez poprawnego
  zakończenia sekwencji oczekiwanej przez hosta (timeout na EP1 IN). Cykl CH2 OFF ≥ 2,5 s (prąd ≤ 20 mA) → ON
  zawsze przywraca czysty boot i High-Speed (pobór spoczynkowy ok. 0,178 A przy 11,99 V).

### Pakiety raportujące na EP1 IN (64 B) — poprawna interpretacja po teście live

Pola 16-bit: `w0` (off 0), `w1` (off 2), `w2` (off 4). Pakiety `w0 = 17` i `w0 = 18` to żądania bitstreamu
(wysyłka surowych 78 756 B na EP2 OUT paczkami po 512 B; firmware programuje FPGA w ~1,56 s i kontynuuje test bez
nagłówka `cmd 2`). Pakiety `w0 = 9` dzielą się wg `w1`:
- `w1 & 0x40`: komunikat tekstowy — **24 znaki ASCII od offsetu `0x10`** (do pierwszego NUL);
- `w1 & 0x80` (w praktyce `0x97`): **lista błędnych pinów** — bajty numerów pinów na offsetach `0x10..0x17` (niezerowe);
- inne (`w1 = 0x17`): **zwykły pakiet postępu / heartbeat** — `w2` to licznik pętli (np. 0..47 w `TEST GND` lub kolejne
  wartości licznika 60..155 w `TEST PinLogic`), **nie** lista błędnych pinów!

### Wyniki testów logicznych

| Test (`cmd 1`, `ProgProcNum`) | Status końcowy (`w0`) | Pakiety list błędnych pinów (`w1 & 0x80`) | Wynik |
|---|---|---|---|
| `0` — `TEST PinLogic` | `3` (`OK`), ~3,2 s, 2 przeładowania bitstreamu (`17` i `18`) | **0** (zero list błędów, brak komunikatów `Constant High/Low`) | **PASS** |
| `1` — `TEST GND` | `3` (`OK`), ~1,8 s, 1 bitstream (`18` = `GENERAL~.BIN`) | **0** | **PASS** |
| `3` — `TEST PinDrv1` (2026-12-24, dodatkowo) | `3` (`OK`), ~1,6 s, bitstream `17` (`GENERAL_.BIN`), 48 heartbeatów (po 1 na pin 0..47) | **0** | **PASS** |
| `4` — `TEST PinDrv2` (j.w.) | `3` (`OK`), ~1,6 s, 48 heartbeatów | **0** | **PASS** |
| `5` — `TEST PinDrv3` (j.w.) | `3` (`OK`), ~1,6 s, 48 heartbeatów | **0** | **PASS** |

### Pomiary napięć multimetrem Sanwa PC7000 (z podstawki DIP-48 względem Pin 24 GND)

**Przyrząd pomiarowy:** multimetr cyfrowy **Sanwa PC7000** (True RMS, dokładność podstawowa DCV **±(0,03% + 2 d)**,
impedancja wejściowa **10 MΩ**, rozdzielczość do 0,01 mV w zakresach wysokiej rozdzielczości). Przy napięciach 1,8–12 V
błąd przyrządu wynosi zaledwie kilkanaście mV, a obciążenie wejściowe 10 MΩ jest niemal pomijalne dla regulatorów —
stąd obserwowane różnice ~0,5 V w `Calibrate2` są realnym offsetem wyjścia układu, a nie niepewnością pomiaru.

- **`Calibrate` (`idx=6`, oryginalny obraz):** okno napięciowe trwa dokładnie **30,4 s** (500 kroków licznika `0..499`
  co ~60 ms), po czym firmware sam wyłącza V1–V3 (`DAC=0`) i przywraca V4=70, a status końcowy to `3`.
  Uruchomione w pętli 8-krotnej. Pomiar użytkownika:
  - **Pin 1 = 12 V**, **Pin 25 = 5,1 V**, **Pin 48 = 5,1 V**, **Pin 24 = GND** → **wszystkie w tolerancji ±0,2 V (PASS)**.
- **`Calibrate2` (`idx=7`, oryginalny obraz z `+7` w `POWER_SetVCCs`):** surowe kody DAC zapisywane do ch1/ch2 to
  `33+7=40` i `18+7=25`. Pomiar użytkownika:
  - **Pin 1 = 12 V**, **Pin 25 = 3,78 V** (cel 3,3 V), **Pin 48 = 2,3 V** (cel 1,8 V), **Pin 24 = GND** →
    obie szyny niskie o ok. **+0,5 V powyżej celu** (poza ±0,2 V), podczas gdy V1 i V2/V3 na poziomie 5 V były poprawne.
- **Eksperyment wyjaśniający (obraz w RAM, bez modyfikacji flash):** patch `0x20002DB0` z `add r0, r4, #7` (`0xE2840007`)
  na `mov r0, r4` (`0xE1A00004`), czyli wyłączenie dodawania `+7` dla ch1/ch2 (surowe kody DAC **33** i **18**).
  Pomiar użytkownika:
  - **Pin 1 = 12,023 V**, **Pin 25 = 3,12 V** (w tolerancji 3,3 V ± 0,2 V!), **Pin 48 = 2,06 V** (~+0,26 V od 1,8 V),
    **Pin 24 = GND**.
  - Wniosek: **regulatory V1/V2/V3 i tor DAC działają poprawnie** — obniżenie kodów z 40/25 do 33/18 obniżyło napięcia
    o ~0,66 V i ~0,24 V zgodnie z liniowym współczynnikiem (~0,09 V/kod). Przesunięcie na niskich napięciach jest
    efektem skalowania/kompensacji kodu DAC na tym torze (nie uszkodzeniem płyty). Dokładny powód różnicy względem
    warunków referencyjnych Xelteka (np. kalibracja DAC zapisana w EEPROM/FRAM i ładowana normalnie przez bazowy firmware
    `resource180` / `TestSP`, której nie wykonywaliśmy przed skokiem bezpośrednio z boota do `sp601SST`) pozostaje
    otwartym, drugorzędnym pytaniem — nie wpływa na ocenę FPGA i pin-driverów.

Logi sesji (host na Pi): `out/sp601s_test/logs/` (`phase1.log`, `cal1.log`, `cal2.log`, `cal2_no7.log`).
