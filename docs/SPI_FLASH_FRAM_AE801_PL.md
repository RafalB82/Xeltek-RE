# SP611S — płyta MPU, flash SPI z T48, FRAM `MB85RC16` i protokół `AE801`/`AE81` z dekompilacji

Data analizy: **2026-12-25**. Dokument uzupełnia `ANALIZA.md` (§8 architektura sprzętu)
oraz `ANALIZA_SP6K_TEST_FPGA.md` o wyniki zewnętrznego odczytu pamięci programatorem
**XGecu T48** i szczegółową analizę funkcji zabezpieczenia **`AE801`** w
zdekompilowanym firmware rezydentnym SP611S (zrzut flash SPI z `AT45DB161`,
194 funkcje zdekompilowane lokalnie w Ghidra).

> **Zrzuty pamięci i zdjęcia płyty NIE są częścią repozytorium.** Pliki binarne
> z T48 (`sp611s_dump/*.BIN`) i zdjęcia własnościowej płyty (`IMG_1263.HEIC`,
> `IMG_1267.HEIC`) pozostają wyłącznie lokalnie i są objęte `.gitignore` —
> dokładnie tak jak wcześniejszy zrzut `/home/rafal/xeltek_dumps/`.

---

## 1. Weryfikacja flasha SPI AT45DB161 zewnętrznym programatorem T48

Plik z T48: `sp611s_dump/AT45DB161E[Page528]@SOIC8.BIN` (nazwa w konwencji Xgpro).

| Cecha | Wartość |
|---|---|
| Rozmiar pliku | **2 162 816 B** (`0x210080`) |
| Strumień główny pamięci | **2 162 688 B** (4 096 stron × 528 B, tryb `Page528` = bit 0 rejestru statusu `0`) |
| Dodatkowy blok na końcu | **128 B** (`0x210000..0x21007F`) — **OTP Security Register** |
| SHA-256 pierwszych 2 162 688 B | `0c65ee88bc0562e939072110db9dc090ca2172a9012121a09ad9ac2439c62027` |
| SHA-256 całego pliku z T48 | `2fa8f5b61c6bb139ad1c1d58cfa3929b12b5b3af88c85f1a70907a71f9759591` |

### Wniosek porównawczy z naszym zrzutem SPI (`AT45DB161_sp611s_bootflash.bin`)
- Pierwsze **2 162 688 bajtów są zgodne bajt po bajcie** z wcześniejszym zrzutem
  zrobionym na żywo po SPI0 (`0x03`) — **0 różniących się bajtów** (0 stron z różnicami).
- Ostatni bajt różny od `0xFF` nadal leży pod offsetem **`0xD057`** (~53,3 KB kodu ARM;
  pozostałe ~97,5% pamięci głównej to `0xFF`). Pamięć nie została naruszona ani zmieniona.
- Powód innej długości i innego pełnego SHA-256 to wyłącznie **128 B dopisane na końcu
  przez programator**:
  - `0x210000..0x21003F` (64 B): obszar użytkownika OTP — **same `0xFF`**
    (nigdy nie zaprogramowany),
  - `0x210040..0x21007F` (64 B): fabryczny **Unique Device Identifier** kości
    (pierwsze 16 B: `0e 06 1c 15 05 16 1f 26 00 01 79 05 ff ff 2b ff` — zawiera JEDEC ID
    `1F 26 00 01`; dalej ASCII `00PGQ031`, bajty `0b 33 36` (`36`) oraz wypełnienie `0x40`).

Układ odczytany w T48 jako `AT45DB161E` to **osobna kość** SPI boot-flash — **nie** jest to
ani chip `AE801`/`AE801`, ani FRAM.

---

## 2. Mapa komponentów płyty CPU (`SP6K MPU BOARD`)

Zdjęcia (`IMG_1263.HEIC`, `IMG_1267.HEIC` — lokalne, niecommitowane) pokazują jedną stronę
płyty z nadrukiem **`SP6K MPU BOARD` / `Copyright XELTEK 2009.09`** (moduł procesorowy
w stosie płyt programatora, nie płyta pin-driverów Xilinx).

