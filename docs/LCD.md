# Sterowanie wyświetlaczem LCD programatora SP611S (20×4 HD44780)

**Dokument dwujęzyczny: [Polski](LCD.md) · [English](en/LCD.md)**

![Fizyczny ekran LCD programatora SP611S z własnym sterownikiem `own_stack`: napis `Hacked by RafalB82` i wiersze statusu](images/sp611s_lcd_hacked.jpeg)

Stan: 2026-12-24 — **zweryfikowane statycznie z binarnego `sp601SST` i na żywo na SP611S**
(własny sterownik w `own_stack`, test na fizycznym ekranie LCD).

## 1. Z czego pochodzi ta wiedza i jaki był dotychczas stan udokumentowania

- **Publiczny projekt `beketata/sded5-algo`** zawiera plik `LCD.cpp` z logiką sterownika
  (`LCD_Init`, `LCD_WaitForReady`, `LCD_WriteInstruction`, `LCD_Print`) i pinami `PA16/PA17/PA18/PB25`,
  ale zapis danych odbywa się przez makro `_U13_DAC_LCD_Data` z pliku `common.h`, którego autor repozytorium
  **nie opublikował** — z samego publicznego źródła nie da się odczytać fizycznego adresu MMIO portu danych LCD.
- W naszym repo `own_stack/fw/main.cpp` `LCD_Print()` i `LCD_Init()` były dotychczas **pustymi stubami**
  (`(void)line; (void)str;`), mimo wywołań w `usb_init.cpp`.
- Brakujący adres i komplet sekwencji odzyskaliśmy z **dekompilacji binarnego `sp601SST.usb`** (oficjalnego self-testu
  dla SP611S) i zweryfikowaliśmy bezpośrednio w kodzie maszynowym:
  - `lcd_wait_ready` (`0x2000268C`) — odczyt flagi zajętości z `ldrh` z `0x30040004`, test bitu `0x80`,
  - `LCD_WriteInstruction` (`0x20002730`) — zapis `strh` do `0x30040004` z `RS=0, RW=0`,
  - zapis znaku (`0x2000279C`) — zapis `strh` do `0x30040004` z `RS=1, RW=0`,
  - `LCD_Init` (`0x20002818`) — konfiguracja 4 pinów PIO i komendy `0x01, 0x38, 0x0E, 0x06`,
  - funkcje PIO: `0x2000402C` = zapis do **PIO_SODR** (`+0x30`, ustaw pin = 1), `0x20004038` = zapis do **PIO_CODR** (`+0x34`, pin = 0).
  - Funkcje te są zgodne 1:1 z publicznym `LCD.cpp` (`PA16=E, PA17=RW, PA18=RS, PB25=D7_Z`, 20 znaków na linię,
    adresy wierszy `0x80/0xC0/0x94/0xD4`).

## 2. Architektura fizyczna

- **Kontroler wyświetlacza:** alfanumeryczny **HD44780-kompatybilny**, rozdzielczość **20×4 znaki**.
- **Magistrala danych:** 8-bitowa równoległa (`D7..D0` w młodszym bajcie słowa), **współdzielona z przetwornikiem DAC**
  szyn zasilania `V1..V4` na sub-obszarze **EBI CS2** (`0x30000000`, mapowany uncached w MMU):
  - **Port danych LCD / DAC: `0x30040004`** — dostęp **16-bitowy (`strh` / `ldrh`)**,
  - `0x30040000` — odrębny port **LED / brzęczyk** (oraz odczyt bitu 7 statusu prądowego), **nie** jest portem LCD,
  - `0x30040008 + 2*ch` (`ch = 0..3`) — rejestry kanałów DAC `V1..V4`.
  - Zapis DAC (`POWER_SetVCCs`) również pisze do `0x30040004`, sterując tymi samymi pinami PA16/PA17/PB25 —
    dlatego **nie należy pisać do LCD równolegle z aktualizacją napięć DAC**.

### Piny sterujące (AT91SAM9G20)

