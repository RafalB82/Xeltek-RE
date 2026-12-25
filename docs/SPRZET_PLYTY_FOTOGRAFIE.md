# Dokumentacja fotograficzna płyt programatora Xeltek SP611S / SP6100

Data: **2026-12-25**. Zestaw **32 zdjęć** czterech płyt, z których zbudowany jest
programator (rozłożony na płyty składowe). Obrazy są w pełnej rozdzielczości
**4032 × 3024 px**, z zastosowaną korektą orientacji EXIF i usuniętymi metadanymi
(prywatność), zapisane jako progresywne JPEG q80 (łącznie **~38 MiB**). Zdjęcia
zostały otagowane opisowymi nazwami plików, a oryginalny numer zdjęcia (`IMG_…`)
zachowano na końcu nazwy, by łatwo było powiązać je z notatkami roboczymi autora.

Celem tego dokumentu jest **uzupełnienie luki w publicznej dokumentacji fotograficznej**
tej rodziny programatorów: dotąd w repo dostępne było tylko zdjęcie ekranu LCD
(`images/sp611s_lcd_hacked.jpeg`), a zdjęcia płyt, oznaczeń układów, złączy
i montażu w stosie nie były nigdzie opublikowane.

> W repozytorium publikowane są **wyłącznie zdjęcia** i ta dokumentacja — nie są
> dołączane żadne zrzuty pamięci firmware'u, pliki MIDI ani nagrania wideo.
> Dokument techniczny uzupełniają: [`ANALIZA.md`](ANALIZA.md),
> [`FIRMWARE_I_USB.md`](FIRMWARE_I_USB.md), [`LCD.md`](LCD.md),
> [`ANALIZA_SP6K_TEST_FPGA.md`](ANALIZA_SP6K_TEST_FPGA.md) oraz
> [`PLAN_TESTU_PINOUTU.md`](PLAN_TESTU_PINOUTU.md).

---

## 1. Cztery płyty programatora

| Płyta | Nadruk na laminacie | Rola | Kod / data montażu na naklejce |
|---|---|---|---|
| **`motherboard`** | **`SP6K MPU BOARD`** · `Copyright XELTEK 2009.09` | Procesor ARM, USB High-Speed, SDRAM, flash boot, FRAM, karta CF, DAC V1–V4, logika `AE81`/`AE801` | *(brak naklejki w tym zestawie; datowniki IC: 2014/2015)* |
| **`fpga_board`** | **`SP3000A IO BOARD`** · `Copyright XELTEK 2008.03` | FPGA Xilinx Spartan-IIE `XC2S50E`, rejestry przesuwne i stopnie IO | **`XELT-28` `150518294`** → 2015-05-18 |
| **`socket_board`** | **`SP3000A DRV BOARD`** · `Copyright XELTEK 2008.03` | Płyta driverów pinów z wbudowanym gniazdem **ZIF-48 ARIES** | **`XELT-27` `150519286`** → 2015-05-19 |
| **`psu_board`** | **`SPAT POWER BOARD`** · `Copyright XELTEK 2007.06` | Przetwornice i stabilizatory programowalnych napięć V1–V4, trymery kalibracyjne | **`XELT-18` `150508503`** → 2015-05-08 |

Projekty PCB pochodzą z lat **2007–2009** (wspólna platforma `SP6K`/`SP3000A`/`SPAT`
używana w rodzinie SuperPro), egzemplarz został zmontowany w **maju 2015** — potwierdzają
to zarówno naklejki montażowe `XELT-*`, jak i datowniki na układach (`1407`, `1502`, `1503`).

### Widoki ogólne (TOP)

| `SP6K MPU BOARD` | `SP3000A IO BOARD` |
|---|---|
| ![SP6K MPU BOARD — strona top](images/boards/motherboard/sp6k_mpu_board_top_IMG_1263.jpeg) | ![SP3000A IO BOARD — strona top](images/boards/fpga_board/sp3000a_io_board_top_IMG_1271.jpeg) |

| `SP3000A DRV BOARD` | `SPAT POWER BOARD` |
|---|---|
| ![SP3000A DRV BOARD — strona top z gniazdem ZIF-48](images/boards/socket_board/sp3000a_drv_board_top_IMG_1280.jpeg) | ![SPAT POWER BOARD — strona top](images/boards/psu_board/spat_power_board_top_IMG_1290.jpeg) |

