# Pinout and FPGA tests of the 48-pin socket (SP611S/610P)

**Bilingual document: [English](README.en.md) · [Polish](README.md)**

Status: **2026-12-23, verified live** on SP611S (XC2S50E FT256, USB
High-Speed, own `own_stack`). Logs: `../../live/pinout/`.

## Key findings

1. **D14 (ISP1581) aliasing on the shared EBI.** The FPGA sees `NWE` not only
   for writes to `0x30000000..FF`, but also for writes to the USB controller
   D14 (`0x10000000`). During every USB command `own_stack` writes:
   - `D14_OFF_INT` = `0x18` → `A_i` = 12 (and 13 for `WR32`),
   - `D14_OFF_BUFLEN` = `0x1C` → `A_i` = 14,
   - `D14_OFF_DATA` = `0x20` → `A_i` = 16,
   - `D14_OFF_EPINDEX` = `0x2C` → `A_i` = 22.

   Therefore **writable FPGA registers must not use `A_i` ∈ {12,13,14,16,22}**
   (they get overwritten by USB data, e.g. `0x0040` = 64 at `0x1C`, `0x1000`
   at `0x18`, `0x0002` at `0x2C`). Read-only registers are safe.
   Safe addresses used in `xeltek_test48`: `A_i` = 8, 9, 11, 15, 17, 18, 19
   (write/read), 21, 23, 24 (pad read). Mapping: `A_i = addr[6:1]`.

2. **The actual 48 socket lines of SP611S.** `xeltek_probe.BIN` configures 152
   free FT256 balls as Hi-Z inputs and exposes them in 10 words
   `0x30000010..0x30000022`. Result:
   - BIAS=GND: 146 zeros and 6 ones (B6, B7, C7, C15, D8, D14 — other board
     circuits, not the socket);
   - BIAS=3.3 V: 54 ones = those 6 + **48 socket balls**:
     `A3 A4 A5 B3 B4 B5 C1 C2 C4 C5 C6 D1 D2 D3 D5 D6 D7 E1 E2 E3 E4 E6 E7
      F1 F2 F3 F4 F5 G1 G2 G3 G4 G5 H1 H2 H3 J1 J2 J3 K1 K2 K3 L1 L2 L3 M3 N3 N5`.
   - Of the 40 socket balls in `research/sded5-fpga/xeltek.ucf` only **14**
     overlap these 48 (`C4 C5 D1 D5 E2 G1 G3 H2 H3 J1 J3 K3 L2 N5`); 26 are
     other board pins and 34 socket balls are absent from that UCF. **The
     `sded5` UCF does not describe the SP611S socket** — do not use it for
     pinout.

3. **`xeltek_test48.BIN`** — 48 socket lines in 3 banks of 16, each an IOBUF
   with OE/OUT/IN:
   - `0x10`/`0x12`: OUTA/OEA, `0x16`/`0x1E`: OUTB/OEB,
   - `0x22`/`0x24`: OUTC/OEC, `0x26`: GEN (bit0; 0 after config = Hi-Z),
   - `0x2A`/`0x2E`/`0x30`: INA/INB/INC (pad readback).
   Live test (BIAS=3.3 V from Rigol CH1 3.3 V/20 mA, common ground
   CH1−/CH2−): **48/48 lines passed** `AAAA/5555/FFFF/0000` patterns,
   walking-1 on every line, Hi-Z release (3.3 V wins) and walking OE on every
   line. Log: `../../live/pinout/test_pinout48_3v3.log`.

4. **Physical DIP-48 pin map** (pin 1..48 → bank/bit → ball) obtained by
   touching consecutive pins to GND at BIAS=3.3 V (`map_pins.py`). Logs:
   `../../live/pinout/pinmap_monitor.log` (pin 1) and
   `../../live/pinout/pinmap_full.log` (pins 2..48). CSV:
   `sp611s_socket_pinmap.csv` and `sp611s_socket_ball2pin.csv`.

