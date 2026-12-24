# Analysis of `sp601SST.usb` (and other `Xeltek_test/` files) — FPGA control and calibration on SP611S

**Bilingual document: [English](SP601SST_FPGA_ANALYSIS.md) · [Polish](../ANALIZA_SP601SST_FPGA.md)**

Date: 2026-12-24. Static analysis (`.usb` decryption + ARM disassembly + `SP6100.EXE`, `device.wrz`/`mic.wls`,
`xsp611s.csv`) **and live tests on a real SP611S board** (results in section 6: `PinLogic`, `GND`, `PinDrv1–3` and
calibration voltage measurements taken with a multimeter).

## 1. Main finding: this is the correct self-test for SP611S

`sp601SST.usb` is **Xeltek's official hardware self-test algorithm for the SP611S** (unlike `sp6k__st.usb`, which is
for the 144-pin SP6100/SP6K chassis). Three independent places in our own `nsp61x_2026-01-29` package confirm it:

1. **Official supported-device list `xsp611s.csv`** contains exactly:
   `XELTEK,##################66666666666TST,`
   (plus `222…UP`, `333…MCU`, `SP5KTEST-LOG`, `SYSTEM-CLK-TEST`; it does **not** contain `111…TST` or `888…TST`).
2. **Record in `device.wrz` + `mic.wls`** (`category=4` MIC, offset `0xA373A0`) for `##################66666666666TST`:
   - tag `0x03` = `'06-SP601sTEST'`
   - tag `0x06` = **48 pins**
   - tag `0x09` (`.usb` algorithm) = **`SP601SST`** (the file from the download may be named lowercase `sp601SST.usb` — Windows matches case-insensitively)
   - tag `0x0e` (pin-driver `.BIN`) = **`general~`**
   - tag `0x1f` (default Auto sequence) = `'012'` → indices `0, 1, 2` (PinLogic, GND, PinDriver), unless edited in the GUI.
3. For comparison, **`xsp610p.csv`** (the SP610P model) lists **`##################88888888888TST`** = `08-SP600pTEST`
   → algorithm **`SP600PST`** — so the second new `.usb` file (`sp600PST.usb`) belongs to **SP610P**, not SP611S.

## 2. Files in `Xeltek_test/` and their public source

> **Source / download (vendor files, excluded from repo):** `Xeltek_test/` (with `PrgAdapterID.exe`, `sp601SST.usb`,
> `sp600PST.usb`, `sp6k__st.usb`) is covered by `.gitignore`. The files can be downloaded publicly from Xeltek at
> **<https://www.xeltek.com/software/dxwritingtool/>** — an open directory (DX Writing Tool / adapter utility), containing:
> `PrgAdapterID.exe` (~2.1 MB), `sp601SST.usb` (~42 K), `sp600PST.usb` (~39 K), `sp6k__st.usb` (~44 K),
> `sp5k__st.usb` (~39 K) and `sp5k__sn.usb` (~38 K, an extra file not present locally in `Xeltek_test/`).

| File | Size | `.usb` header | XOR key | Target model |
|---|---|---|---|---|
| **`sp601SST.usb`** | **43,072 B** | `4e6822c74f06383e` | `54b8e60e803ac466` | **SP611S** (48-pin, entry `666…TST`) |
| `sp600PST.usb` | 39,644 B | `6f102d6f44604bd9` | `742b5db4e2c468f7` | **SP610P** (48-pin, entry `888…TST`) |
| `sp6k__st.usb` | 45,564 B | `3282084d01f355c5` | `c270485714fb22ce` | SP6100 / SP6K 144-pin (`111…TST`) |
| `PrgAdapterID.exe` | 2,199,552 B | Windows MFC application ("Adapter ID") | — | adapter ID test (DX0001 / AE80) + pin contact |

SHA-256:
- `sp601SST.usb`: `1c395a57a6c1958d2403d1ad52c80e8c7fc26ca8796184b4aad1847e08d8a055`
- decrypted ARM image (43,056 B = `0xA830` B, based at `0x20000000`): `a715d0ad4ea75f845c8f1e5bd74774d58983f2e40c479bfce548272299707b83`
- `sp600PST.usb`: `4bbc07e423a3b7476c1d871887498434c582864a9caf59a14c0f9cfff68d4473` (39,628 B image, SHA-256 `f94d68519aab93320a0124981891fa590a9b2ba646a0c70a195e43aacc3b3312`)