| Pozycja | Oznaczenie na układzie | Rola |
|---|---|---|
| **U4** | Atmel `AT91SAM9G20-CU` (datownik `1502`) | MCU ARM926EJ-S w obudowie **BGA LFBGA-217** (brak nóżek wyprowadzonych na zewnątrz obudowy; sufiks `-CU` = BGA) |
| **U6, U7** | 2× Winbond `W9825G6KH-6` | SDRAM 256 Mbit (32 MB) każda → **64 MB RAM** (spójne z `0x20000000` i stosami pod `0x20800000`) |
| **U12** | `ISP1582BS` (logo Philips/NXP) | Kontroler USB 2.0 High-Speed pod `0x10000000` (EBI CS0, interfejs D14 w MMIO) |
| **U13** | `XELTEK ELECTRONICS AE81`, `1407`, `ZA335453`, `CHINA` | Duży układ logiczny w **QFP-100** z logo i kodem własnym Xelteka (logika klejąca / dekoder EBI / multiplekser magistral — patrz §5); kod `AE81` występuje również na starszym 5000E |
| **U14** | Logo Xelteka (4 łuski, jak na U13) + **`AE8D1`** (`AE801`) | **SOIC-8 — układ `AE801` programatora** (mikrokontroler ID / anti-clone, spięty fizycznie z logiką `AE81` U13). **Został na płycie** — nie był wylutowywany ani odczytywany w T48 |
| **U9** | **Fujitsu `MB85RC16`** | **FRAM 16 Kbit (2 KB) po I²C**, SOIC-8 przy złączu JP2; obok pull-upy **R14/R15 `103` (10 kΩ)** i kondensator C57 |
| **U10** | `HCT245` (74HCT245) | 8-bitowy transceiver szyny |
| **U11** | TI `TLC7225C` (nadruk odwrócony) | DAC 8-bitowy — kanały napięć V1..V4 (MMIO `0x30040008 + 2*ch`) |
| **U1** | `AMS1117` (SOT-223) | Stabilizator liniowy zasilania |
| **U3** | transceiver RS-232 (SOIC-16) | Port szeregowy przy złączu J6 |
| **U8** | Adesto **`45DB161E`** (`SHD`) | **Flash bootowy SPI** na SPI0 (`PA0`–`PA3`, CS `PA3`), 4096×528 B + 128 B rejestru OTP Security Register; zawiera rezydentny firmware zweryfikowany w §1 |
| inne | Gniazdo **CompactFlash**, koszyczek baterii RTC, brzęczyk **SPK1** (`+`), złącza `JP1`, `J2`, `J4`, `J5`, `J6` | Tryb offline z CF, RTC SAM9G20, dźwięk (`Buzzer_Beep` / `own_stack`) |

---

## 3. FRAM `MB85RC16` (U9) — odczyt T48 z samymi `0x00` i co na to mówi firmware

### Plik odczytu
- `sp611s_dump/MB85RC16.BIN`: **2 048 B** (prawidłowy rozmiar MB85RC16 = 16 Kbit),
  SHA-256 **`e5a00aa9991ac8a5ee3109844d84a55583bd20572ad3ffcd42792f3c36b183ad`**.
- Zawartość: **100% bajtów `0x00`** (brak `0xFF` i innych bajtów).
- Układ był **wyłącznie odczytywany** w T48 (bez kasowania). Nie był to U14 (`AE801`).

