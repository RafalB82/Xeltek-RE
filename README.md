# Xeltek SUPERPRO 610P / 611S — reverse engineering

**Bilingual repository: [English](README.md) · [Polski](README.pl.md)**

![SP611S running `own_stack` — physical 20×4 LCD showing `Hacked by RafalB82`](docs/images/sp611s_lcd_hacked.jpeg)

Reverse-engineering notes, tools and a working custom stack for the Xeltek
SUPERPRO 610P/611S USB device programmer (application release
`nsp61x_2026-01-29`, hardware SP611S, AT91SAM9G20 + ISP1582 + Xilinx XC2S50E).
Everything here was derived from static analysis of the vendor software, live
tests on the programmer, and the public `beketata/sded5-*` project.

> **Scope and disclaimer.** The repository contains our own documentation,
> scripts, firmware and bitstream builds. **No vendor firmware, installer
> packages, device databases or extracted proprietary binaries are committed.**
> The vendor release ZIPs (`nsp61x*`, `nsp611s*`), unpacked `USBBIN`/`USBLIB`/
> `USBALGO*` trees and extracted Windows firmware blobs are intentionally
> git-ignored; the tools expect them locally in the project directory. The
> `research/sded5-*` directories are git submodules pointing to the original
> public upstream repositories. Following anything here can damage your
> programmer or a device in the socket. **You break it, you keep both pieces.**

---

## What is in this repository

| Path | Contents |
|---|---|
| [`docs/en/ANALYSIS.md`](docs/en/ANALYSIS.md) · [PL](docs/ANALIZA.md) | Main RE report: release map, USB layer, protocol, `.usb` format, device database, hardware architecture (AT91SAM9G20, ISP1582, XC2S50E), own stack and live results |
| [`docs/en/FIRMWARE_AND_USB.md`](docs/en/FIRMWARE_AND_USB.md) · [PL](docs/FIRMWARE_I_USB.md) | What `SP6100.EXE` uploads (loader, base firmware, pin-driver, `.usb`), custom `.usb` image, `own_stack` results |
| [`docs/en/BUILDING_UPDATE.md`](docs/en/BUILDING_UPDATE.md) · [PL](docs/BUDOWA_AKTUALIZACJI.md) | Anatomy of a `.usb` algorithm and a complete update checklist (database, algorithm, pin-driver, parameters) |
| [`docs/en/PINOUT_TEST_PLAN.md`](docs/en/PINOUT_TEST_PLAN.md) · [PL](docs/PLAN_TESTU_PINOUTU.md) | 48-pin socket pinout plan and 2026-12-23 live results (`xeltek_test48`, probe, D14 bus aliasing, DIP pin map) |
| [`docs/en/SP601SST_FPGA_ANALYSIS.md`](docs/en/SP601SST_FPGA_ANALYSIS.md) · [PL](docs/ANALIZA_SP601SST_FPGA.md) | Official SP611S self-test (`sp601SST.usb`): FPGA/pin-driver control, bitstream fetch, voltage calibration and 2026-12-24 live results |
| [`docs/en/SP6K_TEST_FPGA_ANALYSIS.md`](docs/en/SP6K_TEST_FPGA_ANALYSIS.md) · [PL](docs/ANALIZA_SP6K_TEST_FPGA.md) | Analysis of the 144-pin `sp6k__st.usb` test (`Xeltek-6100N-Test.zip`) and comparison with SP611S FPGA/pin-driver |
| [`docs/en/HARDWARE_BOARDS_PHOTO_GUIDE.md`](docs/en/HARDWARE_BOARDS_PHOTO_GUIDE.md) · [PL](docs/SPRZET_PLYTY_FOTOGRAFIE.md) | **32 full-resolution photos** of all four SP611S boards (top/bottom/details), indexed with IC markings, connectors and inter-board wiring |
| [`docs/en/SP611S_EXTENSION_ANALYSIS.md`](docs/en/SP611S_EXTENSION_ANALYSIS.md) · [PL](docs/MOZLIWOSCI_ROZSZERZENIA_SP611S.md) | Potential SP611S functionality extensions (voltage/clock glitching, power control, ISE 10.1 evaluation results) |
| [`docs/en/LCD.md`](docs/en/LCD.md) · [PL](docs/LCD.md) | SP611S LCD (20×4 HD44780): data port `0x30040004`, control pins, HD44780 sequences and `own_stack` LCD driver |
| [`docs/en/BUZZER_SOUND_AND_MIDI.md`](docs/en/BUZZER_SOUND_AND_MIDI.md) · [PL](docs/BUZZER_DZWIEK_I_MIDI.md) | Piezo buzzer sound analysis (`0x30040000` bit `0x08`), TC0 timing calibration (`31/10` vs stock `31/20`), `own_stack` tone/melody commands `0x31`/`0x32` and `tools/midi_to_c.py` converter with Axel F case study |
| [`docs/en/SPI_FLASH_FRAM_AE801.md`](docs/en/SPI_FLASH_FRAM_AE801.md) · [PL](docs/SPI_FLASH_FRAM_AE801_PL.md) | MPU board memory/ID map (`SP6K MPU BOARD`): T48 verification of `AT45DB161E` boot flash (+128 B OTP/UID), `MB85RC16` FRAM (`U9`, PA23/PA24), `AE801`/`AE81` protocol from resident decompilation, and read-only `own_stack` SPI0 dumper (`cmd 0x30`, `tools/spi_flash_dump.py`) |
| [`own_stack/README.en.md`](own_stack/README.en.md) · [PL](own_stack/README.md) | Custom ARM firmware for the programmer, Python host tools, `.usb` packaging and the rebuilt XC2S50E bitstream |
| [`own_stack/fpga/README.en.md`](own_stack/fpga/README.en.md) · [PL](own_stack/fpga/README.md) | XC2S50E bitstream rebuilt from `sded5-fpga` with ISE 6.3i/Wine and native ISE 10.1 (`OWN_FPGA_XC2S50E*.BIN`, both live-verified) |
| [`own_stack/fpga/pinout/README.en.md`](own_stack/fpga/pinout/README.en.md) · [PL](own_stack/fpga/pinout/README.md) | 48-line socket test/probe bitstreams, SP611S 48-ball list, full DIP-48 pin map and D14/USB EBI aliasing notes |
| [`tools/`](tools/) | RE and protocol tooling: `.usb` decrypt/encrypt, database parser, unpackers, live probes, safe Rigol DP832 power-cycle helper |
| [`analysis/`](analysis/) | Ghidra decompilation extracts and analysis helper scripts |
| [`live/`](live/) | Protocol captures and test logs from the live SP611S sessions |
| `research/sded5-*` | Submodules: public `beketata/sded5-algo`, `sded5-fpga`, `sded5-prog` (upstream references) |