Zakres ujęć: `motherboard` zawiera **wyłącznie stronę TOP** (1 widok ogólny + 4 makra);
dla pozostałych trzech płyt sfotografowano **TOP, BOTTOM i zdjęcia detali**.

---

## 2. Indeks zdjęć (32 pliki)

Kliknięcie nazwy otwiera zdjęcie w pełnej rozdzielczości — drobne nadruki laserowe
(`45DB161E`, `RC16`, `XC2S50E`, `SP3232EEN`, `TLC7225C`) są na nich czytelne po powiększeniu.

### 2.1 `motherboard` — `SP6K MPU BOARD` (`images/boards/motherboard/`)

| Plik | Strona / rodzaj | Co widać |
|---|---|---|
| [sp6k_mpu_board_top_IMG_1263.jpeg](images/boards/motherboard/sp6k_mpu_board_top_IMG_1263.jpeg) | **TOP — cała płyta** | U4 AT91SAM9G20-CU, U6/U7 SDRAM, U8 flash, U9 FRAM, U10 HCT245, U11 TLC7225C, U12 ISP1582BS, U13 AE81, U14 AE801, U1 AMS1117-1.5, U3 SP3232EEN, SPK1, CF, USB Type-B, J7, J4/J5/J6, JP1/JP2 |
| [sp6k_mpu_board_detail_u8_flash_IMG_1265.jpeg](images/boards/motherboard/sp6k_mpu_board_detail_u8_flash_IMG_1265.jpeg) | makro **U8** | **Adesto `45DB161E`** (`adesto1451`, `SHD`) — zewnętrzny flash SPI z bootloaderem/rezydentem; sąsiednie rezystory `R13`, `R14`/`R15` (`101`), `S4` |
| [sp6k_mpu_board_detail_u9_fram_IMG_1266.jpeg](images/boards/motherboard/sp6k_mpu_board_detail_u9_fram_IMG_1266.jpeg) | makro **U9** | **FRAM Fujitsu `RC16`** (`MB85RC16`, lot `E11503`), R14/R15 `101` (100 Ω), C57, nieobsadzone piny 2×10 |
| [sp6k_mpu_board_detail_ae81_ae801_IMG_1267.jpeg](images/boards/motherboard/sp6k_mpu_board_detail_ae81_ae801_IMG_1267.jpeg) | makro **U13/U14** | Narożnik QFP-100 **`XELTEK AE81`** i SOIC-8 z logo Xelteka **`AE8D1`/`AE801`**, obok C17/C18, R6/R7, kwarc Y2 (`TARO`) i ścieżki do U13 |
| [sp6k_mpu_board_detail_u12_usb_IMG_1268.jpeg](images/boards/motherboard/sp6k_mpu_board_detail_u12_usb_IMG_1268.jpeg) | makro **U12** | **`ISP1582BS`** (QFP-48, `78DCT BZ`, `D78126`), kwarc Y3, rezystory RR19/R20/R16, C57/C64 |

### 2.2 `fpga_board` — `SP3000A IO BOARD` (`images/boards/fpga_board/`)