### Jak rezydent SP611S obsługuje FRAM (dowody z dekompilacji Stage 2)
- **Magistrala:** bit-bang I²C w samej pamięci rezydenta realizowany na **PA23 = SDA**
  (maska `0x800000`) i **PA24 = SCL** (maska `0x1000000`), na rejestrach PIOA:
  - `0xFFFFF410` (`PIO_OER` — włączenie sterowania linią), `0xFFFFF414` (`PIO_ODR` —
    zwolnienie linii do odczytu), `0xFFFFF430` (`PIO_SODR` — stan wysoki),
    `0xFFFFF434` (`PIO_CODR` — stan niski), `0xFFFFF43C` (`PIO_PDSR` — odczyt stanu pinu).
  - *(Uwaga do dokumentacji self-testu: `ANALIZA_SP6K_TEST_FPGA.md` podaje dla `TEST FRAM`
    w obrazie `sp6k__st.usb` linie PA20/PA23. W rezydencie z flasha SPI funkcje FRAM
    jednoznacznie przełączają maski PA23 (`0x800000`) i PA24 (`0x1000000`); wspólna jest
    linia PA23. Obserwacje pochodzą z dwóch różnych obrazów kodu.)*
- **Protokół i funkcje (VA Stage 2):**
  - `FUN_2000850c` — START I²C, `FUN_20008570` — STOP I²C,
  - `FUN_200085d4(byte)` — wysłanie bajtu (8 bitów, po 5 µs na półtakt zegara) i sprawdzenie
    **ACK** przez zwolnienie SDA do wejścia i polling `PDSR & 0x800000` (do 200 prób).
    Brak ACK → komunikat na LCD **`WRITE FR RAM ERROR!`** i sygnał brzęczyka,
  - `FUN_20008714(offset, value)` — zapis pojedynczego bajtu (`0xA0` adres urządzenia zapisu,
    `offset`, `value`, STOP),
  - `FUN_20008744(buf)` — odczyt **16 bajtów od adresu `0x00`**: `0xA0`, adres `0x00`,
    ponowny START, `0xA1` odczyt z ACK między bajtami i NACK/STOP po 16. bajcie.
    Format adresowania (`0xA0` + bajt adresu, bity A2..A0 jako starsze bity bloku dla 16 Kbit)
    jest identyczny z protokołem używanym przez T48 dla `MB85RC16` — czyli **protokołem
    kompatybilnym z 24C16**.

### Kiedy firmware pisze do FRAM-u — i dlaczego same zera są wiarygodne
Przeszukanie wszystkich wywołań funkcji zapisu FRAM w rezydencie wykazuje **wyłącznie trzy
miejsca**, z których wszystkie należą do **trybu samodzielnego (offline) z kartą CompactFlash**:

1. `UI_SelectProjectCF` (`0x200098e0`): przy inicjalizacji zapisuje pętlą do offsetów
   **`0x00–0x0E` wartość `0x20` (ASCII spacja)** (`FUN_20008714(i, 0x20)`).
2. `UI_PinCheckReport` (`0x200088e4`): licznik **Pass/Fail** jako znaki ASCII `'0'–'9'`
   (zamienia `' '` na `'0'`, inkrementuje cyfry z przeniesieniem `'9'→'0'`), po operacji
   zapisuje 15 bajtów pod `0x00..0x0E`.
3. `UI_SettingOptionMenu` (`0x20008e2c`): zapisuje bajt opcji pod adresem **`0x0F`**
   (`FUN_20008714(0xf, value)`, opcje menu 0..6).

Odczyt 16 bajtów (`FUN_20008744`) odbywa się również w `UI_MainMenu` (`0x2000aa54`, menu
LCD trybu offline). **Podczas normalnej pracy z PC po USB (`USB_DispatchCommand`) firmware
nie wykonuje żadnego zapisu do FRAM-u.**

Wniosek: **nowy układ MB85RC16 ma z fabryki same `0x00`** (FRAM, w przeciwieństwie do flasha,
nie jest fabrycznie kasowany do `0xFF`). Jeżeli programator nie przeszedł inicjalizacji
projektu w trybie offline z kartą CF, FRAM nigdy nie został zapisany i jego prawdziwą
zawartością są właśnie zera. Ponieważ firmware zgłasza błąd braku ACK (`WRITE FR RAM ERROR!`),
a programator bootuje bez tego błędu, sama komunikacja I²C FRAM-u jest sprawna.