| Sygnał LCD | Pin AT91 | Port PIO | SODR (ustaw = 1) | CODR (wyzeruj = 0) | Znaczenie |
|---|---|---|---|---|---|
| **E** (Enable) | **PA16** | PIOA `0xFFFFF400` | `0xFFFFF430` | `0xFFFFF434` | strob zatrzaskujący; komenda/znak łapany **opadającym zboczem E** |
| **RW** | **PA17** | PIOA `0xFFFFF400` | `0xFFFFF430` | `0xFFFFF434` | `0` = zapis do LCD, `1` = odczyt z LCD |
| **RS** | **PA18** | PIOA `0xFFFFF400` | `0xFFFFF430` | `0xFFFFF434` | `0` = rejestr instrukcji (komendy), `1` = rejestr danych (znaki) |
| **D7_Z** | **PB25** | **PIOB** `0xFFFFF600` | `0xFFFFF630` | `0xFFFFF634` | `0` = linia D7 jako wyjście (zapis), `1` = D7 jako wejście (odczyt BF) |

Maski bitów: PA16 = `0x10000`, PA17 = `0x20000`, PA18 = `0x40000` (razem `E+RW+RS` = `0x70000`), PB25 = `0x2000000`.

Podświetlanie i kontrast **nie są sterowane z tych funkcji** (nie występują w `LCD_Init`/`LCD_Print`).

## 3. Sekwencje protokołu

### 3.1. Odczekanie na gotowość (`WaitForReady`) — flaga BF (Busy Flag, bit 7)

W pętli (z limitem czasowym — w oryginale ok. 12 000 iteracji):
1. `RW = 1` (`PA17` SODR), `D7_Z = 1` (`PB25` SODR — D7 wejściowy),
2. `RS = 0` (`PA18` CODR — rejestr instrukcji), `E = 0` (`PA16` CODR),
3. `E = 1` (`PA16` SODR), odczekaj ~2 µs,
4. odczytaj `v = ldrh` z `0x30040004` (zwraca bieżący adres/flagę BF w bitach, istotny jest bit 7 = `0x80`),
5. `E = 0` (`PA16` CODR),
6. jeśli `(v & 0x80) == 0` → LCD gotowy, odczekaj ~2 µs i zakończ; inaczej powtórz.

Jeśli timeout minie bez zwolnienia BF: oryginał ustawiał flagę sticky `_LCD_isBusy` i pomijał kolejne zapisy.
W naszym `own_stack` stosujemy bezpieczniejszy wariant: **przejście w tryb zapisów czasowych** (stałe opóźnienia
~2 ms na bajt) — LCD nadal otrzymuje znaki, a pętla USB nigdy nie blokuje się długimi oczekiwaniami na BF.

### 3.2. Zapis komendy (`RS = 0`)

1. Wykonaj `WaitForReady`.
2. `E = 0`, `RW = 0` (zapis), `RS = 0` (instrukcja), `D7_Z = 0` (D7 wyjściowy), odczekaj ~2 µs.
3. `E = 1`, odczekaj ~2 µs.
4. `strh cmd → 0x30040004` (zapis **16-bitowy** `uint16_t`, młodszy bajt = komenda), odczekaj ~2 µs.
5. `E = 0` (zbocze opadające zatrzaskuje komendę w HD44780), odczekaj ~2 µs.

### 3.3. Zapis znaku (`RS = 1`)

Identyczny jak zapis komendy, z wyjątkiem **`RS = 1`** (`PA18` SODR) przed ustawieniem `E = 1`.

### 3.4. Inicjalizacja (`LCD_Init`)

Konfiguracja pinów (`PA16` wyjście 0, `PA17` wyjście 1, `PA18` wyjście 1, `PB25` wyjście 1; upewnić się, że zegary
`PMC_PCER` dla PIOA i PIOB są włączone) i wysłanie komend:
- `0x01` — clear display (po tej komendzie odczekać ~2–3 ms lub odczytać BF),
- `0x38` — function set: interfejs 8-bit, tryb 2-linii, font 5×8,
- `0x0E` (kursor ON) lub `0x0C` (kursor OFF — wybór w `own_stack`) — display ON,
- `0x06` — entry mode: adres DDRAM autoinkrementowany, bez przesuwania ekranu.

### 3.5. Adresy wierszy i wypisywanie tekstu (20×4)

