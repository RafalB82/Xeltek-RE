# Budowa algorytmu `.usb` i kompletnej aktualizacji

**Dokument dwujęzyczny: [Polski](BUDOWA_AKTUALIZACJI.md) · [English](en/BUDOWA_AKTUALIZACJI.md)**

Stan: 2026-12-19. Dokument opisuje, z czego składa się firmware algorytmu
ładowany do programatora Xeltek SUPERPRO 610P/611S oraz co trzeba przygotować,
żeby dodać nowy układ.

## 1. Czy nowy układ zawsze wymaga nowego algorytmu?

Nie zawsze. Wpis w bazie wybiera trzy rzeczy:

1. plik algorytmu `.usb` (TLV tag `0x09`),
2. pin-driver `.BIN` (TLV `0x0e`/`0x0f`/`0x21..0x23`) — bitstream FPGA pin-drivera,
3. parametry bloku `0x29c` (timingi, liczba pinów, strefy, rozmiary, maski).

Możliwe scenariusze:

- **Nowy układ, ten sam protokół i pinout:** często wystarczy dodać wpis w bazie
  (`.wls` + `.wrz`) i użyć istniejącego algorytmu `.usb` oraz istniejącego
  pin-drivera `.BIN`. Przykładowo wiele układów AVR używa `ATME48PV.usb`,
  wiele PIC — `P24HJ64X.usb`, a `general~` jest wspólnym pin-driverem.
- **Inne timingi/operacje, ale znany sprzęt:** można zmodyfikować istniejący
  obraz `.usb` (patch funkcji/stałych) lub zbudować własny firmware algorytmu
  zgodny z ABI protokołu.
- **Nowa obudowa/pinout, którego nie obsługuje żaden istniejący `.BIN`:**
  potrzebny jest nowy **bitstream FPGA pin-drivera** (Xilinx) — to najtrudniejszy
  element, bo z firmware ARM nie da się go wygenerować bez projektu FPGA.

## 2. Czym jest obraz algorytmu `.usb`

Obraz `.usb` to **pełny, samodzielny firmware bare-metal ARM** ładowany pod
`0x20000000`, a nie tylko wtyczka do firmware bazowego.

- Rdzeń: **ARMv5 / ARM926EJ-S**, little-endian, tryb ARM, bez RTOS.
- Obraz jest linkowany pod stały adres `0x20000000`; długość zależy od algorytmu
  (spotkane obrazy ok. `0x8644`–`0x18xxx` B; limit `0x2fa00` B).
- Wspólny prefiks wszystkich obrazów (`.usb` i `initbin.bin`) to ok. `0x1c4` B
  (wektory + początek startu), ale dalszy kod jest kompilowany/linkowany osobno
  dla każdego algorytmu — adresy funkcji są przesunięte między obrazami.
- Program ładujący `cmd 0x0d` (w loaderze/bazie) wyłącza MMU/cache i wykonuje
  skok pod `0x20000000`; obraz algorytmu sam wykonuje start (wektory, stos,
  PLL/SDRAMC/MMU, AIC, GPIO, kontroler USB).
- Aplikacja `SP6100.EXE` po wczytaniu pliku `.usb`:
  - dla `ALGO6`/`ALGO8`: czyta 16-bajtowy nagłówek ASCII, wyprowadza klucz
    `MD5("Hash Code(61xx) is " + header).hexdigest()[:16]`, odszyfrowuje XOR
    region (offset `0x110`, 592 bloki po 16 B co 32 B), dopełnia zerami do
    `0x2fa00`,
  - dla `ALGO7`: pliki w wydaniu są **surowe** (od razu wektor ARM, bez
    nagłówka i XOR) — format zależy od katalogu/typu programatora.

### Warstwy wewnątrz firmware algorytmu

1. **Startup/wektory** — jak w `resource180`: niskie wektory, stos w SRAM
   `0x00300000`, inicjalizacja PLL/PMC, SDRAMC, MMU, AIC, PIO.
2. **Wspólny runtime** — odpowiednik kodu z bazy (`resource180`):
   - obsługa kontrolera USB/FIFO pod `0x10000000` (pakiety, endpointy,
     przerwania, status `0x40` B na EP1 IN),
   - dispatcher komend protokołu (`cmd 0x0d`, `0x0f`, `0x07`, `0x02`, `0x0b`,
     `0x0c`, handshake `cmd 5/10/6`),
   - odbiór pin-drivera `.BIN` i bit-bang do FPGA pin-drivera (PIOA.7 clock,
     PIOB.6 data),
   - bufor bloku parametrów `0x29c` i obsługa pętli zdarzeń.