Opcjonalny test rozstrzygający poprawność odczytu/zapisu w T48 **bez wpływu na firmware**:
zapis i odczyt jednego bajtu testowego (np. `0xA5`) pod adresem **`0x0100`** — poza całym
zakresem `0x00–0x0F` używanym przez Xelteka (po teście można przywrócić `0x00`).

---

## 4. Co to jest `AE801` i jak działa jego protokół w rezydencie SP611S

### Ustalenia fizyczne i z literatury (`beketata`)
- `AE801` to **8-pinowy mikrokontroler identyfikacyjny / anti-clone** z własnym programem
  i pamięcią — **nie pamięć EEPROM/FRAM dostępna standardowym protokołem**.
- W systemie Xelteka występują **dwa takie układy na wspólnej linii szeregowej**:
  1. **własny `AE801` programatora na płycie MPU** — przechowuje **model programatora
     i numer seryjny** (to nasz **U14**, nadruk własny Xelteka `AE801`/`AE8D1`),
  2. **`AE801` w adapterze gniazdowym (DX/CX)** — przechowuje **typ adaptera**
     (np. `DX0001`) i **licznik cykli / „wiek” adaptera** (ograniczenie żywotności).
- Z artykułu `beketata` (Habr 320870, demontaż SP6100 / adapter CX/DX) znany jest format
  pinów samego `AE801`: pin 1 i 4 GND, pin 8 zasilanie +5 V, pin 3 półdupleksowa linia
  danych UART (~10,5 kb/s), pin 7 aktywne wysokie CS, pin 6 zegar 4 MHz przy podniesionym CS.
  Artykuł opisuje wymianę: **6 bajtów losowych** od chipa → odpowiedzi RSA → challenge
  4 bajtów z chipa szyfrowany przez programator (4 słowa 16-bitowe = 8 B big-endian) →
  odwrotny challenge → pakietowanie ~11 B informacji jako po 1 bicie (LSB) w **88 bajtach**
  z inwersją bajtu wg LSB markera → końcowa ramka **133 bajty** z **48-bajtowym blokiem
  identyfikacyjnym**. Na SP6100 użyto modularnego potęgowania RSA o małych kluczach
  (moduł `2773`).

### Pełna implementacja tego protokołu w dekompilacji rezydenta SP611S
Protokół `AE801` **nie** jest realizowany przez samo bit-bangowanie 10,5 kb/s na pojedynczym
pinie UART, tylko przez **interfejs szeregowy prowadzony przez logikę magistrali/`AE81`**
(piny procesora z zegarem strobowym i linią gotowości). Wszystkie poniższe adresy to VA
w SDRAM Stage 2 (`VA = 0x20000000 + (flash_offset − 0x1080)`).

#### A. Komendy USB i bufory w SDRAM
W `USB_DispatchCommand` (`0x2000534C`):
- **`cmd 5`** (`case 5` → `USB_EP2_ReceiveBlock`): zapisuje bufor od hosta do SDRAM pod
  **`0x20040000`** (wskaźnik globalny `DAT_20003e1c = 0x20040000`; host przesyła tu `0x1000`
  bajtów losowych/parametrów). Bufor ten jest odczytywany przez funkcje protokołu jako
  źródło bajtów sterujących i wyzwań.
- **`cmd 0x0a`** (`case 10`) → **`FUN_20003ff4(8)`**.
- **`cmd 0x14`** (`case 0x14`) → **`FUN_20003ff4(0x11)`**.
  Parametr `param_1` (`8` lub `0x11`) jest zapisywany jako słowo 16-bitowe do rejestru MMIO
  **`0x30040002`** na czas trwania sesji i **zerowany do `0` po zakończeniu**. Jest to
  selektor trybu/kanału dla interfejsu `AE801` — naturalne wytłumaczenie dla dwóch układów
  `AE801` na jednej magistrali (własny programatora vs układ adaptera).
