# own_stack — custom stack for Xeltek SUPERPRO 610P/611S

**Bilingual document: [English](README.en.md) · [Polish](README.md)**

Status: 2026-12-19. Built and verified live on **SP611S** (USB High-Speed, firmware
loaded through `loader.bin`). Source materials: public project `beketata/sded5-*`
(Habr 430634), our RE of `nsp61x_2026-01-29` and `docs/en/ANALYSIS.md`.

## Contents

- `fw/` — custom algorithm firmware for AT91SAM9G20 (ARM926EJ-S), linked at
  `0x20000000`, built with `arm-none-eabi-gcc/g++` 14.2.1:
  - `startup.S` — vectors, `LowLevelInit`, vector copy to 0, MMU/cache,
  - `main.cpp` — PLL/SDRAM/AIC/MMU, inherits D14 state from `loader.bin`, **20×4 LCD driver**
    (HD44780 at `0x30040004` + PA16/PA17/PA18/PB25, startup banner `Hacked by RafalB82` — see `../docs/en/LCD.md`),
  - `proto.cpp` — protocol commands + XC2S50E bit-bang,
  - `common.h`, `main.h`, `linker.ld`, `Makefile`,
  - `at91lib/` — copied AT91SAM9G20 headers/structures, PIO and ISP1581/1582
    driver from `sded5-algo` (headers/structures + PIO only; our own USB loop is
    in `proto.cpp`).
- `host/build_usb.py` — builds `out/OWN_STACK.usb` (16 B ASCII-hex header
  `5a17c0de20261220` + XOR image per ALGO6/8 format) and converts
  `research/sded5-fpga/sded5.mcs` to `out/OWN_FPGA.BIN` (78756 B, zero-padded).
- `host/test_stack.py` — live test through libusb on the Raspberry Pi 4
  (`usb-gateway`), after `unbind usbip-host` for `1-1.4`; requires High-Speed
  (`dev.speed == 3`, EP2 bulk 512 B). Performs no uncontrolled USB resets.
- `host/test_own_fpga.py` — live test of the regenerated XC2S50E bitstream
  (`fpga/OWN_FPGA_XC2S50E.BIN`): `cmd 2` → `INIT=1 DONE=1` → test registers
  `0x30000010..0x30000016` → restore stock `GENERAL~.BIN`.
- `host/test_lcd_live.py` — live test of the LCD driver (2026-12-24): upload of the new
  `OWN_STACK` with LCD, `cmd 7`, `cmd 0x0f`, `cmd 2` (`GENERAL~.BIN` → `INIT+DONE`) and `cmd 1` read.
- `out/` — built artifacts:
  - `OWN_STACK.usb` — `.usb` file (13690 B, SHA-256
    `91aaae9037d19182e22e72d74ef5fd4bba93e00851330edb60fe4da499cd5132`; 2026-12-24 build with LCD),
  - `OWN_STACK.decrypted.bin` — ARM image (13674 B, 0x356a),
  - `OWN_STACK.padded_2fa00.bin` — image zero-padded to `0x2fa00`,
  - `OWN_FPGA.BIN` — historical conversion of `sded5.mcs` (69900 B, XC2S50) +
    zero padding to 78756 B (note: **this is not a valid XC2S50E bitstream** —
    see below).
- `live/` — dumps and logs from live tests: `own_cmd0f.bin`, `own_cmd0c.bin`,
  `own_stack_test.log`, `own_fpga_xc2s50e_test.log`.
- `fpga/` — regenerated XC2S50E bitstream and build:
  - `OWN_FPGA_XC2S50E.BIN` — 78 756 B, Xeltek format (bits reversed per byte),
    SHA-256 `c87e52cc23094798af5657af224a0c4876294c9f9fc2b4453676907bc134d9ed`,
  - `xeltek_xc2s50e_standard.bin`, `xeltek_xc2s50e.bit`,
  - `build_ise63.sh` — reproducible build (ISE 6.3i under Wine),
  - `build_ise101.sh` + `ise101/` — **unmodified** source build with native
    Linux ISE 10.1 (`OWN_FPGA_XC2S50E_ISE101.BIN`, 78 756 B, SHA-256
    `9cc4f10aff05d129f8772de28fb64a14534b7170522704e12cd535cdb170b7be`;
    **verified live 2026-12-23**, different hash from the 6.3i image),
  - `pinout/` — `xeltek_probe` (152 FT256 inputs), `xeltek_test48` (48 socket
    lines, 3×16 OE/OUT/IN banks), `sp611s_socket_pinmap.csv` /
    `sp611s_socket_ball2pin.csv` maps, stock channel maps
    `stock_general_channel_map.csv` / `stock_general_ball2channel.csv`
    and the D14 aliasing notes; `README.md` / `README.en.md` inside `pinout/`,
  - `README.md` (PL) / `README.en.md` (EN) — ISE 6.3i/Wine, ISE 10.1 Linux
    setup and build pipeline.

## Build

```bash
cd /home/rafal/xeltek/own_stack/fw && make
cd /home/rafal/xeltek && python3 own_stack/host/build_usb.py
```

Upload to the Pi (or run locally after copying `own_stack/`):
```bash
scp own_stack/out/OWN_STACK.padded_2fa00.bin own_stack/out/OWN_FPGA.BIN \
    usb-gateway:/tmp/sp611probe/own_stack/out/
scp own_stack/host/test_stack.py usb-gateway:/tmp/sp611probe/own_stack/host/
ssh usb-gateway 'cd /tmp/sp611probe/own_stack && sudo env \
  PYTHONPATH=/tmp/sp611probe/pylib LD_LIBRARY_PATH=/usr/lib/aarch64-linux-gnu \
  python3 host/test_stack.py'
```

## What the custom firmware does