| Plik | Strona / rodzaj | Co widać |
|---|---|---|
| [sp3000a_io_board_top_IMG_1271.jpeg](images/boards/fpga_board/sp3000a_io_board_top_IMG_1271.jpeg) | **TOP — cała płyta** | U1 Xilinx FPGA, U5–U11, złącza `JP2` (długa żeńska listwa stosowa) i `JP1` (2×10), przekaźnik Shinmei, tranzystory `G25–G48`, `R1–R97`, diody `M7`, C20 220 µF/16 V |
| [sp3000a_io_board_detail_u5_u6_u7_IMG_1272.jpeg](images/boards/fpga_board/sp3000a_io_board_detail_u5_u6_u7_IMG_1272.jpeg) | makro prawa kolumna | **`U7`, `U6`, `U5` = `74HC4094D`** (NXP), rezystory `R74–R97` (`221`/`122`) |
| [sp3000a_io_board_detail_left_drivers_IMG_1273.jpeg](images/boards/fpga_board/sp3000a_io_board_detail_left_drivers_IMG_1273.jpeg) | makro lewa kolumna | **`U9`/`U11`/`U8`/`U10`**: `74HC4094D` i `ULN2003A` naprzemiennie, diody `M7`, tranzystory `Q1–Q13`, `DP*` |
| [sp3000a_io_board_detail_jp2_resistors_IMG_1274.jpeg](images/boards/fpga_board/sp3000a_io_board_detail_jp2_resistors_IMG_1274.jpeg) | makro `JP2`/`R` | Rząd rezystorów `R13–R24` (`221`/`122`) i żeńska listwa `JP2` |
| [sp3000a_io_board_detail_jp2_transistors_IMG_1275.jpeg](images/boards/fpga_board/sp3000a_io_board_detail_jp2_transistors_IMG_1275.jpeg) | makro `G25–G48` | `JP2`, tranzystory SOT-23 **`G48`→`G25`**, diody `DP*`, nadruk `SP3000A IO BOARD 2008.03` |
| [sp3000a_io_board_bottom_IMG_1276.jpeg](images/boards/fpga_board/sp3000a_io_board_bottom_IMG_1276.jpeg) | **BOTTOM — cała płyta** | Naklejka `XELT-28 150518294`, męskie IDC **`JP3` i `JP4`**, U2–U4, `G1–G24`, `R25–R73`, `DP13–DP23`, `RP1–RP6` |
| [sp3000a_io_board_detail_u2_u3_u4_IMG_1277.jpeg](images/boards/fpga_board/sp3000a_io_board_detail_u2_u3_u4_IMG_1277.jpeg) | makro **U2–U4** | **3× `74HC4094D`** (NXP), rezystory `R50–R73` (`221`), tranzystory `G1–G17` |
| [sp3000a_io_board_detail_jp4_g1_g24_IMG_1278.jpeg](images/boards/fpga_board/sp3000a_io_board_detail_jp4_g1_g24_IMG_1278.jpeg) | makro **`JP4`** | Męskie złącze IDC z zamkami oraz rząd tranzystorów `G1–G12` |
| [sp3000a_io_board_detail_rp_nets_IMG_1279.jpeg](images/boards/fpga_board/sp3000a_io_board_detail_rp_nets_IMG_1279.jpeg) | makro **`RP1–RP6`** | Sieci rezystorowe: wąskie SOP-8 `RP4–RP6` z nadrukiem **`103` (10 kΩ)** i szersze `RP1–RP3` |

### 2.3 `socket_board` — `SP3000A DRV BOARD` (`images/boards/socket_board/`)