## Key findings in one screen

- **Programmer hardware:** ARM926EJ-S **Atmel AT91SAM9G20**, SDRAM at `0x20000000`,
  USB controller **Philips/NXP ISP1581/ISP1582 (D14)** at `0x10000000` (gives
  USB 2.0 High-Speed), FPGA **Xilinx XC2S50E** at `0x30000000` (pin-driver).
  Stock plug-ins are bare-metal ARM images loaded at `0x20000000` (`loader.bin`
  at `0x20200000`); the pin-driver `.BIN` is a 78 756 B XC2S50E bitstream
  bit-banged onto the FPGA through PIOA.7/PIOB.6.
- **USB protocol:** 12 B command header (`cmd`, `flag`, `addr`, `len`) on PIPE02
  plus data on PIPE00/01 and 0x40 B status/event packets on PIPE03. Requires
  **USB High-Speed** (`dev.speed == 3`, EP2 bulk 512 B); Full-Speed enumeration
  causes ZLP/EPIPE and can hang the stock firmware.
- **`.usb` format:** 16-byte ASCII-hex header + ARM image with a partial XOR
  region (`MD5("Hash Code(61xx) is " + header)[:16]`, 592 blocks of 16 B every
  32 B from offset `0x110`). `SP6100.EXE` decrypts on the PC and uploads the
  plain image.
- **Device database:** `device.wrz` index (416 manufacturers, 104 259 device
  records) + TLV records in `*.wls`; a device entry selects the `.usb`
  algorithm (tag `0x09`), the pin-driver `.BIN` (tag `0x0e`/`0x0f`/`0x21..0x23`)
  and parameters packed into the `0x29c` block.
