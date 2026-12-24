# Analysis of the `Xeltek-6100N-Test.zip` diagnostic tool with respect to FPGA control on SP611S

**Bilingual document: [English](SP6K_TEST_FPGA_ANALYSIS.md) · [Polish](../ANALIZA_SP6K_TEST_FPGA.md)**

> **Update (2026-12-24):** `Xeltek_test/` has since been supplied with **`sp601SST.usb`** (plus `sp600PST.usb` and
> `PrgAdapterID.exe`) from Xeltek's public directory <https://www.xeltek.com/software/dxwritingtool/>. According to
> the official `xsp611s.csv` list, **`sp601SST.usb`** (`06-SP601sTEST`, entry `##################66666666666TST`) is
> the proper self-test for SP611S — and it **was subsequently run live on SP611S with positive results**
> (`PinLogic`, `GND`, `PinDrv1–3` PASS + voltage measurements). See [SP601SST_FPGA_ANALYSIS.md](SP601SST_FPGA_ANALYSIS.md)
> for its full analysis and live results. This document covers the **static** analysis of the 144-pin `sp6k__st.usb`.

Analysis date: 2026-12-24. **Static** analysis (ARM image decryption + Capstone/objdump disassembly + cross-reference
with `nsp61x_2026-01-29` `.wrz`/`.wls` database and the public `sded5-algo` source).
**`sp6k__st.usb` itself was not executed on a live SP611S board** (live tests were run on the SP611S-specific `sp601SST.usb`).

## 1. Contents of `Xeltek_test/`

The folder holds 4 service packages (the whole `Xeltek_test/` folder is git-ignored — tools and `.usb` files can be
downloaded publicly from Xeltek at **<https://www.xeltek.com/software/dxwritingtool/>**, which hosts, among others,
`PrgAdapterID.exe`, `sp601SST.usb`, `sp600PST.usb`, `sp6k__st.usb`, `sp5k__st.usb` and `sp5k__sn.usb`):

| Package | Files | Image format | Target model / era |
|---|---|---|---|
| `Xeltek-6100N-Test.zip` | `sp6k__st.usb` (45,564 B, 2023-02-11), `SP6100 Hardware Test Instructions.pdf` (3 pages) | `.usb` with ASCII-hex header + `nsp61x` XOR | **SP6100 / SP6K (144-pin chassis)**, test `SP6K__ST` |
| `Xeltek-SP5000-Test.zip` | `sp5k__st.usb` (37,152 B, 2009), `SuperPro 5000 Programmer Hardware Test_Customer.doc` | raw ARM image without 16 B header (`23 00 00 ea`) | older **SP5000** (SHA-256 `1e150d46…`) |
| `Xeltek-SP5004GP-Test.zip` | `sp5k__st.usb` (37,152 B, 2009), `5004GP HW Test Guide.doc` | byte-identical file (same SHA-256) | older **SP5004GP** |
| `sp3000uTEST-Archive.zip` | `TSETUSB1.USB` (13,344 B, 2005), `readme.txt` | ASCII hex-dump text (`00000000: 2300 00ea …`), repeated header block | **SP3000U** (CF-card test, device `####..111...`) |

The newest and only package in the `nsp61x`-compatible `.usb` format is **`Xeltek-6100N-Test.zip`**.

## 2. Procedure from the PDF and database linkage

PDF ("SuperPro 6100 Hardware Self-test Procedure", Xeltek Sunnyvale):
1. `sp6k_st.USB` (in the zip `sp6k__st.usb`) goes to `C:\SP6100\algo1`.
2. Select manufacturer `Xeltek` and device **`####..111...TST`**
   (screenshot: 18× `#`, 11× `1`, `TST`; title bar `… 1000H*8 144Pins MCPU`, `Algo: SP6K__ST`).
3. `Edit Auto` shows 13 functions on the left; the selected **Auto** list on the right has 10 items
   (excluding `Cf Write`, `Cf Verify`, `Cf Read`):
   `TEST PinLogic`, `TEST GND`, `TEST PinDriver`, `TEST PinDrv1`, `TEST PinDrv2`, `TEST PinDrv3`,
   `Calibrate`, `Calibrate2`, `TEST FRAM`, `TEST_TYPE`.