| Plik | Strona / rodzaj | Co widać |
|---|---|---|
| [sp3000a_drv_board_top_IMG_1280.jpeg](images/boards/socket_board/sp3000a_drv_board_top_IMG_1280.jpeg) | **TOP — cała płyta** | **Gniazdo ZIF-48 `ARIES`**, 4 czerwone podkładki/śruby, `Q49–Q96`, diody `M7`, `RP25–RP48`, `U14–U26` |
| [sp3000a_drv_board_detail_left_upper_IMG_1281.jpeg](images/boards/socket_board/sp3000a_drv_board_detail_left_upper_IMG_1281.jpeg) | makro lewa góra | **`U20`/`U14`/`U21`** (`ULN2003A`, `74HC4094D`), `RP26`/`RP38`/`RP39`, `Q50–Q60`, `D2–D12` |
| [sp3000a_drv_board_detail_left_lower_IMG_1282.jpeg](images/boards/socket_board/sp3000a_drv_board_detail_left_lower_IMG_1282.jpeg) | makro lewa dolna | **`U22`/`U16`**, sieci `RP28`/`RP41`/`RP29`/`RP42`/`RP30`, `Q61–Q70`, `D10–D24` |
| [sp3000a_drv_board_detail_right_upper_IMG_1283.jpeg](images/boards/socket_board/sp3000a_drv_board_detail_right_upper_IMG_1283.jpeg) | makro prawa góra | **`U18`/`U24`/`U17`**, `RP32–RP34`, `Q77–Q86`, `M7` |
| [sp3000a_drv_board_detail_right_zif_IMG_1284.jpeg](images/boards/socket_board/sp3000a_drv_board_detail_right_zif_IMG_1284.jpeg) | makro ZIF / prawa | Nadruk `ARIES`, **`U26`, `U19`, `U25`, `U18`**, `RP33–RP36`, `Q82–Q96`, `C7` |
| [sp3000a_drv_board_bottom_IMG_1285.jpeg](images/boards/socket_board/sp3000a_drv_board_bottom_IMG_1285.jpeg) | **BOTTOM — cała płyta** | Naklejka `XELT-27 150519286`, 4 białe dystanse nylonowe, **`JP1` (2×10)** i **`JP2` (listwa stosowa)**, `Q1–Q48`, `U1–U13`, rezystory `102`/`103`, elektrolit 220 µF/16 V |
| [sp3000a_drv_board_detail_bottom_right_IMG_1286.jpeg](images/boards/socket_board/sp3000a_drv_board_detail_bottom_right_IMG_1286.jpeg) | makro bottom prawy | **`U7` (`ULN2003A`), `U1` (`74HC4094D`), `U8`, `U9`**, `Q2–Q13`, `RP1/RP2/RP3/RP14/RP15` |
| [sp3000a_drv_board_detail_bottom_u2_u3_u9_IMG_1287.jpeg](images/boards/socket_board/sp3000a_drv_board_detail_bottom_u2_u3_u9_IMG_1287.jpeg) | makro bottom prawy dół | **`U2` (`74HC4094D`), `U9` (`ULN2003A`)**, `Q10–Q20`, sieci `102`/`103` |
| [sp3000a_drv_board_detail_bottom_left_IMG_1288.jpeg](images/boards/socket_board/sp3000a_drv_board_detail_bottom_left_IMG_1288.jpeg) | makro bottom lewy | **`U4` (`74HC4094D`), `U11` (`ULN2003A`), `U10` (`ULN2003A`)**, `JP1`, `Q28–Q48` |
| [sp3000a_drv_board_detail_bottom_u5_u6_u13_IMG_1289.jpeg](images/boards/socket_board/sp3000a_drv_board_detail_bottom_u5_u6_u13_IMG_1289.jpeg) | makro bottom lewy góra | **`U6`, `U13` (`ULN2003A`), `U5`, `U12`, `U11`**, `Q1–Q48` |

### 2.4 `psu_board` — `SPAT POWER BOARD` (`images/boards/psu_board/`)

| Plik | Strona / rodzaj | Co widać |
|---|---|---|
| [spat_power_board_top_IMG_1290.jpeg](images/boards/psu_board/spat_power_board_top_IMG_1290.jpeg) | **TOP — cała płyta** | 3× przetwornica `MC34063`, cewki Würth `221`, 3× `LM317T` na radiatorach, `U4 AMS1117-1.8`, `U7 MC34074DG`, `LM336-5.0`, trymery `VR1–VR3`, kondensatory, białe złącze zasilania |
| [spat_power_board_detail_lm317t_IMG_1291.jpeg](images/boards/psu_board/spat_power_board_detail_lm317t_IMG_1291.jpeg) | makro regulatory | Dwa **ST `LM317T`** na radiatorach, `U2` (`34063`), `VR1–VR3` |
| [spat_power_board_detail_u7_ams1117_IMG_1292.jpeg](images/boards/psu_board/spat_power_board_detail_u7_ams1117_IMG_1292.jpeg) | makro **U7/U4** | **`MC34074DG`** (quad op-amp ON Semi), **`AMS1117-1.8` (`U4`)**, cewka `221` |
| [spat_power_board_detail_mc34063_l1_l3_IMG_1293.jpeg](images/boards/psu_board/spat_power_board_detail_mc34063_l1_l3_IMG_1293.jpeg) | makro **`U1`/L1/L3** | **`U1` = `34063 PGCCA`**, cewki `L1`, `L3` (`221`), diody `SS14`, kondensator 47 µF/50 V |
| [spat_power_board_detail_u7_inductor_IMG_1294.jpeg](images/boards/psu_board/spat_power_board_detail_u7_inductor_IMG_1294.jpeg) | makro `U7`/cewka | **`MC34074DG`**, **`AMS1117-1.8`**, cewka Würth `221`, `SS14` |
| [spat_power_board_detail_lm336_mc34074_IMG_1295.jpeg](images/boards/psu_board/spat_power_board_detail_lm336_mc34074_IMG_1295.jpeg) | makro referencja | **`LM336 M5.0`** (referencja 5 V, designator `Q3`), **`MC34074DG` (`U7`)**, trymer `VR3` |
| [spat_power_board_detail_u2_ss14_IMG_1296.jpeg](images/boards/psu_board/spat_power_board_detail_u2_ss14_IMG_1296.jpeg) | makro **`U2`/L2** | **`U2` = `34063 PGCCA`**, cewka `221`, diota `SS14`, `VR1` |
| [spat_power_board_bottom_IMG_1297.jpeg](images/boards/psu_board/spat_power_board_bottom_IMG_1297.jpeg) | **BOTTOM — cała płyta** | Nadruk `SPAT POWER BOARD 2007.06`, naklejka `XELT-18 150508503`, żeńska listwa, 4 wiązki grubych ścieżek mocy i pola lutownicze, 3 czerwone izolowane dystanse |

