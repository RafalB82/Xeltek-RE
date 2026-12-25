# Photographic hardware guide — Xeltek SP611S / SP6100 programmer boards

Date: **2026-12-25**. A set of **32 photos** of the four boards that make up the
programmer (disassembled into individual PCBs). Images are full resolution
**4032 × 3024 px**, EXIF orientation normalized and EXIF metadata stripped for
privacy, stored as progressive JPEG q80 (**~38 MiB total**). Files carry descriptive
names while preserving the original camera number (`IMG_…`) for traceability.

The purpose is to close a gap in public photographic documentation of this programmer
family: until now the repository only had a photo of the LCD banner
(`images/sp611s_lcd_hacked.jpeg`), with no published photos of the PCBs, IC markings,
connectors, or the board stack assembly.

> Only **photographs** and this documentation are published — no firmware memory
> dumps, MIDI files, or video recordings are included. Companion technical documents:
> [`ANALYSIS.md`](ANALYSIS.md) *(EN)* / [`ANALIZA.md`](../ANALIZA.md) *(PL)*,
> [`FIRMWARE_AND_USB.md`](FIRMWARE_AND_USB.md),
> [`LCD.md`](LCD.md), [`SP6K_TEST_FPGA_ANALYSIS.md`](SP6K_TEST_FPGA_ANALYSIS.md),
> and [`PINOUT_TEST_PLAN.md`](PINOUT_TEST_PLAN.md).

---

## 1. The four boards

| Board | Silkscreen | Role | Assembly sticker |
|---|---|---|---|
| **`motherboard`** | **`SP6K MPU BOARD`** · `Copyright XELTEK 2009.09` | ARM CPU, USB High-Speed, SDRAM, boot flash, FRAM, CF slot, V1–V4 DAC, `AE81`/`AE801` security logic | *(no sticker in this set; IC date codes 2014/2015)* |
| **`fpga_board`** | **`SP3000A IO BOARD`** · `Copyright XELTEK 2008.03` | Xilinx Spartan-IIE `XC2S50E` FPGA, shift registers and IO buffers | **`XELT-28` `150518294`** → 2015-05-18 |
| **`socket_board`** | **`SP3000A DRV BOARD`** · `Copyright XELTEK 2008.03` | Pin-driver board with built-in **ARIES ZIF-48** socket | **`XELT-27` `150519286`** → 2015-05-19 |
| **`psu_board`** | **`SPAT POWER BOARD`** · `Copyright XELTEK 2007.06` | Programmable V1–V4 supplies, DC-DC converters, calibration trimmers | **`XELT-18` `150508503`** → 2015-05-08 |

The PCB designs date from **2007–2009** (shared `SP6K`/`SP3000A`/`SPAT` platform used
across the SuperPro family); this unit was assembled in **May 2015**, confirmed both by
the `XELT-*` assembly stickers and IC date codes (`1407`, `1502`, `1503`).

### Overview views (TOP)

| `SP6K MPU BOARD` | `SP3000A IO BOARD` |
|---|---|
| ![SP6K MPU BOARD top side](../images/boards/motherboard/sp6k_mpu_board_top_IMG_1263.jpeg) | ![SP3000A IO BOARD top side](../images/boards/fpga_board/sp3000a_io_board_top_IMG_1271.jpeg) |

| `SP3000A DRV BOARD` | `SPAT POWER BOARD` |
|---|---|
| ![SP3000A DRV BOARD top side with ZIF-48](../images/boards/socket_board/sp3000a_drv_board_top_IMG_1280.jpeg) | ![SPAT POWER BOARD top side](../images/boards/psu_board/spat_power_board_top_IMG_1290.jpeg) |

Coverage: `motherboard` contains **TOP only** (1 overview + 4 close-ups); for the other
three boards both **TOP, BOTTOM and detail shots** are provided.

---

## 2. Complete photo index (32 files)

Click a filename to open the full-resolution image — fine laser markings (`45DB161E`,
`RC16`, `XC2S50E`, `SP3232EEN`, `TLC7225C`) remain legible when zoomed.

### 2.1 `motherboard` — `SP6K MPU BOARD` (`images/boards/motherboard/`)

