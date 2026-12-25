# SUPERPRO 610P / 611S — analiza wydania `nsp61x_2026-01-29`

**Dokument dwujęzyczny: [Polski](ANALIZA.md) · [English](en/ANALYSIS.md)**

Źródło: `nsp61x_2026-01-29/` (rozpakowane `nsp61x.zip`, build 2026-01-29).
Analiza statyczna: Ghidra 12.1.4 (MCP `rea`) + skrypty w `tools/`.
Wszystkie adresy funkcji odnoszą się do `unpacked/USBBIN/SP6100.EXE` (imagebase `0x400000`, x86 32-bit, MFC/VC++).

---

## 1. Mapa wydania i role plików

```
Setup.exe / Setup.ini      instalator (2018/2013), mapuje ZIP-y na katalogi:
                           USBBIN->bin, USBLIB->lib, USBALGO6->algo6, 7->algo7, 8->algo8
USBBIN.DAT -> bin/
  SP6100.EXE               aplikacja główna (MFC, GUI + cała logika USB/programatora)
  DlgExt.dll               rozszerzenie dialogów (eksporty _Dlg*: wybór urządzenia,
                           parametry, DownloadLib, PassWord, ...)
  ManuList.dll             lista producentów (UI)
  loader.bin               firmware ładowany do programatora pod 0x20200000 (max 0xf800 B)
  loader_.bin              wariant loadera (4.5 KB) — używany przy stanowisku/CF (FUN_0043d627)
  initbin.bin              firmware bazowy pod 0x20000000 (35 708 B); NIE jest referencjonowany
                           przez SP6100.EXE — używają go TestSP.exe/TTLTest.exe/CopyCF.exe
  xeusb5.sys               sterownik USB (WDM, odmiana Philips „USB Generic Device Driver”)
  xeusb564*.sys            wersje x64 sterownika
  SPLINK.EXE, muti_p.exe, TestSP.exe, TTLTest.exe, CopyCF.exe, SockServe.dll
                           narzędzia pomocnicze (SPLINK = „HypLnkEx”, stary link)
USBLIB.DAT -> lib/         baza urządzeń (3933 pliki)
Wydania USBALGO6/7/8.DAT   katalogi algorytmów .usb (po 3705 plików)
```

W `bin/` wszystkie pliki poza `.usb`/`.wls`/bazą są **identyczne** między wydaniami 2025-03 i 2026-01 — zmiana dotyczy tylko danych (USBLIB + USBALGO*).

---

## 2. Warstwa USB — jak program rozmawia ze sterownikiem

### 2.1 Sterownik `xeusb5.sys`
- USB VID/PID: **`VID_6022&PID_5000`** (`xeusbw5k.inf`, klasa `XEUSB`, GUID klasy
  `{310F4539-D625-492e-9156-D1E4364856A4}`).
- Sterownik jest odmianą `UsbDevice.sys` Philipsa (WDM), rejestruje interfejs urządzenia
  i udostępnia **6 nazwanych rur** `\PIPE00` … `\PIPE05` (UTF-16 `\PIPE00` w `.sys`).
- Aplikacja otwiera ścieżkę interfejsu przez `SetupDi*` i `CreateFileA`, potem otwiera
  `ścieżka\PIPE%02d` dla 0..5 (`FUN_00427002`, format `PIPE%02d` @ `0x4ad354`).
- Odczyt/zapis: `ReadFile`/`WriteFile` z `OVERLAPPED` (`FUN_004274c2(dir, pipe, buf, len)`):
  - `dir=0` → WriteFile (wysyłka do programatora), `dir=1` → ReadFile (odbiór),
  - faktycznie używane są **rury 0..3** (0 = bulk OUT, 1 = bulk IN, 2 = control OUT, 3 = control IN);
- `DeviceIoControl` w `FUN_0042a0a2` (reset/abort rur):
  - **`0x220014`** i **`0x220008`** na każdym otwartym uchwycie (w `xeusb5.sys` dyspozytor
    IOCTL obsługuje `0x220000/4/8/10/14` + standardowe `0x800020xx`).
- `FUN_0042a0a2(2/4)` jest wołane przy błędzie/na końcu operacji, żeby wyczyścić rury.

### 2.2 Handshake/autoryzacja (`FUN_00429982`, ok. `0x429982`)
Przy połączeniu aplikacja:
1. Generuje 0x1000 pseudolosowych bajtów (`FUN_00454069/4076`, seed z czasu),
   przycina bity: bajty 0..0x3F albo 0xC0..0xFF.
2. Wysyła nagłówek 12 B **cmd=5** (addr `0x20040000`, len `0x1000`) na PIPE02,
   potem 0x1000 B na PIPE00, czyta 0x40 B statusu z PIPE03 (oczekuje `status[0]==3`).
3. Wysyła 2 B `{0x000A, 0}` na PIPE02, czyta 0x40 B odpowiedzi z PIPE03.
   Z odpowiedzi bierze m.in.:
   - `resp[0], resp[1]` → identyfikatory sprzętu/wersji do `FUN_0040a615` (wybór ALGO),
   - `resp[0x00..0x0F]` → `DAT_004afe14` (serial/ID; 0xFF→0x20),
   - `resp[0x20..]` → sprawdzane przez `FUN_0040a3d1`,
   - `resp[0x30..0x3F]` → `DAT_004b0064`.
4. Wysyła nagłówek 12 B **cmd=6** (addr `0x20040000`, len `0x400`) na PIPE02,
   czyta 0x400 B z PIPE01 (odpowiedź programatora), status z PIPE03 (`[0]==3`).
5. Weryfikuje challenge-response na `resp[0x40..0x52]` (XOR/tablica `DAT_004ad250`,
   indeksy z `resp[0x41..0x43]`, suma kontrolna w `resp[0x44]`, itd.).
6. Dopiero po sukcesie `FUN_0040a615(resp[0], resp[1])` ustawia typ programatora:
   - sprawdza `run_init.ini` `[SupportID]` (`Number`, `ID1`, `ID2`) i plik `xeloem.id`
     (w wydaniu: linie `00`,`01`,`02`,`03`,`05`),
   - ustawia globalny selektor `DAT_004b01c0` (wartości `1,2,4,8,0x10`).

### 2.3 Wybór katalogu algorytmów (`FUN_00413c19`, ok. `0x413c19`)
Funkcja buduje ścieżkę `...\ALGOn` na podstawie `DAT_004b01c0` i flagi `param_2`:

| `DAT_004b01c0` | `param_2==0` | w przeciwnym razie |
|---|---|---|
| 0x10, 4, 8 | `\ALGO1` | `\ALGO2` |
| 2 | `\ALGO6` | `\ALGO7` |
| 1 | `\ALGO8` | `\ALGO2` |