4. **ZIF48 DX0001** socket adapter (DIP-48), no chips or other adapters installed; run `Auto`.
5. Calibration voltages measured with a multimeter relative to **Pin 24 = GND**:
   - `VP1` on **Pin 1 and Pin 2** = **12.0 V ± 0.2 V**
   - `VP2` on **Pin 23, 25, 47, 48** = **5.0 V ± 0.2 V** (log strings also mention 71,72 / 73,74 — 144-pin numbering)
   - second step (`Calibrate2`): `VP3` = **3.3 V** on Pin 23, 25 and `VP4` = **1.8 V** on Pin 47, 48.
6. Pass criterion: no pin-number lists below any Pin-Driver Test stage (even if `Operate OK!` is displayed).

### Device records in our `nsp61x_2026-01-29` database

In `unpacked/USBLIB/device.wrz` + `mic.wls` (`category = 4`, MIC) there are **three** test entries in this family:

| Name in `device.wrz` | Tag `0x03` | Tag `0x06` (pins) | Tag `0x09` (`.usb` algo) | Tag `0x0e` (pin-driver) | Tag `0x1f` |
|---|---|---|---|---|---|
| `##################11111111111TST` (off `0xA37273`) | `01-SP6KTEST` | **144** | **`SP6K__ST`** | **`general~`** | `'012'` |
| `##################66666666666TST` (off `0xA373A0`) | `06-SP601sTEST` | **48** | **`SP601SST`** | **`general~`** | `'012'` |
| `##################88888888888TST` (off `0xA373DF`) | `08-SP600pTEST` | **48** | **`SP600PST`** | **`general~`** | `'012'` |