- **`cmd 6`** (`case 6` → `USB_EP2_SendBlock`): odczytuje hostowi bufor z `0x20040000`.
  Nasze wcześniejsze skrypty live `tools/probe_hs_full.py` (oraz `probe_alg*.py`,
  `probe_stage2.py`) wykonywały na sprzęcie dokładnie tę sekwencję `cmd 5` (`0x1000` B
  pod `0x20040000`) → `cmd 0x0a` → `cmd 6` (odczyt `0x400` B z `0x20040000`).

#### B. Inicjalizacja sesji — `FUN_20003f4c`
- Konfiguruje deskryptory pinów przez `FUN_200008ac(..., 1)` i rejestry pomocnicze magistrali.
- Zapisuje słowo **`0x00B9`** pod **`0x30040004`** (`*(u16 *)(0x30040000 + 4) = 0xB9`).
- Konfiguruje **PLL B** w kontrolerze zegara `PMC`: `0xFFFFFC44 = 0x13`, bit `0x200` w
  `0xFFFFFC20` i oczekiwanie na flagę `LOCKB` (`0x200`) w `PMC_SR` (`0xFFFFFC68`).

#### C. Fizyczne piny GPIO i ramka bajtu (zweryfikowane z literałów pamięci flash)
Deskryptory pinów mają układ `{maska, port_base, ...}` — odczytane bezpośrednio z obrazu
flash pod wskaźnikami literalnymi funkcji (`FUN_200009b4` = zapis `SODR` na `port+0x30`
czyli pin = 1; `FUN_200009c0` = zapis `CODR` na `port+0x34` czyli pin = 0; `FUN_200009cc` =
odczyt stanu pinu):

| Sygnał | Pin AT91SAM9G20 | Maska / port z literału flash | Funkcja w transmisji |
|---|---|---|---|
| **Zegar / strob** | **PB20** | `0x100000` na PIOB (`0xFFFFF600`) | Dwa impulsy zegarowe na każdy bit danych (`CODR`→`SODR`) |
| **CS / kierunek** | **PB21** | `0x200000` na PIOB | Stan wysoki przy nadawaniu z ARM do układu, niski przy odbiorze/idle |
| **Dane TX (ARM→chip)** | **PB25** | `0x2000000` na PIOB | Wyjście bitów danych (`FUN_200039cc`) |
| **Dane RX (chip→ARM)** | **PB22** | `0x400000` na PIOB | Wejście bitów danych (`FUN_20003778`) |
| **READY / handshake** | **PC3** | `0x8` na PIOC (`0xFFFFF800`) | Wejście gotowości — po każdym takcie czeka w pętli `while (read(PC3) == 0)` |

**Ramka bajtu:** **10 bitów LSB-first** = 8 bitów danych + **bit parzystości** (suma jedynek
mod 2) + **bit ramkujący/stop = 1** (bit 9, maska `0x200`).
- Odbiór (`FUN_20003778`): robi startową synchronizację na PB20/PC3 (z limitem timeoutu
  `0xA00001` iteracji), zbiera 10 bitów z PB22, sprawdza `bit9 == 1` (`& 0x200`) i zgodność
  parzystości. Błąd parzystości/stopu/timeoutu ustawia globalną flagę błędu sesji
  `*DAT_20003de0 = 1` (i zwraca `0`).
- Wysyłka (`FUN_200039cc`): liczy parzystość, ustawia bit 9 (`| 2` na starszym bajcie słowa
  ramki), wystawia bity na PB25 taktowane parą impulsów PB20 z oczekiwaniem na PC3.

#### D. Przebieg wymiany kryptograficznej w `FUN_20003ff4` (608 B)
1. **6 bajtów losowych od układu** — pętla dla indeksów `0x2a..0x2f` wywołuje `FUN_20003778()`.
2. **Ramka komendy/trybu** — wysyła 4 bajty z bufora hosta (`puVar2[0..3]`), następnie stałe
   bajty kontrolne **`0x55`, `0x10`, `0x00`, `0x00`, `0x00`** oraz odczytuje 1 bajt.