---

## 3. Zestawienie układów na płytach

### `SP6K MPU BOARD` (TOP)
| Designator | Układ | Funkcja / powiązanie z firmware |
|---|---|---|
| **U4** | Atmel **`AT91SAM9G20-CU`** (BGA-217, `1502`) | CPU ARM926EJ-S; EBI: CS0 USB, CS1 SDRAM, CS2 logika I/O |
| **U6, U7** | 2× Winbond **`W9825G6KH-6`** (256 Mbit = 32 MB każda) | **64 MB SDRAM** pod `0x20000000` |
| **U8** | Adesto **`45DB161E`** (`AT45DB161E`, `SHD`) | **Boot flash SPI** na SPI0 (`PA0–PA3`), 4096×528 B + 128 B OTP; rezydentny firmware |
| **U9** | Fujitsu **`MB85RC16`** (top-mark **`RC16`**) | **FRAM 16 Kbit (2 KB)** na bit-bang I²C `PA23=SDA`, `PA24=SCL`; zapis tylko w trybie CF (`WRITE FR RAM ERROR!` przy braku ACK) |
| **U12** | NXP/Philips **`ISP1582BS`** (QFP-48) + kwarc **Y3** | Kontroler **USB 2.0 High-Speed** na `0x10000000` (D14), USB Type-B |
| **U11** | TI **`TLC7225C`** (SOIC-20) | **Quad DAC** — cztery kanały analogowe **V1–V4** (`0x30040008+2*ch`) |
| **U10** | **`74HCT245`** (SOIC-20) | Bufor/transceiver magistrali |
| **U3** | **`SP3232EEN`** (SOIC-16) | Transceiver RS-232, LED `DS1` przy torze |
| **U13** | **Xeltek `AE81`** (QFP-100, `1407`) | Własna logika Xelteka: dekoder EBI, mostek do `AE801`, magistrala `0x30040000`, CF |
| **U14** | **Xeltek `AE801`** (`AE8D1`, SOIC-8) + kwarc **Y2 (`TARO`)** | 8-pinowy mikrokontroler ID/anti-clone (model/SN programatora; w adapterze DX/CX drugi egzemplarz z typem adaptera i licznikiem cykli) |
| **U1** | **`AMS1117-1.5`** (SOT-223) | Stabilizator 1,5 V |
| **U2** | SOT-23-5 | Mały układ zasilania/kontroli przy USB |
| — | `RR*` **`270`** (27 Ω), `R14/R15` **`101`** (100 Ω), `SPK1`, `J7` | Rezystory szeregowe szyn, rezystory toru FRAM, brzęczyk (`0x30040000` bit `0x08`), bateria RTC |

Złącza: CF 50-pin, USB Type-B, męskie IDC `J4`, `J5`, męskie **1×7 `J6`** (JTAG/debug),
żeńskie listwy stosowe drobnopitchowe `JP1` i `JP2` (~1,27 mm), nieobsadzony blok
**2×10 (20-pin)** i **3-pin**.

