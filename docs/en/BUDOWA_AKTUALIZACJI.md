# Structure of a `.usb` algorithm and a complete update

**Bilingual document: [English](BUDOWA_AKTUALIZACJI.md) · [Polski](../BUDOWA_AKTUALIZACJI.md)**

Status: 2026-12-19. This document describes what the algorithm firmware loaded
into the Xeltek SUPERPRO 610P/611S programmer consists of, and what has to be
prepared to add a new device.

## 1. Does a new device always need a new algorithm?

Not always. A database entry selects three things:

1. the algorithm file `.usb` (TLV tag `0x09`),
2. the pin-driver `.BIN` (TLV `0x0e`/`0x0f`/`0x21..0x23`) — FPGA pin-driver bitstream,
3. parameters of the `0x29c` block (timings, pin count, zones, sizes, masks).

Possible scenarios:

- **New device, same protocol and pinout:** often it is enough to add a database
  entry (`.wls` + `.wrz`) and reuse an existing `.usb` algorithm and an existing
  pin-driver `.BIN`. For example many AVR devices use `ATME48PV.usb`, many PICs
  use `P24HJ64X.usb`, and `general~` is a shared pin-driver.
- **Different timings/operations, but known hardware:** an existing `.usb` image can
  be modified (patch functions/constants) or custom algorithm firmware can be built
  conforming to the protocol ABI.
- **New package/pinout unsupported by any existing `.BIN`:** a new **FPGA pin-driver
  bitstream** (Xilinx) is needed — the hardest element, because it cannot be
  generated from ARM firmware without an FPGA project.

## 2. What a `.usb` algorithm image is

A `.usb` image is **complete, standalone bare-metal ARM firmware** loaded at
`0x20000000`, not just a plug-in for the base firmware.

- Core: **ARMv5 / ARM926EJ-S**, little-endian, ARM mode, no RTOS.
- The image is linked at the fixed address `0x20000000`; its length depends on the
  algorithm (observed images about `0x8644`–`0x18xxx` B; limit `0x2fa00` B).
- The common prefix of all images (`.usb` and `initbin.bin`) is about `0x1c4` B
  (vectors + beginning of startup), but the rest of the code is compiled/linked
  separately for each algorithm — function addresses shift between images.
- The `cmd 0x0d` loader (in the loader/base firmware) disables MMU/cache and jumps
  to `0x20000000`; the algorithm image performs startup itself (vectors, stack,
  PLL/SDRAMC/MMU, AIC, GPIO, USB controller).
- After loading a `.usb` file, `SP6100.EXE`:
  - for `ALGO6`/`ALGO8`: reads the 16-byte ASCII header, derives the key
    `MD5("Hash Code(61xx) is " + header).hexdigest()[:16]`, decrypts the XOR region
    (offset `0x110`, 592 blocks of 16 B every 32 B), pads with zeros to `0x2fa00`,
  - for `ALGO7`: files in the release are **raw** (ARM vectors immediately, no
    header or XOR) — the format depends on the directory/programmer type.

### Layers inside algorithm firmware

1. **Startup/vectors** — as in `resource180`: low vectors, stack in SRAM
   `0x00300000`, PLL/PMC, SDRAMC, MMU, AIC, PIO initialisation.
2. **Common runtime** — equivalent of the base firmware code (`resource180`):
   - USB controller/FIFO handling at `0x10000000` (packets, endpoints, interrupts,
     0x40 B status on EP1 IN),
   - protocol command dispatcher (`cmd 0x0d`, `0x0f`, `0x07`, `0x02`, `0x0b`,
     `0x0c`, handshake `cmd 5/10/6`),
   - receiving the pin-driver `.BIN` and bit-banging it into the pin-driver FPGA
     (PIOA.7 clock, PIOB.6 data),
   - parameter block buffer `0x29c` and event loop handling.