Wartości komend ustawienia adresu DDRAM dla kolejnych wierszy (zgodne z `eLCD_LINE` w `common.h`):

| Wiersz (0..3) | Komenda DDRAM | Adres DDRAM | Bazowa wartość `eLCD_LINE` |
|---|---|---|---|
| **Wiersz 1** | `0x80` | `0x00` | `eLCD_LINE1 = 0x80` |
| **Wiersz 2** | `0xC0` | `0x40` | `eLCD_LINE2 = 0xC0` |
| **Wiersz 3** | `0x94` | `0x14` | `eLCD_LINE3 = 0x94` |
| **Wiersz 4** | `0xD4` | `0x54` | `eLCD_LINE4 = 0xD4` |

Wypisanie na pozycji `pos` (0..19): wysyłamy komendę `baza_wiersza + pos` (czyli `0x80 | addr_DDRAM`), a następnie znaki.
W `own_stack` `LCD_Print(line, str)` ustawia `(BYTE)line` i wypisuje dokładnie 20 znaków, dopełniając resztę spacjami.

## 4. Minimalny przykład samodzielny (bez `at91lib`)

```c
#include <stdint.h>

#define LCD_PORT     (*(volatile uint16_t *)0x30040004u)
#define PIOA_SODR    (*(volatile uint32_t *)0xFFFFF430u)
#define PIOA_CODR    (*(volatile uint32_t *)0xFFFFF434u)
#define PIOA_OER     (*(volatile uint32_t *)0xFFFFF410u)
#define PIOA_PER     (*(volatile uint32_t *)0xFFFFF400u)
#define PIOB_SODR    (*(volatile uint32_t *)0xFFFFF630u)
#define PIOB_CODR    (*(volatile uint32_t *)0xFFFFF634u)
#define PIOB_OER     (*(volatile uint32_t *)0xFFFFF610u)
#define PIOB_PER     (*(volatile uint32_t *)0xFFFFF600u)

#define LCD_E_MASK   (1u << 16)   /* PA16 */
#define LCD_RW_MASK  (1u << 17)   /* PA17 */
#define LCD_RS_MASK  (1u << 18)   /* PA18 */
#define LCD_D7Z_MASK (1u << 25)   /* PB25 */

static volatile int g_lcd_timed = 0;

static inline void lcd_delay_us(unsigned us) { volatile unsigned n = us * 20; while (n--) __asm__ volatile("nop"); }
static inline void lcd_delay_ms(unsigned ms) { lcd_delay_us(ms * 1000u); }

static void lcd_wait_ready(void)
{
    if (g_lcd_timed) { lcd_delay_ms(2); return; }
    for (unsigned n = 0; n < 4000; n++) {
        PIOA_SODR = LCD_RW_MASK;
        PIOB_SODR = LCD_D7Z_MASK;
        PIOA_CODR = LCD_RS_MASK | LCD_E_MASK;
        PIOA_SODR = LCD_E_MASK;
        lcd_delay_us(2);
        uint16_t v = LCD_PORT;
        PIOA_CODR = LCD_E_MASK;
        if (!(v & 0x80u)) { lcd_delay_us(2); return; }
    }
    g_lcd_timed = 1;  /* brak odczytu BF -> zapis czasowy, nie wyłączamy LCD */
}

static void lcd_write(uint8_t val, int data_mode)
{
    lcd_wait_ready();
    PIOA_CODR = LCD_E_MASK | LCD_RW_MASK;
    if (data_mode) PIOA_SODR = LCD_RS_MASK; else PIOA_CODR = LCD_RS_MASK;
    PIOB_CODR = LCD_D7Z_MASK;
    lcd_delay_us(2);
    PIOA_SODR = LCD_E_MASK;
    lcd_delay_us(2);
    LCD_PORT = val;
    lcd_delay_us(2);
    PIOA_CODR = LCD_E_MASK;
    lcd_delay_us(2);
}

void lcd_init_20x4(void)
{
    /* Zakłada włączone zegary PMC dla PIOA i PIOB (w own_stack: PIO_Init / PMC_PCER) */
    PIOA_PER |= (LCD_E_MASK | LCD_RW_MASK | LCD_RS_MASK);
    PIOA_OER |= (LCD_E_MASK | LCD_RW_MASK | LCD_RS_MASK);
    PIOB_PER |= LCD_D7Z_MASK;
    PIOB_OER |= LCD_D7Z_MASK;
    g_lcd_timed = 0;

    lcd_write(0x01, 0); lcd_delay_ms(3);
    lcd_write(0x38, 0);
    lcd_write(0x0C, 0);
    lcd_write(0x06, 0);
}

void lcd_print_line(unsigned line, const char *s)
{
    static const uint8_t base[4] = { 0x80, 0xC0, 0x94, 0xD4 };
    if (line > 3) return;
    lcd_write(base[line], 0);
    for (int i = 0; i < 20; i++)
        lcd_write((s && *s) ? (uint8_t)*s++ : ' ', 1);
}
```