Decryption uses the standard `tools/usb_algo.py` (XOR region from `0x110`, 0x250 blocks of 16 B every 32 B):
`python3 tools/usb_algo.py decrypt sp601SST.usb sp601SST.dec.bin`.
Decrypted images are derived vendor firmware and are **not committed** (`.gitignore`).

In brief, the other two files:
- `sp600PST`: 8 functions (`TEST PinLogic`, `TEST GND`, `TEST PinDriver`, `TEST PinDrv1`, `TEST PinDrv2`, `Calibrate`,
  `Calibrate1`, `Calibrate2`, procedure letters `ooooooopro`), only 2 supply rails V1/V2 (no `PinDrv3`); voltage strings
  `12V(V1) : Pin1`, `5V(V2) : Pin48`, `GND : Pin24` and `5V(V1) : Pin1`, `1.8V(V2) : Pin48` — SP600P/SP610P has a simpler
  power architecture than SP601S/SP611S.
- `PrgAdapterID.exe`: **Adapter ID** tool (HASP/dongle strings), loads `\bin\loader.bin`, `\bin\initbin.bin` (also
  embeds an ARM image in `.data` with strings `Pin Check Error!`, `Config Error!`), pin-drivers `GENERAL~` and
  `GENERAL_`, adapter identifiers `DX0001`, `AE80DISP`, `AE80_N`, `AE80_N(ADP_BOARD`. It identifies / pin-checks
  **socket adapters**, not the programmer board self-test `SP601sTEST`.

## 3. `sp601SST.usb` functions and USB protocol

USB dispatcher: **`0x2000884C`** (`main` `0x200024F4` → `0x2000884C`), `CMD_PROG` buffer at **`0x2000AF64`** on
**EP1 OUT (`0x01`)**:
`u16 Cmd` (+0), `u16 ProgProcNum` (+2), `u32 BaseAddr` (+4), `u32 Size` (+8).
- 64 B status replies on **EP1 IN (`0x81`)** via `0x200065C0` (`u16[0]` = 3 OK / 4 error / `0xFF04`).
- Block data and the feature list go to **EP2 IN (`0x82`)** in 512 B packets (`0x2000767C`).
- Supported `Cmd`: `1` (run procedure → `0x200083F8`), `2` (upload `.BIN` bitstream → `0x20007B68`), `3`/`4`,
  `5`/`6` (RAM block R/W at `BaseAddr`/`Size`), `7` (status from `chipInSocket+0x6C`), `8` (`SOCKET_CkeckInsertIC` →
  `0x20007E4C`), `0x0B`/`0x0C` (`chipInSocket` parameter block; `cmd 0x0b` sets `BaseAddr` to `chipInSocket`),
  `0x0D` (code download + jump), `0x0E`, `0x0F` (15 → feature list on EP2 IN, `0x20007744`), `0x12`, `0x14`, `0x4F` (79),
  `0x88` (136 → adapter check + `SOCKET_CkeckInsertIC`).

### The 13 functions (names `0x2000A3C8`, handlers `0x2000A418`)

`cmd 0x0f` response with `Size=0x200` (512 B on EP2 IN):
`TEST PinLogic\0TEST GND\0TEST PinDriver\0TEST PinDrv1\0TEST PinDrv2\0TEST PinDrv3\0Calibrate\0Calibrate2\0Cf Write\0Cf Verify\0Cf Read\0TEST FRAM\0TEST_TYPE\0$\0oooooooopvrorpr\0$\0` (plus uninitialized stack tail).

