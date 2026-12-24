# Potential SP611S functionality extensions — FPGA, power control, glitching and other directions

**Bilingual document: [English](SP611S_EXTENSION_ANALYSIS.md) · [Polish](../MOZLIWOSCI_ROZSZERZENIA_SP611S.md)**

Analysis date: **2026-12-24** — feasibility analysis grounded in our own live measurements on SP611S
(48 socket balls pinout, `GENERAL~` channel map, DAC voltage measurements with a Sanwa PC7000 multimeter,
working 20×4 LCD driver) and in **practical ISE 10.1 builds** (`xst → ngdbuild → map → par → trce → bitgen`)
for the target **Xilinx XC2S50E-6FT256** FPGA. This is a feasibility study — **evaluation bitstreams were not
loaded onto live hardware**, and no target chips were fault-injected.

## 1. Goal and overall verdict

The idea is to use the **Xeltek SP611S** programmer (XC2S50E FPGA + DAC V1–V4 power rails + analog switch matrix +
ZIF-48 socket lines + ARM AT91SAM9G20 CPU + 20×4 LCD + High-Speed USB) not just as a programmer, but as a
versatile measurement tool — in particular for **fault injection (voltage and clock glitching)** when studying
read-out protection of chips.

**Overall assessment:**
- **An FPGA bitstream for precise time-domain control (pulses, delays, sweep, trigger, clock gating) is feasible
  with ample resource margin** — verified by building a test core all the way to a `.bin` file of exactly
  **78,756 B** and meeting timing at a 100 MHz internal clock.
- **The bitstream alone cannot create a fast VDD drop:** the built-in SP611S DAC + regulators + switch matrix are
  driven by software from the CPU (micro-/milliseconds) and filtered by capacitors. They are suitable for
  **static voltage setup** and **power cycling between attempts**, but an effective voltage glitch of tens to
  hundreds of nanoseconds requires an **external crowbar circuit (fast MOSFET + gate driver)** driven by an FPGA
  output pin, on an isolated local supply for the target chip.
- **SP611S has an FPGA input clock constraint:** in Spartan-IIE global clock buffers require GCLKIOB pins, and the
  GCLKIOB pins are **not wired to the ZIF-48 socket** (one of them is the CPU `NWE` strobe). This must be resolved
  either by probing the board pins (`T8/T9/C8` — do they have an onboard oscillator?) or via an architecture using
  local/ring clocking or delay lines.

## 2. Foundation already verified live on SP611S

1. **All 48 ZIF-48 lines connect directly to independent IOBs of the XC2S50E** (48-ball map in
   `own_stack/fpga/pinout/sp611s_socket_pinmap.csv`, DIP-pin↔ball mapping verified with a probe). Our custom
   `xeltek_test48.BIN` passed a live **48/48 line** test as full `IOBUF`s with independent output values,
   tri-state enable (Hi-Z) and pad readback.
   - With our own bitstream **we are not tied to the stock `GENERAL~` channel order** (where channels CH24..CH47
     map to DIP pins 48..25 in reverse) — in UCF we assign functions directly to the exact FT256 balls of the
     desired DIP pins.
2. **CPU ↔ FPGA bus (EBI CS2, 16-bit `strh`/`ldrh` at `0x30000000`):**
   - FPGA pins: `A_i[6:1]`, `D_io[15:0]`, `NRD_i_n`, `NWE_i_n` (`B8` — physically a GCLKIOB!), `NCS2_RD_i_n`.
   - Custom writable registers must avoid addresses where the FPGA sees CPU writes to the D14 USB controller
     (`A_i ∈ {12,13,14,16,22}`, covering `INT 0x18`, `BUFLEN 0x1C`, `DATA 0x20`, `EPINDEX 0x2C`, plus the wider D14
     register window `0x00–0x2C`). In our live `xeltek_test48` and `own_stack` tests, proven safe write addresses
     are e.g. `A_i = {8, 9, 10, 11, 15, 17, 18, 19}` (bytes `0x10, 0x12, 0x14, 0x16, 0x1E, 0x22, 0x24, 0x26`), and
     read-only addresses also include `A_i = 21, 23, 24` (`0x2A, 0x2E, 0x30`).
   - Updating parameters from the CPU over EBI (a few words) takes tens of µs, but **the actual timing sequence
     must execute in FPGA hardware** — software delays via USB are far too slow and jittery.