| File | Side / view | Visible components |
|---|---|---|
| [sp6k_mpu_board_top_IMG_1263.jpeg](../images/boards/motherboard/sp6k_mpu_board_top_IMG_1263.jpeg) | **TOP — full board** | U4 AT91SAM9G20-CU, U6/U7 SDRAM, U8 flash, U9 FRAM, U10 HCT245, U11 TLC7225C, U12 ISP1582BS, U13 AE81, U14 AE801, U1 AMS1117-1.5, U3 SP3232EEN, SPK1, CF, USB Type-B, J7, J4/J5/J6, JP1/JP2 |
| [sp6k_mpu_board_detail_u8_flash_IMG_1265.jpeg](../images/boards/motherboard/sp6k_mpu_board_detail_u8_flash_IMG_1265.jpeg) | close-up **U8** | **Adesto `45DB161E`** (`adesto1451`, `SHD`) — SPI boot flash; nearby `R13`, `R14`/`R15` (`101`), `S4` |
| [sp6k_mpu_board_detail_u9_fram_IMG_1266.jpeg](../images/boards/motherboard/sp6k_mpu_board_detail_u9_fram_IMG_1266.jpeg) | close-up **U9** | **Fujitsu FRAM `RC16`** (`MB85RC16`, lot `E11503`), R14/R15 `101` (100 Ω), C57, unpopulated 2×10 through-hole block |
| [sp6k_mpu_board_detail_ae81_ae801_IMG_1267.jpeg](../images/boards/motherboard/sp6k_mpu_board_detail_ae81_ae801_IMG_1267.jpeg) | close-up **U13/U14** | QFP-100 **`XELTEK AE81`** corner and SOIC-8 Xeltek logo **`AE8D1`/`AE801`**, C17/C18, R6/R7, crystal Y2 (`TARO`) and traces toward U13 |
| [sp6k_mpu_board_detail_u12_usb_IMG_1268.jpeg](../images/boards/motherboard/sp6k_mpu_board_detail_u12_usb_IMG_1268.jpeg) | close-up **U12** | **`ISP1582BS`** (QFP-48, `78DCT BZ`, `D78126`), crystal Y3, RR19/R20/R16, C57/C64 |

### 2.2 `fpga_board` — `SP3000A IO BOARD` (`images/boards/fpga_board/`)

| File | Side / view | Visible components |
|---|---|---|
| [sp3000a_io_board_top_IMG_1271.jpeg](../images/boards/fpga_board/sp3000a_io_board_top_IMG_1271.jpeg) | **TOP — full board** | U1 Xilinx FPGA, U5–U11, `JP2` (long female stack socket), `JP1` (2×10), Shinmei relay, `G25–G48`, `R1–R97`, `M7` diodes, C20 220 µF/16 V |
| [sp3000a_io_board_detail_u5_u6_u7_IMG_1272.jpeg](../images/boards/fpga_board/sp3000a_io_board_detail_u5_u6_u7_IMG_1272.jpeg) | close-up right column | **`U7`, `U6`, `U5` = `74HC4094D`** (NXP), `R74–R97` (`221`/`122`) |
| [sp3000a_io_board_detail_left_drivers_IMG_1273.jpeg](../images/boards/fpga_board/sp3000a_io_board_detail_left_drivers_IMG_1273.jpeg) | close-up left column | **`U9`/`U11`/`U8`/`U10`**: alternating `74HC4094D` and `ULN2003A`, `M7` diodes, `Q1–Q13`, `DP*` |
| [sp3000a_io_board_detail_jp2_resistors_IMG_1274.jpeg](../images/boards/fpga_board/sp3000a_io_board_detail_jp2_resistors_IMG_1274.jpeg) | close-up `JP2`/`R` | `R13–R24` (`221`/`122`) and female header `JP2` |
| [sp3000a_io_board_detail_jp2_transistors_IMG_1275.jpeg](../images/boards/fpga_board/sp3000a_io_board_detail_jp2_transistors_IMG_1275.jpeg) | close-up `G25–G48` | `JP2`, SOT-23 transistors **`G48`→`G25`**, `DP*`, silkscreen `SP3000A IO BOARD 2008.03` |
| [sp3000a_io_board_bottom_IMG_1276.jpeg](../images/boards/fpga_board/sp3000a_io_board_bottom_IMG_1276.jpeg) | **BOTTOM — full board** | `XELT-28 150518294` sticker, male IDC **`JP3` and `JP4`**, U2–U4, `G1–G24`, `R25–R73`, `DP13–DP23`, `RP1–RP6` |
| [sp3000a_io_board_detail_u2_u3_u4_IMG_1277.jpeg](../images/boards/fpga_board/sp3000a_io_board_detail_u2_u3_u4_IMG_1277.jpeg) | close-up **U2–U4** | **3× `74HC4094D`** (NXP), `R50–R73` (`221`), `G1–G17` |
| [sp3000a_io_board_detail_jp4_g1_g24_IMG_1278.jpeg](../images/boards/fpga_board/sp3000a_io_board_detail_jp4_g1_g24_IMG_1278.jpeg) | close-up **`JP4`** | Male shrouded IDC header and `G1–G12` transistor row |
| [sp3000a_io_board_detail_rp_nets_IMG_1279.jpeg](../images/boards/fpga_board/sp3000a_io_board_detail_rp_nets_IMG_1279.jpeg) | close-up **`RP1–RP6`** | Resistor networks: narrow SOP-8 `RP4–RP6` marked **`103` (10 kΩ)** and wider `RP1–RP3` |