3. **`FUN_20003e4c` — odwrotny challenge-response:**
   wysyła marker i 4 bajty danych (z tablicy `DAT_200046b0`), odbiera **8 bajtów** zaszyfrowanej
   przez układ odpowiedzi (4 słowa 16-bitowe w porządku big-endian), **odszyfrowuje je
   procesorem ARM** funkcją `FUN_20003e28` i porównuje po słowach z oryginalnymi 4 bajtami.
   Dodatkowo sprawdza powrót bajtu markera. Niezgodność → flaga błędu.
4. **`FUN_20003d18` — szyfrowanie RSA po stronie ARM:**
   wysyła bajt markera, odbiera **4 bajty** z układu, szyfruje każdy funkcją `FUN_20003cc4`
   zwracającą `undefined2` (słowo 16-bitowe), wysyła **8 bajtów** z powrotem do układu w
   kolejności **high byte → low byte**, a na końcu weryfikuje echo markera.
5. **Matematyka RSA — `FUN_20003c60(x, exp, mod)`:**
   wykonuje czystą potęgowanie modularne **`x^exp mod mod` w pętli** z wynikiem
   maskowanym `& 0xFFFF` (modulo realizowane dzieleniem `divmod_u32_s2`).
   To wyjaśnia, dlaczego w obrazach SP611S **nie ma statycznej 256-wyrazowej tablicy RSA**
   znanego z SP6100 — klucze/moduły są parametryzowane i liczone proceduralnie.
6. **Rozpakowanie bitów z 88 bajtów — `FUN_20003b90(buf+0x30)`:**
   wysyła bajt markera (`bVar1`), odbiera **88 bajtów (`0x58`)** do lokalnej tablicy
   `local_6c[88]` plus 1 bajt markera końcowego. Następnie składa bajty informacyjne z samych
   **bitów najmniej znaczących (LSB)** odebranych bajtów i wykonuje **`~byte` (inwersję),
   gdy `(bVar1 & 1) != 0`** — identycznie jak krok 6 w opisie `beketata`.
7. **Ramka informacyjna końcowa — 133 bajty (`0x85`):**
   odbiera **`0x40` (64) bajtów** do bufora wynikowego `DAT_20003dec` i kontynuuje odczyt do
   osiągnięcia indeksu **`0x85` = 133 bajty** w buforze `0x20040000` (`puVar2`).
   Po zakończeniu zeruje rejestr trybu **`0x30040002 = 0`**, potwierdza zdarzenie w rejestrze
   przerwań (`0xFFFFFC04 = 0x200`) i ewentualnie uzupełnia pole statusu (jeśli błąd, wpisuje
   kod z `DAT_200046bc` pod `DAT_20003dec + 0x3e`).

---

## 5. Czy `AE81` / `AE801` są używane przez bitstream FPGA?

**Nie — w dekompilacji widać wyraźny, pełny podział na dwa niezależne mechanizmy.**

### A. Bitstream `.BIN` z `USBLIB/` dotyczy wyłącznie FPGA pin-driver Xilinx XC2S50E
- Ładowarka bitstreamu w rezydencie to **`FUN_200047c4`** (688 B, string błędu
  **`Config Error!   `**), wywoływana przez USB **`cmd 2`** (`USB_DispatchCommand` case 2)
  oraz z poziomu trybu offline z CF przez `FUN_20005670`.
- **Bitstream pochodzi z komputera po USB** — pętla odbiera słowa z portu danych ISP1582
  (`0x1000001c` długość bufora, `0x10000020` dane, `0x1000002c` indeks EP = 4). Przed
  pobraniem firmware wysyła hostowi kod żądanego pliku bibliotecznego na EP1 IN:
  `17` (`0x11` = `GENERAL_`), `18` (`0x12` = `GENERAL~`) lub `19` (bitstream dla konkretnego
  układu — tak widać to w `FUN_20004a74` i w `SOCKET_CkeckInsertIC` z `sded5`).