Pełna ścieżka algorytmu (`FUN_004090a3`):
`<katalog>\ALGOn\<8-znakowa nazwa algorytmu z TLV tag 0x09>.usb`.

---

## 3. Protokół programatora (PC ↔ firmware)

Komunikacja jest dwukierunkowa przez 4 rury. Pakiety sterujące mają 2 formy.

### 3.0 Inicjalizacja po podłączeniu (weryfikacja na żywo + `FUN_0040a211`)

**Ważne:** handshake `cmd 5/10/6` NIE jest pierwszym kontaktem z programatorem.
`FUN_0040a211` najpierw woła `FUN_0040a063(this, 1)`:
1. `loader.bin` → **`cmd 0x0d`**, addr **`0x20200000`**, len **`0xf800`** (dopełnione zerami).
2. Zasób wbudowany w `SP6100.EXE`: **`RT_BINARYFILE` id 180** (37680 B, RVA `0xb8888`)
   → zapis do `bin\TEMPBIN.bin` (`FUN_00409006`) → **`cmd 0x0d`**, addr **`0x20000000`**,
   len **`0x2fa00`** (3× `0xfe00`, dopełnione zerami). To bazowy firmware programatora
   (wspólny prefiks `0x1c4` z `initbin.bin` i obrazami `.usb`).
3. **`cmd 0x0f`** — odczyt `0x200` B @ **`0x00002000`** (PIPE01); bufor parsowany przez
   `FUN_00409f6a` (`$`-separatory → `DAT_004b01c4`).
4. **`cmd 7`** (2 B `{7,0}`) — identyfikacja; odpowiedź 0x40 B na PIPE03.
5. **`cmd 2`** + plik pin-driver **`GENERAL~.BIN`** (78756 B: 2 zapisy `0xc000` + `0x73a4`
   na PIPE00).
6. Dopiero teraz wątek `FUN_00429982`: handshake `cmd 5` → `cmd 10` → `cmd 6`.

Wysłanie handshake'u bez kroków 1–5 (do firmware fabrycznego) daje częściową odpowiedź
(`cmd 7` OK, `cmd 5` status `03`, `cmd 10` z markerem `5e f5`), ale `cmd 6` nie zwraca
danych i programator przestaje odpowiadać — wymaga ponownego zasilenia.
Skrypt odtwarzający pełną sekwencję: `tools/probe_sp611s.py`.

#### 3.0.1 Stanowisko testowe — wymóg USB High-Speed (zweryfikowane na żywo)

Programator musi wylicytować **USB 2.0 High-Speed** (`lsusb -t`: `480M`, w PyUSB
`dev.speed == 3`, `bcdUSB == 0x0200`). Wtedy deskryptor EP2 bulk ma
`wMaxPacketSize = 512` i **stockowy, niepatchowany firmware** (`resource180` oraz
obrazy `.usb`) działa poprawnie.

Przy enumeracji **Full-Speed** (`bcdUSB == 0x0110`, `lsusb -t`: `12M`) EP2 bulk ma
`wMaxPacketSize = 64`, a firmware nadal wysyła przez `cmd 5` pakiety po `0x200` B —
host odbiera wtedy ZLP/EPIPE przy `cmd 0x0f` / `cmd 6`, a urządzenie potrafi się
zawiesić. Nie jest to błąd protokołu ani firmware: trzeba wymusić pełny reset
zasilania programatora. Na stanowisku z Raspberry Pi 4 zasilanie CH2 Rigol DP832
(12 V / 1 A, bez zmiany napięcia) jest przełączane SCPI na `/dev/usbtmc0`:

```text
:OUTP CH2,OFF
# odczyt prądu: :MEAS:CURR? CH2 (powtarzać aż ~0 A), zwłoka >= 2 s
:OUTP CH2,ON
```

Przed wyłączeniem i po wyłączeniu należy odczytać pobierany prąd
(`:MEAS:ALL? CH2` / `:MEAS:CURR? CH2`) i odczekać po wyłączeniu minimum 2 s
(dodatkowo do spadku prądu poniżej progu, np. 0.02 A) przed ponownym `ON` —
żeby nie „klapować” napięciem. Nie zmieniać nastaw napięcia ani prądu.
Gotowa procedura i skrypt: `/home/rafal/rigol_dp832_docs/DP832_SCPI_NOTES.md`
oraz `tools/rigol_cycle.py`.

Po resecie należy sprawdzić `lsusb -t` / `dev.speed == 3` i dopiero wtedy ładować
firmware. Na High-Speed zweryfikowano pełną sekwencję bez patchy:
`loader.bin` → `resource180` → `cmd 0x0f` (512 B) → `cmd 7` → `cmd 2` + `GENERAL~.BIN`
(0x133a4) → handshake `cmd 5/10/6` (odpowiedź `cmd 6` 1024 B) → `loader.bin` →
odszyfrowany obraz `.usb` (np. `ALGO8/SYSCLK.usb`) → `cmd 0x0f` algorytmu → `cmd 2`
+ pin-driver → `cmd 0x0b` (0x29c) → `cmd 0x0c` (odczyt 0x400 zgodny z zapisem).
Przy odczycie > jednego pakietu (`cmd 6` 1024 B, `cmd 0x0c` 1024 B) warto dzielić
odczyt na bloki równe maxpacket (512 B na High-Speed), bo firmware wysyła kolejne
kawałki `0x200` B sekwencyjnie; obsługa krótkich odczytów/retry jest wtedy stabilna.

### 3.1 Nagłówek 12-bajtowy (polecenia pamięciowe, PIPE02 → PIPE00/01 + status PIPE03)

```
offset 0: u16 cmd
offset 2: u16 flag/param      (np. 0x29c dla bloku parametrów)
offset 4: u32 addr
offset 8: u32 length
```

| cmd | addr | len | znaczenie (z kodu) |
|---|---|---|---|
| `0x05` | `0x20040000` | `0x1000` | zapis losowego bufora (handshake, PIPE00) |
| `0x06` | `0x20040000` | `0x0400` | odczyt odpowiedzi (handshake, PIPE01) |
| `0x0b` | `0x00002000` | `0x029c` | zapis bloku parametrów urządzenia (PIPE00) |
| `0x0c` | `0x00002000` | `0x0400` | odczyt zwrotny bloku parametrów (weryfikacja, PIPE01) |
| `0x0d` | `0x20000000` | `0x2fa00` | download obrazu algorytmu (3× 0xfe00 na PIPE00) |
| `0x0d` | `0x20200000` | `0x0f800` | download `loader.bin` na PIPE00 |
| `0x0f` | `0x00002000` | `0x0200` | odczyt 0x200 B tabeli/statusu algorytmu (PIPE01); PC parsuje odpowiedź w `FUN_00409f6a` (tekst z `$`-separatorami → lista „tokenów” i tablica operacji `DAT_004b01c4`) |
| `0x02` | `0x00020000` | `0x0400` | poprzedza wysłanie pliku pin-driver `.BIN` (78756 B) w `FUN_004275f0` |