3. **Volatile bitstream loading:** via `cmd 2` or direct bit-bang from ARM inside an `.usb` image (PA7 CCLK, PB6 DIN,
   PA13 PROGRAM, PA14 DONE, PC6 INIT, 78,756 B, byte-bit-mirrored sent LSB-first).
   - Measured configuration time: ~**1.5–1.6 s** per full bitstream (observed in both `sp601SST` and `own_stack`).
   - Zero SPI flash wear and **dynamic switching between bitstreams** depending on the operating mode
     (e.g. pin-driver mode / logic-analyzer mode / glitch engine mode).
4. **Power rails and DAC (live Sanwa PC7000 measurements):**
   - DAC/LCD shared bus port: **`0x30040004`** (`strh`), DAC channels: **`0x30040008 + 2*ch`** (`ch=0..3`: V1, V2, V3, V4),
     strobe control via `PA16` (E), `PA17` (RW), `PB25` (D7_Z). In `POWER_SetVCCs` firmware adds `+7` to the code for
     channels 1 and 2; limits `0xA3` (163) for ch 0..2 and `0xC6` (198) for ch 3.
   - Analog switch matrix: bit-serial ports `0x30080000`, `0x30080002`, `0x30080004` and latch strobe `0x30040002`
     (`7`/`4` → `0`).
   - Empirically measured pairs (raw DAC code written → measured voltage on the socket pin, Sanwa PC7000):

     | Rail | Socket pin (DAC channel) | Raw DAC code | Measured voltage (Sanwa PC7000) | Measurement conditions |
     |---|---|---|---|---|
     | V1 (`ch0`) | Pin 1 | 120 | **12.0 V** (in `Calibrate`, V1 has no `+7`) and **12.023 V** (in the RAM-only test) | `Calibrate` / RAM variant |
     | V2 (`ch1`) | Pin 25 | 57 (input code 50 + 7) | **5.1 V** | stock `Calibrate` |
     | V2 (`ch1`) | Pin 25 | 40 (code 33 + 7) | **3.78 V** | stock `Calibrate2` |
     | V2 (`ch1`) | Pin 25 | 33 (no `+7`) | **3.12 V** | RAM-only experiment without `+7` |
     | V3 (`ch2`) | Pin 48 | 57 (code 50 + 7) | **5.1 V** | stock `Calibrate` |
     | V3 (`ch2`) | Pin 48 | 25 (code 18 + 7) | **2.3 V** | stock `Calibrate2` |
     | V3 (`ch2`) | Pin 48 | 18 (no `+7`) | **2.06 V** | RAM-only experiment without `+7` |

   - Conclusion: regulators and DAC work and respond linearly to codes (~0.09–0.1 V per code scale), but need a
     static calibration curve per channel (best measured with a reference multimeter/ADC).
   - The V4 rail supplies the output stage of the pin drivers (idle code 70 in `sp601SST`, 170 during tests).
   - `0x30040000` (LED/buzzer write, bit 7 on read used as current status flag) and `0x30040004` (shared with LCD!) —
     writing LCD concurrently with DAC updates requires software serialization.
   - More detail in [SP601SST_FPGA_ANALYSIS.md](SP601SST_FPGA_ANALYSIS.md).
5. **Custom RAM-loaded ARM firmware (`own_stack`) and physical 20×4 LCD:**
   - Bare-metal C++ (`arm-none-eabi-g++ 14.2.1`) linked at `0x20000000`, High-Speed USB (`6022:5000`) to host, direct
     local EBI CS2 register access from ARM.
   - Working LCD driver on `0x30040004` — **confirmed on the physical LCD both by photo and visually by the user**
     (see [LCD.md](LCD.md)). It can show sweep progress, current `delay`/`width`, attempt and hit counts, and run
     autonomously even if the PC host is unplugged.