### 2.3 `socket_board` — `SP3000A DRV BOARD` (`images/boards/socket_board/`)

| File | Side / view | Visible components |
|---|---|---|
| [sp3000a_drv_board_top_IMG_1280.jpeg](../images/boards/socket_board/sp3000a_drv_board_top_IMG_1280.jpeg) | **TOP — full board** | **ARIES ZIF-48 socket**, 4 red insulating washers/screws, `Q49–Q96`, `M7` diodes, `RP25–RP48`, `U14–U26` |
| [sp3000a_drv_board_detail_left_upper_IMG_1281.jpeg](../images/boards/socket_board/sp3000a_drv_board_detail_left_upper_IMG_1281.jpeg) | close-up upper left | **`U20`/`U14`/`U21`** (`ULN2003A`, `74HC4094D`), `RP26`/`RP38`/`RP39`, `Q50–Q60`, `D2–D12` |
| [sp3000a_drv_board_detail_left_lower_IMG_1282.jpeg](../images/boards/socket_board/sp3000a_drv_board_detail_left_lower_IMG_1282.jpeg) | close-up lower left | **`U22`/`U16`**, `RP28`/`RP41`/`RP29`/`RP42`/`RP30`, `Q61–Q70`, `D10–D24` |
| [sp3000a_drv_board_detail_right_upper_IMG_1283.jpeg](../images/boards/socket_board/sp3000a_drv_board_detail_right_upper_IMG_1283.jpeg) | close-up upper right | **`U18`/`U24`/`U17`**, `RP32–RP34`, `Q77–Q86`, `M7` |
| [sp3000a_drv_board_detail_right_zif_IMG_1284.jpeg](../images/boards/socket_board/sp3000a_drv_board_detail_right_zif_IMG_1284.jpeg) | close-up ZIF / right | `ARIES` molding, **`U26`, `U19`, `U25`, `U18`**, `RP33–RP36`, `Q82–Q96`, `C7` |
| [sp3000a_drv_board_bottom_IMG_1285.jpeg](../images/boards/socket_board/sp3000a_drv_board_bottom_IMG_1285.jpeg) | **BOTTOM — full board** | `XELT-27 150519286` sticker, 4 white nylon standoffs, **`JP1` (2×10)** and **`JP2` (stack header)**, `Q1–Q48`, `U1–U13`, `102`/`103` resistor networks, 220 µF/16 V cap |
| [sp3000a_drv_board_detail_bottom_right_IMG_1286.jpeg](../images/boards/socket_board/sp3000a_drv_board_detail_bottom_right_IMG_1286.jpeg) | close-up bottom right | **`U7` (`ULN2003A`), `U1` (`74HC4094D`), `U8`, `U9`**, `Q2–Q13`, `RP1/RP2/RP3/RP14/RP15` |
| [sp3000a_drv_board_detail_bottom_u2_u3_u9_IMG_1287.jpeg](../images/boards/socket_board/sp3000a_drv_board_detail_bottom_u2_u3_u9_IMG_1287.jpeg) | close-up bottom lower right | **`U2` (`74HC4094D`), `U9` (`ULN2003A`)**, `Q10–Q20`, `102`/`103` networks |
| [sp3000a_drv_board_detail_bottom_left_IMG_1288.jpeg](../images/boards/socket_board/sp3000a_drv_board_detail_bottom_left_IMG_1288.jpeg) | close-up bottom left | **`U4` (`74HC4094D`), `U11` and `U10` (`ULN2003A`)**, `JP1`, `Q28–Q48` |
| [sp3000a_drv_board_detail_bottom_u5_u6_u13_IMG_1289.jpeg](../images/boards/socket_board/sp3000a_drv_board_detail_bottom_u5_u6_u13_IMG_1289.jpeg) | close-up bottom upper left | **`U6`, `U13` (`ULN2003A`), `U5`, `U12`, `U11`**, `Q1–Q48` |