Po każdym poleceniu `cmd` odczytuje się status `0x40` B z PIPE03 (spodziewany `[0]==3`).
Bloki danych >64 KB są dzielone na kawałki `0xfe00` lub `0x8000`.

### 3.2 Polecenia 2-/4-bajtowe na PIPE02

| pakiet | znaczenie |
|---|---|
| `{u8 7}` (2 B) | odczyt identyfikatora/informacji: odpowiedź 0x40 B na PIPE03, `resp[0]==1`, `resp[8..15]` kopiowane do bufora (`FUN_004296ee`) |
| `{u8 9}` (2 B) | odczyt pojemności/rozmiaru: odpowiedź 0x40 B, `resp[0]==7`, pole 32-bit (`bytes ~0x??00 00`)? zamieniane na potęgę 2 (`0x20..0x20000`) (`FUN_0042978e`) |
| `{u16 1, u16 idx}` (4 B) | start sekwencji testującej pin/wyprowadzenie o indeksie `idx` (`FUN_004292b2` → `FUN_00428bf3`, `FUN_00428e72`) |
| `{u16 8, u16 arg}` lub `{u16 0x88, u16 arg}` (4 B) | start operacji programowania/odczytu/weryfikacji (`FUN_0042907e`); `arg` to parametr operacji |

### 3.3 Zdarzenia/statusy 0x40 B na PIPE03

Pętla obsługi zdarzeń: `FUN_004284c1` (podstawowa) i `FUN_0042907e` (dla cmd 8).
Pierwszy bajt `pkt[0]`:

| kod | obsługa |
|---|---|
| `0x03` | sukces / zakończenie |
| `0x04` | błąd — `FUN_00409908` → komunikat, `FUN_0042a0a2(2)` resetuje rury |
| `0x05` | **odczyt danych z programatora** → `FUN_0042818d(1,pkt,buf,0)` (chunki ≤0x8000 B z PIPE01) |
| `0x06` | **zapis danych do programatora** → `FUN_0042818d(0,pkt,buf,0)` (PIPE00) |
| `0x18` / `0x19` | jak 0x05/0x06, ale tryb rozszerzony `param_4=1` (`FUN_0042785c`/`FUN_00427c65`, adresy 64-bit/segmentacja) |
| `0x09` | postęp operacji (`FUN_004281dc` — pola liczników, aktualizacja progresu) |
| `0x11` | żądanie pliku pin-driver **`GENERAL_.BIN`** (78756 B surowo na PIPE00) |
| `0x12` | żądanie **`GENERAL~.BIN`** |
| `0x1d` | żądanie `<dev+0x72>.BIN` (nazwa z TLV tag 0x0e) |
| `0x1e` | żądanie `<dev+0x994>.BIN` (TLV tag 0x0f) |
| `0x1f` | żądanie `<dev+0x99d>.BIN` (TLV tag 0x21) |
| `0x20` | żądanie `<dev+0x9a6>.BIN` (TLV tag 0x22) |
| `0x21` | żądanie `<dev+0x9af>.BIN` (TLV tag 0x23) |
| `0x1a` | ustawia aktywną strefę pamięci `DAT_004b03b8 = pkt[2]` |
| `0x14` | (w `FUN_0042907e`) sukces zakończenia |
| `0x15` | (w `FUN_0042907e`) wynik błędu/statusu + 3 kolejne pakiety 0x40 B → 0xc0 B danych (m.in. status pinów) |

Pliki `.BIN` pin-drivera są zawsze stałego rozmiaru **`0x133a4` = 78756 B**
(`FUN_00408efe` wczytuje dokładnie tyle bajtów z `USBLIB\<nazwa>.BIN`).

### 3.4 Blok parametrów urządzenia (`0x29c` B pod `0x2000`)

Budowany przez `FUN_0042ae9e(block, dev, op, mode)`. Najważniejsze pola:
```
+0x00  byte  flaga/hardware variant (DAT_004afdea)
+0x03  byte  tryb (1/2/3 zależny od dev+0xc28)
+0x05  byte  flaga
+0x06  byte  flaga z dev+0xc1c
+0x08  byte  dev+0x7b
+0x09  byte  maska stref (2 bity na strefę, z dev+0xcf/d0)
+0x0a..0x13 8B  czasy/timingi (dev+0x830,844,858,86c,880,894,8a8..8ac /10)
+0x14..0x19  6B  pola z dev+0x910,924,8c0,8d4,8e8,8fc
+0x1a  byte  (dev+0xc24 != 0)
+0x1b  byte  kod 0x0b/0x0f/0x13/0x17/0x1b z dev+0x71 (1/2/4/8/16)
+0x1c  byte  dev+0x931
+0x1d..0x21  5B  rozmiar jednostki na strefę (FUN_00408fce >> 1)
+0x22  byte  DAT_004b01e4
+0x23  byte  bitmaska obecnych stref (5 stref)
+0x24  u16   liczba pinów (dev+0x62 lub +0x60)
+0x26..0x29  ID/checksumy (dev+0x84, +0x88 z TLV 0x19/0x1a)
+0x2c  u16   dev+0xbc
+0x3c..      zakresy/pola czasowe (dev+0xa8/adresy stref)
+0x54..     8×0x0c B z dev+0x933 (parametry per strefa)
+0x6c..      nazwa algorytmu (dev+0x66)
+0x7c..0x10b 0x90 B maski pinów (dev+0x36c)
+0x10c..     deskryptory zakresów pamięci (z dev+0x408)
```

### 3.5 Typowy przebieg operacji

1. (po połączeniu) handshake `cmd 5/6/10` → autoryzacja, identyfikacja, wybór `ALGOx`.
2. `loader.bin` → `cmd 0x0d` `0x20200000`, dł. `0xf800` (`FUN_00409f17` → `FUN_0040a15a(this,0xe)`).
3. Algorytm `.usb` → odczyt + deszyfracja → `cmd 0x0d` `0x20000000`, dł. `0x2fa00`
   (`FUN_0040a063`: `FUN_0040a15a(this,0xf)`).
4. `cmd 0x0f` odczyt 0x200 B @0x2000 → `FUN_00409f6a` parsuje listę tokenów/operacji.
5. `cmd 0x02` + pin-driver `.BIN` (78756 B) → konfiguracja pinów (`FUN_0040a15a(this,0x13)`).
6. Dla operacji: `cmd 0x0b` (blok parametrów 0x29c) → `cmd 0x0c` (odczyt kontrolny),
   potem `{8, arg}` na PIPE02 i pętla zdarzeń 0x40 B (transfery danych 0x05/0x06,
   progres 0x09, żądania `.BIN`, zakończenie 0x03 / błąd 0x04).