- **Custom stack (`own_stack/`) verified live on SP611S High-Speed:** custom ARM
  firmware (`12 054` B) loaded through `loader.bin` answers commands `7`, `0x0f`,
  `0x02`, `0x0b/0x0c`, `0x05/0x06`, `0x01`; `.usb` packaging
  `OWN_STACK.usb` (`5a17c0de20261220`); custom XC2S50E bitstream
  `OWN_FPGA_XC2S50E.BIN` loads with `INIT=1 DONE=1` and its registers
  `0x30000010..16` were verified (write/read `0xA55A`, `0x1234`, write-protect
  via `enable_reg`).
- **XC2S50 vs XC2S50E:** public `sded5.mcs` is 69 900 B (XC2S50) and leaves
  `DONE=0` on the XC2S50E board; rebuilding `xeltek.v` for `xc2s50e-6ft256`
  in ISE 6.3i yields a valid 78 756 B bitstream (`OWN_FPGA_XC2S50E.BIN`).
- **Native Linux ISE 10.1:** the full ISE Design Suite 10.1 DVD from
  `ISE_DS.tar` was installed natively (`/home/rafal/ise101_inst/ISE`);
  `own_stack/fpga/build_ise101.sh` builds the original `xeltek.v`/`xeltek.ucf`
  without any source/UCF patches and produces
  `own_stack/fpga/ise101/OWN_FPGA_XC2S50E_ISE101.BIN` (78 756 B, SHA-256
  `9cc4f10aff05d129f8772de28fb64a14534b7170522704e12cd535cdb170b7be`),
  **live-verified 2026-12-23** (`cmd 2` → `INIT=1 DONE=1`, registers
  `0x30000010..16` OK; log `own_stack/live/pinout/ise101_test.log`).
- **48-pin DIP ZIF socket pinout and FPGA tests (live 2026-12-23):**
  `own_stack/fpga/pinout/` contains `xeltek_probe` (152 free FT256 inputs;
  identified the actual 48 socket balls), `xeltek_test48` (48-line IOBUF test
  with OE/OUT/IN; 48/48 lines passed at 3.3 V bias), the full DIP pin 1..48 →
  ball map (`sp611s_socket_pinmap.csv`), the stock `GENERAL~` channel map
  (`stock_general_channel_map.csv`: pins 1..24 → CH00..CH23, pins 25..48 →
  CH47..CH24), and the D14/USB EBI aliasing finding
  (writable FPGA registers must avoid `A_i` 12, 13, 14, 16, 22). The 40-line
  socket map in `research/sded5-fpga/xeltek.ucf` is not valid for SP611S (only
  14/40 balls match). Details: `own_stack/fpga/pinout/README.en.md`.
  `own_stack` still does not control socket power or static keys
  (`cmd 8/18/79/136` are no-ops).

## Custom stack — build and test

```bash
# firmware (arm-none-eabi-gcc/g++ 14.2.1)
cd own_stack/fw && make
# package .usb and convert the public MCS bitstream
cd ../.. && python3 own_stack/host/build_usb.py
# XC2S50E bitstream (requires ISE 6.3i in Wine prefix /home/rafal/.wine-ise)
own_stack/fpga/build_ise63.sh
```

Live tests run on the Raspberry Pi (`usb-gateway`) after unbinding `usbip-host`
for `1-1.4`; the programmer must enumerate at High-Speed. Power is switched via
Rigol DP832 CH2 (12 V / 1 A) with `tools/rigol_cycle.py` — never change the
voltage/current setpoints; switch OFF, wait until current is ~0 A and at least
2 s, then ON.

## Current hardware state (last recorded 2026-12-23, after power off)

- Rigol DP832A: **CH1 OFF, CH2 OFF, CH3 OFF**; settings unchanged (CH1
  3.300 V / 0.020 A, CH2 12.001 V / 1.000 A, CH3 5.250 V / 3.000 A);
  all measured 0.0000 V / 0.0000 A / 0.000 W after OFF. CH1−/CH2− common
  ground connection remains in the fixture.
- Programmer **unpowered** (no `6022:5000` on USB); volatile `own_stack`
  firmware and FPGA bitstream were lost — next session reload loader +
  `OWN_STACK` + chosen bitstream. `usbip-host` was unbound for `1-1.3`;
  `usbgw-autoatach.timer` on zimaboard restarted and active.