### 2.4 `psu_board` — `SPAT POWER BOARD` (`images/boards/psu_board/`)

| File | Side / view | Visible components |
|---|---|---|
| [spat_power_board_top_IMG_1290.jpeg](../images/boards/psu_board/spat_power_board_top_IMG_1290.jpeg) | **TOP — full board** | 3× `MC34063`, Würth `221` inductors, 3× `LM317T` on heatsinks, `U4 AMS1117-1.8`, `U7 MC34074DG`, `LM336-5.0`, `VR1–VR3`, electrolytics, white power connector |
| [spat_power_board_detail_lm317t_IMG_1291.jpeg](../images/boards/psu_board/spat_power_board_detail_lm317t_IMG_1291.jpeg) | close-up regulators | Two **ST `LM317T`** on finned heatsinks, `U2` (`34063`), `VR1–VR3` |
| [spat_power_board_detail_u7_ams1117_IMG_1292.jpeg](../images/boards/psu_board/spat_power_board_detail_u7_ams1117_IMG_1292.jpeg) | close-up **U7/U4** | **`MC34074DG`** (ON Semi quad op-amp), **`AMS1117-1.8` (`U4`)**, `221` inductor |
| [spat_power_board_detail_mc34063_l1_l3_IMG_1293.jpeg](../images/boards/psu_board/spat_power_board_detail_mc34063_l1_l3_IMG_1293.jpeg) | close-up **`U1`/L1/L3** | **`U1` = `34063 PGCCA`**, inductors `L1`, `L3` (`221`), `SS14` diodes, 47 µF/50 V cap |
| [spat_power_board_detail_u7_inductor_IMG_1294.jpeg](../images/boards/psu_board/spat_power_board_detail_u7_inductor_IMG_1294.jpeg) | close-up `U7`/inductor | **`MC34074DG`**, **`AMS1117-1.8`**, Würth `221` inductor, `SS14` |
| [spat_power_board_detail_lm336_mc34074_IMG_1295.jpeg](../images/boards/psu_board/spat_power_board_detail_lm336_mc34074_IMG_1295.jpeg) | close-up reference | **`LM336 M5.0`** (5 V reference, designator `Q3`), **`MC34074DG` (`U7`)**, trimmer `VR3` |
| [spat_power_board_detail_u2_ss14_IMG_1296.jpeg](../images/boards/psu_board/spat_power_board_detail_u2_ss14_IMG_1296.jpeg) | close-up **`U2`/L2** | **`U2` = `34063 PGCCA`**, `221` inductor, `SS14`, `VR1` |
| [spat_power_board_bottom_IMG_1297.jpeg](../images/boards/psu_board/spat_power_board_bottom_IMG_1297.jpeg) | **BOTTOM — full board** | `SPAT POWER BOARD 2007.06`, `XELT-18 150508503` sticker, female header, **4 bundles of wide power traces** to tinned solder pads, 3 red insulated standoffs |

---

## 3. Component inventory by board

### `SP6K MPU BOARD` (TOP)
| Designator | IC | Function / firmware link |
|---|---|---|
| **U4** | Atmel **`AT91SAM9G20-CU`** (BGA-217, `1502`) | ARM926EJ-S CPU; EBI CS0 USB, CS1 SDRAM, CS2 I/O logic |
| **U6, U7** | 2× Winbond **`W9825G6KH-6`** (256 Mbit = 32 MB each) | **64 MB SDRAM** at `0x20000000` |
| **U8** | Adesto **`45DB161E`** (`AT45DB161E`, `SHD`) | **SPI boot flash** on SPI0 (`PA0–PA3`), 4096×528 B + 128 B OTP; resident firmware |
| **U9** | Fujitsu **`MB85RC16`** (short marking **`RC16`**) | **16 Kbit (2 KB) FRAM** on bit-banged I²C (`PA23=SDA`, `PA24=SCL`); written only in offline CF mode (`WRITE FR RAM ERROR!` on missing ACK) |
| **U12** | NXP/Philips **`ISP1582BS`** (QFP-48) + crystal **Y3** | **USB 2.0 High-Speed** controller at `0x10000000` (D14 interface), USB Type-B socket |
| **U11** | TI **`TLC7225C`** (SOIC-20) | **Quad DAC** — analog outputs **V1–V4** (`0x30040008 + 2*ch`) |
| **U10** | **`74HCT245`** (SOIC-20) | Octal bus transceiver/buffer |
| **U3** | **`SP3232EEN`** (SOIC-16) | RS-232 transceiver; `DS1` LED nearby |
| **U13** | **Xeltek `AE81`** (QFP-100, `1407`) | Xeltek custom logic: EBI glue logic, `AE801` serial bridge, `0x30040000` bus |
| **U14** | **Xeltek `AE801`** (`AE8D1`, SOIC-8) + crystal **Y2 (`TARO`)** | 8-pin ID / anti-clone microcontroller (programmer model/serial; a second one in DX/CX socket adapters stores adapter type and cycle count) |
| **U1** | **`AMS1117-1.5`** (SOT-223) | 1.5 V linear regulator |
| **U2** | SOT-23-5 | Small USB-side power/control IC |
| — | `RR*` **`270`** (27 Ω), `R14/R15` **`101`** (100 Ω), `SPK1`, `J7` | Bus series damping, FRAM line resistors, buzzer (`0x30040000` bit `0x08`), RTC battery holder |