7. Test insertion/pinów: `{1, idx}` lub `{8, arg}` → zwrot 0xc0 B (przez zdarzenie 0x15)
   porównywany z maską pinów (`FUN_0042a877`, `FUN_0042a621`): komunikaty
   „No device in the socket”, „Device inserted backwards or damaged”, itd.

---

## 4. Pliki algorytmów `.usb` — format i deszyfracja

Ustalono z `FUN_00409cec` (ładowanie) i `FUN_004090a3` (ścieżka):

- **Nagłówek 16 B**: 16 znaków ASCII `[0-9a-f]` („hash code”, unikalny per plik).
- Dalej **obraz ARM** (little-endian, wektory startowe, branch `0xEA00002D` pod offsetem 0,
  bazowany na **`0x20000000`**). Obraz ładowany jest do programatora jako `0x2fa00` B
  (wyzerowane dopełnienie, max 195072 B).
- **Region 0x110..** na dysku jest częściowo XOR-owany:
  - `klucz = MD5("Hash Code(61xx) is " + naglowek16).hexdigest()[:16]` (ASCII),
  - od offsetu obrazu **`0x110`**, **`0x250` (592) bloków**, krok **32 B**, po **16 B** XOR;
  - bloki naprzemiennie: 16 B zaszyfrowane / 16 B jawne.
- XOR jest symetryczny — ten sam kod służy do deszyfracji i ponownego zaszyfrowania.
- Test: po deszyfracji kod ARM jest spójny (np. `sub r0,r0,#0x60; msr cpsr_c,#0xd7; mov sp,r0...`).
- Pierwsze `0x110` B obrazu jest identyczne we wszystkich `.usb` i w `initbin.bin`
  (wspólny startup); dalej obrazy się różnią (ok. 38–73 KB).
- `loader.bin` i `loader_.bin` nie mają nagłówka ani XOR — to zwykłe obrazy ARM
  (wektory wskazują `0x20200000`); `initbin.bin` wskazuje `0x20000000`.

Narzędzie: `tools/usb_algo.py` (`info`, `decrypt`, `encrypt` z `--header`).

---

## 5. Baza urządzeń: `device.wrz` + `*.wls`

### 5.1 `device.wrz` (indeks)
```
u32 n_manufacturers (416)
per producent:
  u8 len + nazwa (np. "Ablerex")
  u32 n_devices
  per urzadzenie:
    u8 len + nazwa (np. "33FJ64GS606-Q64")
    13 B rekordu:
      u32 enc_offset
      u8  kategoria (0=EPROM, 1=BPROM, 2=DSRAM, 3=PAD, 4=MIC)
      u16 field_a
      u16 field_b
      u8[4] salt
    offset = enc_offset XOR MD5("TMD " + salt)[1:5]   (LE)
```
W wydaniu 2026-01: 416 producentów, **104 259** rekordów (EPROM 33 246, BPROM 450,
DSRAM 292, PAD 2 353, MIC 67 918). Parsuje się dokładnie do końca pliku
(`tools/xeltek_db.py`).

### 5.2 `*.wls` (rekordy TLV)
Plik to ciąg rekordów `u16 length + payload[length]`. `offset` z `device.wrz`
wskazuje na `u16 length`. Payload to strumień TLV parsowany przez `FUN_00412d06`.
Wybrane tagi (pełna tabela w `tools/xeltek_db.py`):
```
0x06 u16   liczba pinów A        -> dev+0x60
0x07 u16   liczba pinów B        -> dev+0x62
0x09 [8]   nazwa algorytmu .usb  -> dev+0x66   (np. "P24HJ64X", "25_ALL_4")
0x0d u8    selektor 1/2/4/8/16   -> dev+0x71
0x0e [8]   pin-driver .BIN       -> dev+0x72   (np. "general~")
0x0f [8]   pin-driver .BIN       -> dev+0x994
0x13 len   maska pinów           -> dev+0x36c
0x16 str   opis/obudowa          -> dev+0xf59 (np. "QFN64")
0x19/1a 4  ID/checksumy ASCII hex-> dev+0x84/+0x88
0x1d [8]   dane (nieuzywane jako sciezka) -> dev+0x8c
0x20 u16+  blok binarny (FUN_0040b4e3)
0x21..23 [8] kolejne pin-drivery -> dev+0x99d/+0x9a6/+0x9af
0x24 len   tekst z '/'           -> dev+0xbe0 / dev+0xbf9
0x28..2c   nazwy (np. "PIC33FJ64GS606", algorytm, adapter) -> dev+0xc2c..+0xd00
0x2d..2f   opis stref pamięci (FUN_0040b2cd) -> dev+0x94/+0xf0/+0x14c
0x30/31    opisy (np. "P24HJXXX", "BGAB") -> dev+0xf9b/+0xf7a
```
Przykład (`Ablerex,33FJ64GS606-Q64`, `mic.wls` offset 0):
nazwa algorytmu **`P24HJ64X`**, pin-driver **`general~`**, 64 piny,
opis `PIC33FJ64GS606`, strefa `...Flash...`, obudowa `QFN64`.

### 5.3 Pozostałe pliki w `USBLIB`
- `*.cfg` — binarne konfiguracje opcji/ekranów per urządzenie (dialogi w stylu
  „Set Watchdog Timer”, „Memory Protection Options”).
- `*.pro`, `*.dls` — 32-bitowe DLL-e x86 eksportujące `T51main` (starsze algorytmy
  T51/PLD, linkowane do MSVCRT40); nie są używane przez ścieżkę USB `.usb`.
- `*.BIN` (np. `GENERAL_.BIN`, `164CMQ64.BIN`, `RX210Q48.BIN`) — pliki 78756 B
  przesyłane do programatora jako pin-driver/konfiguracja (patrz §3.3).
- `5k_*.lib` — zaszyfrowane/skompresowane biblioteki pomocnicze (GIF-y, XLS, licencje);
  `sp_Help.lib`, `HelpChip.lib` — pomoc.
- `author.wls` — tabela autoryzacji/„author” (16-bajtowe bloki XOR-owane).
- `device.wrz` — indeks (wyżej).
- `xsp610p.*`, `xsp611s.*` — wygenerowane listy wsparcia (czysty tekst/csv/htm/xlsx);
  nie są używane przez `SP6100.EXE` do ładowania bazy (tylko dokumentacja).

---

## 6. Wnioski pod własną aktualizację