3. **Algorithm-specific part** — sequences for the target device:
   - program / read / verify / blank-check / erase,
   - controlling the FPGA pin-driver through registers `0x30000000`/`+2`,
   - data stream through `0x10080000`,
   - data/progress events to the host (types `0x05`, `0x06`, `0x09`, `0x11..0x23`,
     `0x03`/`0x04`, `0x15`, `0x18`, `0x19` — see `docs/en/ANALIZA.md` §3.3).
4. **`cmd 0x0f` token table** — 512-byte response built from a table of pointers to
   strings, e.g.:
   `Program\0Read\0Verify\0Blank_check\0Erase\0$\0o\0$\0...`
   (in `SYSCLK.usb` this is the special `TEST\0$\0o\0$\0...`).
   `SP6100.EXE` parses it through `FUN_00409f6a` and builds the operation list/UI from
   it. A new algorithm must return a format compatible with this parser.

## 3. Protocol that our own algorithm must implement

Minimum set compatible with the application:

- **start** and emission of `0x40` B statuses on EP1 IN (`pkt[0]=0x03` success,
  `0x04` error),
- **`cmd 0x0f`** — return the token list (512 B on EP2 IN; at High-Speed chunks of
  `0x200` B),
- **`cmd 0x02`** — receive `0x133a4` B pin-driver and bit-bang it into the Xilinx
  FPGA (analogous to `FUN_20004f0c` in `resource180`),
- **`cmd 0x0b`** — receive the `0x29c` parameter block (with `cmd 0x0c` read-back
  check `0x400` B),
- **`cmd 0x0d`** — receive a new image at the address from the header and jump
  (useful for reloading; standard in loader/base firmware),
- **`{u16 1, u16 idx}` / `{u16 8, u16 arg}`** — start pin test / operation,
- event loop on EP1 IN: `0x05`/`0x06` (data read/write via PIPE01/00), `0x09`
  progress, `0x11..0x23` `.BIN` file requests, `0x03`/`0x04` completion.
- Parameters from the `0x29c` block (offsets in `docs/en/ANALIZA.md` §3.4) must be
  interpreted in algorithm logic: pin count, zones, unit sizes, timings, pin masks
  and algorithm name.

## 4. How to build a custom algorithm

### Variant A — fastest: reuse an existing `.usb`
1. Pick the closest existing algorithm (e.g. `ATME48PV`, `P24HJ64X`, `25_ALL_4` —
   in `USBALGO8`/`USBALGO6`).
2. Verify that its protocol and timings fit the new device.
3. Add a database entry (`.wls` TLV + `.wrz`) with tag `0x09` pointing at this file.
4. Do not copy the `.usb` under a new name unless needed — you can reference the
   existing file.

### Variant B — patch an existing `.usb`
- Decrypt the image (`tools/usb_algo.py decrypt`), find algorithm functions, change
  constants/sequences, re-encrypt with a 16-byte header.
- Requires analysis of the specific image (no symbols); good for small changes such
  as different timings/IDs.

### Variant C — custom firmware from scratch
- Toolchain: any ARMv5 (ARM mode) toolchain producing a **raw binary** linked at
  `0x20000000` (e.g. `arm-none-eabi-gcc` with a custom linker script, IAR/Keil —
  the original shows traces of an IAR-like runtime, but it is not required).
- Must implement:
  - startup/vectors and peripheral initialisation (or adapt the sequence from an
    existing image),
  - USB handling through `0x10000000` (including High-Speed maxpacket 512 B),
  - dispatcher and required commands plus the event loop,
  - pin-driver bit-bang on PIOA.7/PIOB.6,
  - actual programming logic on registers `0x30000000`/`0x10080000` according to the
    target device protocol.
- There is no public SDK or source for the original runtime — this is reconstruction
  work. The safest approach is to start from an existing image template and replace
  algorithm functions while preserving the ABI/protocol.
