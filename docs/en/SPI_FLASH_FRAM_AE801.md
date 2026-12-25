# SP611S — MPU board map, T48 flash verification, MB85RC16 FRAM and `AE801`/`AE81` protocol from decompilation

Analysis date: **2026-12-25**. Companion to `ANALYSIS.md` (§8 hardware architecture)
and `SP6K_TEST_FPGA_ANALYSIS.md`, adding external programmer (XGecu T48) readout
verification and detailed analysis of the **`AE801`** security/ID functions in the
decompiled SP611S resident firmware (from SPI flash `AT45DB161`, 194 functions
decompiled locally in Ghidra).

> **Memory dumps and board photos are NOT part of this repository.** T48 dump binaries
> (`sp611s_dump/*.BIN`) and board photos (`IMG_1263.HEIC`, `IMG_1267.HEIC`) stay local
> only and are covered by `.gitignore` — same as the earlier SPI dump under
> `/home/rafal/xeltek_dumps/`.

---

## 1. External T48 verification of the SPI AT45DB161 flash

File produced by T48: `sp611s_dump/AT45DB161E[Page528]@SOIC8.BIN` (Xgpro naming convention).

| Property | Value |
|---|---|
| File size | **2,162,816 B** (`0x210080`) |
| Main memory stream | **2,162,688 B** (4,096 pages × 528 B; `Page528` mode = status register bit 0 = 0) |
| Extra trailing block | **128 B** (`0x210000..0x21007F`) — **OTP Security Register** |
| SHA-256 of first 2,162,688 B | `0c65ee88bc0562e939072110db9dc090ca2172a9012121a09ad9ac2439c62027` |
| SHA-256 of full T48 file | `2fa8f5b61c6bb139ad1c1d58cfa3929b12b5b3af88c85f1a70907a71f9759591` |

### Comparison with our SPI dump (`AT45DB161_sp611s_bootflash.bin`)
- The first **2,162,688 bytes are byte-for-byte identical** to the earlier live SPI0
  (`0x03`) dump — **0 differing bytes** across all pages.
- Last non-`0xFF` byte is still at offset **`0xD057`** (~53.3 KB of ARM code; the remaining
  ~97.5% of main memory is `0xFF`). Flash contents were not modified.
- The different file size and full-file hash come exclusively from the **128 trailing
  bytes appended by the programmer**:
  - `0x210000..0x21003F` (64 B): user OTP space — all **`0xFF`** (never programmed),
  - `0x210040..0x21007F` (64 B): factory **Unique Device Identifier** (first 16 B:
    `0e 06 1c 15 05 16 1f 26 00 01 79 05 ff ff 2b ff` — containing JEDEC ID `1F 26 00 01`;
    followed by ASCII `00PGQ031`, bytes `0b 33 36` (`36`) and `0x40` padding).

The chip read as `AT45DB161E` in T48 is a **separate SPI boot-flash IC** — neither `AE801`
nor the FRAM.

---

## 2. MPU board component map (`SP6K MPU BOARD`)