| DIP pin | Bank | Bit | FT256 ball |
|---:|---|---:|---|
| 1 | A | 2 | A5 |
| 2 | A | 5 | B5 |
| 3 | A | 10 | C6 |
| 4 | A | 1 | A4 |
| 5 | B | 0 | D7 |
| 6 | A | 4 | B4 |
| 7 | B | 5 | E6 |
| 8 | A | 0 | A3 |
| 9 | B | 11 | F5 |
| 10 | A | 3 | B3 |
| 11 | C | 0 | G5 |
| 12 | B | 6 | E7 |
| 13 | B | 10 | F4 |
| 14 | A | 7 | C2 |
| 15 | B | 15 | G4 |
| 16 | A | 6 | C1 |
| 17 | A | 15 | D6 |
| 18 | A | 12 | D2 |
| 19 | A | 14 | D5 |
| 20 | A | 11 | D1 |
| 21 | A | 8 | C4 |
| 22 | B | 2 | E2 |
| 23 | A | 9 | C5 |
| 24 | B | 1 | E1 |
| 25 | C | 11 | L2 |
| 26 | C | 15 | N5 |
| 27 | C | 10 | L1 |
| 28 | C | 14 | N3 |
| 29 | C | 8 | K2 |
| 30 | C | 13 | M3 |
| 31 | C | 7 | K1 |
| 32 | C | 12 | L3 |
| 33 | C | 5 | J2 |
| 34 | C | 9 | K3 |
| 35 | C | 4 | J1 |
| 36 | C | 6 | J3 |
| 37 | C | 1 | H1 |
| 38 | C | 3 | H3 |
| 39 | C | 2 | H2 |
| 40 | B | 14 | G3 |
| 41 | B | 12 | G1 |
| 42 | B | 9 | F3 |
| 43 | B | 13 | G2 |
| 44 | B | 3 | E3 |
| 45 | B | 7 | F1 |
| 46 | A | 13 | D3 |
| 47 | B | 8 | F2 |
| 48 | B | 4 | E4 |

## Stock `GENERAL~` channel map (2026-12-23)

With `GENERAL~.BIN` (all channels in state 2 = input with pull-up, BIAS=3.3 V,
touching physical pins 1..48 to GND) the channel order was
(log `../../live/pinout/stock_channel_map7.log`):

- pins **1..24 → CH00..CH23** (ascending; pin N → CH[N−1]),
- pins **25..48 → CH47, CH46, …, CH24** (descending; pin 25 → CH47,
  pin 48 → CH24, i.e. CH = 72 − pin).

Full channel→DIP pin→ball map: `stock_general_channel_map.csv`
(`channel,dip_pin,bank,bit,ball`) and the inverse
`stock_general_ball2channel.csv`. Examples: `CH00 → pin1 → A5`,
`CH23 → pin24 → E1`, `CH24 → pin48 → E4`, `CH47 → pin25 → L2`. The ball map
was re-checked with `xeltek_test48`: pin 1 → A5, pin 24 → E1, pin 25 → L2,
pin 48 → E4 (log `../../live/pinout/pin_contact_check2.log`).

## Files

| File | Meaning |
|---|---|
| `xeltek_probe.v/.ucf`, `out/xeltek_probe.BIN` | probe bitstream, 152 Hi-Z inputs; `xeltek_probe_map.txt` maps bit→ball |
| `xeltek_test48.v/.ucf`, `out/xeltek_test48.BIN` | 48-line socket test (3×16 banks); `xeltek_test48_map.txt` maps bank/bit→ball |
| `sp611s_socket_pinmap.csv` | `dip_pin,bank,bit,ball` |
| `sp611s_socket_ball2pin.csv` | `ball,dip_pin,bank,bit` |
| `stock_general_channel_map.csv` | `channel,dip_pin,bank,bit,ball` (stock `GENERAL~` channel map) |
| `stock_general_ball2channel.csv` | `ball,channel,dip_pin,bank,bit` |
| `build_pinout.sh` | builds both bitstreams with native ISE 10.1 (unmodified sources/UCF) |
| `out/` | Xeltek-format bitstreams (byte-bit reversed), `.bit`, map/par/syr reports |

## Build

```bash
/home/rafal/xeltek/own_stack/fpga/pinout/build_pinout.sh
```

Requires native ISE 10.1 (`/home/rafal/ise101_inst/ISE/settings32.sh`;
`ISE_SETTINGS` can be overridden). Produces `out/xeltek_test48.BIN` and
`out/xeltek_probe.BIN` (78 756 B, header `FF FF FF FF 55 99 AA 66`).

## Live test and mapping

```bash
# 48-line test (BIAS=3.3 V)
sudo env PYTHONPATH=/tmp/sp611probe/pylib SP611_ROOT=/tmp/sp611probe \
    OWN_ROOT=/tmp/sp611probe/own_stack python3 host/test_pinout.py test --bias 3v3

# ball scan (probe)
sudo env ... python3 host/test_pinout.py probe

# mapping monitor: touch pins 1..48 to GND
sudo env ... python3 host/map_pins.py
```

Note: `own_stack` does not control socket power or keys; BIAS 3.3 V comes from
an external supply (here Rigol DP832 CH1 3.3 V / 20 mA with **common ground**
CH1−/CH2−; without common ground the 3.3 V rail floats relative to the FPGA).
With 22 kΩ the maximum current of all 48 lines is ~7.2 mA, below the 20 mA
limit.