- **Does not call `USB_Init()`** (the stock loader has already enumerated D14 at
  High-Speed and set the address/endpoints). The firmware only clears its own
  software flags and `D14_INT`; it does not change the USB address or endpoint
  configuration.
- **D14 (ISP1581/1582)**: all registers accessed 16/32-bit
  (`D14_WR16/RD16/WR32/RD32`; 8-bit writes on the 16-bit EBI bus are unreliable),
  no FIQ — direct polling of `D14_INT`:
  - EP1 RX = bit 12, EP2 RX = bit 14 (clear through W1C `D14_INT`),
  - EP1/EP2 transmission without blocking on the TX flag (D14 FIFO holds the
    packet until the host IN transaction; between EP2 packets there is a short
    delay).
- **MMU**: 1 MB sections; critical is mapping `0xFFF00000` (index `0xFFF`) as
  uncached device — otherwise PIO/PMC/AIC access (`0xFFFFFxxx`) causes a
  translation fault. (Our first bug: `pt[raw>>18]` instead of `pt[0xFFF]`.)
- **Commands**:
  - `0x07` → 64 B status `[0]=1` (like stock),
  - `0x0f` → 512 B token table in `sded5-algo` format
    (`Program\0Read\0Verify\0Blank_Check\0Erase\0...$\0prvbeperprv\0$\0`),
  - `0x02` → receive 78756 B and bit-bang XC2S50E: PIOA.7 CCLK, PIOB.6 DIN,
    PA13 PROGRAM, PA14 DONE, PC6 INIT; sequence as in stock `resource180`
    (without waiting for INIT=0 before releasing PROGRAM; after the stream PA14
    as input, 2× CCLK, check INIT=1 and DONE=1). Status in bytes 2..3:
    bit0=INIT, bit1=DONE, bit4=CCLK; status 4 if configuration failed,
  - `0x0b` / `0x0c` → parameter block `PROG_STRUC` (0x29c) in `_chipInSocket`
    and 0x400 read-back (0x29c + zeros),
  - `0x05` / `0x06` → memory write/read at the address from the header,
  - `0x01` with `ProgProcNum`: 1 = write word 16-bit at `BaseAddr` (area
    `0x30000000..0x300000FF`), 2 = read word (result in status bytes 2..3),
    14/15 = power-on/off no-op, 0 = test (status 3),
  - `0x08`, `0x12`, `0x4f`, `0x88` — no hardware effect (status 3); we
    deliberately do not touch DAC/socket power.

## Live test result (2026-12-19, SP611S, High-Speed)

Full log: `live/own_stack_test.log`.

| Step | Result |
|---|---|
| upload `loader.bin` + `OWN_STACK` | status `03` |
| `cmd 7` | `01 00...` |
| `cmd 0x0f` | 512 B, tokens `Program\0Read\0Verify\0Blank_Check\0Erase\0...` (saved `live/own_cmd0f.bin`) |
| `cmd 0x0b`/`0x0c` | write 0x29c and 0x400 read-back matches (saved `live/own_cmd0c.bin`) |
| `cmd 5`/`0x06` | 0x400 @`0x20040000` write/read matches |
| `cmd 2` + stock `GENERAL~.BIN` (XC2S50E, 78756 B) | status `03`, `INIT=1 DONE=1`, ~124 ms |
| `cmd 1` stock FPGA: pin 0, registers `0x30000000`/`0x30000002` | `state 0→bit0=0`, `state 1→bit0=1`, `state 2 (pull-up input)→bit0=1` |
| `cmd 2` + `OWN_FPGA.BIN` (from `sded5.mcs`) | status `04`, `INIT=1 DONE=0` — historical; the MCS is XC2S50 |
| `cmd 2` + `OWN_FPGA_XC2S50E.BIN` (ISE 6.3i) | status `03`, `INIT=1 DONE=1`, ~125 ms |
| `cmd 1` own FPGA: `0x30000010..16` | `0xA55A→0xA55A`, `0x1234→0x1234`; `enable_reg=1` blocks writes; `0x30000014=0x0000` |
| repeat `cmd 2` + stock `GENERAL~.BIN` | status `03`, `INIT=1 DONE=1` |
| final `cmd 7` | `01` |

## XC2S50 vs XC2S50E bitstream — resolved

- The SP611S/6100 board has a **Xilinx XC2S50E**: 630 048 configuration bits =
  **78 756 B** (all stock `USBLIB/*.BIN` are 78 756 B and configure our board:
  `INIT=1, DONE=1`).
- `research/sded5-fpga/sded5.mcs` is **69 900 B** = 559 200 bits = the size of
  **XC2S50 (non-E)**. Uploading `sded5.mcs` (even zero-padded to 78 756 B) to
  XC2S50E gives `INIT=1`, `DONE=0`, so configuration does not complete.
- **Solution (2026-12-19):** ISE 6.3i (Windows) was installed under Wine
  (`WINEPREFIX=/home/rafal/.wine-ise`) and `xeltek.v`/`xeltek.ucf` were built for
  `xc2s50e-6ft256` (`fpga/build_ise63.sh`, compatibility: output-only ports
  `inout→output`, UCF indices `[n]→<n>`). This produced `OWN_FPGA_XC2S50E.BIN`
  (78 756 B, bit-reversed), verified live: `cmd 2` → status `03`,
  `INIT=1 DONE=1`; registers `0x30000010..16` work (`0xA55A`/`0x1234` write/read,
  `enable_reg` blocks writes, read `0x30000014=0x0000`).
- Details, log and build: `fpga/README.en.md`,
  `live/own_fpga_xc2s50e_test.log`, `host/test_own_fpga.py`.
  After tests stock `GENERAL~.BIN` was restored as the active pin-driver.