1. **Nowe/zmienione urządzenie** wymaga:
   - dopisania rekordu w `device.wrz` (offset w `.wls` + kategoria + 13 B z XOR/MD5),
   - dopisania rekordu TLV do właściwego `eprom/bprom/dsram/pad/mic.wls`
     (u16 length + payload),
   - pliku algorytmu `<nazwa>.usb` w `algo6/algo7/algo8` (nazwa z TLV 0x09),
   - używanego pliku pin-driver `.BIN` (78756 B, TLV 0x0e/0x0f/0x21..0x23) —
     można użyć istniejącego.
2. **Własny `.usb`**: można rozpakować istniejący (16 B nagłówka + XOR), zmienić obraz
   ARM, ponownie zaszyfrować z zachowaniem nagłówka (`tools/usb_algo.py encrypt`).
   Program sam odszyfrowuje plik na PC i wysyła jawny obraz pod `0x20000000`.
   Trzeba zachować ABI firmware programatora (punkt wejścia/wektory, tabela
   `$`-tokenów zwracana przez `cmd 0x0f`, protokół zdarzeń z §3.3).
3. **Kontenery `USB*.DAT`** mają prosty format (nazwa\0 + u32 size_padded + u32 hash/CRC?
   + dane z zerowym paddingiem) — `tools/dat_unpack.py`; do spakowania wystarczy odwrotna
   operacja (4-bajtowy nagłówek kontenera zachować z oryginału).
4. **Kontrola autoryzacji** (`run_init.ini [SupportID]`, `xeloem.id`) dotyczy sprzętu
   programatora i handshake’u (`FUN_0040a615`); nie blokuje dodawania nowych układów,
   dopóki zmiany idą w ramach istniejącego typu programatora.
5. **Ryzyko**: ID/checksumy w TLV (tagi 0x19/0x1a) i challenge-response w handshake
   nie zostały w pełni odwzorowane funkcjonalnie (opublikowano strukturę i miejsca
   w kodzie); ewentualne modyfikacje tych pól trzeba zweryfikować na sprzęcie.
6. **Stan weryfikacji na żywo (SP611S, USB High-Speed)**: cała ścieżka hosta działa
   na stockowych plikach z wydania — ładowanie `loader.bin` + `resource180`,
   `cmd 0x0f`/`cmd 7`, `cmd 2` + `GENERAL~.BIN`, handshake `cmd 5/10/6` (1024 B),
   ponowne ładowanie `loader.bin` + odszyfrowanego obrazu `.usb` (`SYSCLK.usb`),
   `cmd 0x0f` algorytmu, `cmd 2` + pin-driver oraz `cmd 0x0b`/`cmd 0x0c`
   (zapis 0x29c i poprawny odczyt 0x400). To potwierdza, że własny obraz `.usb`
   i/lub zmodyfikowana baza danych urządzeń mogą być testowane bez zmian w protokole USB.

---

## 7. Skrypty

- `tools/dat_unpack.py <katalog_wydania>` — rozpakowuje `USBBIN/USBLIB/USBALGO*.DAT`.
- `tools/diff_releases.py <stare_unpacked> <nowe_unpacked>` — porównanie wydań.
- `tools/usb_algo.py info|decrypt|encrypt <plik.usb>` — nagłówek, deszyfracja XOR, zapis ARM.
- `tools/xeltek_db.py list|show <USBLIB> [fraza]` — `device.wrz` + TLV z `.wls`.
- `tools/extract_windows_firmware.py` — ekstrakcja firmware'u wysyłanego przez `SP6100.EXE`
  do `out/windows_upload_2026-01-29/` (opis: `docs/FIRMWARE_I_USB.md`).
- `tools/build_own_usb.py` — buduje własny obraz `.usb` z nowym nagłówkiem/tokenem
  (`out/own_usb/OWN_ALGO.usb`).
- `tools/probe_own_usb.py` — test załadowania własnego `.usb` na żywo.
- `tools/rigol_cycle.py` — bezpieczny cykl zasilania CH2 Rigol DP832 (odczyt prądu,
  zwłoka ≥2 s, kontrola prądu po OFF; stop/start `rigol-overlay` przed bezpośrednim USBTMC).

---

## 8. Architektura sprzętowa wynikająca z firmware

Wnioski z analizy kodu ładowanego do programatora (`loader.bin`, `resource180`,
obrazy `.usb`); to **architektura widziana przez firmware**, nie pełna specyfikacja
płytki.

### 8.1 Rdzeń i peryferia wbudowane
- **CPU:** 32-bit ARM, little-endian, tryb ARM, **ARMv5** (występuje `blx`,
  instrukcje CP15: MMU, cache, TLB; brak VFP/NEON w badanym kodzie) — klasa
  **ARM926EJ-S**.
- **Peryferia wbudowane w stylu Atmel AT91SAM9:** AIC (`0xFFFFF000`, wektor IRQ
  przez `AIC_IVR` `0xFFFFF100`, rejestry IECR/IDCR/ICCR/ISCR/EOICR/SPU
  `0xFFFFF120..0x134`), PMC (`0xFFFFFC00`, PLLAR/PLLBR/MCKR/SR), SDRAMC
  (`0xFFFFEA00`), watchdog (`0xFFFFFD44`), PIO w obszarze `0xFFFFFxxx`.
  To wskazuje na **Atmel AT91SAM9G20** (ARM926EJ-S); potwierdzone przez publiczny
  opis zdemontowanego SuperPro 6100 (Habr 430634 — patrz §9).
- **Pamięć wewnętrzna:** tablica stron MMU i stos w `0x00300000`/`0x00301000`
  (wewnętrzny SRAM); niskie wektory (`0x00000000`) są kopiowane z obrazu w
  `0x20000020` (0x800 B), IRQ/FIQ korzystają z AIC.
- **SDRAM zewnętrzny:** pod `0x20000000` (CS1, mapowany z cache); tam ładowane
  są `resource180`/algorytm (`0x20000000`) i `loader.bin` (`0x20200000`).
- **MMU:** mapowanie sekcjami 1 MB: RAM `0x20000000` cache'owany; obszary
  urządzeń `0x10000000` i `0x30000000` oraz region `0xFFF00000` — bez cache.

### 8.2 Logika zewnętrzna (memory-mapped)
- **`0x10000000` — kontroler USB Philips/NXP ISP1581/ISP1582 (D14)** na EBI CS0
  (16-bitowe rejestry `D14_CNTRL_REG`):
  `+0x04` maxpacket endpointu, `+0x08` typ/konfiguracja endpointu,
  `+0x0c` tryb (m.in. soft-connect), `+0x18` status przerwań,
  `+0x1c` długość bufora, `+0x20` port danych, `+0x28` control/unlock
  (`0xAA37` w `FUN_200031a8`), `+0x2c` indeks endpointu (2/3 = EP1 OUT/IN,
  4/5 = EP2 OUT/IN, 6/7 = EP3 OUT/IN). Firmware konfiguruje pakiety zależnie od
  prędkości (512 B dla EP2 w High-Speed, 64 B w Full-Speed). Dzięki ISP1582
  urządzenie negocjuje USB 2.0 High-Speed (AT91SAM9G20 ma tylko Full-Speed UDP).
  To nie jest FPGA ani kontroler wbudowany w AT91.