- **Working reference:** `own_stack/fw/` — custom firmware built from scratch
  (`arm-none-eabi-g++`) based on `sded5-algo` and our findings; it loads through
  `loader.bin` and supports `7`, `0x0f`, `0x02`, `0x0b/0x0c`, `0x05/0x06`, `0x01`.
  Key points: inherit D14 state from the loader (no `USB_Init`), 16-bit D14 writes,
  direct `D14_INT` polling, MMU mapping of `0xFFF00000`, INIT/DONE sequence as in
  stock `resource180`. Details and results: `own_stack/README.en.md`,
  `docs/en/ANALIZA.md` §10.

### Packaging `.usb`
1. Build the ARM image (max `0x2fa00` B, raw, zero-pad if needed).
2. Choose a 16-byte ASCII-hex header (e.g. `5a17c0de20261219`).
3. Encrypt the XOR region (`tools/usb_algo.py encrypt --header ...` for `ALGO6/8`;
   for `ALGO7` check the raw format).
4. Save as `<name>.usb` in the appropriate `USBALGO6/7/8` directory.
5. Update the `USBALGO*.DAT` container (inverse of `tools/dat_unpack.py`).

## 5. Complete update — checklist

1. **Device record in the database:**
   - a new TLV record in `mic.wls` / `eprom.wls` / `bprom.wls` / `dsram.wls` /
     `pad.wls`,
   - a new 13-byte record in `device.wrz` (offset, category, A/B fields, salt).
2. **Algorithm:** `<name>.usb` in the chosen `USBALGO6/7/8` + repack `USBALGO*.DAT`.
3. **Pin-driver:** existing `.BIN` from `USBLIB` or a new Xilinx bitstream (only if
   a new FPGA pin-driver configuration is needed) + repack `USBLIB.DAT`.
4. **Parameters** `0x29c`: derived from the TLV record fields — verify the mapping to
   §3.4 fields (`FUN_0042ae9e`), especially pin masks, zones, timings and pin count.
5. **Database/ID/handshake:** normally unchanged as long as we use the existing
   programmer type (`run_init.ini`, `xeloem.id`, `FUN_0040a615`).
6. **Base firmware (`resource180`) only if:** we add new protocol commands, change
   the pin-driver format or common runtime behaviour. Then replace
   `RT_BINARYFILE/180` in `SP6100.EXE` (or distribute a custom client).
7. **Test:** on High-Speed (`dev.speed==3`): loader + algorithm → `cmd 0x0f` (tokens)
   → pin-driver → `cmd 0x0b/0x0c` → operation on the device.

## 6. What we already have and what is missing

- We have: `.usb` format + XOR, `usb_algo.py`/`build_own_usb.py` tools, a working
  live protocol (handshake, algorithm, pin-driver, `cmd 0x0b/0x0c`), database parser
  `xeltek_db.py`, a reference custom `.usb` (`out/own_usb/OWN_ALGO.usb`) with a
  replaced token, and a **complete custom stack** `own_stack/` (custom ARM firmware
  + host + `.usb` packaging; `OWN_STACK.usb`, header `5a17c0de20261220`), including
  a **custom XC2S50E bitstream** `own_stack/fpga/OWN_FPGA_XC2S50E.BIN` built in ISE
  6.3i under Wine and verified live (`INIT=1 DONE=1`, registers `0x30000010..16`;
  `own_stack/fpga/README.en.md`).
- Missing:
  - actual programming logic for a target device (the current firmware has protocol
    commands, pin-driver and register test; it lacks the full programming sequence
    for a specific chip),
  - full reproduction of challenge-response and TLV fields `0x19`/`0x1a`,
  - tooling to write `device.wrz`/`.wls` and repack `USB*.DAT` (currently we have a
    parser and unpacker only).
- Risk: a wrong pin-driver/algorithm can drive pins incorrectly; tests with a socketed
  device and verification of voltages/timings are mandatory.
