# Driving the SP611S programmer LCD (20×4 HD44780)

**Bilingual document: [English](LCD.md) · [Polski](../LCD.md)**

Status: 2026-12-24 — **verified statically from `sp601SST` binary disassembly and live on SP611S**
(custom driver in `own_stack`, tested on the physical LCD panel).

## 1. Where this knowledge comes from and prior documentation state

- **Public `beketata/sded5-algo`** ships `LCD.cpp` with the driver logic (`LCD_Init`, `LCD_WaitForReady`,
  `LCD_WriteInstruction`, `LCD_Print`) and pins `PA16/PA17/PA18/PB25`, but data writes go through the
  `_U13_DAC_LCD_Data` macro from a `common.h` file the author **did not publish** — so the physical MMIO data-port
  address could not be read from the public repo alone.
- In our `own_stack/fw/main.cpp` `LCD_Print()` and `LCD_Init()` used to be **empty stubs**, despite `usb_init.cpp` calling `LCD_Print`.
- We recovered the missing address and full sequences from **disassembling `sp601SST.usb`** (the official SP611S self-test)
  and verified machine-code instructions directly:
  - `lcd_wait_ready` (`0x2000268C`) — reads `ldrh` from `0x30040004`, tests bit `0x80` (busy flag BF),
  - `LCD_WriteInstruction` (`0x20002730`) — writes `strh` to `0x30040004` with `RS=0, RW=0`,
  - char write (`0x2000279C`) — writes `strh` to `0x30040004` with `RS=1, RW=0`,
  - `LCD_Init` (`0x20002818`) — configures the 4 PIO pins and sends `0x01, 0x38, 0x0E, 0x06`,
  - PIO helpers: `0x2000402C` writes **PIO_SODR** (`+0x30`, pin = 1), `0x20004038` writes **PIO_CODR** (`+0x34`, pin = 0).
  - Everything matches public `LCD.cpp` 1:1 (`PA16=E, PA17=RW, PA18=RS, PB25=D7_Z`, 20 chars per line, line addresses `0x80/0xC0/0x94/0xD4`).

## 2. Physical architecture

- **LCD controller:** character **HD44780-compatible**, **20×4 characters**.
- **Data bus:** 8-bit parallel (`D7..D0` in low byte of a word), **shared with the power-rail DAC** (`V1..V4`) on the
  **EBI CS2** sub-range (`0x30000000`, mapped uncached in MMU):
  - **LCD / DAC data port: `0x30040004`** — accessed **16-bit (`strh` / `ldrh`)**,
  - `0x30040000` — separate **LED / buzzer** port (and bit-7 current status on read), **not** the LCD port,
  - `0x30040008 + 2*ch` (`ch = 0..3`) — DAC channel registers `V1..V4`.
  - DAC writes (`POWER_SetVCCs`) also write `0x30040004` while toggling PA16/PA17/PB25 — so **do not write LCD concurrently with DAC updates**.

### Control pins (AT91SAM9G20)

| LCD signal | AT91 pin | PIO port | SODR (set = 1) | CODR (clear = 0) | Meaning |
|---|---|---|---|---|---|
| **E** (Enable) | **PA16** | PIOA `0xFFFFF400` | `0xFFFFF430` | `0xFFFFF434` | latch strobe; data/instruction latched on **falling E edge** |
| **RW** | **PA17** | PIOA `0xFFFFF400` | `0xFFFFF430` | `0xFFFFF434` | `0` = write to LCD, `1` = read from LCD |
| **RS** | **PA18** | PIOA `0xFFFFF400` | `0xFFFFF430` | `0xFFFFF434` | `0` = instruction register, `1` = data register |
| **D7_Z** | **PB25** | **PIOB** `0xFFFFF600` | `0xFFFFF630` | `0xFFFFF634` | `0` = D7 as output (write), `1` = D7 as input (BF read) |

Bit masks: PA16 = `0x10000`, PA17 = `0x20000`, PA18 = `0x40000` (combined `E+RW+RS` = `0x70000`), PB25 = `0x2000000`.

Backlight and contrast are **not** controlled by these routines.

## 3. Protocol sequences

### 3.1. Wait for ready (Busy Flag BF = bit 7)

Loop with a bounded timeout (~12,000 iterations in stock):
1. `RW = 1` (PA17 SODR), `D7_Z = 1` (PB25 SODR — D7 input),
2. `RS = 0` (PA18 CODR — instruction register), `E = 0` (PA16 CODR),
3. `E = 1` (PA16 SODR), wait ~2 µs,
4. read `v = ldrh` from `0x30040004` (bit 7 = `0x80` is BF),
5. `E = 0` (PA16 CODR),
6. if `(v & 0x80) == 0` → ready, wait ~2 µs and return; otherwise repeat.

Original on timeout set a sticky `_LCD_isBusy` flag and skipped future writes. `own_stack` instead **switches to timed
writes** (fixed ~2 ms per byte delay) — the LCD still receives characters and the USB loop never blocks on BF.