- **`0x10080000`** — dodatkowy port/FIFO danych używany przez algorytmy przy
  strumieniowaniu danych programowania (odczyt halfwordów z tego adresu;
  dokładny układ nieopisany w źródłach publicznych).
- **`0x30000000`** (i `+0x02`, oryg. `0x30000000..0x3000000E`) — interfejs
  **FPGA Xilinx XC2S50E** (pin-driver / sterowanie 144 pinami gniazda przez
  rejestry adresowe za CPLD-dekoderem z napisem XELTEK). Publiczny projekt
  `sded5-fpga` pokazuje, że można wgrać własny bitstream XC2S50E i użyć
  własnych rejestrów (`0x30000010..0x30000016`).
- **`0x30040000`–`0x30040008+` i `0x30080000`–`0x30080004`** — okno rejestrów logiki płyty
  CPU (`AE81`): LED/brzęczyk/flagi (`0x30040000`), rejestr trybu/sesji (`0x30040002`),
  szyna LCD/DAC (`0x30040004`, `0x30040008+2*ch`), a pod `0x30080000`–`04` bank
  przełączników zasilania. Okna te są dekodowane przez logikę płyty MPU, odrębnie od
  rejestrów kanałów XC2S50E pod `0x30000000/2`. Dodatkowo okno `0x10080000`–`06` obsługuje
  port karty CompactFlash (`ANALIZA_SP6K_TEST_FPGA.md`), a okno `0x10080002/4` w algorytmach
  służy też strumieniowaniu danych.
- **Układy `AE81` (`U13`) i `AE801` (`U14`) oraz FRAM `MB85RC16` (`U9`):** pełna mapa płyty
  `SP6K MPU BOARD`, weryfikacja flasha SPI zewnętrznym programatorem T48 (zgodność 100%
  + 128 B OTP Security Register), wyjaśnienie zawartości FRAM oraz zdekompilowany
  protokół kryptograficznego ID `AE801` (`cmd 5`/`0x0a`/`0x14`/`6`, GPIO PB20–PB25/PC3,
  rejestry `0x30040002/4`) i jego rozdział od bitstreamu XC2S50E: **[`SPI_FLASH_FRAM_AE801_PL.md`](SPI_FLASH_FRAM_AE801_PL.md)**.

### 8.3 Model wykonania firmware
- Firmware jest **bare-metal**: wektory + inicjalizacja PLL/PMC, SDRAMC, MMU,
  AIC i urządzeń zewnętrznych, następnie pętla główna (obsługa zdarzeń USB i
  dispatcher komend) plus obsługa przerwań przez AIC; brak OS/RTOS.
- `loader.bin` (linkowany pod `0x20200000`) obsługuje `cmd 0x0d`/`cmd 0x0f` i
  skok do nowego obrazu; `resource180` (baza pod `0x20000000`) zawiera pełny
  dispatcher protokołu i handshake; obrazy `.usb` (też pod `0x20000000`) mają
  wspólny rdzeń runtime z przesuniętymi adresami i kod algorytmu konkretnego
  układu.
- Programator po resecie ma **rezydentny firmware boot** (nie ma go w
  wyekstrahowanych plikach), który obsługuje pierwszy `cmd 0x0d` i pozwala
  załadować `loader.bin` do SDRAM. Publiczny opis 6100 (Habr 320870/430634)
  podaje, że boot chain jest w **SPI flash** na płycie MCU: wbudowany ROM
  ładuje pierwszy bootloader z SPI flash do wewnętrznego RAM (remap na 0),
  ten inicjalizuje SDRAM pod `0x20000000` i ładuje drugi bootloader z SPI
  flash, który konfiguruje kontroler USB, wyświetla LCD, komunikuje się z
  AE801 i wchodzi w pętlę komend. (W 6100 `loader.bin` był pod `0x20020000`;
  w naszym SP611S/`nsp61x` jest pod `0x20200000` — różnica wersji/modelu.)

### 8.4 Baza układów a FPGA programatora

- **Baza (`USBLIB/device.wrz` + `*.wls`) nie jest wysyłana do programatora.**
  Jest indeksem po stronie PC; z niej `SP6100.EXE` wybiera:
  1. **algorytm `.usb`** (TLV tag `0x09`) — firmware ARM dla danego układu,
  2. **pin-driver `.BIN`** (TLV tag `0x0e`/`0x0f`/`0x21..0x23`, np. `general~`,
     `general_`, pliki per obudowa),
  3. parametry do bloku `0x29c` (timingi, liczba pinów, strefy, rozmiary jednostek,
     maski pinów, zakresy pamięci — patrz §3.4), wysyłanego przez `cmd 0x0b`.
- **Pliki pin-driver `.BIN` to bitstreamy FPGA Xilinx**, nie surowe dane pinów.
  Wszystkie mają stały rozmiar `0x133a4` (78756 B) i po **odwróceniu bitów w każdym
  bajcie** (firmware wysyła LSB-first) zaczynają się standardowym nagłówkiem
  Xilinx: `FF FF FF FF AA 99 55 66`, po którym idą słowa konfiguracyjne
  (`0x30008001`, `0x30016001`, ...).
- Firmware `cmd 2` (`FUN_20004f0c`) odbiera bitstream przez `cmd 4`/PIPE00 i
  **bit-banguje go na GPIO**: PIOA.7 = clock (SODR/CODR `0x80`, rejestry
  `0xFFFFF430`/`0xFFFFF434`), PIOB.6 = data (SODR/CODR `0x40`, rejestry
  `0xFFFFF630`/`0xFFFFF634`). Po konfiguracji pin-driver FPGA jest sterowany
  przez rejestry `0x30000000`/`0x30000002` (wybór pinu i trybu).
- **Wpływ bazy na FPGA jest więc dwustopniowy:**
  - **bezpośredni:** wpis układu wybiera konkretny **bitstream FPGA pin-drivera**
    (`.BIN`); zmiana wpisu na inny `.BIN` zmienia konfigurację logiczną FPGA
    (mapowanie pinów, ścieżki pin-drivera),
  - **pośredni:** wybrany algorytm `.usb` (ARM) realizuje sekwencje i zapisuje
    rejestry sterujące FPGA (`0x30000000`, `0x10080000`), a blok parametrów
    `0x29c` z bazy dostarcza mu timingi, liczbę pinów, strefy i maski.