| Index | Name | Handler (`0x…`) | Notes |
|---|---|---|---|
| 0 | `TEST PinLogic` | `2000060C` | Fetches `GENERAL_.BIN` (code 17), then `GENERAL~.BIN` (code 18); logic/short tests; reports `index+1` as pin number |
| 1 | `TEST GND` | `20000CA0` | `Gnd Test:` — fetches `GENERAL~.BIN` (code 18), pin + switch matrix (GND) test |
| 2 | `TEST PinDriver` | `20001708` | 3 passes of worker `0x200010F0` for `mode = 0, 1, 2` (V1, V2, V3) |
| 3 | `TEST PinDrv1` | `2000160C` | `PinDriver V1 Test:` → `0x200010F0(0)` |
| 4 | `TEST PinDrv2` | `20001660` | `PinDriver V2 Test:` → `0x200010F0(1)` |
| 5 | `TEST PinDrv3` | `200016B4` | `PinDriver V3 Test:` → `0x200010F0(2)` |
| 6 | `Calibrate` | `20001778` | **12 V on Pin 1**, **5 V on Pin 25**, **5 V on Pin 48**, **Pin 24 = GND**; ~500 progress steps |
| 7 | `Calibrate2` | `200018F4` | **12 V on Pin 1**, **3.3 V on Pin 25**, **1.8 V on Pin 48**, **Pin 24 = GND** |
| 8–10 | `Cf Write` / `Cf Verify` / `Cf Read` | `200001D4` / `200004AC` / `20000300` | CompactFlash card (`0x10080000`); normally omitted from Auto |
| 11 | `TEST FRAM` | `20001D98` | FRAM via bit-banged I²C (PIOA) |
| 12 | `TEST_TYPE` | `20001FEC` | Programmer type detection / test |

### Running via `cmd 1` (`0x200083F8`)

- At entry it sets V4 (I/O driver supply voltage) via `POWER_SetVCCs(3, x)` (`0x20002D60`):
  `x = chipInSocket[0x1C]*5 + 2` if `chipInSocket[0x1C] != 0`, else **`170` (`0xAA`)**.
- `ProgProcNum` `0..12` runs a single handler from `0x2000A418`. The code checks `< 16`, but entries 13–15 are not
  handlers — **use only `0..12`**.
- `ProgProcNum` = `0xFF` runs the Auto sequence from bytes **`chipInSocket[0x5C + i]`** (`i=0..15`, indices `<16`).
- After each test it checks bit 7 of `ldrh` from **`0x30040000`** (`0x20008744`); if 0 it reports `Over Currrent!!!`.
- **Automatic cleanup at the end of every `cmd 1`** (`0x2000878C..0x200087BC`): clears matrix chains (`0x20002C70`),
  **sets V1, V2, V3 DAC codes to 0 (off)** and returns V4 to idle **70**. This happens autonomously in firmware on the ARM.

### EP1 IN reporting (`0x20003A7C(value)`)

Sends a 64 B status packet on EP1 IN with `u16` at offset 0 = `9`. See section 6.1 for the live-verified field layout
(text at `0x10` for `w1 & 0x40`, 8 pin bytes at `0x10` for `w1 & 0x80`, and heartbeat/progress counter `w2` otherwise).

## 4. FPGA control (XC2S50E) — exact addresses and procedures

### 4.1. Pin-driver interface (`GENERAL~` / `GENERAL_`) — identical to SP611S stock

All accesses are 16-bit (`strh`/`ldrh`):
- **`0x30000000`** (`strh`) = pin-driver channel index,
- **`0x30000002`** (`strh`) = channel mode: **`0`** = drive low (0), **`1`** = drive high (1), **`2`** = input with pull-up
  (pull-up in `GENERAL~`, pull-down in `GENERAL_`); **read `ldrh` & `1`** = logic level from the pin comparator.

Helpers in the image:
- `fpga_set_pin` = **`0x200032DC(pin, state)`**
- `fpga_get_pin` = **`0x200032F0(pin)`** → returns bit 0
- `fpga_set_input` = **`0x2000335C(pin)`** (state = 2)

Loop ranges:
- setup passes often sweep indices `0..143` (`0x90`) setting state 2 or 0 via `0x30000000` (only `0..47` connect to the SP611S socket),
- **measurements, masks and error lists iterate over the 48 pins `0..47` (`0x30`)**, reporting pin number as `index + 1` (`1..48`).

Note on index↔DIP mapping on SP611S: in our earlier live `own_stack` + `GENERAL~.BIN` measurement, channel/index
`24..47` read physical DIP pins `48..25` (`dip_pin = 72 - index` for index 24..47, see
`own_stack/fpga/pinout/stock_general_channel_map.csv`). `sp601SST` reports `index+1`. Set/read on a given channel index
is self-consistent, but if a fault is reported for pins 25..48, cross-check the reported number with that map.

PinDriver worker (`0x200010F0(mode)`):
- fetches `GENERAL_.BIN` (code 17), sets all channels to state 2,
- sets DAC channel `ch = mode` (0, 1 or 2) to code `50`,
- for enabled pins `0..47` drives external matrix switch (`0x20002FA0(pin, 0)`), reads `fpga_get_pin(pin)` (`0x200032F0`)
  and checks transitions `0/1`; for `mode = 2` (V3) skips specific indices excluded from the test table.