## 5. Implementacja w `own_stack` i test na żywo (2026-12-24)

- W `own_stack/fw/main.cpp` zastąpiono stuby działającym sterownikiem:
  - `LCD_Init()` — włącza zegary `PMC_PCER` dla PIOA/PIOB, konfiguruje 4 piny przez `PIO_Configure`, wysyła sekwencję init
    i od razu wyświetla stały baner:
    - wiersz 1: **`Hacked by RafalB82`** (18 znaków + 2 spacje),
    - wiersz 2: `own_stack SP611S`,
    - wiersz 3: status dynamiczny (początkowo `LCD READY`),
    - wiersz 4: `20x4 HD44780`.
  - `LCD_Print(eLCD_LINE line, const char *str)` — zapisuje pełną 20-znakową linię z podanym typem `eLCD_LINE`.
  - `LCD_Status(const char *str)` — aktualizuje **wyłącznie wiersz 3** (linia 1 z napisem `Hacked by RafalB82` pozostaje nienaruszona).
  - `proto.cpp` aktualizuje wiersz 3 na zdarzeniach: `cmd 1` odczyt/zapis rejestru FPGA (`cmd1: FPGA read` / `cmd1: FPGA write`)
    i `cmd 2` ładowania bitstreamu (`Loading FPGA...` → `FPGA INIT+DONE OK` lub `FPGA CFG ERROR`).
  - `main()` wywołuje `LCD_Init()` przy starcie przed wejściem w pętlę USB. `usb_init.cpp` wywołuje `LCD_Print(eLCD_LINE4, "USB ID ERROR!")`
    dla błędu ID USB.

### Wyniki testu na żywo na SP611S

Skrypt testowy: **`own_stack/host/test_lcd_live.py`** (ładuje `loader.bin` + nowy `OWN_STACK`, sprawdza komendy USB,
ładuje stock `GENERAL~.BIN` przez `cmd 2` i wykonuje odczyt `cmd 1`).

Na SP611S (USB High-Speed, `speed=3`) potwierdzone przez USB:
- upload `loader.bin` i `OWN_STACK` (`13674` B obraz ARM, `0x356a`): oba statusy `03`,
- `cmd 7` → status `01` (własny firmware działa i pętla główna obsługuje USB),
- `cmd 0x0f` → poprawna lista tokenów (`Program`, `Read`, `Verify`, `Blank_Check`...) + status `03`,
- `cmd 2` + stock `GENERAL~.BIN` → status `3`, `extra = 0x0013` (**`INIT=1`, `DONE=1`**) — FPGA skonfigurowane,
- `cmd 1` (proc 2, odczyt `0x30000002`) → status `03`, odczyt `0xfffe`.

Na fizycznym ekranie LCD programatora **potwierdzono wizualnie (użytkownik, 2026-12-24)** wyświetlanie się
kompletnego tekstu w czterech wierszach:
```
Hacked by RafalB82
own_stack SP611S
cmd1: FPGA read
20x4 HD44780
```
W szczególności wymagany napis **`Hacked by RafalB82` jest widoczny na pierwszej linii ekranu**. Po potwierdzeniu
zasilanie CH2 Rigola zostało bezpiecznie wyłączone (CH1/CH2/CH3 OFF, usługi `rigol-overlay` i `usbgw-autoatach.timer` aktywne).