- **Potwierdzenie z zrzutu flash:** cała użyta pamięć AT45DB161 zawiera tylko **53,3 KB**
  kodu ARM (koniec `0xD057`), podczas gdy **jeden bitstream ma 78 756 B**. Nie ma w flashu
  żadnych bitstreamów — są zawsze dostarczane z katalogu `USBLIB/` po stronie PC.
- **Piny konfiguracji XC2S50E (zweryfikowane z deskryptorów w flashu):**
  - **PA13** (`0x2000` PIOA) — **PROGRAM**,
  - **PA14** (`0x4000` PIOA) — **DONE** (po wysyłce przełączany do odczytu),
  - **PC6** (`0x40` PIOC) — **INIT** (początkowa pętla oczekiwania na stan `1` oraz w pętli
    danych),
  - **PA7** (`0x80` PIOA) — **CCLK** (zapisy `0x80` bezpośrednio na `port+0x30` SODR i
    `port+0x34` CODR),
  - **PB6** (`0x40` PIOB) — **DIN** (zapisy `0x40` na `port+0x30`/`+0x34` zależnie od bitu),
  - dodatkowo **PB7** (`0x80` PIOB) konfigurowany przy starcie.
  Zgodne z wcześniejszymi ustaleniami na żywo (`docs/ANALIZA.md` §10.1, `cmd 0x02` → `INIT=1 DONE=1`).
- Po skonfigurowaniu ARM steruje pinami programatora przez rejestry indeksowane FPGA:
  **`0x30000000` (indeks kanału `0..143`) i `0x30000002` (tryb `0`/`1`/`2` i odczyt bitu stanu)**
  — np. w teście kontaktu pinów **`FUN_20004a74`** (USB `cmd 8`). Dla naszego własnego
  bitstreamu `OWN_FPGA_XC2S50E.BIN` testowaliśmy osobne rejestry `0x30000010..16`.

### B. `AE81` (U13) i `AE801` (U14) działają poza tym bitstreamem
- **Do `AE81` nie jest wgrywany żaden bitstream przez firmware ARM.** `AE81` jest stałą
  logiką płyty MPU (CPLD/logika klejąca — w rodzinie 5000E ten sam kod `AE81` był opisywany
  jako prawdopodobny OTP FPGA). Zapewnia dekodowanie przestrzeni EBI i dostęp do okien
  magistrali używanych wspólnie przez `loader.bin`, bazę `resource180` i rezydenta:
  - `0x10080000`–`0x10080006`: port karty **CompactFlash** (status w `+6`, maski `0xF800`,
    wartości `0x5800`/`0x5000` — poprawka wcześniejszego ogólnego opisu `0x10080000` jako
    „FIFO danych”, patrz też `ANALIZA_SP6K_TEST_FPGA.md` § „Port CF”),
  - `0x30040000`: LED/brzęczyk/flagi (`REG_LEDS_BUZZER`), `0x30040002` — rejestr trybu/sesji
    używany także w transmisji `AE801`, `0x30040004` — szyna LCD/DAC (używana też do zapisu
    `0x00B9` przy inicjalizacji interfejsu `AE801`), `0x30040008+2*ch` — DAC,
  - `0x30080000`–`0x30080004`: bank przełączników zasilania/kluczy pinów
    (`FUN_20006700`, `FUN_200067f0`, `FUN_2000688c`, `FUN_20006954`).
- **Protokół `AE801` nie dotyka rejestrów pin-drivera `0x30000000/2`.** W całym grafie
  wywołań `FUN_20003ff4` (`FUN_20003778`, `FUN_200039cc`, `FUN_20003b90`, `FUN_20003d18`,
  `FUN_20003e4c`, `FUN_20003f4c`) transmisja biegnie wyłącznie po GPIO **PB20, PB21, PB22,
  PB25, PC3** i rejestrach magistrali **`0x30040002` / `0x30040004`**.
