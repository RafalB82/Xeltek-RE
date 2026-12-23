# Live test plan — 48-pin socket pinout of the SP611S/610P

**Bilingual document: [English](PLAN_TESTU_PINOUTU.md) · [Polski](../PLAN_TESTU_PINOUTU.md)**

Status: **COMPLETED (2026-12-23)** — plan saved 2026-12-19; results at the end
and in `../../own_stack/fpga/pinout/README.en.md`.

## Starting point / findings

- SP611S/610P has a **48-pin DIP ZIF** (Xeltek manual: 610P/611S = 48 pins;
  6100 = 144 pins via adapters). Stock `GENERAL~.BIN` / `GENERAL_.BIN` support pin
  scanning through registers `0x30000000` (pin select `XIL_SOCKET_PIN_NUM`) and
  `0x30000002` (state/read; 0 = output 0, 1 = output 1, 2 = input with pull-up or
  pull-down). This works live through own_stack `cmd 1` (verified for pin 0:
  `write 0x30000000=0`, `write 0x30000002=state`, read `0x30000002` bit0 = 0/1/1
  for state 0/1/2 on `GENERAL~.BIN`).
- `xeltek.v` from `research/sded5-fpga/` (project for SuperPro 6100/SDED5) has
  **40 socket lines**: 17 addr + 16 data + 4 control (RSTIN/CE/OE/WE) +
  ID0 + LOCK + BUSY. On the 48-pin socket there are **8 lines** outside this set.
  The XC2S50E ball assignments from the UCF (6100) also have to be confirmed against
  the physical SP611S socket.
- `sded5-algo` shows that the original architecture also has **static levels** via
  shift registers + transistor keys (`SOCKET_CLK1/2/3_DATA`, `SOCKET_Strobes`,
  `SOCKET_Keys_*`, `SOCKET_SetupPowerPins`, `SOCKET_PowerOn/Off`). Some of the 8
  unknown pins may therefore not be dynamic FPGA lines.
- `own_stack` currently does not control socket power or static keys
  (`cmd 8/18/79/136` = no-op); `cmd 1` supports word write/read at
  `0x30000000..0x300000FF`.

## Fixture recommendation (instead of only 100 kΩ to GND)

100 kΩ to GND is too weak and one-sided (it does not distinguish Hi-Z from a forced
0, nor test Voh/Vol under load or input thresholds). Minimum:

- a **DIP-48** socket saver / adapter inserted into the ZIF (protects the socket),
- **22 kΩ** (range 10–47 kΩ) from each pin to a common **BIAS** rail,
- BIAS switchable by jumper/relay **GND ↔ external 3.3 V**
  (current-limited PSU, common ground with the programmer),
- test pads / 2×24 header for all pins,
- optional movable 1 kΩ / 10 kΩ load resistor tested one pin at a time.

Only afterwards (optional) an active fixture with a 3.3 V MCU (RP2040/STM32 +
I/O expanders, e.g. 3× MCP23017) and 1–10 kΩ series resistors for automated scanning
of the whole pinout, short detection, Hi-Z and SRAM/EEPROM emulation. A real DIP
memory chip (SRAM 62256/IS61LV256 or EEPROM 28C256) is the final stage — it requires
VCC (own_stack does not enable it) and covers only 28–32 of the 48 pins.

## Test bitstream v1 — reading the known 40 lines

Goal: `xeltek_test.v` (a variant of `xeltek.v`) with **tri-state `inout`** for all
socket lines, independent OE per line, and real pad read-back (IOBUF). After
configuration all OE=0 by default (Hi-Z).

Proposed register map (`A_i[6:1]` as in the original):

| Address | Register |
|---|---|
| `0x30000010` | `OUT0` — data `SOCKET_DATA_io[15:0]` |
| `0x30000012` | `OE0` — data direction (1=drive) |
| `0x30000014` | `IN0` — data pad read-back |
| `0x30000016` | `OUT1` — `SOCKET_ADDR_o[15:0]` |
| `0x30000018` | `OE1` |
| `0x3000001A` | `IN1` — address pad read-back |
| `0x3000001C` | `OUT2` — `{LOCK, ID0, WE, OE, CE, RSTIN, ADDR[16]}` |
| `0x3000001E` | `OE2` |
| `0x30000020` | `IN2` — read-back of 7 pads + `BUSY` |