- Sam kontroler USB (ISP1582 pod `0x10000000`) pozostaje aktywny podczas
  ładowania `.BIN` (`cmd 2` nie zrywa USB); FPGA pin-drivera (XC2S50E) jest
  osobnym układem konfigurowanym przez bit-bang, a nie kontrolerem USB.
  W publicznym projekcie `sded5-fpga` użyto własnego bitstreamu XC2S50E
  (ISE 10.1) i własnych rejestrów `0x30000010..16`.

---

## 9. Źródła zewnętrzne (research 2026-12-19)

Najbardziej wartościowe publiczne źródła dotyczące rodziny SuperPro 6100
(architektonicznie zgodnej z 610P/611S; nie znaleziono osobnego projektu
dokładnie dla `nsp61x`/SP611S):

- Habr / `beketata`, **„Механизм защиты от клонирования адаптеров XELTEK”**
  (2017): <https://habr.com/ru/articles/320870>,
  tłumaczenie EN: <https://sudonull.com/post/73839-XELTEK-adapter-cloning-protection-mechanism>
  — demontaż 6100, AT91SAM9G20, ISP1582, XC2S50E, AE801, boot chain,
  protokół AE801/RSA, `loader.bin` pod `0x20020000`. Pełna implementacja tego
  protokołu zdekompilowana w rezydencie SP611S (z pinami GPIO i komendami USB):
  patrz `SPI_FLASH_FRAM_AE801_PL.md`.
- Habr / `beketata`, **„Создание программного модуля для программатора XELTEK
  SuperPro 6100”** (2018): <https://habr.com/ru/articles/430634>,
  EN: <https://sudonull.com/post/8042-Creating-a-software-module-for-the-programmer-XELTEK-SuperPro-6100>
  — własny firmware algorytmu (C, IAR), własny host C#, własny bitstream FPGA
  XC2S50E, rejestry D14/ISP1581 i `0x300000xx`.
- Repozytoria autora:
  - <https://github.com/beketata/sded5-algo> — algorytm ARM (protokół, komendy,
    pin-driver bit-bang, D14),
  - <https://github.com/beketata/sded5-fpga> — Verilog/UCF/ISE dla XC2S50E,
  - <https://github.com/beketata/sded5-prog> — host C# (pipe'y, struktury USB).
  Klony robocze: `research/sded5-{algo,fpga,prog}/`.
- <https://proghq.org/wiki/Xeltek> — teardown starszego SuperPro 5000E
  (AT91R40008, XC2S50E, TLC7226, AE81, flash z bootloaderem; inne modele).
- <https://stevenrhine.com/?p=135889> — teardown SuperPro 6100;
  <https://stevenrhine.com/?p=131474> — własne adaptery CX/DX i „Magic Chip”.
- <https://mattmillman.com/getting-rid-of-that-darn-device-information-dialogue-in-xelteks-superpro-programmer-software>
  — tylko patch UI `SP6100.EXE`, nie protokół/baza.
- <https://github.com/jimparis/superpro280u> — Linux reader dla starszego 280U
  (inny model/protokół).
- Brak potwierdzonego publicznego projektu dla dokładnie SP611S/`nsp61x`
  (`.usb` XOR, `device.wrz`, `xeusb5.sys`) — nasza analiza uzupełnia ten brak.

---

## 10. Własny stos `own_stack` — budowa i weryfikacja na żywo (2026-12-19)

Zbudowano kompletny własny stos na podstawie materiałów `beketata/sded5-*`
i naszych ustaleń: firmware ARM (`own_stack/fw/`, `arm-none-eabi-g++` 14.2.1),
host Python (`own_stack/host/`), pakowanie `.usb` (`own_stack/out/OWN_STACK.usb`,
nagłówek `5a17c0de20261220`, obraz 12 054 B w buildzie z 2026-12-19) oraz konwersja bitstreamu FPGA.
Szczegóły: `own_stack/README.md`, log: `own_stack/live/own_stack_test.log`.
*(Aktualizacja 2026-12-24: dodano działający sterownik wyświetlacza LCD 20×4 HD44780 na `0x30040004` + PA16/PA17/PA18/PB25;
aktualny obraz `fw.bin` ma 13 674 B. Opis i wyniki live: `docs/LCD.md`.)*

### 10.1 Kluczowe szczegóły implementacji (na podstawie testów)

- **Nie wywoływać `USB_Init()` w obrazie algorytmu.** `loader.bin` pozostawia
  D14 (ISP1581/1582) wyenumerowany w High-Speed z ustawionym adresem i
  endpointami; stockowe obrazy `.usb` tylko zerują flagi i przejmują obsługę.
  Nasz firmware zeruje `_USB_Int_Flag`/`_USB_Kernel_Flag`/`_USB_Device`, czyści
  `D14_INT` i **nie zmienia** `D14_ADDRESS` ani konfiguracji endpointów.
- **D14 na 16-bitowej magistrali EBI**: rejestry 8-bitowe (`D14_ENDPT_INDEX`,
  `D14_INT_CONFIG`) trzeba pisać jako 16-bit (`strh`), nie `strb`; dotyczy to
  też `D14_BUFFER_LENGTH`, `D14_DATA_PORT`. Czytanie `D14_INT` jest 32-bitowe.
- **Bez FIQ**: zamiast wektora FIQ można bezpośrednio odpytywać `D14_INT`
  (bit 12 = EP1 RX, bit 14 = EP2 RX; W1C przez zapis bitu) i nie czekać na
  flagę EP1TX/EP2TX — FIFO D14 trzyma pakiet do transakcji IN hosta; przy
  wielu pakietach EP2 (np. `cmd 0x0c`: 2×512 B) dodać krótkie opóźnienie
  między pakietami.
- **MMU**: sekcja `0xFFF00000` (indeks `0xFFF`, nie `raw>>18`) musi być
  zmapowana jako uncached device (`0xFFF00C12`) — inaczej dostęp do
  `PIO/PMC/AIC` (`0xFFFFFxxx`) daje translation fault i firmware wisi.
  PIOA/PIOB/PIOC: włączyć `PMC_PCER` (bit 2/3/4) przed bit-bangiem.
- **`cmd 0x02` (bit-bang XC2S50E)**: sekwencja jak w stock `resource180`:
  PROGRAM (PA13) low → po 10 µs PROGRAM high → **czekać na INIT=1** (PC6),
  bez oczekiwania na INIT=0 (wersja z `sded5-algo` z `while(INIT)` wiesza się
  na SP611S). Po 78 756 B: PA14 jako input, 2× CCLK, sprawdzić INIT=1 i
  DONE=1. Firmware zwraca w bajtach 2..3 statusu: bit0=INIT, bit1=DONE,
  bit4=CCLK; status `4` gdy INIT lub DONE = 0.