### `SP3000A IO BOARD` (TOP + BOTTOM)
| Designator | Układ | Funkcja |
|---|---|---|
| **U1** | Xilinx Spartan-IIE **`XC2S50E-6FT256`** (**BGA FT256**, `XC2S50E`, `FTG256`, `-6C`) | **FPGA pin-driver** — jedyny cel bitstreamów `.BIN` (78 756 B) ładowanych z PC przez `cmd 2` |
| **U2–U9** | **8× NXP `74HC4094D`** (`U2–U4` bottom, `U5–U7` i `U8–U9` top) | 8-bitowe rejestry przesuwne SIPO (64 wyjścia) |
| **U10, U11** | **2× TI `ULN2003A`** | 7-kanałowe sterowniki Darlingtona (przekaźnik Shinmei, obciążenia) |
| — | Tranzystory **`G1–G24`** (bottom) + **`G25–G48`** (top), diody `DP*`/`D5`, `M7`, `RP1–RP6` (`103`), R `221`/`122`, `C20` 220 µF/16 V | Warstwa dopasowania/sterowania 48 kanałów IO |
| — | `JP1` **2×10 żeńska** (20 pin), `JP2` **długa żeńska listwa stosowa**, `JP3`/`JP4` **męskie IDC** (bottom) | Połączenia w stosie i taśmami IDC |

### `SP3000A DRV BOARD` (TOP + BOTTOM)
| Element | Liczba / oznaczenia | Funkcja |
|---|---|---|
| **Gniazdo** | **ZIF-48 `ARIES`** | 48-pinowe gniazdo programowanego układu / adaptera DX0001 |
| **`74HC4094D`** | **12×**: `U1–U6` (bottom), `U14–U19` (top) | 96 wyjść przesuwnych do sterowania driverami pinów |
| **`ULN2003A`** | **14×**: `U7–U13` (bottom), `U20–U26` (top) | 98 kanałów Darlingtona (kluczowanie zasilania/pinów) |
| **Tranzystory** | **96×**: `Q1–Q48` (bottom) + `Q49–Q96` (top) | 2 stopnie tranzystorowe na każdy z 48 pinów ZIF |
| **Pasywne** | Diodes `M7` (SMA), `RP*` `102` (1 kΩ) i `103` (10 kΩ) / `331`, elektrolit 220 µF/16 V | Gasiki, rezystory bazowe/pull-down, odsprzężenie |
| **Złącza** | **`JP2`** długa męska listwa stosowa (łączy się z żeńską `JP2` IO), **`JP1`** męska 2×10 (20 pin), 4 białe nylonowe dystanse | Stos płyt i połączenie z `SP3000A IO BOARD` |

### `SPAT POWER BOARD` (TOP + BOTTOM)
| Element | Oznaczenia | Funkcja |
|---|---|---|
| **Przetwornice DC-DC** | **3× `MC34063`** (`U1`, `U2` + trzeci), 3× cewka Würth **`221` (220 µH)**, diody **`SS14`** | Stopień wstępny zasilania szyn programowalnych |
| **Regulatory liniowe** | **3× ST `LM317T` na radiatorach + `U8` `LM317`** = 4× LM317, **`U4` `AMS1117-1.8`**, SOT-89 **`78L15`** (`Q1`) | Czyste napięcia V1–V4 i zasilanie pomocnicze |
| **Analog / kalibracja** | **`U7` `MC34074DG`** (quad op-amp), **`LM336-5.0`** (`Q3`), **trymery `VR1–VR3`** | Pętle regulacji, referencja 5 V, ręczna kalibracja napięć |
| **Zasilanie i bottom** | Białe złącze Molex, kondensatory 470 µF/35 V i 47 µF/50 V; na spodzie żeńska listwa + **4 wiązki grubych ścieżek mocy** do grup ocynowanych pól lutowniczych i 3 czerwone izolowane dystanse | Doprowadzenie i rozprowadzenie prądów programowania/pin-drivera |

---

## 4. Połączenia między płytami i przepływ sygnałów