## 3. Hard XC2S50E resources and ISE 10.1 evaluation results

### 3.1. Device resources (from ISE 10.1 reports for `xc2s50e-6ft256`)

| Resource | Count / capacity | Source |
|---|---|---|
| Slices | **768** | `map` (`out of 768`) |
| 4-input LUTs / flip-flops | **1,536 LUT / 1,536 FF** | `map` |
| Distributed LUT RAM | built as 32×1 RAMs (2 LUTs per 32×1) | `map` (`Number used for 32x1 RAMs`) |
| Block RAMs | **8 blocks `RAMB4`** (4 Kibit each = 512 B at 8-bit width; total **32 Kibit = 4 KiB**) | test build with `RAMB4_S8`: `map` `Number of Block RAMs: 1 out of 8` |
| Bonded IOBs (FT256 package) | **178** | `map` |
| Global clock networks GCLK | **4** | `map` (`Number of GCLKs: ... out of 4`) |
| GCLKIOB pins (package clock pads) | **4**: `T9` (GCLKPAD0), `T8` (GCLKPAD1), `B8` (GCLKPAD2), `C8` (GCLKPAD3) | `partgen` → `xc2s50eft256.pkg` + `map` checks |
| DLL blocks (`CLKDLL` / `CLKDLLE`) | **4** | `map` (`Number of DLLs: 1 out of 4`) — the `DCM` primitive does **not** exist for `spartan2e` |

Clock-related architectural constraints:
- On Spartan-IIE use **`CLKDLL` or `CLKDLLE`** (outputs `CLK0`, `CLK2X` frequency-doubling output, `CLKDV` divider
  e.g. 2.0, `CLK90/180/270`); there is **no** `CLKFX` fractional frequency synthesizer (that arrived with `DCM`
  on Spartan-3/Virtex-II). Instantiating `DCM` fails in `ngdbuild` with
  `Symbol 'DCM' is not supported in target 'spartan2e'`.
- Hardware rule enforced by `map` (`MapLib:93`): **every input-pad `IBUFG` and `BUFGP` must be placed on a physical
  `GCLKIOB` site** — driving an ordinary ZIF socket pin into an FSM clock without disabling global clock buffer
  insertion causes a `map` error.

### 3.2. Mapping GCLKIOB pins to the SP611S board

Cross-check of the 4 GCLKIOB pins against the 48 socket balls and the CPU bus UCF:

| GCLKIOB pin (FT256) | FPGA role | Wired to ZIF-48? | What we know on SP611S PCB |
|---|---|---|---|
| `T9` | GCLKPAD0 | **No** | Unknown (did not appear in the BIAS-probed socket balls — likely NC, pulled, or an onboard oscillator) |
| `T8` | GCLKPAD1 | **No** | Unknown (as above) |
| `B8` | GCLKPAD2 | **No** | **Wired to CPU `NWE_i_n`** — an EBI CPU write strobe, not a periodic clock (bursty; unsuitable as a `CLKIN` for a DLL) |
| `C8` | GCLKPAD3 | **No** | Unknown (as `T9`/`T8`) |

### 3.3. Evaluation glitch engine — measured build and timing results

Built in ISE 10.1 (scratch files locally in `/tmp/opencode/glitch_eval`, outside the repo):