3. **Część właściwa algorytmu** — sekwencje dla konkretnego układu:
   - programowanie / odczyt / weryfikacja / blank-check / erase,
   - sterowanie pin-driverem FPGA przez rejestry `0x30000000`/`+2`,
   - strumień danych przez `0x10080000`,
   - obsługa zdarzeń danych/progresu do hosta (typy `0x05`, `0x06`, `0x09`,
     `0x11..0x23`, `0x03`/`0x04`, `0x15`, `0x18`, `0x19` — patrz
     `docs/ANALIZA.md` §3.3).
4. **Tabela tokenów `cmd 0x0f`** — 512-bajtowa odpowiedź budowana z tabeli
   wskaźników do napisów, np.:
   `Program\0Read\0Verify\0Blank_check\0Erase\0$\0o\0$\0...`
   (w `SYSCLK.usb` jest to specjalne `TEST\0$\0o\0$\0...`).
   `SP6100.EXE` parsuje ją przez `FUN_00409f6a` i na tej podstawie buduje
   listę operacji/UI. Nowy algorytm musi zwrócić format zgodny z parserem.

## 3. Protokół, który musi obsłużyć własny algorytm

Minimalny zestaw zgodny z aplikacją:

- **start** i emisja statusów `0x40` B na EP1 IN (`pkt[0]=0x03` sukces,
  `0x04` błąd),
- **`cmd 0x0f`** — zwrot listy tokenów (512 B na EP2 IN, przy High-Speed
  porcja `0x200` B),
- **`cmd 0x02`** — odbiór `0x133a4` B pin-drivera i bit-bang do Xilinx FPGA
  (funkcja analogiczna do `FUN_20004f0c` w `resource180`),
- **`cmd 0x0b`** — odbiór bloku parametrów `0x29c` (z `cmd 0x0c` odczyt kontrolny
  `0x400` B),
- **`cmd 0x0d`** — odbiór nowego obrazu pod adres z nagłówka i skok (przydatne
  do ponownego ładowania; w loaderze/bazie jest w standardzie),
- **`{u16 1, u16 idx}` / `{u16 8, u16 arg}`** — start testu pinów / operacji,
- pętla zdarzeń na EP1 IN: `0x05`/`0x06` (odczyt/zapis danych przez PIPE01/00),
  `0x09` postęp, `0x11..0x23` żądania plików `.BIN`, `0x03`/`0x04` zakończenie.
- Parametry z bloku `0x29c` (offset wg `docs/ANALIZA.md` §3.4) trzeba
  zinterpretować w logice algorytmu: m.in. liczba pinów, strefy, rozmiary
  jednostek, timingi, maski pinów i nazwa algorytmu.

## 4. Jak zbudować własny algorytm

### Wariant A — najszybszy: ponowne użycie istniejącego `.usb`
1. Wybierz najbliższy istniejący algorytm (np. `ATME48PV`, `P24HJ64X`,
   `25_ALL_4` — w `USBALGO8`/`USBALGO6`).
2. Sprawdź, czy jego protokół i timingi pasują do nowego układu.
3. Dodaj wpis w bazie (`.wls` TLV + `.wrz`) z tagiem `0x09` wskazującym ten plik.
4. Nie kopiuj `.usb` pod nową nazwę bez potrzeby — możesz wskazać istniejący plik.

### Wariant B — patch istniejącego `.usb`
- Odszyfruj obraz (`tools/usb_algo.py decrypt`), znajdź funkcje algorytmu,
  zmień stałe/sekwencje, zaszyfruj ponownie z 16-bajtowym nagłówkiem.
- Wymaga analizy konkretnego obrazu (brak symboli); dobre do małych zmian,
  np. innych czasów/identyfikatorów.

### Wariant C — własny firmware od zera
- Toolchain: dowolny dla ARMv5 (ARM mode), wynik **raw binary** linkowany pod
  `0x20000000` (np. `arm-none-eabi-gcc` z własnym linker scriptem, IAR/Keil —
  oryginał ma ślady runtime IAR-like, ale nie jest to wymagane).
- Trzeba zaimplementować:
  - startup/wektory i inicjalizację peryferiów (lub zaadaptować sekwencję
    z istniejącego obrazu),
  - obsługę USB przez `0x10000000` (z uwzględnieniem High-Speed maxpacket 512 B),
  - dispatcher i wymagane komendy oraz pętlę zdarzeń,
  - bit-bang pin-drivera na PIOA.7/PIOB.6,
  - właściwą logikę programowania na rejestrach `0x30000000`/`0x10080000`
    według protokołu docelowego układu.
- Nie ma publicznego SDK ani źródła oryginalnego runtime — to praca odtwórcza.
  Najbezpieczniej zacząć od szablonu istniejącego obrazu i podmieniać funkcje
  algorytmu, zachowując ABI/protokół.