Connectors: CF 50-pin, USB Type-B, male IDC `J4` / `J5`, single-row **1×7 `J6`** (JTAG/debug),
fine-pitch female stack sockets `JP1` and `JP2` (~1.27 mm pitch), unpopulated
**2×10 (20-pin)** and **3-pin** footprints.

### `SP3000A IO BOARD` (TOP + BOTTOM)
| Designator | IC | Function |
|---|---|---|
| **U1** | Xilinx Spartan-IIE **`XC2S50E-6FT256`** (**BGA FT256**, `XC2S50E`, `FTG256`, `-6C`) | **Pin-driver FPGA** — the only target of 78,756 B `.BIN` bitstreams loaded via `cmd 2` |
| **U2–U9** | **8× NXP `74HC4094D`** (`U2–U4` bottom, `U5–U7` and `U8–U9` top) | 8-bit serial-in/parallel-out shift registers (64 outputs) |
| **U10, U11** | **2× TI `ULN2003A`** | 7-channel Darlington sink drivers (Shinmei relay coil / loads) |
| — | `G1–G24` (bottom) + `G25–G48` (top) transistors, `DP*` / `D5` and `M7` diodes, `RP1–RP6` (`103`), `221`/`122` resistors, `C20` 220 µF/16 V | Interface / clamp / channel buffer stage for 48 IO lines |
| — | `JP1` **female 2×10** (20 pin), `JP2` **long female stack socket**, `JP3`/`JP4` **male IDC** (bottom) | Board stack and ribbon-cable interconnect |

### `SP3000A DRV BOARD` (TOP + BOTTOM)
| Element | Count / designators | Function |
|---|---|---|
| **Socket** | **ZIF-48 `ARIES`** | 48-pin socket for the DUT / DX0001 adapter |
| **`74HC4094D`** | **12×**: `U1–U6` (bottom), `U14–U19` (top) | 96 shift-register outputs driving the pin-driver stage |
| **`ULN2003A`** | **14×**: `U7–U13` (bottom), `U20–U26` (top) | 98 Darlington channels for power/pin switching |
| **Transistors** | **96×**: `Q1–Q48` (bottom) + `Q49–Q96` (top) | Two switching/driver transistors per ZIF socket pin |
| **Passives** | `M7` diodes (SMA), `RP*` `102` (1 kΩ) and `103` (10 kΩ) / `331` networks, 220 µF/16 V cap | Clamps, base/pull-down resistors, decoupling |
| **Connectors** | **`JP2`** long male stack header (mates with female `JP2` on IO board), **`JP1`** male 2×10 (20 pin), 4 white nylon standoffs | Board stack and connection to `SP3000A IO BOARD` |

### `SPAT POWER BOARD` (TOP + BOTTOM)
| Element | Designators | Function |
|---|---|---|
| **DC-DC converters** | **3× `MC34063`** (`U1`, `U2` + third), 3× Würth **`221` (220 µH)** inductors, **`SS14`** Schottky diodes | Pre-regulation for programmable voltage rails |
| **Linear regulators** | **3× ST `LM317T` on heatsinks + `U8` `LM317`** = 4× LM317, **`U4` `AMS1117-1.8`**, SOT-89 **`78L15`** (`Q1`) | Clean programmable V1–V4 rails and auxiliary supply |
| **Analog / calibration** | **`U7` `MC34074DG`** (quad op-amp), **`LM336-5.0`** (`Q3`), **trimmers `VR1–VR3`** | Regulation loops, 5 V reference, manual voltage calibration |
| **Power & bottom** | White Molex power connector, 470 µF/35 V and 47 µF/50 V electrolytics; bottom side: female header + **4 bundles of wide power traces** to grouped tinned solder pads and 3 red insulated standoffs | Power input and high-current distribution to the pin drivers |