**Variant `glitch_clkb` — clock from GCLKIOB pin (`T9`) via `IBUFG` + `CLKDLL` (`CLK2X`) + `BUFG` — FULL BUILD OK:**
- Logic contents (a realistic, useful core, not a synthetic benchmark):
  - 8 CS2 configuration registers avoiding D14 aliases (`ctrl` — arm, mode 0/1/2, trigger edge polarity, `out_en`;
    `delay_l` 16-bit, `delay_h` 8-bit → **24-bit delay**, `width` **16-bit**, `gap` **16-bit**, `sweep` — LFSR jitter
    mask on low delay bits plus per-attempt delay step),
  - 4-state FSM (`IDLE → DELAY → PULSE → GAP`), synchronized external trigger edge detector, **16-bit LFSR**
    for pseudo-random timing offsets,
  - modes: crowbar pulse (`crowbar_out`), target clock gating (`gated_clk_out` masking clock cycles from an input
    pin), glitch combined with target reset line,
  - 16 lines of bank C as full CPU-driven IOBUFs for target communication (e.g. UART/GPIO/SWD), remaining lines in
    Hi-Z with pad readback to status registers, status and counters readable by CPU over CS2.

| Parameter | Result from ISE 10.1 |
|---|---|
| Build flow (`xst → ngdbuild → map → par → trce → bitgen`) | **All stages completed with zero errors** |
| `.bin` file | **78,756 B** (exact Xeltek bitstream size; after byte bit-mirroring ready for `cmd 2`) |
| LUT usage | **372 / 1,536 (24%)** (392 including route-through = 25%) |
| FF usage | **179 / 1,536 (11%)** |
| Occupied slices | **267 / 768 (34%)** |
| Bonded IOBs used | **72 / 178 (40%)** (48 socket + 16 D + 6 A + 3 strobes + 1 clock) |
| DLLs / GCLK nets / GCLKIOBs | 1/4 DLL, 3/4 GCLK (incl. CPU clock BUFG), 2/4 GCLKIOB |
| `sys_clk` clock network | global `GCLKBUF0`, fanout 42, **net skew 0.057 ns**, max net delay 0.401 ns |
| Derived clock constraint from `TIMESPEC` on `CLKIN` (`20 ns` = 50 MHz → `CLK2X` = `10 ns` = 100 MHz) | **Timing met: setup slack `+0.127 ns`, hold slack `+1.657 ns`, timing score = 0 errors** |
| Remaining unconstrained paths (`trce -u` report) | minimum period **11.905 ns (~84.0 MHz)** — production V1 must explicitly constrain all clock domains (`TIMESPEC PERIOD` on CS2 clock and pad-to-reg paths too) so every path has formal slack |

**Takeaway from this synthesis:** a time-resolution of **10 ns per clock tick** (100 MHz internal clock) is achievable:
- 24-bit delay: 10 ns step, range 0 to ~167 ms,
- 16-bit pulse width: 10 ns step, range 10 ns – ~655 µs.

### 3.4. What did not pass or still needs work (honest evaluation status)
- **Clock from a ZIF socket pin through global `BUFG`:** does not work on `LINE_A[15]` (`D6`) — XST automatically
  inferred `BUFGP` and `map` raised `MapLib:93` (GCLKIOB required). Forcing `-bufg 0` in XST disabled `BUFG` for
  `NWE_i_n` (`B8`) too, causing an IOB packing conflict on its GCLKIOB site. This can be addressed by design (moving
  all configuration registers into a single `sys_clk` domain that samples the CS2 bus synchronously instead of
  clocking registers on `posedge NWE`), **but that variant has not yet been run to completion in `map`**.
- **Ring oscillator built from `INV` primitives:** `map` trimmed the combinational loop and its dependent registers
  (`MapLib:978/979`). The standard solution uses explicit `LUT1` primitives with `INIT` and `LOC`/`RLOC` placement
  constraints plus loop-merging suppression — **needs a dedicated test**, so we do not count it as verified yet.
- **Volatile bitstream:** disappears when power is cut — in live sessions the programmer is powered from Rigol CH2
  at High-Speed USB.

## 4. Two fault-injection directions and their hardware requirements

### 4.1. Voltage glitching on VDD using an external crowbar

Why the SP611S DAC + matrix alone is insufficient:
- DAC codes and matrix switch states are set by software on the AT91, taking tens to hundreds of µs plus regulator
  settling constants (in our `Calibrate` live runs the multimeter-measured static voltages were good, but those are
  DC rails — not nanosecond pulse generators).