- **Działający wzorzec:** `own_stack/fw/` — własny firmware zbudowany od zera
  (`arm-none-eabi-g++`) na bazie `sded5-algo` i naszych ustaleń; ładuje się przez
  `loader.bin`, obsługuje `7`, `0x0f`, `0x02`, `0x0b/0x0c`, `0x05/0x06`, `0x01`.
  Kluczowe: dziedziczenie stanu D14 z loadera (bez `USB_Init`), 16-bitowe zapisy
  D14, bezpośredni poll `D14_INT`, mapowanie MMU `0xFFF00000`, sekwencja INIT/DONE
  jak w stock `resource180`. Szczegóły i wyniki: `own_stack/README.md`,
  `docs/ANALIZA.md` §10.

### Pakowanie `.usb`
1. Zbuduj obraz ARM (max `0x2fa00` B, bez ELF; w razie potrzeby dopełnij zera).
2. Wybierz 16-bajtowy nagłówek ASCII-hex (np. `5a17c0de20261219`).
3. Zaszyfruj region XOR (`tools/usb_algo.py encrypt --header ...` dla
   `ALGO6/8`; dla `ALGO7` sprawdź format surowy).
4. Zapisz jako `<nazwa>.usb` w odpowiednim katalogu `USBALGO6/7/8`.
5. Zaktualizuj kontener `USBALGO*.DAT` (odwrotność `tools/dat_unpack.py`).

## 5. Kompletna aktualizacja — lista elementów

1. **Rekord urządzenia w bazie:**
   - nowy rekord TLV w `mic.wls` / `eprom.wls` / `bprom.wls` / `dsram.wls` /
     `pad.wls`,
   - nowy 13-bajtowy rekord w `device.wrz` (offset, kategoria, pola A/B, salt).
2. **Algorytm:** `<nazwa>.usb` w wybranym `USBALGO6/7/8` + repack
   `USBALGO*.DAT`.
3. **Pin-driver:** istniejący `.BIN` z `USBLIB` albo nowy bitstream Xilinx
   (tylko jeśli potrzebna nowa konfiguracja FPGA pin-drivera) + repack
   `USBLIB.DAT`.
4. **Parametry** `0x29c`: wynikają z pól TLV rekordu — trzeba zweryfikować
   mapowanie na pola §3.4 (`FUN_0042ae9e`), zwłaszcza maski pinów, strefy,
   timingi i liczbę pinów.
5. **Baza/ID/handshake:** zwykle bez zmian, dopóki używamy istniejącego typu
   programatora (`run_init.ini`, `xeloem.id`, `FUN_0040a615`).
6. **Firmware bazowy (`resource180`) tylko jeśli:** dodajemy nowe komendy
   protokołu, zmieniamy format pin-drivera lub zachowanie wspólnego runtime.
   Wtedy trzeba podmienić `RT_BINARYFILE/180` w `SP6100.EXE` (albo dystrybuować
   własnego klienta).
7. **Test:** na High-Speed (`dev.speed==3`): loader + algorytm → `cmd 0x0f`
   (tokeny) → pin-driver → `cmd 0x0b/0x0c` → operacja na układzie.

## 6. Co już mamy, a czego brakuje

- Mamy: format `.usb` + XOR, narzędzia `usb_algo.py`/`build_own_usb.py`,
  działający protokół na żywo (handshake, algorytm, pin-driver, `cmd 0x0b/0x0c`),
  parser bazy `xeltek_db.py`, wzorcowy własny `.usb` (`out/own_usb/OWN_ALGO.usb`)
  z podmienionym tokenem oraz **pełny własny stos** `own_stack/` (własny firmware
  ARM + host + pakowanie `.usb`; `OWN_STACK.usb`, nagłówek `5a17c0de20261220`),
  w tym **własny bitstream XC2S50E** `own_stack/fpga/OWN_FPGA_XC2S50E.BIN`
  zbudowany w ISE 6.3i pod Wine i zweryfikowany na żywo (`INIT=1 DONE=1`,
  rejestry `0x30000010..16`; `own_stack/fpga/README.md`).
- Brakuje:
  - właściwej logiki programowania docelowego układu (obecny firmware ma
    komendy protokołu, pin-driver i test rejestrów; brak pełnej sekwencji
    programowania konkretnego czipa),
  - pełnego odwzorowania challenge-response i pól TLV `0x19`/`0x1a`,
  - narzędzia do zapisu `device.wrz`/`.wls` i repackingu `USB*.DAT`
    (na razie mamy parser i rozpakowanie).
- Ryzyko: błędny pin-driver/algorytm może źle sterować pinami; testy na
  podstawionym układzie i weryfikacja napięć/timingów są obowiązkowe.