- `rigol-overlay.service` on the Pi: active (restarted after SCPI accesses).
- **O-007 pinout completed:** 48 socket balls identified, full DIP 1..48 map
  in `own_stack/fpga/pinout/sp611s_socket_pinmap.csv`, `xeltek_test48`
  passed 48/48 at BIAS=3.3 V, and stock `GENERAL~` channel map completed
  (`stock_general_channel_map.csv`: pins 1..24 → CH00..CH23, pins 25..48 →
  CH47..CH24). Remaining: build the target pin-driver on these 48 balls and
  run a real-device test (choose chip + VCC/GND supply). Note: killing a host
  client mid-command can leave a stale status packet on EP1 IN; drain/retry
  on next open.

## Documentation languages

Every document has an English and a Polish version (English files live in `docs/en/` with
English filenames; Polish files live in `docs/` with Polish filenames):

- [`docs/en/ANALYSIS.md`](docs/en/ANALYSIS.md) (EN) · [`docs/ANALIZA.md`](docs/ANALIZA.md) (PL)
- [`docs/en/FIRMWARE_AND_USB.md`](docs/en/FIRMWARE_AND_USB.md) (EN) · [`docs/FIRMWARE_I_USB.md`](docs/FIRMWARE_I_USB.md) (PL)
- [`docs/en/BUILDING_UPDATE.md`](docs/en/BUILDING_UPDATE.md) (EN) · [`docs/BUDOWA_AKTUALIZACJI.md`](docs/BUDOWA_AKTUALIZACJI.md) (PL)
- [`docs/en/PINOUT_TEST_PLAN.md`](docs/en/PINOUT_TEST_PLAN.md) (EN) · [`docs/PLAN_TESTU_PINOUTU.md`](docs/PLAN_TESTU_PINOUTU.md) (PL)
- [`docs/en/SP601SST_FPGA_ANALYSIS.md`](docs/en/SP601SST_FPGA_ANALYSIS.md) (EN) · [`docs/ANALIZA_SP601SST_FPGA.md`](docs/ANALIZA_SP601SST_FPGA.md) (PL)
- [`docs/en/SP6K_TEST_FPGA_ANALYSIS.md`](docs/en/SP6K_TEST_FPGA_ANALYSIS.md) (EN) · [`docs/ANALIZA_SP6K_TEST_FPGA.md`](docs/ANALIZA_SP6K_TEST_FPGA.md) (PL)
- [`docs/en/HARDWARE_BOARDS_PHOTO_GUIDE.md`](docs/en/HARDWARE_BOARDS_PHOTO_GUIDE.md) (EN) · [`docs/SPRZET_PLYTY_FOTOGRAFIE.md`](docs/SPRZET_PLYTY_FOTOGRAFIE.md) (PL)
- [`docs/en/SP611S_EXTENSION_ANALYSIS.md`](docs/en/SP611S_EXTENSION_ANALYSIS.md) (EN) · [`docs/MOZLIWOSCI_ROZSZERZENIA_SP611S.md`](docs/MOZLIWOSCI_ROZSZERZENIA_SP611S.md) (PL)
- [`docs/en/LCD.md`](docs/en/LCD.md) (EN) · [`docs/LCD.md`](docs/LCD.md) (PL)
- [`docs/en/BUZZER_SOUND_AND_MIDI.md`](docs/en/BUZZER_SOUND_AND_MIDI.md) (EN) · [`docs/BUZZER_DZWIEK_I_MIDI.md`](docs/BUZZER_DZWIEK_I_MIDI.md) (PL)
- [`docs/en/SPI_FLASH_FRAM_AE801.md`](docs/en/SPI_FLASH_FRAM_AE801.md) (EN) · [`docs/SPI_FLASH_FRAM_AE801_PL.md`](docs/SPI_FLASH_FRAM_AE801_PL.md) (PL)
- [`own_stack/README.en.md`](own_stack/README.en.md) (EN) · [`own_stack/README.md`](own_stack/README.md) (PL)
- [`own_stack/fpga/README.en.md`](own_stack/fpga/README.en.md) (EN) · [`own_stack/fpga/README.md`](own_stack/fpga/README.md) (PL)
- [`own_stack/fpga/pinout/README.en.md`](own_stack/fpga/pinout/README.en.md) (EN) · [`own_stack/fpga/pinout/README.md`](own_stack/fpga/pinout/README.md) (PL)

Polish documents are the original working notes; `docs/en/` holds their English
translations.

## License

MIT — see [`LICENSE`](LICENSE). Third-party vendor software and the public
`beketata/sded5-*` repositories are not redistributed here; their own licenses
and copyrights apply.