- Target VDD bypass capacitors absorb rapid voltage changes — changing an SP611S DAC code will practically never
  produce a clean 50–300 ns voltage dip at the target pin.

Target topology with a crowbar:

```
SP611S power (12 V Rigol CH2) or a separate 12 V supply
        │
        ▼
┌──────────────────── target adapter (external PCB) ───────────────────────┐
│  Isolated regulator LDO / DC-DC for TARGET (e.g. 3.3 V or 1.8 V, 0.2–0.5 A)│
│        │ VDD_TARGET (local supply rail feeding ONLY the target chip)      │
│        ├──────────────► target VDD pins                                   │
│        │                  (target VDD decoupling capacitors disconnected  │
│        │                   or reduced via jumpers / component removal!)   │
│        │                                                                  │
│        ▼                                                                  │
│   D–N-MOSFET crowbar (low Rds_on, fast switching, close to VDD pin)       │
│        S ──► GND                                                          │
│        G ◄── gate driver (e.g. TC442x, or direct for very low Qg) ◄──┐    │
│                                                                     │    │
│  Level shifters (1.8 V / 3.3 V / 5 V) for UART / SPI / SWD ◄──► target│    │
└─────────────────────────────────────────────────────────────────────┼────┘
                                                                      │
                      signal wires from ZIF-48 / FPGA output (LINE_B[0])│
                      FPGA LINE_B[0] ──► crowbar gate driver             │
                      FPGA LINE_B[1] ──► target RESET                    │
                      FPGA LINE_A[0] ◄── target trigger signal           │
```

Critical safety rules:
1. **Never crowbar the SP611S's own shared V1/V2/V3 regulators** — shorting those rails to ground through a MOSFET
   will brown out the AT91 CPU, USB and FPGA or trip the power supply. The crowbar must act on the target's local
   VDD rail isolated by its own LDO on the adapter.
2. **An FPGA pin never shorts VDD to GND directly** — the FPGA only drives the gate of a MOSFET (or its driver).
   Protect FPGA input pins from 5 V/12 V (series resistors, clamp diodes or 74LVC buffers; **Spartan-IIE inputs are
   not unconditionally 5 V tolerant**).
3. **Measurement instrument for tuning:** a multimeter can only set static voltage levels. Verifying the real VDD
   dip during a crowbar glitch (ns edges, depth, ringing) requires an **oscilloscope with a 10× probe** (ideally
   with a short ground spring right on target VDD/GND) — whether we have one available needs to be established.

### 4.2. Clock glitching (clock cycle dropping or stretching) — lighter hardware approach

- Our ISE-tested core already includes a `gated_clk_out = target_clk & ~glitch_active` mode (target clock from a
  socket pin passes through a LUT gate on the FPGA; gate duration counted in `sys_clk` cycles).
- Advantages: **no power electronics and no removal of VDD capacitors** — we only drive the target clock line.
- Limitations: works mainly on targets clocked externally or with a crystal input usable as a clock input; if an
  MCU uses an internal PLL with lock detection, distorting the clock can cause PLL unlock and a clock-domain reset
  rather than corrupting one instruction. Single-cycle clock stretch or narrow pulse distortion is often more
  surgical than long gating.
- Candidate bitstream enhancement: counting width/delay **in the target clock domain** (e.g. synchronized to a
  socket clock pin) — gives exact N-cycle target-clock timing instead of sampling with the FPGA clock.

## 5. Expanding the bitstream and ARM firmware

### 5.1. Glitch engine — features to add beyond the evaluation core