### 4.2. Bitstream — fetching from host and bit-banging

- `req_libfile` = **`0x20003C18(code)`**: sends a 64 B packet on **EP1 IN** with `u16` at byte offset 0 = `code` (**17** or **18**;
  byte offset 2 = `0`) via `0x200065C0`, then **immediately** calls `0x20007B68` (`USB_LibFile_Receive`), waiting for
  **raw bitstream bytes on EP2 OUT without a `cmd 2` header**.
- Codes verified directly in Windows `SP6100.EXE` (`FUN_004275F0` @ `0x004275F0`):
  - **17 (`0x11`)** → **`GENERAL_.BIN`** (`0x42764C`, push `"GENERAL_"`),
  - **18 (`0x12`)** → **`GENERAL~.BIN`** (`0x427662`, push `"GENERAL~"`),
  - both sent by `FUN_004274C2` over EP2 (`PIPE00`) in **two raw chunks of `0xC000` + `0x73A4` B** (total `0x133A4` = 78,756 B, no `cmd 2` header),
  - codes `30..33` fetch bitstreams from `.wls` tags `0x0F` / `0x21` / `0x22` / `0x23` with fallback to `GENERAL~`.
- `GENERAL~.BIN` and `GENERAL_.BIN` differ by only **183 bytes** (pull-up vs pull-down config) — channel mapping is identical.
- Bit-bang XC2S50E pinout (`0x20007B68`): **PA13** PROGRAM, **PA14** DONE, **PC6** INIT, **PA7** CCLK, **PB6** DIN (plus PB7);
  16-bit words read from ISP1582 data port (`0x10000020`, endpoint index 4 = EP2 OUT), shifted LSB-first (i.e. raw `.BIN`
  file bytes shifted byte-bit-mirrored LSB-first — identical to `own_stack`); 2 extra CCLK pulses at the end; checks `INIT`
  (on failure prints `Config Error!` and spins forever — host must supply bitstreams on request to avoid this).

### 4.3. Voltages, DAC and switch matrix (48-pin SP601S/SP611S board)

- DAC (`POWER_SetVCCs` = `0x20002D60`): writes byte to `0x30040004` and to channel register **`0x30040008 + 2*ch`** (`ch = 0..3`),
  toggling pins **PA16, PA17, PB25** (shared DAC/LCD bus, same as `sded5-algo`).
  Code-to-voltage relationship inferred from parameters and live measurements:
  - **V1 (`ch0`)**: `V1 ≈ code/10` V (no `+7` added) → `code=120` gives **12 V**.
  - **V2 (`ch1`) and V3 (`ch2`)**: firmware adds **`+7`** to the byte written to the DAC. With `code=50` raw code is 57 (≈5 V);
    with `code=33` raw is 40; with `code=18` raw is 25.
  - **V4 (`ch3`)**: I/O driver supply (code limit `0xC6`=198); idle = **70** (`0x46`), during `cmd 1` default **170** (`0xAA`).
- Switch matrix:
  - `0x20002DFC` shifts **48 bytes** of array `byte_2000AA5E[47..0]` to **`0x30080004`** (bit 23 selects **Pin 24 = GND**),
  - `0x20002FA0(pos, val)` sets/clears a bit in chains **`0x30080000`**, **`0x30080002`** and strobes **`0x30040002`** (`7`→`0` or `4`→`0`).

Calibration pin assignments (confirmed live):
- `Calibrate`: Pin 1 = **12 V** (V1 ch0 code 120), Pin 25 = **5 V** (V2 ch1 code 50 → raw 57), Pin 48 = **5 V** (V3 ch2 code 50 → raw 57), Pin 24 = GND.
- `Calibrate2`: Pin 1 = **12 V** (ch0 120), Pin 25 = **3.3 V** (ch1 code 33 → raw 40), Pin 48 = **1.8 V** (ch2 code 18 → raw 25), Pin 24 = GND.

**Host requirement:** after setting DAC codes both handlers run a **500-iteration loop with ~60 ms delay and a progress
packet `0x20003A7C(i)` on EP1 IN** (`0x20001888..0x200018B4`) — holding voltages on pins for **~30.4 s** and emitting ~500
64 B packets. A custom host **must keep reading EP1 IN** during that window or the endpoint FIFO fills and firmware stalls.