TODO: synthesise in ISE 6.3i (verify IOBUFs are actually generated, not only OBUFT
without a read path), validate, test with the fixture: first OE=0 and read-back
response to external BIAS, then walking 1/0 on outputs.

## How to check the remaining 8 socket lines

### Stage A — `GENERAL~.BIN` / `GENERAL_.BIN` as a reference (without guessing balls)

Through own_stack `cmd 1` iterate indices `0..47`:

- write `0x30000000 = i` (pin select),
- `0x30000002 = 0/1/2` (output 0 / output 1 / input with pull-up or pull-down),
- read `0x30000002` bit 0.

With the passive/active fixture build a table **index → physical DIP pin** and check
whether all 48 pins respond dynamically and which indices correspond to lines from
`xeltek.v`. The set difference will show the 8 remaining pins. If a pin does not
respond to `GENERAL~`/`GENERAL_`, it is most likely a static/power/ground/transistor
key pin — to be checked analogically or through the `SOCKET_Keys_*` path.

### Stage B — if the missing 8 lines are dynamic: input-scan bitstream

Safe bitstream `xeltek_probe.v`:

1. keep the CPU bus and the known 40 lines,
2. configure **all other legal FT256 I/Os as Hi-Z inputs** (no outputs; skip
   dedicated/config pins),
3. expose them as further read registers through `A_i` (e.g. 8×16 bits).

On the fixture: all socket pins through 22 kΩ to GND, and one unknown pin at a time
pulled up externally to 3.3 V through 10 kΩ (current-limited). Read the scan
registers: the bit that changes identifies the exact XC2S50E ball/pin connected to
that socket pin. Then add those 8 lines to `xeltek_test.v` / the target bitstream.

If a pin is not connected to any scanned FPGA input — treat it as static/power/ground
and check continuity/with a multimeter or through the `SOCKET_Keys` path.

## Hardware state after saving the plan (2026-12-19)

- Rigol DP832A: **CH1 OFF, CH2 OFF, CH3 OFF** (confirmed by `:OUTP?`),
  CH2 after OFF: `:MEAS:ALL? = 0.0000,0.0000,0.000`; CH2 settings unchanged
  (12.001 V / 1.000 A). Programmer disconnected from USB (no `6022:5000` on the Pi —
  CH2 power off).
- `rigol-overlay.service` on the Pi: active (restored after SCPI);
  `usbgw-autoatach.timer` on zimaboard: active.


## Implementation result (2026-12-23)

- Built and live-verified `own_stack/fpga/pinout/xeltek_probe.BIN` (152 FT256
  inputs): at BIAS=3.3 V (Rigol CH1 3.3 V/20 mA, common ground CH1−/CH2−)
  54 balls read 1 = 6 constant ones (B6,B7,C7,C15,D8,D14) + **48 socket
  balls**: `A3 A4 A5 B3 B4 B5 C1 C2 C4 C5 C6 D1 D2 D3 D5 D6 D7 E1 E2 E3 E4 E6
  E7 F1 F2 F3 F4 F5 G1 G2 G3 G4 G5 H1 H2 H3 J1 J2 J3 K1 K2 K3 L1 L2 L3 M3 N3
  N5`. This is **not** the 40-line map from `research/sded5-fpga/xeltek.ucf`
  (only 14/40 balls match).
- Built `own_stack/fpga/pinout/xeltek_test48.BIN` (48 lines in 3×16 banks,
  per-line OE/OUT/IN, addresses safe from D14 aliasing). All 48 lines passed
  patterns, walking-1, walking OE and Hi-Z tests.
- Full physical DIP pin 1..48 → bank/bit → ball map:
  `own_stack/fpga/pinout/sp611s_socket_pinmap.csv` (logs
  `own_stack/live/pinout/pinmap_*.log`).
- **D14 aliasing:** the FPGA sees `NWE` also for D14 writes at `0x10000000`
  (A_i=12/13,14,16,22), so writable FPGA registers must avoid those addresses.

- **Stock `GENERAL~` channel map (2026-12-23):** touching pins 1..48 to GND
  with all channels `state=2` (BIAS=3.3 V) produced `CH00..CH23` for pins
  1..24 and `CH47..CH24` for pins 25..48. Full channel→pin→ball map:
  `own_stack/fpga/pinout/stock_general_channel_map.csv`.