| Feature | Benefit | Rough resource cost on XC2S50E |
|---|---|---|
| Double pulse / N-pulse sequence with separate delays (`t1, w1, t2, w2`) | Glitching check + post-check verify windows — common in RDP attacks | +20–40 LUT/FF — fits easily in remaining space |
| Hardware sweep (`delay` and `width` auto-incremented after each attempt without CPU register writes) | Sweep loop runs at maximum FPGA speed without CPU bus overhead | +tens of LUTs (counters and end-of-range comparators) |
| UART byte/sequence trigger (RX + pattern matcher in FPGA) | Synchronize glitch to a specific bootloader read/program command byte | +a few hundred LUTs (UART RX, FSMs, match buffer) |
| Counters synchronized to target clock (`clk_target`) | Fire at exact cycle N of target clock (requires proper CDC care across domains) | +50–100 LUT/FF; placement/skew handling is key (see §3) |
| Status + `done` flag + per-attempt result register (`hit`) written by ARM | Fast ARM-side loop and clear progress reporting | negligible |

### 5.2. Control loop on ARM (`own_stack` `.usb`) + on-device LCD UI

- The AT91SAM9G20 runs on-board and accesses CS2 registers via 16-bit `strh`/`ldrh` — a complete attempt cycle
  (write parameters, set `arm`, poll FPGA `done` flag, issue UART/SPI/SWD command to target, read response, record
  result) can take **hundreds of µs to a few ms** — with no USB round-trip per attempt.
- The PC host over High-Speed USB (`6022:5000`) receives sweep results, lists of successful parameter windows
  `(delay, width, jitter)` and extracted memory/dumps (bulk block transfers on EP2 as in our `cmd 6` / `0x0c`).
- The **20×4 LCD** can display live search progress on the bench even without a PC screen: e.g. row 1 banner,
  row 2 `D:xxxxx W:xxx`, row 3 `Try:12345 Hit:4`, row 4 `VDD=3.30V ARM`.

### 5.3. Other potential SP611S extensions (beyond glitching)

The FPGA and board resources also enable completely different uses — worth listing as a pool of ideas:

1. **Custom pin-drivers and real-time pin-sequence generators without stock `.BIN` files:**
   - already demonstrated with `xeltek_test48` (48/48 IOBUF lines); we can build custom function-to-DIP mappings
     with full control over pin assignment and no stock `GENERAL~` indexing quirks.
   - Programmatic static voltage sequencing for unusual target supply requirements (ordered VPP/VCC sequencing
     from ARM via DAC with hardware-timed matrix switching within safe current limits).
2. **Logic analyzer / waveform capture on the socket with a hardware trigger:**
   - We have **8 BRAM blocks of 4 Kibit** (**4 KiB** total block RAM) plus distributed LUT RAM in FPGA.
   - At 8 channels × 1 bit, 4 KiB stores **4,096 samples** across all 8 channels simultaneously; at 16 channels
     **2,048 samples**; at 32 channels **1,024 samples** — at 50–100 MHz sampling this is a **10–80 µs** high-speed
     window around a trigger event, transferable over CS2 into AT91 SDRAM and then via USB to the PC.
   - Analyzer inputs must be protected appropriately (socket lines are for logic levels — never feed 12 V into
     FPGA pins without proper dividers/buffers).
3. **High-speed interfaces and protocol bridges on FPGA:**
   - fast UART baud rates, SPI master with hardware clocking, I²C (open-drain via IOBUF `OE`), simple SWD/JTAG engines —
     useful for fast SPI flash access or talking to bootloaders on socket lines (with an appropriate voltage-level
     adapter on ZIF).
4. **EEPROM / companion IC emulation in BRAM:**
   - 4 KiB BRAM is enough to emulate e.g. I²C EEPROMs (up to 24C04/24C08 class, 1 KB, with I²C timing control) or small
     SPI EEPROMs (a few hundred bytes up to ~4 KiB) — useful for testing adapters, bench emulation without swapping
     physical chips, and verifying programmer pin sequences.
5. **Socket and adapter diagnostic station (building on our pinout test):**
   - standalone LCD-based bench tool: socket open/short/pull test (with the resistor fixture), FPGA timing checks,
     DAC voltage checks with results printed directly on the programmer screen.

## 6. Rough effort estimate and confidence level