Conclusions:
- `sp6k__st.usb` from this zip is the **official `SP6K__ST` test algorithm** for the 144-pin family (SP6K / SP6100), not an SP601S/SP611S variant.
- Our 48-pin class has dedicated entries **`SP601SST`** (`06-SP601sTEST`) and `SP600PST` (`08-SP600pTEST` for SP600P / SP610P).
- None of `SP6K__ST.usb`, `SP601SST.usb` or `SP600PST.usb` is inside the standard `USBALGO6.ZIP` / `USBALGO7.ZIP` /
  `USBALGO8.ZIP` archives of `nsp61x_2026-01-29` — Xeltek distributes them separately via its open download directory
  (<https://www.xeltek.com/software/dxwritingtool/>) and service packages. `USBALGO8` does contain `sp5kST.usb`
  (`SP5KTEST` — 144-pin test with voltages on Pin 1 / 25 / 48 / 24).

## 3. Format and decryption of `sp6k__st.usb`

- File size: `45,564` B (`0xB1FC`): 16 B header + `45,548` B (`0xB1EC`) ARM image.
- Header (hash code): **`3282084d01f355c5`**
- XOR key: `MD5("Hash Code(61xx) is 3282084d01f355c5")[:16]` ASCII = **`c270485714fb22ce`**
- XOR region: standard offset `0x110` of the image, `0x250` blocks of 16 B every `32` B (`tools/usb_algo.py`).
- Decrypted image linked at **`0x20000000`** (vector 0: `2d 00 00 ea` = `b 0x200000bc`); IRQ/FIQ vectors (`+0x20..+0x5c`)
  are `ldr pc, [pc, #…]` — a **complete standalone firmware image** (not a patch to `resource180`).
- SHA-256:
  - `sp6k__st.usb`: `43f3b1486d0b366d7f4a3ccac42388a40d173b2dfef0870cf78dc9f834cb84b1`
  - decrypted image (`sp6k__st.dec.bin`): `6554ba1a00e55f015e1137f5a1b6c3f4741edf261c8d00b5791a46086e9f4760`
- The image **does not embed an FPGA bitstream** (`0x133a4` = 78,756 B exceeds the whole file) — it downloads the
  pin-driver bitstream from the host over USB and configures the XC2S50E itself.

## 4. USB protocol between host and `sp6k__st`

USB dispatcher: **`0x20007BA8`** (called in main loop `0x20002AAC` → `0x200036C8` ISR/D14 + `0x20007BA8`).
Commands arrive on **EP1 OUT (`0x01`)** into buffer `0x2000B84C` (`CMD_PROG`):

| Offset | Type | Meaning |
|---|---|---|
| `+0` | `u16` | `Cmd` (command number) |
| `+2` | `u16` | `ProgProcNum` (Auto function index / flags; for `cmd 0x88` bit 0) |
| `+4` | `u32` | `BaseAddr` (memory address for data blocks) |
| `+8` | `u32` | `Size` (byte count for data blocks; 512 B steps on EP2) |

Status replies: **64 B on EP1 IN (`0x81`)** via `0x200055F0` (ISP1582: `EPINDEX` `+0x2C` = 3, `BUFLEN` `+0x1C` = 64,
data `+0x20`); `u16[0]` = `3` (OK) or `4` / `0xFF04` (error / test fail).
Block data and the feature list go on **EP2 IN (`0x82`)** in 512 B packets (`0x200066D0`, `EPINDEX=5`).

Supported `Cmd` values (jump table / comparisons at `0x20007BF0..0x20007C80`):
- `0x01` (1): **run procedure/test** → `0x20007780`.
- `0x02` (2): **load pin-driver `.BIN`** → `0x20006BBC` (receives `0x133A4` B from EP2 OUT + bit-bangs XC2S50E).
- `0x03`, `0x04`: auxiliary USB functions (`0x20006AA8`, `0x20006950`).
- `0x05` / `0x06`: memory block write/read (`0x20006894` / `0x200066D0`) at `BaseAddr` of length `Size`.
- `0x07` (7): read `chipInSocket+0x6C` via `0x200056C4`.
- `0x08` (8): `SOCKET_CkeckInsertIC` (`0x20006EA0` — pin contact check).
- `0x0B` / `0x0C` (11/12): write/read `chipInSocket` parameter structure (`*(0x2000AE2C)` → `0x2000B57C`), analogous to basefw `cmd 0x0b/0x0c`.
- `0x0D` (13): receive code block on EP2 and jump via pointer (`blx` to the `BaseAddr` field — without returning the EP1 status in a way that lets a host-driven reload complete cleanly, as observed on sibling `sp601SST`).
- `0x0E` (14): short function with no pin effect (`0x20006890`).
- `0x0F` (15): **feature list** → `0x20006798` builds the list on stack and sends `Size` bytes from header on EP2 IN
  (for `Size = 0x200` one 512 B packet, like `OWN_ALGO`). Initial content:
  ```
  TEST PinLogic\0TEST GND\0TEST PinDriver\0TEST PinDrv1\0TEST PinDrv2\0TEST PinDrv3\0
  Calibrate\0Calibrate2\0Cf Write\0Cf Verify\0Cf Read\0TEST FRAM\0TEST_TYPE\0$\0
  oooooooopvrorpr\0$\0
  ```
  (Remainder of the 512 B buffer after the last `\0` is uninitialized stack data.)
- `0x12` (18): LED/beeper pattern; `0x14` (20): other function; `0x4F` (79): offline/batch mode;
  `0x88` (136): adapter check + `SOCKET_CkeckInsertIC`.

### How `cmd 1` maps to functions (`0x20007780`)

Before running a test `cmd 1` sets the V4 rail voltage (pin-driver output stage supply):
`POWER_SetVCCs(3, x)` (`0x20008D68`) with `x = chipInSocket[0x1C]*5 + 2` (when byte `[chipInSocket+0x1C] != 0`) or **`x = 0xAA` (170)** otherwise.

Then for `ProgProcNum` in `cmd 1`:
- **`ProgProcNum` in `0..12`**: calls single handler from pointer table **`0x2000ADD0`**
  (code checks `< 16`, but entries 13–15 point to strings/data — never pass `13..15`).
- **`ProgProcNum == 0xFF`**: Auto sequence — loop up to 16 steps over bytes **`chipInSocket[0x5C + i]`**
  (function indices 0..12, must be `< 16`), with `'v'` (VCC verify) special-case handling and cycle letters from `oooooooopvrorpr`.
- After handler completion (`0x20007AC8`) firmware **reads `ldrh` from `0x30040000` and checks bit 7**: if 0 it sets the
  error flag and sends **`Over Currrent!!!`** (string `0x2000A7A2`).
- During tests, text messages (24 chars) and pin lists are sent live to host in **64 B EP1 IN packets** with word 0 = `9`
  (`0x20009A24` / `0x20009B38` — this is how PC shows "Logic Test:", "Constant High Pin(s):" and pin numbers).

### Table of the 13 Auto functions (names `0x2000AD80`, handlers `0x2000ADD0`)

| Index | Name | Handler | What it does (summary) |
|---|---|---|---|
| 0 | `TEST PinLogic` | `0x20000B40` | Pin logic over indices **0..143**: fetches `GENERAL_.BIN` from host (code 17), sets state=2 and reads back, then drives 0/1 and checks shorts; fetches `GENERAL~.BIN` (code 18); strings `Constant High/Low Pin(s):`, `Pins Shorted:` |
| 1 | `TEST GND` | `0x20001184` | `Gnd Test:` — fetches `GENERAL~.BIN` (code 18), tests via `0x30000000/2` **and** external switch bank (`0x20008E04` → `0x30080004`) |
| 2 | `TEST PinDriver` | `0x20001B0C` | `PinDriver Test:` — 3 passes of `0x200015B0(mode)` for `mode = 0, 1, 2` |
| 3 | `TEST PinDrv1` | `0x20001A08` | `PinDriver V1 Test:` → `0x200015B0(0)` |
| 4 | `TEST PinDrv2` | `0x20001A64` | `PinDriver V2 Test:` → `0x200015B0(1)` |
| 5 | `TEST PinDrv3` | `0x20001AB8` | `PinDriver V3 Test:` → `0x200015B0(2)` |
| 6 | `Calibrate` | `0x20001B7C` | Sets DAC ch0=120, ch1=50, ch2=50; routes supplies through switch matrix for 0-based indices `0,1` (Pin1,2), `22,24` (Pin23,25), `46,47` (Pin47,48), `70..73` (Pin71–74); Pin24 as GND (`byte_2000B41A[0x17]=1`); prints voltages |
| 7 | `Calibrate2` | `0x20001DBC` | Sets DAC ch0=120, ch1=33 (3.3 V), ch2=18 (1.8 V); analogous switch-matrix routing |
| 8 | `Cf Write` | `0x2000065C` | CompactFlash write (port `0x10080000`) — **not** in target Auto from PDF |
| 9 | `Cf Verify` | `0x20000954` | CF verify — **not** in PDF Auto |
| 10 | `Cf Read` | `0x20000790` | CF read — **not** in selected Auto list from Fig. 2 (last two Auto items are `TEST FRAM` and `TEST_TYPE`) |
| 11 | `TEST FRAM` | `0x20002348` | FRAM/EEPROM test over bit-banged **I²C on PIOA.20 (SDA) and PIOA.23 (SCL)** (`0xFFFFF430/434`, OER) |
| 12 | `TEST_TYPE` | `0x2000259C` | Programmer type detection/verification (I²C/ADC routines, does not use `0x30000000` pin-driver registers) |

Pin-driver worker details:
- `0x200015B0(mode)` (`PinDriver V1/V2/V3`):
  - fetches bitstream `17` (`GENERAL_.BIN`),
  - sets all 144 indices to state=2,
  - sets DAC channel `mode` (`ch = 0/1/2`) to code `50` (for ch1/ch2 `POWER_SetVCCs` adds `+7`, giving 57),
  - for successive indices toggles **external analog switches** (`0x20008ECC(pin, 0/1)`) and reads the pin via FPGA
    (`0x20009298(pin)`); for `mode = 0, 1` skips indices `>= 72` (`0x48`), for `mode = 2` tests all `0..143` —
    confirming the V1/V2/V3 rail partition of the 144-pin chassis.

## 5. FPGA control (XC2S50E) — the core of the question

SP611S has the same configuration node and EBI CS2 bus as the analyzed code (`AT91SAM9G20`, `XC2S50E` FPGA, 78,756 B
`0x133A4` bitstream, pin-driver registers at `0x30000000/2`). All pin-driver accesses are **16-bit (`strh` / `ldrh`)**
(MMU maps CS2 `0x30000000` as uncached, 16-bit DBW).

### 5.1. FPGA registers in stock pin-driver mode (`GENERAL~` / `GENERAL_`)

Only two registers are used:

| Address | Access | Function |
|---|---|---|
| `0x30000000` | `strh` (write) | **pin-driver channel index** (`0..143` in this algorithm; on SP611S physical socket channels are CH00..CH47) |
| `0x30000002` | `strh` (write) | **channel mode / state**: `0` = output 0, `1` = output 1, `2` = input with pull-up (in `GENERAL~.BIN` pull-up ~47 kΩ, in `GENERAL_.BIN` pull-down ~12 kΩ) |
| `0x30000002` | `ldrh` (read), bit 0 (`& 1`) | **comparator result / logic state read from the pin** |

Code helpers (clean and directly portable to our own firmware):
- `0x20009284` — `void fpga_set_pin(u32 pin, u32 state)`:
  `strh pin → [0x30000000]`; `strh state → [0x30000002]`.
- `0x20009298` — `u32 fpga_get_pin(u32 pin)`:
  `strh pin → [0x30000000]`; `return ldrh [0x30000002] & 1`.
- `0x20009304` — `void fpga_set_input(u32 pin)`: `strh pin → [0x30000000]`; `strh 2 → [0x30000002]`.
- `0x20009340` / `0x20009240` — buffered variants for ranges of indices.

This matches 100% both our earlier live SP611S findings (`own_stack` `cmd 1` on `0x30000000/2` with stock `GENERAL~.BIN`)
and public `sded5-algo` (`SOCKET.cpp`, `PROGPROC.cpp`: `XIL_SOCKET_PIN_NUM` / `XIL_SOCKET_PIN_STATE` = 0/1/2, comments
on ~47 k pull-up in `GENERAL~` and ~12 k pull-down in `GENERAL_`).
**Note:** `sp6k__st` uses only the stock indexed interface `0x30000000/2` — it **does not** use the `0x30000010..0x30000016`
register map from public `sded5-fpga` / `OWN_FPGA_XC2S50E*.BIN` (and reloads bitstreams to `GENERAL_`/`GENERAL~` anyway).

SMC setup for CS2 in startup code (`0x20003134` / `0x2000315C`):
`SMC_SETUP2` (`0xFFFFEC20`) = `0x00020002`, `SMC_PULSE2` = `0x07040704`, `SMC_CYCLE2` = `0x00070007`,
`SMC_CTRL2` preserved — 16-bit EBI CS2.

### 5.2. Loading the XC2S50E bitstream (`cmd 2` and internal fetch)

Bitstream loading is performed by **`0x20006BBC`** (called from the `cmd 2` case and internally from tests via `0x20009BC0`):

1. **Two sources of a bitstream:**
   - Host sends `cmd 2` (`u16 Cmd=2` on EP1 OUT) and then raw `.BIN` bitstream on EP2 OUT (`0x02`).
   - **Algorithm-initiated request:** `0x20009BC0(code)` sends a 64-byte packet on **EP1 IN (`0x81`)** with
     `u16[0] = code` (`u16[1]=0`), then immediately enters `0x20006BBC` and **waits for raw bitstream bytes on EP2 OUT**
     (it does not parse a `cmd 2` header from the host!). Observed `code` values:
     - **`17` (`0x11`)** → **`GENERAL_.BIN`** (pull-down) — used in `TEST PinLogic` and all PinDriver tests,
     - **`18` (`0x12`)** → **`GENERAL~.BIN`** (pull-up) — used in `TEST PinLogic` and `TEST GND`.
     (In `SP6100.EXE` `FUN_004275F0` we independently verified code `17` → filename `"GENERAL_"` and `18` → `"GENERAL~"`,
     sent as two raw chunks `0xC000` + `0x73A4` without a `cmd 2` header.)
   - Consequence for a custom Python host: when running a test via `cmd 1`, listen on EP1 IN for `u16[0] ∈ {17, 18}` and
     respond by writing **raw 78,756 B `.BIN` bytes directly to EP2 OUT** (512 B packets in High-Speed; final packet
     468 B). Without this, the test stalls waiting for the bitstream.
2. **XC2S50E bit-bang pinout** (identical to SP611S `resource180` / `own_stack`):
   - **PA13** (`0x2000`) = `PROGRAM_B` (pulses configuration reset before sending),
   - **PA14** (`0x4000`) = `DONE` (configured as pull-up input afterwards),
   - **PC6** (`0x40` in PIOC) = **`INIT`** (waits for `INIT = 1` before clocking; checks `INIT` afterwards — if 0 prints `Config Error!` and **hangs forever** at `0x20006E20`),
   - **PA7** (`0x80` in PIOA) = **`CCLK`**,
   - **PB6** (`0x40` in PIOB) = **`DIN`** (set before rising CCLK edge; 2 extra CCLK pulses after transmission),
   - also configures PB7.
3. **Bit order:** reads 16-bit words from ISP1582 data port (`0x10000020`, endpoint index 4 = EP2 OUT, count from buffer
   length `+0x1C`) and shifts 16 bits **LSB-first** — i.e. raw `.BIN` file bytes sent byte-bit-mirrored LSB-first, exactly
   like `own_stack` and stock `cmd 2` (no byte bit-reversal needed in Python).
4. **Timing:** shifting 78,756 B (630,048 bits) is done by a pure ARM bit-bang loop (~1.56 s per load as measured live
   on SP611S with `sp601SST`). `req_libfile` is called multiple times within a single test (at least 2 reloads in `TEST PinLogic`).

## 6. What `sp6k__st` drives BEYOND XC2S50E (important for SP611S!)

This is not a pure "FPGA register test" — it drives the whole power/analog and peripheral platform of 6100/6K:

1. **Shared LCD / DAC / LED / overcurrent bus at `0x30040000` (CS2 + offset `0x40000`):**
   - `0x30040000` (`strh`): LED/beeper flags (`0x20002B68`); read `ldrh` bit 7 = **current OK / overcurrent flag**
     (`0x20007AC8` → `Over Currrent!!!`).
   - `0x30040004` (`strh`/`ldrh`): **LCD** data/command port (shared with DAC data; DAC write also does `strh val → 0x30040004`).
   - `0x30040008 + 2*ch` (`strh`, ch = 0..3): shadow/channel registers of the 4 DAC channels **`V1..V4`**
     (`word_30040008[a1]` in `sded5-algo`; V1/V2/V3 scaled regulator rails, V4 = I/O driver output supply).
   - Latch / RW control from **PA16** (`E` latch), **PA17** (`RW`) and **PB25** (`D7` direction) — identical to
     `_PA16_LCD_E`, `_PA17_LCD_RW`, `_PB25_DAC_LCD_D7_Z` in `sded5-algo` (`main.cpp` `POWER_SetVCCs`).
   - Function `0x20008D68(ch, code)` (`POWER_SetVCCs`): limits code to `0xA3` (163) for ch 0..2 and adds **`+7`** to the
     written byte for ch1/ch2; limit `0xC6` (198) for ch3.
2. **External switch matrix (three independent shift registers at CS2 + `0x80000`):**
   - bit-serial data ports (1 bit per `strh`): **`0x30080000`**, **`0x30080002`**, **`0x30080004`**,
   - latch strobes: **`0x30040002`** (`7`→`0` or `4`→`0`).
   - Buffer `0x2000B96C` with bank table `byte_2000B4AA[pin]` ∈ {0,1,2}; `0x20008ECC(pin, val)` updates a pin's bit and
     shifts the corresponding chain; `0x20008E04` shifts `byte_2000B41A` to `0x30080004` + strobe.
   - `0x20008C78` init zeroes the chains and strobes `0x30040002`.
3. **CF (CompactFlash) port:** `0x10080000` (`+0`, `+2`, `+4`, status at `+6` — bit masks `0xF800`, expected values like
   `0x5800`/`0x5000`; on bit `0x10` error prints `Cf CARD ERROR!`). This explains the previously uncharacterized `0x10080000`
   in `docs/en/ANALYSIS.md` §8.2 — in these self-test images it is the **CF card interface**, not the FPGA pin-driver port.
4. **USART1 (`0xFFFB4000`)** — configured serial port (debug/service session, `0x20003040`), not FPGA.
5. **FRAM I²C on PA20/PA23** — `TEST FRAM` toggles those PIOA pins.

### Note: side effects of just booting the image (init before USB!)

`main` (`0x20002AAC`) before entering its USB command loop calls **`0x2000555C`**, which **without any host command**:
- calls `POWER_SetVCCs(3, 90)` (`0x20005568`) — sets channel **V4** DAC code to **90** (whereas tests later set V4 to `170`
  and `sp601SST` uses idle V4 = 70),
- calls `0x20008C78()` (`0x2000556C`) — writes and clocks the **external switch matrix** on `0x30080000/2/4` and
  strobes `0x30040002` with `7`/`0`.

Uploading and jumping to `sp6k__st` is therefore **not** an inert "firmware read".

## 7. Suitability assessment for SP611S — conclusions

1. **Fully compatible and valuable to reuse:**
   - XC2S50E bitstream programming (78,756 B, PA13/PA14/PC6/PA7/PB6, LSB-first, 2 extra CCLK) — identical to stock `cmd 2`
     and `own_stack`, and confirmed in both `sp6k__st` and live-tested `sp601SST`.
   - Pin-driver protocol `0x30000000` (`u16` index) and `0x30000002` (state `0/1/2` + bit 0 read) with `GENERAL~.BIN` and
     `GENERAL_.BIN` — **exactly the same interface** verified live on SP611S (both by `own_stack` and by official
     `sp601SST` tests which passed on SP611S).
   - Full `GENERAL~.BIN` (**code 18**, pull-up ~47 kΩ) and `GENERAL_.BIN` (**code 17**, pull-down ~12 kΩ) pairing —
     alternating pull-up and pull-down distinguishes shorts/stuck pins from driven levels without an external BIAS resistor.
   - Useful test patterns for our own `.usb` / `own_stack` (`TEST PinLogic` input/pull states, `Can't change Hight to LOW` transition checks, `Pins Shorted` checks).
2. **What NOT to transfer directly from `sp6k__st` onto SP611S (hardware risk / wrong results):**
   - **Hardcoded 144 channels (indices `0..143`)**: on SP611S with stock `GENERAL~.BIN` real socket channels are CH00..CH47,
     and the index→DIP-48 map for the second half is non-linear in our `own_stack` measurement:
     indices `0..23` → DIP `1..24` (`index = pin - 1`), indices `24..47` → DIP `48..25` descending (`dip_pin = 72 - index`,
     per `own_stack/fpga/pinout/stock_general_channel_map.csv`). `sp6k__st` assumes linear `index i ↔ Pin (i+1)` over 144 indices.
   - **144-pin switch-matrix topology (`0x30080000/2/4`, strobe `0x30040002`):** the port addresses themselves exist on
     the platform (confirmed live on SP611S via `sp601SST`), **but `sp6k__st` sets 144-pin matrix positions** (e.g.
     positions 70–73 for Pin 71–74, and supplies on Pin 1,2 / 23,25 / 47,48 instead of Pin 1 / 25 / 48 as in `sp601SST`).
     Running `Calibrate` from `sp6k__st` on SP611S would route 12 V to wrong matrix positions — on SP611S use **only** `sp601SST`.
   - **LCD/DAC bus `0x30040000/4/8..E` and bit-7 overcurrent check** — executed on every test; bit 7 = 0 raises `Over Currrent!!!`.
   - **`TEST PinDrv1/2` change rail DAC codes and `cmd 1` changes V4** — avoid on unverified pin/matrix combinations.
3. **Recommendation:**
   - For the factory self-test on **SP611S**, use **`sp601SST.usb`** (entry `##################66666666666TST` = `06-SP601sTEST`,
     48 pins, `general~`) — see [SP601SST_FPGA_ANALYSIS.md](SP601SST_FPGA_ANALYSIS.md), where live execution on SP611S passed.
   - `sp6k__st.usb` is best treated here as a reference for the XC2S50E bitstream loader and `0x30000000/2` pin-driver helpers.

## 8. Host USB sequence skeleton (reference — not executed for `sp6k__st`)

```python
# 1) loader.bin (30064 B) -> cmd 0x0d @ 0x20200000, padded to 0xf800 (EP2 OUT, 64 B status on EP1 IN = 03)
# 2) sp6k__st.dec.bin (45548 B) zero-padded to 0x2fa00 -> cmd 0x0d @ 0x20000000 (3 x 0xfe00 on EP2 OUT)
# 3) Read feature list only (NOTE: booting the image already runs DAC V4=90 init and 0x30080000 matrix writes!):
#    EP1 OUT: struct.pack("<HHII", 0x0f, 0, 0x2000, 0x200)
#    EP2 IN (0x82): read 512 B; EP1 IN (0x81): 64 B status (u16[0] == 3)
# 4) If running a single test (e.g. idx=0 TEST PinLogic) — HOST MUST serve bitstream requests:
#    EP1 OUT: struct.pack("<HHII", 1, idx, 0, 0)   # idx in 0..12 (do not use 0xff without params in cmd 0x0b!)
#    receive loop:
#      - read EP1 IN (0x81) 64 B: u16 words:
#          word[0] == 17  -> send RAW USBLIB/GENERAL_.BIN bytes (78756 B) to EP2 OUT (0x02, 512 B chunks)
#          word[0] == 18  -> send RAW USBLIB/GENERAL~.BIN bytes (78756 B) to EP2 OUT (0x02, 512 B chunks)
#          word[0] == 9   -> test text/log or heartbeat (decode by w1 flags: 0x40 text, 0x80 fault pin list, else progress)
#          word[0] == 3 / 4 / 0xff04 -> final EP1 IN status after step completes
```