```text
PC (USB High-Speed)
  → USB Type-B → U12 ISP1582BS (MPU, kwarc Y3) → EBI CS0 → U4 AT91SAM9G20
       ├─ U6+U7 SDRAM 64 MB (0x20000000)
       ├─ U8 AT45DB161E (SPI0) — boot/rezydent
       ├─ U9 MB85RC16 (I²C PA23/PA24) — FRAM
       ├─ CF 50-pin (0x10080000) — tryb offline
       ├─ U13 AE81 ↔ U14 AE801 — zabezpieczenie ID / RSA
       ├─ SPK1 (0x30040000 bit 0x08) + DS1 LED
       ├─ U11 TLC7225C (DAC V1–V4) ──────────────► SPAT POWER BOARD
       │                                            MC34063 ×3 + LM317 ×4
       │                                            + VR1–VR3 + LM336-5 + MC34074
       │                                            → szyny V1–V4 / duże prądy
       │                                            → grube ścieżki BOTTOM
       │                                                      │
       └─ bit-bang konfiguracji FPGA (cmd 2):                 │ zasilanie driverów / pinów
          PA7 CCLK, PB6 DIN, PA13 PROGRAM, PA14 DONE, PC6 INIT
              │  (przez listwy stosowe)
              ▼
      ┌─────────────────────────────┐
      │ SP3000A IO BOARD            │
      │ U1 Xilinx XC2S50E-6FT256    │ ◄─ bitstream .BIN z PC (78 756 B)
      │ 8× 74HC4094D + 2× ULN2003A  │
      │ G1–G48 + przekaźnik Shinmei │
      └──────┬──────────────────────┘
             │ JP2 (długa listwa żeńska IO ↔ męska DRV) + JP1 2×10
             ▼
      ┌─────────────────────────────┐
      │ SP3000A DRV BOARD           │
      │ 12× 74HC4094D + 14× ULN2003A│
      │ 96 tranzystorów Q1–Q96      │
      │ + diody M7 + sieci RP*      │
      └──────┬──────────────────────┘
             ▼
      ZIF-48 ARIES → programowany układ / adapter DX/CX
```

Kluczowe zależności potwierdzone fotograficznie i w kodzie:
- **U1 `XC2S50E-6FT256` na płycie IO** to fizyczny cel plików bitstream `USBLIB/*.BIN`
  (78 756 B) — nie ma z nim żadnego połączenia z `AE81`/`AE801` na płycie MPU, które są
  stałą logiką zabezpieczeń i dekodowania szyn (szczegóły protokołu `AE801` w
  [`ANALIZA.md`](ANALIZA.md) §8 oraz w dokumentacji rezydenta).
- **Ścieżka napięć programowania:** 4-kanałowy DAC `TLC7225C` (zapis pod
  `0x30040008+2*ch`) → płyta `SPAT POWER BOARD` (wzmacniacze MC34074, regulatory LM317,
  przetwornice MC34063, trymery VR1–VR3) → zasilanie pin-driverów i pinów gniazda ZIF.
  W algorytmach `.usb` (`sded5`) kanały V1–V3 są skalowane ×5 od napięcia DAC (do ~15,9 V),
  a V4 jest powtórnikiem napięcia driverów (do ~3,86 V).
- **Montaż w stosie:** płyty łączą długie listwy `JP2` (DRV męska ↔ IO żeńska), listwy
  `JP1` (2×10), taśmy IDC na `J4`/`J5` (MPU) oraz `JP3`/`JP4` (IO), a także białe
  dystanse nylonowe i śruby z czerwonymi podkładkami izolacyjnymi.

---

## 5. Uwagi o zdjęciach i licencja

- Wszystkie pliki to oryginalne zdjęcia autora repo (`RafalB82`) wykonane podczas
  rozbiórki i dokumentacji zestawu SP611S. Metadane EXIF zostały usunięte, a orientacja
  ustawiona tak, by napisy na płytach czytały się naturalnie.
- Aby odczytać detale, otwórz plik w pełnej rozdzielczości (4032 × 3024) i powiększ:
  w tego typu makro zdjęciach zachowana jest ostrość pozwalająca przeczytać m.in.
  `45DB161E`, `RC16`, `XC2S50E-6FT256`, `SP3232EEN`, `TLC7225C`, `ULN2003A`,
  `74HC4094D`, `MC34074DG`, `LM336-5.0`, `AMS1117-1.8` czy `ARIES`.
- Zdjęcia i tekst dokumentacji są udostępniane na licencji MIT repo
  ([`LICENSE`](../LICENSE)); oznaczenia handlowe Xeltek, Xilinx, Atmel/Microchip,
  Winbond, TI, NXP, Adesto, Fujitsu, ARIES i innych producentów należą do ich właścicieli.
  Publikacja ma charakter dokumentacyjno-badawczy (reverse engineering).