### 3.2. Write instruction (`RS = 0`)

1. `WaitForReady`.
2. `E = 0`, `RW = 0` (write), `RS = 0` (instruction), `D7_Z = 0` (D7 output), wait ~2 µs.
3. `E = 1`, wait ~2 µs.
4. `strh cmd → 0x30040004` (**16-bit** `uint16_t` write, low byte = command), wait ~2 µs.
5. `E = 0` (falling edge latches into HD44780), wait ~2 µs.

### 3.3. Write character (`RS = 1`)

Identical to instruction write, except **`RS = 1`** (`PA18` SODR) before `E = 1`.

### 3.4. Initialization (`LCD_Init`)

Configure pins (`PA16` output 0, `PA17` output 1, `PA18` output 1, `PB25` output 1; ensure PIOA/PIOB `PMC_PCER` clocks on) and send:
- `0x01` — clear display (wait ~2–3 ms afterwards),
- `0x38` — function set: 8-bit interface, 2-line mode, 5×8 font,
- `0x0E` (cursor on) or `0x0C` (cursor off — choice in `own_stack`) — display ON,
- `0x06` — entry mode: DDRAM address increment, no display shift.

### 3.5. Row addresses for 20×4

DDRAM set-address commands per row (matching `eLCD_LINE` in `common.h`):

| Row (0..3) | DDRAM command | DDRAM address | `eLCD_LINE` enum |
|---|---|---|---|
| **Row 1** | `0x80` | `0x00` | `eLCD_LINE1 = 0x80` |
| **Row 2** | `0xC0` | `0x40` | `eLCD_LINE2 = 0xC0` |
| **Row 3** | `0x94` | `0x14` | `eLCD_LINE3 = 0x94` |
| **Row 4** | `0xD4` | `0x54` | `eLCD_LINE4 = 0xD4` |

To print at position `pos` (0..19): send command `row_base + pos` (`0x80 | ddram_addr`), then character bytes.
In `own_stack` `LCD_Print(line, str)` sets `(BYTE)line` and writes exactly 20 characters, space-padded.

## 4. Minimal standalone example

Same register-level C code as in the Polish version (`docs/LCD.md` §4): 16-bit accesses on `0x30040004`, SODR/CODR on
PIOA/PIOB (`0xFFFFF430/434` and `0xFFFFF630/634`), with BF polling and timed-write fallback.

## 5. Implementation in `own_stack` and live test (2026-12-24)

- Replaced the stubs in `own_stack/fw/main.cpp` with a working driver:
  - `LCD_Init()` — enables `PMC_PCER` clocks for PIOA/PIOB, configures pins via `PIO_Configure`, runs LCD init and displays the permanent banner:
    - row 1: **`Hacked by RafalB82`** (18 chars + 2 spaces),
    - row 2: `own_stack SP611S`,
    - row 3: dynamic status (initially `LCD READY`),
    - row 4: `20x4 HD44780`.
  - `LCD_Print(eLCD_LINE line, const char *str)` — writes a full 20-char line at `eLCD_LINE`.
  - `LCD_Status(const char *str)` — updates **row 3 only** (row 1 `Hacked by RafalB82` stays intact).
  - `proto.cpp` updates row 3 on `cmd 1` FPGA register reads/writes (`cmd1: FPGA read` / `cmd1: FPGA write`) and
    `cmd 2` bitstream loading (`Loading FPGA...` → `FPGA INIT+DONE OK` or `FPGA CFG ERROR`).
  - `main()` calls `LCD_Init()` at startup before entering the USB loop.

### Live results on SP611S

Test script: **`own_stack/host/test_lcd_live.py`** (uploads `loader.bin` + new `OWN_STACK`, checks USB commands,
loads stock `GENERAL~.BIN` via `cmd 2` and executes a `cmd 1` register read).

On SP611S (USB High-Speed, `speed=3`), verified over USB:
- uploads of `loader.bin` and `OWN_STACK` (`13,674` B ARM image, `0x356a`): both status `03`,
- `cmd 7` → status `01` (custom firmware alive, main loop servicing USB),
- `cmd 0x0f` → valid feature tokens (`Program`, `Read`, `Verify`, `Blank_Check`...) + status `03`,
- `cmd 2` + stock `GENERAL~.BIN` → status `3`, `extra = 0x0013` (**`INIT=1`, `DONE=1`**),
- `cmd 1` (proc 2, read `0x30000002`) → status `03`, read value `0xfffe`.

On the physical programmer LCD **visual inspection confirmed** (by the user, 2026-12-24) the complete text across
all four rows:
```
Hacked by RafalB82
own_stack SP611S
cmd1: FPGA read
20x4 HD44780
```
In particular, **`Hacked by RafalB82` is visibly displayed on row 1 of the LCD**. After confirmation, Rigol CH2 power
was safely switched off (CH1/CH2/CH3 OFF, `rigol-overlay` and `usbgw-autoatach.timer` services active).