- Ponieważ fizycznie `AE801` (U14) jest połączony z logiką **`AE81`** (U13), to właśnie ten
  blok logiki stanowi pośrednika między szyną/GPIO procesora a układem `AE801` (synchronizacja
  zegara, linia gotowości PC3, wybór kanału z `0x30040002` dla dwóch chipów `AE801` na
  wspólnej linii szeregowej).
- **Praktyczne konsekwencje dla `own_stack` i własnych bitstreamów:**
  - Podmiana bitstreamu w XC2S50E (np. nasz `OWN_FPGA_XC2S50E.BIN` z rejestrami
    `0x30000010..16`) **nie rusza `AE801` ani FRAM-u** — wymiana ID/RSA działa tak samo.
    Potwierdza to nasz wcześniejszy test live, w którym sekwencja `cmd 5` → `cmd 0x0a` →
    `cmd 6` była uruchamiana zaraz po załadowaniu pinów/bitstreamu i przed załadowaniem
    `loader.bin`/algorytmu.
  - Przed uruchomieniem stockowego algorytmu `.usb` lub testu kontaktu pinów trzeba wgrać
    **stockowy bitstream XC2S50E**, ponieważ algorytm steruje gniazdem przez rejestry
    `0x30000000/2` i pobiera bitstreamy `GENERAL~`/`GENERAL_` z komputera.
  - Warto rozróżniać dwa różne błędy adaptera: błąd **protokołu ID `AE801`** (flaga błędu
    sesji w rezydencie `*DAT_20003de0`, odrzucony przez hosta przy `cmd 0x0a`/`0x14`) oraz
    błąd **kontaktu/komunikacji algorytmu** (`_isAdapterError` w `SOCKET_CkeckInsertIC` /
    `FUN_20004a74`, z komunikatem LCD `ADAPTER ERROR!` w trybie offline lub napisami
    `ERROR CODE: ...` w kodzie algorytmu).

---

## 6. Narzędzie tylko-do-odczytu flasha SPI0 (`own_stack`)

Opisana wyżej ścieżka odczytu SPI0 została zaimplementowana jako **tylko-do-odczytu**
rozszerzenie naszego własnego stosu ARM (bez redystrybucji firmware'u producenta i zrzutów):

- `own_stack/fw/spi_probe.h` / `spi_probe.cpp` — pasywny snapshot rejestrów PIO/PMC/SPI
  (`spi_probe_snapshot`) oraz generyczna transakcja SPI0 (`spi_probe_xfer`) z CS sterowanym
  w trybie open-drain na `PA3 (NPCS0)` i zabezpieczeniami (lista pinów chronionych, przerwanie
  gdy CS jest zewnętrznie przeciągnięty do 0). **Nigdy nie generuje komend kasowania,
  programowania ani write-enable.**
- `own_stack/fw/proto.cpp` — komenda USB `0x30`: subcmd `0` zwraca pasywny snapshot,
  subcmd `1` wykonuje transakcję prefiks+odczyt i zwraca dane na EP2 IN. Współistnieje
  z komendami brzęczyka (`0x31`) i melodii (`0x32`).
- `tools/spi_flash_dump.py` — hostowy dumper z twardą białą listą `READ_ONLY_OPCODES`
  (`0x9F`, `0x05`, `0x35`, `0xD7`, `0x03`, `0x0B`, `0xD2`), sondowaniem JEDEC po kandydatach
  CS SPI0, pełnym zrzutem `0x03` i weryfikacją stron pojedynczą komendą `0xD2`.

Wynik na SP611S: JEDEC `1F 26 00 01 00 00 00 00`, status `0xD7 = 0xAC` (RDY, gęstość
16 Mbit, `PROTECT=0`, strony 528 B), CS = `PA3`; zrzut 2 162 688 B zgodny bajt w bajt
z niezależnym odczytem T48 (§1).