| Stage / component | Estimated effort | Confidence in estimate |
|---|---|---|
| FPGA timing core synthesis (registers, delay/width, LFSR, trigger, basic modes) | 1–2 days | **High — our core already passed full build and timing in ISE 10.1** |
| Finalizing FPGA clock architecture (live probe of `T8/T9/C8`, or local/ring clock variant passing `map`) | 0.5–2 days | Medium-high — depends on whether `T8/T9/C8` have an oscillator; without global clock input we must prove local-clock map flow |
| RTL simulation (automated testbench for sequences and sweep) + full `TIMESPEC` coverage | 1–2 days | High |
| ARM `.usb` firmware (attempt loop, UART/SPI to target, USB result streaming, LCD progress screen) | 2–4 days | High — `own_stack` skeleton, LCD driver and Python host already exist |
| Dry-run bitstream test on empty socket / resistor fixture (pulse measurement from pins) | 0.5–1 day | High — our upload and bitstream loading path already works live |
| External crowbar adapter board (PCB, MOSFET, driver, isolated LDO, level shifters, C-isolation jumpers) | 1–3 days design + fabrication time | Requires analog design and an oscilloscope to verify waveforms |
| Actual readout-protection bypass on a specific target chip model | cannot be guaranteed upfront | **Target-dependent**: RDP/BOD/DCDC internals, trigger jitter, time constraints and ability to isolate VDD capacitance |

## 7. Proposed phased roadmap and verification plan (zero risk to the board)

1. **Step 0 — passive live GCLK probe (`T8/T9/C8`) and level check (~15–30 min):**
   - input-only bitstream (all three candidate GCLK pads as pure inputs, no output driving), edge counter / sample
     register and static level register, read via `cmd 1` on `own_stack`.
   - If any of `T8/T9/C8` counts thousands of edges over a fixed window, the board has an oscillator and we can
     feed it straight into `CLKDLL` (`CLKIN` on its GCLKIOB, `CLK2X` up to ~100 MHz) on the global clock network.
   - If none oscillates, fall back to target-clock-domain or ring-clock architecture and validate `map` flow first.
2. **Stage 1 — Glitch V1 bitstream (source code in repo via PR):**
   - clean directory `own_stack/fpga/glitch/` (Verilog, UCF mapped from `sp611s_socket_pinmap.csv`, `build_ise101.sh`
     producing both the 78,756 B Xeltek-format bitstream and standard Xilinx `.bin`, RTL testbench),
   - explicit `PERIOD` constraints for **every** clock domain (no unconstrained paths in `trce`), timing-driven
     placement check,
   - dry-run test on an empty socket (no crowbar, no chips — logic-level outputs only on FPGA lines B0..B3).
3. **Stage 2 — ARM loop and LCD status (`own_stack` via PR):**
   - add a dedicated sweep command in `proto.cpp` (parameters `mode, delay_start, delay_end, delay_step,
     width_start, width_end, width_step, jitter_mask`), live LCD status (keeping the required `Hacked by RafalB82`
     string on a row), tested dry with a simulated trigger.
4. **Stage 3 — safe external crowbar adapter (only after oscilloscope measurements):**
   - isolated, current-limited VDD for the target, first tested against a known resistive load before connecting
     any real chip for fault-injection experiments.

## 8. One-paragraph summary

As a hardware platform, SP611S is a surprisingly strong base for custom measurement experiments: it already has
48 directly and individually controllable IOBs on the ZIF-48 socket (verified live), controllable V1–V4 power rails
and an analog switch matrix (measured live with a multimeter), an on-board AT91SAM9G20 ARM with direct EBI CS2 access,
our own working 20×4 LCD driver (with `Hacked by RafalB82` visually confirmed on screen), and High-Speed USB. The
glitch timing-engine bitstream itself is compact (our test used ~24% LUTs and ~11% FFs) and reaches 100 MHz via
`CLKDLL`. The main open items lie outside the bitstream alone: an accurate reference clock source (the GCLKIOB pins
are not wired to the ZIF socket), an external isolated MOSFET crowbar stage for fast VDD pulls on the target, and
the physics/security countermeasures of the target chip itself (trigger jitter and BOD/protection circuitry).