Photos (`IMG_1263.HEIC`, `IMG_1267.HEIC` — local, uncommitted) show one side of the board
silkscreened **`SP6K MPU BOARD` / `Copyright XELTEK 2009.09`** (the CPU module in the
programmer's board stack, not the Xilinx pin-driver board).

| Designator | Package marking | Role |
|---|---|---|
| **U4** | Atmel `AT91SAM9G20-CU` (date code `1502`) | ARM926EJ-S MCU in **LFBGA-217 BGA** package (`-CU` = BGA, no external gull-wing leads) |
| **U6, U7** | 2× Winbond `W9825G6KH-6` | 256 Mbit (32 MB) SDRAM each → **64 MB total RAM** (consistent with `0x20000000` and stacks at `0x20800000`) |
| **U12** | `ISP1582BS` (Philips/NXP logo) | USB 2.0 High-Speed controller at `0x10000000` (EBI CS0, D14 register interface in MMIO) |
| **U13** | `XELTEK ELECTRONICS AE81`, `1407`, `ZA335453`, `CHINA` | Large custom-logic IC in **QFP-100** with Xeltek logo and custom part code (glue logic / EBI decoder / bus multiplexer — see §5); code `AE81` also appears on the older 5000E |
| **U14** | Xeltek 4-petal logo (same as U13) + **`AE8D1`** (`AE801`) | **SOIC-8 — programmer's own `AE801`** (ID/anti-clone microcontroller, physically connected to `AE81` U13 logic). **Remained on the board** — neither desoldered nor read in T48 |
| **U9** | **Fujitsu `MB85RC16`** | **16 Kbit (2 KB) I²C FRAM**, SOIC-8 near JP2; adjacent pull-ups **R14/R15 `103` (10 kΩ)** and capacitor C57 |
| **U10** | `HCT245` (74HCT245) | 8-bit bus transceiver |
| **U11** | TI `TLC7225C` (inverted marking) | 8-bit DAC — supply voltage channels V1..V4 (MMIO `0x30040008 + 2*ch`) |
| **U1** | `AMS1117` (SOT-223) | Linear voltage regulator |
| **U3** | RS-232 transceiver (SOIC-16) | Serial port near header J6 |
| **U8** | Adesto **`45DB161E`** (`SHD`) | **SPI boot flash** on SPI0 (`PA0`–`PA3`, CS `PA3`), 4096×528 B + 128 B OTP Security Register; holds the resident firmware verified in §1 |
| other | **CompactFlash** slot, RTC coin-cell holder, buzzer **SPK1** (`+`), headers `JP1`, `J2`, `J4`, `J5`, `J6` | Offline CF mode, SAM9G20 RTC, sound (`Buzzer_Beep` / `own_stack`) |

---

## 3. FRAM `MB85RC16` (U9) — all-zero T48 readout vs firmware behavior

### Readout file
- `sp611s_dump/MB85RC16.BIN`: **2,048 B** (correct size for 16 Kbit MB85RC16),
  SHA-256 **`e5a00aa9991ac8a5ee3109844d84a55583bd20572ad3ffcd42792f3c36b183ad`**.
- Contents: **100% `0x00` bytes** (no `0xFF` or other values).
- Chip was **read-only** in T48 (no erase performed), and it was **not** U14 (`AE801`).

### How resident SP611S accesses FRAM (evidence from Stage 2 decompilation)
- **Bus:** bit-banged I²C inside resident code on **PA23 = SDA** (mask `0x800000`) and
  **PA24 = SCL** (mask `0x1000000`) via PIOA registers:
  - `0xFFFFF410` (`PIO_OER` — drive output), `0xFFFFF414` (`PIO_ODR` — release pin to input),
    `0xFFFFF430` (`PIO_SODR` — drive high), `0xFFFFF434` (`PIO_CODR` — drive low),
    `0xFFFFF43C` (`PIO_PDSR` — pin state read).
  - *(Note on self-test docs: `SP6K_TEST_FPGA_ANALYSIS.md` lists PA20/PA23 for `TEST FRAM`
    in the `sp6k__st.usb` image. Resident code from SPI flash unambiguously toggles masks
    PA23 (`0x800000`) and PA24 (`0x1000000`); PA23 is common to both observations, which
    come from two different code images.)*
- **Protocol and functions (Stage 2 VA):**
  - `FUN_2000850c` — I²C START, `FUN_20008570` — I²C STOP,
  - `FUN_200085d4(byte)` — byte write (8 bits, 5 µs half-periods) + **ACK check** by
    releasing SDA to input and polling `PDSR & 0x800000` (up to 200 retries). Missing ACK
    → LCD message **`WRITE FR RAM ERROR!`** and buzzer,
  - `FUN_20008714(offset, value)` — single-byte write (`0xA0` write address, `offset`,
    `value`, STOP),
  - `FUN_20008744(buf)` — reads **16 bytes starting at address `0x00`**: `0xA0`, byte
    address `0x00`, repeated START, `0xA1` read with ACK between bytes and NACK/STOP after
    byte 16. Addressing (`0xA0` + address byte, A2..A0 used as upper block bits for 16 Kbit)
    is the same protocol T48 uses for `MB85RC16` — **24C16-compatible framing**.

### When firmware writes FRAM — and why all zeros are credible
Searching all callers of the FRAM write functions in the resident shows **only three call
sites**, **all belonging to standalone offline mode with a CompactFlash card**:

1. `UI_SelectProjectCF` (`0x200098e0`): initializes offsets **`0x00–0x0E` to `0x20` (ASCII
   space)** in a loop (`FUN_20008714(i, 0x20)`).
2. `UI_PinCheckReport` (`0x200088e4`): **Pass/Fail** counters as ASCII `'0'–'9'` (converts
   `' '` to `'0'`, increments digits with `'9'→'0'` carry), writes 15 bytes back to
   `0x00..0x0E`.
3. `UI_SettingOptionMenu` (`0x20008e2c`): writes the option byte at address **`0x0F`**
   (`FUN_20008714(0xf, value)`, menu options 0..6).

The 16-byte read (`FUN_20008744`) is also called from `UI_MainMenu` (`0x2000aa54`, offline
LCD menu). **During normal PC/USB operation (`USB_DispatchCommand`) firmware never writes
FRAM.**

Conclusion: **factory-fresh MB85RC16 is initialized to `0x00`** (unlike flash, FRAM is not
shipped erased to `0xFF`). If the unit never went through CF project initialization in
offline mode, the FRAM was never written and genuinely contains all zeros. Because the
firmware checks for I²C ACK and raises `WRITE FR RAM ERROR!` on its absence (and the
programmer boots normally without it), FRAM I²C communication on the board is working.

Optional T48 read/write verification test **with zero firmware impact**: write and read
back a single test byte (e.g. `0xA5`) at address **`0x0100`** — outside the entire
`0x00–0x0F` range used by Xeltek (restore `0x00` afterwards if desired).

---

## 4. What `AE801` is and how its protocol works in SP611S resident decompilation

### Physical background and public literature (`beketata`)
- `AE801` is an **8-pin ID / anti-clone microcontroller** with its own program and memory —
  **not a standard-protocol EEPROM/FRAM**.
- The system uses **two such chips on a shared serial bus**:
  1. **programmer's own `AE801` on the MPU board** — stores the **programmer model and
     serial number** (this is our **U14**, custom Xeltek marking `AE801`/`AE8D1`),
  2. **adapter's `AE801` inside DX/CX socket adapters** — stores the **adapter type**
     (e.g. `DX0001`) and **cycle counter / adapter "age"** (lifetime limiting).
- From `beketata`'s article (Habr 320870, SP6100 / CX/DX adapter teardown): pin 1 and 4 GND,
  pin 8 +5 V supply, pin 3 half-duplex UART data line (~10.5 kbaud), pin 7 active-high CS,
  pin 6 4 MHz clock when CS is high. The exchange consists of: **6 random bytes** from the
  chip → RSA responses → 4-byte challenge from the chip encrypted by the programmer
  (4 × 16-bit words = 8 B big-endian) → reverse challenge → packing ~11 bytes of info as
  1 bit (LSB) per byte into **88 bytes** with byte inversion according to marker LSB → final
  **133-byte** frame containing a **48-byte ID block**. On SP6100 the RSA modular
  exponentiation used small keys (modulus `2773`).

### Full implementation of this protocol in our SP611S resident decompilation
In SP611S the `AE801` protocol is **not** bit-banged as a plain 10.5 kbaud UART directly on
one pin — it runs through a **serial interface driven via the bus logic / `AE81`** (CPU
pins with a strobe clock and a READY handshake input). All addresses below are Stage 2 VAs
in SDRAM (`VA = 0x20000000 + (flash_offset − 0x1080)`).

#### A. USB commands and SDRAM buffers
In `USB_DispatchCommand` (`0x2000534C`):
- **`cmd 5`** (`case 5` → `USB_EP2_ReceiveBlock`): receives a buffer from the host into
  SDRAM at **`0x20040000`** (global pointer `DAT_20003e1c = 0x20040000`; host scripts send
  `0x1000` random/parameter bytes here). The protocol functions read this buffer as their
  source of control bytes and challenges.
- **`cmd 0x0a`** (`case 10`) → calls **`FUN_20003ff4(8)`**.
- **`cmd 0x14`** (`case 0x14`) → calls **`FUN_20003ff4(0x11)`**.
  The `param_1` argument (`8` or `0x11`) is written as a 16-bit word to MMIO register
  **`0x30040002`** for the duration of the session and **reset to `0` afterwards**. It acts
  as a mode/channel selector for the `AE801` interface — a natural explanation for two
  `AE801` chips sharing one serial bus (programmer's own vs socket adapter's chip).
- **`cmd 6`** (`case 6` → `USB_EP2_SendBlock`): sends the `0x20040000` buffer back to the
  host. Our earlier live scripts `tools/probe_hs_full.py` (and `probe_alg*.py`,
  `probe_stage2.py`) already executed this exact `cmd 5` (`0x1000` B at `0x20040000`) →
  `cmd 0x0a` → `cmd 6` (read `0x400` B from `0x20040000`) sequence on the real hardware.

#### B. Session initialization — `FUN_20003f4c`
- Configures GPIO pin descriptors via `FUN_200008ac(..., 1)` and auxiliary bus registers.
- Writes halfword **`0x00B9`** to **`0x30040004`** (`*(u16 *)(0x30040000 + 4) = 0xB9`).
- Configures **PLL B** in the `PMC` clock controller: `0xFFFFFC44 = 0x13`, bit `0x200` in
  `0xFFFFFC20`, and waits for `LOCKB` (`0x200`) in `PMC_SR` (`0xFFFFFC68`).

#### C. Physical GPIO pins and byte framing (verified from flash literal pools)
Pin descriptor structs have layout `{mask, port_base, ...}` — read directly from the flash
image at the literal pointers used by the functions (`FUN_200009b4` writes `SODR` at
`port+0x30`, i.e. pin = 1; `FUN_200009c0` writes `CODR` at `port+0x34`, i.e. pin = 0;
`FUN_200009cc` reads pin state):

| Signal | AT91SAM9G20 pin | Mask / port from flash literal | Role in transmission |
|---|---|---|---|
| **Clock / strobe** | **PB20** | `0x100000` on PIOB (`0xFFFFF600`) | Two clock pulses per data bit (`CODR`→`SODR`) |
| **CS / direction** | **PB21** | `0x200000` on PIOB | High while ARM transmits to chip, low during receive/idle |
| **TX data (ARM→chip)** | **PB25** | `0x2000000` on PIOB | Data bit output (`FUN_200039cc`) |
| **RX data (chip→ARM)** | **PB22** | `0x400000` on PIOB | Data bit input (`FUN_20003778`) |
| **READY / handshake** | **PC3** | `0x8` on PIOC (`0xFFFFF800`) | Ready input — after each clock step busy-waits `while (read(PC3) == 0)` |

**Byte frame:** **10 bits LSB-first** = 8 data bits + **parity bit** (mod-2 sum of data
bits) + **framing/stop bit = 1** (bit 9, mask `0x200`).
- Receive (`FUN_20003778`): initial sync on PB20/PC3 (bounded by timeout `0xA00001` loop
  count), samples 10 bits from PB22, checks `bit9 == 1` (`& 0x200`) and parity match.
  Parity/stop/timeout failure sets global session error flag **`*DAT_20003de0 = 1`**
  (and returns `0`).
- Transmit (`FUN_200039cc`): computes parity, sets bit 9 (`| 2` on high byte of frame
  word), drives bits on PB25 clocked by PB20 pulse pairs with PC3 ready waits.

#### D. Cryptographic exchange flow inside `FUN_20003ff4` (608 B)
1. **6 random bytes from the chip** — loop over indices `0x2a..0x2f` calling `FUN_20003778()`.
2. **Command/mode frame** — sends 4 bytes from the host buffer (`puVar2[0..3]`), followed by
   constant control bytes **`0x55`, `0x10`, `0x00`, `0x00`, `0x00`** and reads 1 byte.
3. **`FUN_20003e4c` — reverse challenge-response:**
   sends a marker and 4 data bytes (from array `DAT_200046b0`), receives **8 bytes** of the
   chip-encrypted response (4 × 16-bit words big-endian), **decrypts them on the ARM** via
   `FUN_20003e28` and compares word-by-word against the original 4 bytes. Also checks marker
   echo. Mismatch → error flag.
4. **`FUN_20003d18` — RSA encryption on the ARM side:**
   sends a marker byte, receives **4 bytes** from the chip, encrypts each with `FUN_20003cc4`
   returning `undefined2` (16-bit word), sends **8 bytes** back to the chip **high byte → low
   byte** per word, and finally verifies marker echo.
5. **RSA math — `FUN_20003c60(x, exp, mod)`:**
   performs modular exponentiation **`x^exp mod mod` in a loop** with result masked
   `& 0xFFFF` (modulo via division `divmod_u32_s2`). This explains why SP611S binaries do
   **not** contain the static 256-entry RSA table known from SP6100 — keys/modulus are
   parameterized and computed procedurally.
6. **Bit unpacking from 88 bytes — `FUN_20003b90(buf+0x30)`:**
   sends a marker byte (`bVar1`), receives **88 bytes (`0x58`)** into local `local_6c[88]`
   plus 1 trailing marker byte. It then assembles information bytes from only the
   **least significant bits (LSB)** of received bytes and applies **`~byte` (inversion)**
   whenever **`(bVar1 & 1) != 0`** — identical to step 6 in `beketata`'s description.
7. **Final information frame — 133 bytes (`0x85`):**
   receives **`0x40` (64) bytes** into the result buffer `DAT_20003dec` and continues
   reading up to index **`0x85` = 133 bytes** total into the `0x20040000` buffer (`puVar2`).
   Afterwards it clears mode register **`0x30040002 = 0`**, acknowledges interrupt status
   (`0xFFFFFC04 = 0x200`), and optionally populates status fields (on error writes code from
   `DAT_200046bc` to `DAT_20003dec + 0x3e`).

---

## 5. Are `AE81` / `AE801` used by the FPGA bitstream?

**No — decompilation shows a clear, complete separation between two independent mechanisms.**

### A. `.BIN` bitstreams from `USBLIB/` target only the Xilinx XC2S50E pin-driver FPGA
- The resident bitstream loader is **`FUN_200047c4`** (688 B, error string
  **`Config Error!   `**), called from USB **`cmd 2`** (`USB_DispatchCommand` case 2) and
  locally from CF offline mode via `FUN_20005670`.
- **Bitstream bytes come from the PC over USB** — the loop reads words from the ISP1582 data
  port (`0x1000001c` buffer length, `0x10000020` data, `0x1000002c` endpoint index = 4).
  Before downloading, firmware sends a library file request code on EP1 IN:
  `17` (`0x11` = `GENERAL_`), `18` (`0x12` = `GENERAL~`), or `19` (device-specific bitstream)
  — as seen in `FUN_20004a74` and `SOCKET_CkeckInsertIC` in `sded5`.
- **Confirmation from the flash dump:** the entire used AT45DB161 area holds only **53.3 KB**
  of ARM code (end at `0xD057`), whereas **one bitstream is 78,756 bytes**. There are no
  bitstreams in SPI flash — they are always supplied from `USBLIB/` on the PC side.
- **XC2S50E configuration pins (verified from flash descriptors):**
  - **PA13** (`0x2000` PIOA) — **PROGRAM**,
  - **PA14** (`0x4000` PIOA) — **DONE** (switched to input/read after transfer),
  - **PC6** (`0x40` PIOC) — **INIT** (initial busy-wait for state `1` and polled during data),
  - **PA7** (`0x80` PIOA) — **CCLK** (`0x80` written directly to `port+0x30` SODR and
    `port+0x34` CODR),
  - **PB6** (`0x40` PIOB) — **DIN** (`0x40` written to `port+0x30`/`+0x34` depending on bit),
  - plus **PB7** (`0x80` PIOB) configured at startup.
  Matches our earlier live findings (`docs/en/ANALYSIS.md` §10.1, `cmd 0x02` → `INIT=1 DONE=1`).
- Once configured, the ARM controls socket pins through the FPGA indexed registers:
  **`0x30000000` (channel index `0..143`) and `0x30000002` (mode `0`/`1`/`2` and bit-0 state
  readback)** — e.g. pin-contact test **`FUN_20004a74`** (USB `cmd 8`). For our own bitstream
  `OWN_FPGA_XC2S50E.BIN` we tested separate registers `0x30000010..16`.

### B. `AE81` (U13) and `AE801` (U14) operate independently of that bitstream
- **No bitstream is ever uploaded to `AE81` by ARM firmware.** `AE81` is fixed MPU board
  logic (glue CPLD — on the 5000E family the same `AE81` code was described as a probable
  OTP FPGA). It decodes the EBI address space and exposes bus windows shared by
  `loader.bin`, `resource180` base firmware and the resident:
  - `0x10080000`–`0x10080006`: **CompactFlash card port** (status in `+6`, masks `0xF800`,
    expected values `0x5800`/`0x5000` — refining the earlier generic description of
    `0x10080000` as a data FIFO; see also `SP6K_TEST_FPGA_ANALYSIS.md` CF port section),
  - `0x30040000`: LEDs/buzzer/flags (`REG_LEDS_BUZZER`), `0x30040002` — mode/session register
    also used in `AE801` transfer, `0x30040004` — LCD/DAC bus (also written with `0x00B9` at
    `AE801` interface init), `0x30040008+2*ch` — DAC channels,
  - `0x30080000`–`0x30080004`: power switch / pin-key matrix bank (`FUN_20006700`,
    `FUN_200067f0`, `FUN_2000688c`, `FUN_20006954`).
- **The `AE801` protocol never touches pin-driver registers `0x30000000/2`.** Throughout the
  entire `FUN_20003ff4` call graph (`FUN_20003778`, `FUN_200039cc`, `FUN_20003b90`,
  `FUN_20003d18`, `FUN_20003e4c`, `FUN_20003f4c`) communication runs exclusively on GPIO
  **PB20, PB21, PB22, PB25, PC3** and bus registers **`0x30040002` / `0x30040004`**.
- Since `AE801` (U14) is physically connected to the **`AE81`** (U13) logic, this logic
  block acts as the intermediary between the CPU bus/GPIO and `AE801` (clock
  synchronization, READY line on PC3, and channel selection via `0x30040002` for the two
  `AE801` chips on the shared serial bus).
- **Practical implications for `own_stack` and custom bitstreams:**
  - Replacing the XC2S50E bitstream (e.g. our `OWN_FPGA_XC2S50E.BIN` with `0x30000010..16`
    registers) **does not disturb `AE801` or FRAM** — ID/RSA exchanges work identically.
    Our earlier live test already ran the `cmd 5` → `cmd 0x0a` → `cmd 6` sequence after pin
    loading and before `loader.bin`/algorithm upload.
  - Before running a stock `.usb` algorithm or pin-contact test, the **stock XC2S50E
    bitstream must be loaded**, because algorithms drive the socket via `0x30000000/2` and
    fetch `GENERAL~`/`GENERAL_` bitstreams from the PC.
  - Two different kinds of "adapter error" are worth distinguishing: an **`AE801` ID
    protocol failure** (session error flag `*DAT_20003de0` in the resident, reported to
    the host after `cmd 0x0a`/`0x14`) versus an **algorithm contact/communication failure**
    (`_isAdapterError` in `SOCKET_CkeckInsertIC` / `FUN_20004a74`, shown as LCD
    `ADAPTER ERROR!` in offline mode or `ERROR CODE: ...` strings in the algorithm code).

---

## 6. Read-only SPI0 flash dumper (`own_stack`)

The SPI0 read path described above was implemented as a **read-only** extension of our custom
ARM stack (no vendor firmware or dumps are redistributed):

- `own_stack/fw/spi_probe.h` / `spi_probe.cpp` — passive snapshot of PIO/PMC/SPI registers
  (`spi_probe_snapshot`) and a generic SPI0 transaction (`spi_probe_xfer`) with CS driven
  open-drain on `PA3 (NPCS0)` plus safety checks (protected-pin list, abort if CS is held
  low externally). **No erase, program or write-enable opcodes are ever generated.**
- `own_stack/fw/proto.cpp` — USB `cmd 0x30`: subcmd `0` returns the passive snapshot,
  subcmd `1` performs a read-only prefix+read transaction and returns the bytes on EP2 IN.
  Coexists with the buzzer (`0x31`) and melody (`0x32`) commands.
- `tools/spi_flash_dump.py` — host dumper with a hard `READ_ONLY_OPCODES` whitelist
  (`0x9F`, `0x05`, `0x35`, `0xD7`, `0x03`, `0x0B`, `0xD2`), JEDEC probe across SPI0 CS
  candidates, full-chip `0x03` dump and per-page `0xD2` cross-verification.

Result on SP611S: JEDEC `1F 26 00 01 00 00 00 00`, status `0xD7 = 0xAC` (RDY, 16-Mbit
density, `PROTECT=0`, 528-byte pages), CS = `PA3`; the 2,162,688-byte dump matched the
independent T48 readout byte-for-byte (§1).