---

## 4. Inter-board connections and signal / power flow

```text
PC (USB High-Speed)
  → USB Type-B → U12 ISP1582BS (MPU, Y3 crystal) → EBI CS0 → U4 AT91SAM9G20
       ├─ U6+U7 SDRAM 64 MB (0x20000000)
       ├─ U8 AT45DB161E (SPI0) — boot / resident firmware
       ├─ U9 MB85RC16 (I²C PA23/PA24) — FRAM
       ├─ CF 50-pin (0x10080000) — offline mode
       ├─ U13 AE81 ↔ U14 AE801 — anti-clone ID / RSA
       ├─ SPK1 (0x30040000 bit 0x08) + DS1 LED
       ├─ U11 TLC7225C (DAC V1–V4) ──────────────► SPAT POWER BOARD
       │                                            MC34063 ×3 + LM317 ×4
       │                                            + VR1–VR3 + LM336-5 + MC34074
       │                                            → V1–V4 rails / high currents
       │                                            → wide copper traces on BOTTOM
       │                                                      │
       └─ FPGA config bit-bang (cmd 2):                       │ driver / pin supply
          PA7 CCLK, PB6 DIN, PA13 PROGRAM, PA14 DONE, PC6 INIT
              │  (via stack headers)
              ▼
      ┌─────────────────────────────┐
      │ SP3000A IO BOARD            │
      │ U1 Xilinx XC2S50E-6FT256    │ ◄─ .BIN bitstream from PC (78,756 B)
      │ 8× 74HC4094D + 2× ULN2003A  │
      │ G1–G48 + Shinmei relay      │
      └──────┬──────────────────────┘
             │ JP2 (female IO ↔ male DRV stack header) + JP1 2×10
             ▼
      ┌─────────────────────────────┐
      │ SP3000A DRV BOARD           │
      │ 12× 74HC4094D + 14× ULN2003A│
      │ 96 transistors Q1–Q96       │
      │ + M7 diodes + RP* networks  │
      └──────┬──────────────────────┘
             ▼
      ZIF-48 ARIES → DUT / DX/CX socket adapter
```

Key dependencies confirmed by the photos and code:
- **U1 `XC2S50E-6FT256` on the IO board** is the physical target of `USBLIB/*.BIN`
  bitstreams (78,756 B) — it is completely separate from `AE81`/`AE801` on the MPU
  board, which are fixed anti-clone / bus-decoding logic.
- **Programming voltage path:** quad DAC `TLC7225C` (written at `0x30040008 + 2*ch`)
  → `SPAT POWER BOARD` (MC34074 op-amps, LM317 linear post-regulators, MC34063
  pre-switchers, VR1–VR3 calibration trimmers) → pin-driver and socket supplies.
  In `.usb` algorithms (`sded5`), V1–V3 are scaled ×5 from the DAC (up to ~15.9 V)
  while V4 follows the pin-driver supply (up to ~3.86 V).
- **Stack mechanics:** long `JP2` headers (male DRV ↔ female IO), `JP1` (2×10), IDC
  ribbon connectors `J4`/`J5` (MPU) and `JP3`/`JP4` (IO), plus white nylon standoffs
  and screws with red insulating washers.

---

## 5. Notes and license

- All images are original photographs by the repository author (`RafalB82`) taken
  while disassembling and documenting an SP611S unit. EXIF metadata was removed and
  orientation normalized; filenames preserve the original `IMG_…` camera indices.
- To inspect fine details, open the full-resolution file (4032 × 3024) and zoom:
  markings such as `45DB161E`, `RC16`, `XC2S50E-6FT256`, `SP3232EEN`, `TLC7225C`,
  `ULN2003A`, `74HC4094D`, `MC34074DG`, `LM336-5.0`, `AMS1117-1.8` and `ARIES`
  are legible in the macro shots.
- Photos and documentation text are released under the repository's MIT license
  ([`LICENSE`](../../LICENSE)). Trademarks of Xeltek, Xilinx, Atmel/Microchip, Winbond,
  TI, NXP, Adesto, Fujitsu, ARIES and other manufacturers belong to their respective
  owners. Publication is for reverse-engineering and documentation purposes.