- **Komendy zweryfikowane na żywo**: `7`, `0x0f`, `0x02`, `0x0b/0x0c`,
  `0x05/0x06`, `0x01` (zapis/odczyt słowa pod adresem `0x30000000..0xFF`).
  `0x0f` zwraca tabelę tokenów w formacie `sded5-algo` (512 B).

### 10.2 Wyniki na żywo (SP611S, High-Speed, 2026-12-19)

- `loader.bin` → `OWN_STACK` (3× `0xfe00`): status `03`.
- `cmd 7` → `01`; `cmd 0x0f` → `Program\0Read\0Verify\0Blank_Check\0Erase\0...`
  (`own_stack/live/own_cmd0f.bin`); `cmd 0x0b/0x0c` → odczyt 0x400 zgodny z
  zapisem 0x29c (`own_stack/live/own_cmd0c.bin`); `cmd 5/0x06` → 0x400 @
  `0x20040000` zgodne.
- `cmd 0x02` + stock `GENERAL~.BIN` (78756 B, XC2S50E): status `03`,
  `INIT=1 DONE=1`, ~124 ms. Następnie `cmd 0x01` na oryginalnych rejestrach
  FPGA `0x30000000`/`0x30000002`: pin 0, `state 0→bit0=0`,
  `state 1→bit0=1`, `state 2 (pull-up input)→bit0=1` — pin-driver działa.
- `cmd 0x02` + `OWN_FPGA.BIN` (konwersja `research/sded5-fpga/sded5.mcs`):
  status `04`, `INIT=1 DONE=0`. Przyczyna: publiczny MCS ma **69 900 B**
  (559 200 bitów = XC2S50), a płytka ma **XC2S50E** (630 048 bitów =
  78 756 B; wszystkie stockowe `.BIN` mają 78 756 B). `Xeltek.ipf` w repo ma
  `xc2s50`, a `xeltek_summary.html` — `xc2s50e-6ft256` (niespójny projekt).
- **Regeneracja XC2S50E (2026-12-19):** zainstalowano ISE 6.3i pod Wine
  (`WINEPREFIX=/home/rafal/.wine-ise`, ISE w `C:\Xilinx`) i zbudowano
  `xeltek.v`/`xeltek.ucf` dla `xc2s50e-6ft256` (`own_stack/fpga/build_ise63.sh`;
  XST 6.3i wymagał `inout→output` dla portów wyłącznie wyjściowych, ngdbuild
  indeksów UCF `[n]→<n>`). `OWN_FPGA_XC2S50E.BIN` ma 78 756 B, początek
  `FF FF FF FF 55 99 AA 66` (bity odwrócone, SHA-256
  `c87e52cc23094798af5657af224a0c4876294c9f9fc2b4453676907bc134d9ed`);
  `cmd 0x02` → status `03`, `INIT=1 DONE=1` (~125 ms); `cmd 0x01` na
  `0x30000010..16`: `addr_reg` `0xA55A→0xA55A`, `0x1234→0x1234`,
  przy `enable_reg=1` zapis ignorowany, `0x30000014=0x0000`. Log:
  `own_stack/live/own_fpga_xc2s50e_test.log`; test:
  `own_stack/host/test_own_fpga.py`. Po teście przywrócono stock
  `GENERAL~.BIN`.

### 10.3 Wnioski

- Warstwa ARM + USB + protokół + pakowanie `.usb` + host działają w pełni
  (własny firmware odpowiedział na wszystkie komendy i obsłużył pin-driver).
- **Własny bitstream XC2S50E jest gotowy i zweryfikowany na żywo** (ISE 6.3i
  pod Wine); pin-driver z `xeltek.v` działa z rejestrami `0x30000010..16`.
- Dla pełnej aktualizacji można użyć własnego `.usb` + `OWN_FPGA_XC2S50E.BIN`
  zamiast stockowego `GENERAL~.BIN`.
- **ISE 10.1 (natywny Linux, 2026-12-21):** z archiwum `ISE_DS.tar` (pełne
  ISE Design Suite 10.1) zainstalowano natywnie Linux ISE 10.1
  (`/home/rafal/ise101_inst/ISE`). `own_stack/fpga/build_ise101.sh` buduje
  **niezmodyfikowane** `xeltek.v`/`xeltek.ucf` bez obejść (`inout` porty
  wyjściowe i UCF `[n]` akceptowane); wynik `own_stack/fpga/ise101/`:
  `OWN_FPGA_XC2S50E_ISE101.BIN` (78 756 B, SHA-256
  `9cc4f10aff05d129f8772de28fb64a14534b7170522704e12cd535cdb170b7be`),
  0 błędów, DRC 0, routing kompletny. **Zweryfikowany na żywo 2026-12-23**
  (`cmd 2` → status 3, `INIT=1 DONE=1`, rejestry `0x30000010..16` OK; log
  `own_stack/live/pinout/ise101_test.log`); różni się hashem od
  zweryfikowanego `OWN_FPGA_XC2S50E.BIN` z 6.3i.
- **Aliasowanie D14 na EBI (2026-12-23):** FPGA widzi `NWE` także dla zapisów
  do kontrolera USB D14 (`0x10000000`), które `own_stack` wykonuje w każdej
  komendzie (`INT` 0x18→A=12/13, `BUFLEN` 0x1C→A=14, `DATA` 0x20→A=16,
  `EPINDEX` 0x2C→A=22). Rejestry zapisywalne w FPGA nie mogą mieć
  `A_i ∈ {12,13,14,16,22}`; opis w `own_stack/fpga/pinout/README.md`.
- **Pinout 48-pin gniazda SP611S (2026-12-23):** `own_stack/fpga/pinout/` —
  `xeltek_probe` (152 wejścia FT256) wskazał **właściwe 48 balli gniazda**:
  `A3 A4 A5 B3 B4 B5 C1 C2 C4 C5 C6 D1 D2 D3 D5 D6 D7 E1 E2 E3 E4 E6 E7
  F1 F2 F3 F4 F5 G1 G2 G3 G4 G5 H1 H2 H3 J1 J2 J3 K1 K2 K3 L1 L2 L3 M3 N3 N5`
  (z 40 balli w `research/sded5-fpga/xeltek.ucf` tylko 14 pokrywa się z
  gniazdem SP611S); `xeltek_test48` przeszedł 48/48 linii (wzorce, walking-1,
  walking OE, Hi-Z przy BIAS=3,3 V); pełna mapa DIP 1..48→ball:
  `own_stack/fpga/pinout/sp611s_socket_pinmap.csv`.
- **Mapa kanałów stockowego `GENERAL~` (2026-12-23):** przy `GENERAL~`
  kanały 0..23 odpowiadają pinom 1..24 (rosnąco), a kanały 47..24 pinom
  25..48 (malejąco). Pełna mapa kanał→pin→ball:
  `own_stack/fpga/pinout/stock_general_channel_map.csv`.