## 5. How to run on SP611S (procedure verified live 2026-12-24)

**A. Via Windows `SP6100.EXE`:** copy `sp601SST.usb` (as `SP601SST.usb`) into the algorithm directory, select manufacturer
`XELTEK`, device `##################66666666666TST` (`06-SP601sTEST`), insert DX0001 (ZIF48) adapter with no chip, run Auto.

**B. Via custom Linux host (PyUSB) — used and tested in this repo (`tools/sp601sst_selftest.py`):**
1. Clean power cycle first (Rigol CH2 OFF ≥2.5 s with current ≤0.02 A → ON). Required between `.usb` runs.
2. Ensure USB High-Speed (`dev.speed == 3`) and local access on the test host (on Pi: unbind `usbip-host`; on zimaboard
   temporarily stop `usbgw-autoatach.timer` so it doesn't import the device over USB/IP mid-test). Use `sudo` for USB access.
3. Upload `loader.bin` → `cmd 0x0d` @ `0x20200000` (zero-padded to `0xf800`); expect 64 B status `03` on EP1 IN.
4. Upload decrypted `sp601SST.dec.bin` (zero-padded to `0x2fa00`) → `cmd 0x0d` @ `0x20000000` (3 × `0xfe00` on EP2 OUT); status `03`.
   Note: starting the image runs its init (V4 DAC=70 and matrix clear on `0x30080000..`).
5. `cmd 0x0f`: `EP1 OUT` `struct.pack("<HHII", 0x0f, 0, 0x2000, 0x200)` → 512 B feature list on EP2 IN + status on EP1 IN.
6. `cmd 0x0b`: send a `0x29c`-byte parameter block (zeroed block works for single-function `cmd 1` with `ProgProcNum` 0..12).
7. Run `cmd 1` on EP1 OUT: `struct.pack("<HHII", 1, idx, 0, 0)` (`idx` 0..12; avoid 13..15 and `0xff`). Read **EP1 IN (64 B)** loop:
   - `u16[0] == 17` → write raw `GENERAL_.BIN` (78,756 B, 512 B chunks) to **EP2 OUT**;
   - `u16[0] == 18` → write raw `GENERAL~.BIN` (78,756 B) to **EP2 OUT**;
   - `u16[0] == 9` → log text (`w1 & 0x40`) or faulty pin list (`w1 & 0x80`), count heartbeats;
   - other `w0` with low byte `3`/`4` → final status packet, step complete.

## 6. Live tests on SP611S (2026-12-24) — executed and verified

Run on a real **SP611S** (USB High-Speed `speed=3`, `bcdUSB=0x0200`) from Linux Pi (`usb-gateway`) via PyUSB using
**`tools/sp601sst_selftest.py`**. Socket ZIF-48 **empty** (no resistors, no chips). `chipInSocket` sent via `cmd 0x0b`
as an all-zero `0x29c` byte block.

Operational lessons learned live:
- Pi's udev rule auto-binds the programmer to `usbip-host`, and `usbgw-autoatach.timer` on zimaboard immediately imports
  it over USB/IP. For local PyUSB tests on Pi: (1) detach on zimaboard (`usbgw detach`), (2) temporarily stop
  `usbgw-autoatach.timer` on zimaboard, (3) `sudo usbip unbind -b 1-1.3` on Pi (`driver=none`, `speed=480`). All services
  were restored after the session.
- Full `loader.bin` + `sp601SST` upload requires a **fresh power state**. Sending `cmd 0x0d` with `loader.bin` while a
  `.usb` image is already running triggers a direct jump without a status handshake the host expects (EP1 IN timeout).
  A CH2 power cycle (OFF ≥2.5 s, I ≤ 20 mA → ON) reliably restores clean boot and High-Speed (~0.178 A idle current at 11.99 V).

### 6.1. EP1 IN reporting packet format (64 B) — verified from live logs

Halfwords `w0` (byte 0), `w1` (byte 2), `w2` (byte 4):
- `w0 = 17` or `18`: bitstream request (handled as above; firmware configures FPGA in ~1.56 s and continues the test).
- `w0 = 9`:
  - `w1 & 0x40` (e.g. `0x57`): **text message** — **24 ASCII chars at byte offset `0x10`** (up to first NUL);
  - `w1 & 0x80` (e.g. `0x97`): **faulty pin list** — non-zero pin number bytes at offsets **`0x10..0x17`** (up to 8 per packet);
  - otherwise (`w1 = 0x17`): **heartbeat / progress packet** — `w2` is a loop counter (e.g. `0..47` in `TEST GND` or
    `60..155` in `TEST PinLogic`), **not** a list of faulty pins!

### 6.2. Logic and pin-driver test results

| Test (`cmd 1`, `ProgProcNum`) | Final status (`w0`) | Faulty-pin list packets (`w1 & 0x80`) | Result |
|---|---|---|---|
| `0` — `TEST PinLogic` | `3` (OK), ~3.2 s, 2 bitstream reloads (`17` and `18`) | **0** (no Constant High/Low messages) | **PASS** |
| `1` — `TEST GND` | `3` (OK), ~1.8 s, bitstream `18` (`GENERAL~.BIN`) | **0** | **PASS** |
| `3` — `TEST PinDrv1` | `3` (OK), ~1.6 s, bitstream `17` (`GENERAL_.BIN`), 48 heartbeats (1 per pin 0..47) | **0** | **PASS** |
| `4` — `TEST PinDrv2` | `3` (OK), ~1.6 s, 48 heartbeats | **0** | **PASS** |
| `5` — `TEST PinDrv3` | `3` (OK), ~1.6 s, 48 heartbeats | **0** | **PASS** |

### 6.3. Voltage calibration measured by Sanwa PC7000 multimeter (DIP-48 socket, relative to Pin 24 GND)

**Instrument:** **Sanwa PC7000** digital multimeter (True RMS, basic DCV accuracy **±(0.03% + 2 digits)**, input
impedance **10 MΩ**, high-resolution DCV ranges down to 0.01 mV). At 1.8–12 V the meter's own error is only a few to
a dozen millivolts, and the 10 MΩ input impedance imposes negligible loading on the regulators — so the observed
~0.5 V shifts in `Calibrate2` are real circuit output offsets, not measurement uncertainty.

- **`Calibrate` (`idx=6`, stock image):** voltage window lasts **30.4 s** (500 steps `0..499` every ~60 ms), followed by
  firmware automatically switching V1–V3 off (`DAC=0`), restoring V4=70, and returning status `3`. Run 8× in a loop.
  Measured: **Pin 1 = 12 V**, **Pin 25 = 5.1 V**, **Pin 48 = 5.1 V**, **Pin 24 = GND** → **all within ±0.2 V (PASS)**.
- **`Calibrate2` (`idx=7`, stock image with `+7` in `POWER_SetVCCs`):** raw DAC codes written to ch1/ch2 are `33+7=40` and
  `18+7=25`. Measured: **Pin 1 = 12 V**, **Pin 25 = 3.78 V** (target 3.3 V), **Pin 48 = 2.3 V** (target 1.8 V), **Pin 24 = GND** →
  both low rails measured ~**+0.5 V above target** (outside ±0.2 V), while V1 and V2/V3 at the 5 V stage were correct.
- **Explanation experiment (RAM-only image, flash untouched):** patched `0x20002DB0` from `add r0, r4, #7` (`0xE2840007`)
  to `mov r0, r4` (`0xE1A00004`), removing the `+7` for ch1/ch2 (raw DAC codes **33** and **18**). Measured:
  **Pin 1 = 12.023 V**, **Pin 25 = 3.12 V** (inside the 3.3 V ± 0.2 V tolerance!), **Pin 48 = 2.06 V** (~+0.26 V from 1.8 V),
  **Pin 24 = GND**.
  - Conclusion: **the V1/V2/V3 regulators and DAC path work correctly** — lowering codes from 40/25 to 33/18 lowered the
    outputs by ~0.66 V and ~0.24 V as expected. The offset on the low-voltage stage comes from DAC code scaling/offset on
    this measurement node (likely related to DAC calibration values normally loaded from EEPROM/FRAM by the base
    `resource180` firmware or `TestSP`, which we bypassed by jumping straight from boot to `sp601SST`), not from damaged
    regulators. Not relevant to FPGA or pin-driver health.

All post-session hardware state: Rigol CH1/CH2/CH3 OFF (0 V / 0 A, CH2 settings 12 V / 1 A unchanged), programmer powered
off, `rigol-overlay.service` (Pi) and `usbgw-autoatach.timer` (zimaboard) active.
