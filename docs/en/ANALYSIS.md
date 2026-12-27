# SUPERPRO 610P / 611S — analysis of release `nsp61x_2026-01-29`

**Bilingual document: [English](ANALYSIS.md) · [Polish](../ANALIZA.md)**

Source: `nsp61x_2026-01-29/` (unpacked `nsp61x.zip`, build 2026-01-29).
Static analysis: Ghidra 12.1.4 (REA MCP) + scripts in `tools/`.
All function addresses refer to `unpacked/USBBIN/SP6100.EXE` (imagebase `0x400000`, x86 32-bit, MFC/VC++).

---

## 1. Release map and file roles

```
Setup.exe / Setup.ini      installer (2018/2013), maps ZIPs to directories:
                           USBBIN->bin, USBLIB->lib, USBALGO6->algo6, 7->algo7, 8->algo8
USBBIN.DAT -> bin/
  SP6100.EXE               main application (MFC, GUI + all USB/programmer logic)
  DlgExt.dll               dialog extension (exports _Dlg*: device selection,
                           parameters, DownloadLib, PassWord, ...)
  ManuList.dll             manufacturer list (UI)
  loader.bin               firmware loaded into the programmer at 0x20200000 (max 0xf800 B)
  loader_.bin              loader variant (4.5 KB) — used with the station/CF (FUN_0043d627)
  initbin.bin              base firmware at 0x20000000 (35 708 B); NOT referenced
                           by SP6100.EXE — used by TestSP.exe/TTLTest.exe/CopyCF.exe
  xeusb5.sys               USB driver (WDM, Philips "USB Generic Device Driver" variant)
  xeusb564*.sys            x64 driver versions
  SPLINK.EXE, muti_p.exe, TestSP.exe, TTLTest.exe, CopyCF.exe, SockServe.dll
                           helper tools (SPLINK = "HypLnkEx", legacy link)
USBLIB.DAT -> lib/         device database (3933 files)
USBALGO6/7/8.DAT releases  algorithm directories .usb (3705 files each)
```

In `bin/` all files except `.usb`/`.wls`/the database are **identical** between the
2025-03 and 2026-01 releases — only the data changed (USBLIB + USBALGO*).

---

## 2. USB layer — how the application talks to the driver

### 2.1 Driver `xeusb5.sys`
- USB VID/PID: **`VID_6022&PID_5000`** (`xeusbw5k.inf`, class `XEUSB`, class GUID
  `{310F4539-D625-492e-9156-D1E4364856A4}`).
- The driver is a variant of Philips' `UsbDevice.sys` (WDM); it registers a device
  interface and exposes **6 named pipes** `\PIPE00` … `\PIPE05` (UTF-16 `\PIPE00` in `.sys`).
- The application opens the interface path through `SetupDi*` and `CreateFileA`, then
  opens `path\PIPE%02d` for 0..5 (`FUN_00427002`, format `PIPE%02d` @ `0x4ad354`).
- Read/write: `ReadFile`/`WriteFile` with `OVERLAPPED` (`FUN_004274c2(dir, pipe, buf, len)`):
  - `dir=0` → WriteFile (send to programmer), `dir=1` → ReadFile (receive),
  - actually **pipes 0..3** are used (0 = bulk OUT, 1 = bulk IN, 2 = control OUT, 3 = control IN);
- `DeviceIoControl` in `FUN_0042a0a2` (pipe reset/abort):
  - **`0x220014`** and **`0x220008`** on every open handle (in `xeusb5.sys` the IOCTL
    dispatcher handles `0x220000/4/8/10/14` + standard `0x800020xx`).
- `FUN_0042a0a2(2/4)` is called on error/at the end of an operation to flush the pipes.

### 2.2 Handshake/authorization (`FUN_00429982`, around `0x429982`)
On connection the application:
1. Generates 0x1000 pseudo-random bytes (`FUN_00454069/4076`, time-seeded),
   masks bits: bytes 0..0x3F or 0xC0..0xFF.
2. Sends a 12 B header **cmd=5** (addr `0x20040000`, len `0x1000`) on PIPE02,
   then 0x1000 B on PIPE00, reads the 0x40 B status from PIPE03 (expects `status[0]==3`).
3. Sends 2 B `{0x000A, 0}` on PIPE02, reads the 0x40 B response from PIPE03.
   From the response it takes, among others:
   - `resp[0], resp[1]` → hardware/version IDs for `FUN_0040a615` (ALGO selection),
   - `resp[0x00..0x0F]` → `DAT_004afe14` (serial/ID; 0xFF→0x20),
   - `resp[0x20..]` → checked by `FUN_0040a3d1`,
   - `resp[0x30..0x3F]` → `DAT_004b0064`.
4. Sends a 12 B header **cmd=6** (addr `0x20040000`, len `0x400`) on PIPE02,
   reads 0x400 B from PIPE01 (programmer response), status from PIPE03 (`[0]==3`).
5. Verifies the challenge-response in `resp[0x40..0x52]` (XOR/table `DAT_004ad250`,
   indices from `resp[0x41..0x43]`, checksum in `resp[0x44]`, etc.).
6. Only after success `FUN_0040a615(resp[0], resp[1])` sets the programmer type:
   - checks `run_init.ini` `[SupportID]` (`Number`, `ID1`, `ID2`) and `xeloem.id`
     (in the release: lines `00`,`01`,`02`,`03`,`05`),
   - sets the global selector `DAT_004b01c0` (values `1,2,4,8,0x10`).

### 2.3 Algorithm directory selection (`FUN_00413c19`, around `0x413c19`)
The function builds a `...\ALGOn` path from `DAT_004b01c0` and the `param_2` flag:

| `DAT_004b01c0` | `param_2==0` | otherwise |
|---|---|---|
| 0x10, 4, 8 | `\ALGO1` | `\ALGO2` |
| 2 | `\ALGO6` | `\ALGO7` |
| 1 | `\ALGO8` | `\ALGO2` |

Full algorithm path (`FUN_004090a3`):
`<dir>\ALGOn\<8-char algorithm name from TLV tag 0x09>.usb`.

---

## 3. Programmer protocol (PC ↔ firmware)

Communication is bidirectional over 4 pipes. Control packets have 2 forms.

### 3.0 Initialisation after connection (live verification + `FUN_0040a211`)

**Important:** the `cmd 5/10/6` handshake is NOT the first contact with the programmer.
`FUN_0040a211` first calls `FUN_0040a063(this, 1)`:
1. `loader.bin` → **`cmd 0x0d`**, addr **`0x20200000`**, len **`0xf800`** (zero-padded).
2. Resource embedded in `SP6100.EXE`: **`RT_BINARYFILE` id 180** (37680 B, RVA `0xb8888`)
   → written to `bin\TEMPBIN.bin` (`FUN_00409006`) → **`cmd 0x0d`**, addr **`0x20000000`**,
   len **`0x2fa00`** (3× `0xfe00`, zero-padded). This is the programmer base firmware
   (common prefix `0x1c4` with `initbin.bin` and `.usb` images).
3. **`cmd 0x0f`** — read `0x200` B @ **`0x00002000`** (PIPE01); the buffer is parsed by
   `FUN_00409f6a` (`$` separators → `DAT_004b01c4`).
4. **`cmd 7`** (2 B `{7,0}`) — identification; 0x40 B response on PIPE03.
5. **`cmd 2`** + pin-driver **`GENERAL~.BIN`** (78756 B: 2 writes `0xc000` + `0x73a4`
   on PIPE00).
6. Only then does the `FUN_00429982` thread run: handshake `cmd 5` → `cmd 10` → `cmd 6`.

Sending the handshake without steps 1–5 (to factory firmware) gives a partial response
(`cmd 7` OK, `cmd 5` status `03`, `cmd 10` with marker `5e f5`), but `cmd 6` returns no
data and the programmer stops responding — it needs a power cycle.
Script reproducing the full sequence: `tools/probe_sp611s.py`.

#### 3.0.1 Test bench — USB High-Speed requirement (verified live)

The programmer must negotiate **USB 2.0 High-Speed** (`lsusb -t`: `480M`, in PyUSB
`dev.speed == 3`, `bcdUSB == 0x0200`). Then the EP2 bulk descriptor has
`wMaxPacketSize = 512` and **stock, unpatched firmware** (`resource180` and `.usb`
images) works correctly.

With **Full-Speed** enumeration (`bcdUSB == 0x0110`, `lsusb -t`: `12M`) EP2 bulk has
`wMaxPacketSize = 64`, while the firmware still sends `cmd 5` packets of `0x200` B —
the host then receives ZLP/EPIPE on `cmd 0x0f` / `cmd 6`, and the device can hang.
This is not a protocol or firmware bug: a full power cycle of the programmer is
required. On the Raspberry Pi 4 bench, power is supplied from Rigol DP832 CH2
(12 V / 1 A, without changing the voltage) and switched over SCPI on `/dev/usbtmc0`:

```text
:OUTP CH2,OFF
# read current: :MEAS:CURR? CH2 (repeat until ~0 A), delay >= 2 s
:OUTP CH2,ON
```

Before switching off and after switching off, read the drawn current
(`:MEAS:ALL? CH2` / `:MEAS:CURR? CH2`) and wait at least 2 s after switching off
(additionally until the current falls below a threshold, e.g. 0.02 A) before turning
`ON` again — to avoid voltage chatter. Do not change the voltage or current setpoints.
Ready procedure and script: `/home/rafal/rigol_dp832_docs/DP832_SCPI_NOTES.md`
and `tools/rigol_cycle.py`.

After a reset, check `lsusb -t` / `dev.speed == 3` and only then load firmware.
On High-Speed the full sequence was verified without patches:
`loader.bin` → `resource180` → `cmd 0x0f` (512 B) → `cmd 7` → `cmd 2` + `GENERAL~.BIN`
(0x133a4) → handshake `cmd 5/10/6` (`cmd 6` response 1024 B) → `loader.bin` →
decrypted `.usb` image (e.g. `ALGO8/SYSCLK.usb`) → algorithm `cmd 0x0f` → `cmd 2`
+ pin-driver → `cmd 0x0b` (0x29c) → `cmd 0x0c` (0x400 read matching the write).
When reading more than one packet (`cmd 6` 1024 B, `cmd 0x0c` 1024 B), split the read
into blocks equal to maxpacket (512 B on High-Speed), because the firmware sends
subsequent `0x200` B chunks sequentially; short-read/retry handling is then stable.

### 3.1 12-byte header (memory commands, PIPE02 → PIPE00/01 + PIPE03 status)

```
offset 0: u16 cmd
offset 2: u16 flag/param      (e.g. 0x29c for the parameter block)
offset 4: u32 addr
offset 8: u32 length
```

| cmd | addr | len | meaning (from the code) |
|---|---|---|---|
| `0x05` | `0x20040000` | `0x1000` | write random buffer (handshake, PIPE00) |
| `0x06` | `0x20040000` | `0x0400` | read response (handshake, PIPE01) |
| `0x0b` | `0x00002000` | `0x029c` | write device parameter block (PIPE00) |
| `0x0c` | `0x00002000` | `0x0400` | read back parameter block (verification, PIPE01) |
| `0x0d` | `0x20000000` | `0x2fa00` | download algorithm image (3× 0xfe00 on PIPE00) |
| `0x0d` | `0x20200000` | `0x0f800` | download `loader.bin` on PIPE00 |
| `0x0f` | `0x00002000` | `0x0200` | read 0x200 B algorithm token/status table (PIPE01); PC parses the response in `FUN_00409f6a` (text with `$` separators → token list and `DAT_004b01c4` operation array) |
| `0x02` | `0x00020000` | `0x0400` | precedes sending the pin-driver `.BIN` (78756 B) in `FUN_004275f0` |

After each `cmd`, a `0x40` B status is read from PIPE03 (expected `[0]==3`).
Data blocks >64 KB are split into `0xfe00` or `0x8000` chunks.

### 3.2 2-/4-byte commands on PIPE02

| packet | meaning |
|---|---|
| `{u8 7}` (2 B) | read ID/information: 0x40 B response on PIPE03, `resp[0]==1`, `resp[8..15]` copied to buffer (`FUN_004296ee`) |
| `{u8 9}` (2 B) | read capacity/size: 0x40 B response, `resp[0]==7`, 32-bit field (`bytes ~0x??00 00`)? converted to a power of 2 (`0x20..0x20000`) (`FUN_0042978e`) |
| `{u16 1, u16 idx}` (4 B) | start the pin/socket test sequence for index `idx` (`FUN_004292b2` → `FUN_00428bf3`, `FUN_00428e72`) |
| `{u16 8, u16 arg}` or `{u16 0x88, u16 arg}` (4 B) | start the program/read/verify operation (`FUN_0042907e`); `arg` is the operation parameter |

### 3.3 0x40 B events/statuses on PIPE03

Event loop: `FUN_004284c1` (basic) and `FUN_0042907e` (for cmd 8).
First byte `pkt[0]`:

| code | handling |
|---|---|
| `0x03` | success / completion |
| `0x04` | error — `FUN_00409908` → message, `FUN_0042a0a2(2)` resets the pipes |
| `0x05` | **read data from programmer** → `FUN_0042818d(1,pkt,buf,0)` (chunks ≤0x8000 B from PIPE01) |
| `0x06` | **write data to programmer** → `FUN_0042818d(0,pkt,buf,0)` (PIPE00) |
| `0x18` / `0x19` | like 0x05/0x06, but extended mode `param_4=1` (`FUN_0042785c`/`FUN_00427c65`, 64-bit addresses/segmentation) |
| `0x09` | operation progress (`FUN_004281dc` — counter fields, progress update) |
| `0x11` | request pin-driver file **`GENERAL_.BIN`** (78756 B raw on PIPE00) |
| `0x12` | request **`GENERAL~.BIN`** |
| `0x1d` | request `<dev+0x72>.BIN` (name from TLV tag 0x0e) |
| `0x1e` | request `<dev+0x994>.BIN` (TLV tag 0x0f) |
| `0x1f` | request `<dev+0x99d>.BIN` (TLV tag 0x21) |
| `0x20` | request `<dev+0x9a6>.BIN` (TLV tag 0x22) |
| `0x21` | request `<dev+0x9af>.BIN` (TLV tag 0x23) |
| `0x1a` | sets the active memory zone `DAT_004b03b8 = pkt[2]` |
| `0x14` | (in `FUN_0042907e`) completion success |
| `0x15` | (in `FUN_0042907e`) error/status result + 3 more 0x40 B packets → 0xc0 B data (incl. pin status) |

Pin-driver `.BIN` files are always fixed size **`0x133a4` = 78756 B**
(`FUN_00408efe` reads exactly this many bytes from `USBLIB\<name>.BIN`).

### 3.4 Device parameter block (`0x29c` B at `0x2000`)

Built by `FUN_0042ae9e(block, dev, op, mode)`. Key fields:
```
+0x00  byte  flag/hardware variant (DAT_004afdea)
+0x03  byte  mode (1/2/3 depending on dev+0xc28)
+0x05  byte  flag
+0x06  byte  flag from dev+0xc1c
+0x08  byte  dev+0x7b
+0x09  byte  zone mask (2 bits per zone, from dev+0xcf/d0)
+0x0a..0x13 8B  delays/timings (dev+0x830,844,858,86c,880,894,8a8..8ac /10)
+0x14..0x19  6B  fields from dev+0x910,924,8c0,8d4,8e8,8fc
+0x1a  byte  (dev+0xc24 != 0)
+0x1b  byte  code 0x0b/0x0f/0x13/0x17/0x1b from dev+0x71 (1/2/4/8/16)
+0x1c  byte  dev+0x931
+0x1d..0x21  5B  unit size per zone (FUN_00408fce >> 1)
+0x22  byte  DAT_004b01e4
+0x23  byte  bitmask of present zones (5 zones)
+0x24  u16   pin count (dev+0x62 or +0x60)
+0x26..0x29  IDs/checksums (dev+0x84, +0x88 from TLV 0x19/0x1a)
+0x2c  u16   dev+0xbc
+0x3c..      ranges/time fields (dev+0xa8/zone addresses)
+0x54..     8×0x0c B from dev+0x933 (per-zone parameters)
+0x6c..     algorithm name (dev+0x66)
+0x7c..0x10b 0x90 B pin masks (dev+0x36c)
+0x10c..    memory range descriptors (from dev+0x408)
```

### 3.5 Typical operation flow

1. (after connection) handshake `cmd 5/6/10` → authorization, identification, `ALGOx` selection.
2. `loader.bin` → `cmd 0x0d` `0x20200000`, len `0xf800` (`FUN_00409f17` → `FUN_0040a15a(this,0xe)`).
3. Algorithm `.usb` → read + decrypt → `cmd 0x0d` `0x20000000`, len `0x2fa00`
   (`FUN_0040a063`: `FUN_0040a15a(this,0xf)`).
4. `cmd 0x0f` read 0x200 B @0x2000 → `FUN_00409f6a` parses the token/operation list.
5. `cmd 0x02` + pin-driver `.BIN` (78756 B) → pin configuration (`FUN_0040a15a(this,0x13)`).
6. For an operation: `cmd 0x0b` (parameter block 0x29c) → `cmd 0x0c` (read-back check),
   then `{8, arg}` on PIPE02 and the 0x40 B event loop (data transfers 0x05/0x06,
   progress 0x09, `.BIN` requests, completion 0x03 / error 0x04).
7. Insertion/pin test: `{1, idx}` or `{8, arg}` → 0xc0 B response (via event 0x15)
   compared against the pin mask (`FUN_0042a877`, `FUN_0042a621`): messages
   "No device in the socket", "Device inserted backwards or damaged", etc.

---

## 4. `.usb` algorithm files — format and decryption

Established from `FUN_00409cec` (loading) and `FUN_004090a3` (path):

- **16 B header**: 16 ASCII characters `[0-9a-f]` ("hash code", unique per file).
- Followed by an **ARM image** (little-endian, startup vectors, branch `0xEA00002D` at
  offset 0, based at **`0x20000000`**). The image is loaded into the programmer as
  `0x2fa00` B (zero-padded, max 195072 B).
- The **0x110.. region** on disk is partially XOR-encrypted:
  - `key = MD5("Hash Code(61xx) is " + header16).hexdigest()[:16]` (ASCII),
  - starting at image offset **`0x110`**, **0x250 (592) blocks**, stride **32 B**,
    **16 B** XOR each;
  - alternating blocks: 16 B encrypted / 16 B plaintext.
- XOR is symmetric — the same code decrypts and re-encrypts.
- Test: after decryption the ARM code is coherent (e.g. `sub r0,r0,#0x60; msr cpsr_c,#0xd7; mov sp,r0...`).
- The first `0x110` B of the image is identical in all `.usb` files and in `initbin.bin`
  (common startup); the rest differs (about 38–73 KB).
- `loader.bin` and `loader_.bin` have no header or XOR — plain ARM images (vectors
  point to `0x20200000`); `initbin.bin` points to `0x20000000`.

Tool: `tools/usb_algo.py` (`info`, `decrypt`, `encrypt` with `--header`).

---

## 5. Device database: `device.wrz` + `*.wls`

### 5.1 `device.wrz` (index)
```
u32 n_manufacturers (416)
per manufacturer:
  u8 len + name (e.g. "Ablerex")
  u32 n_devices
  per device:
    u8 len + name (e.g. "33FJ64GS606-Q64")
    13 B record:
      u32 enc_offset
      u8  category (0=EPROM, 1=BPROM, 2=DSRAM, 3=PAD, 4=MIC)
      u16 field_a
      u16 field_b
      u8[4] salt
    offset = enc_offset XOR MD5("TMD " + salt)[1:5]   (LE)
```
In the 2026-01 release: 416 manufacturers, **104 259** records (EPROM 33 246, BPROM 450,
DSRAM 292, PAD 2 353, MIC 67 918). It parses exactly to the end of the file
(`tools/xeltek_db.py`).

### 5.2 `*.wls` (TLV records)
The file is a sequence of `u16 length + payload[length]` records. The `offset` from
`device.wrz` points at the `u16 length`. The payload is a TLV stream parsed by
`FUN_00412d06`. Selected tags (full table in `tools/xeltek_db.py`):
```
0x06 u16   pin count A           -> dev+0x60
0x07 u16   pin count B           -> dev+0x62
0x09 [8]   .usb algorithm name   -> dev+0x66   (e.g. "P24HJ64X", "25_ALL_4")
0x0d u8    selector 1/2/4/8/16   -> dev+0x71
0x0e [8]   pin-driver .BIN       -> dev+0x72   (e.g. "general~")
0x0f [8]   pin-driver .BIN       -> dev+0x994
0x13 len   pin mask              -> dev+0x36c
0x16 str   description/package   -> dev+0xf59 (e.g. "QFN64")
0x19/1a 4  ID/checksums ASCII hex-> dev+0x84/+0x88
0x1d [8]   data (not used as path)-> dev+0x8c
0x20 u16+  binary block (FUN_0040b4e3)
0x21..23 [8] further pin-drivers  -> dev+0x99d/+0x9a6/+0x9af
0x24 len   text with '/'          -> dev+0xbe0 / dev+0xbf9
0x28..2c   names (e.g. "PIC33FJ64GS606", algorithm, adapter) -> dev+0xc2c..+0xd00
0x2d..2f   memory zone descriptions (FUN_0040b2cd) -> dev+0x94/+0xf0/+0x14c
0x30/31    descriptions (e.g. "P24HJXXX", "BGAB") -> dev+0xf9b/+0xf7a
```
Example (`Ablerex,33FJ64GS606-Q64`, `mic.wls` offset 0):
algorithm name **`P24HJ64X`**, pin-driver **`general~`**, 64 pins,
description `PIC33FJ64GS606`, zone `...Flash...`, package `QFN64`.

### 5.3 Other files in `USBLIB`
- `*.cfg` — binary option/screen configurations per device (dialogs such as
  "Set Watchdog Timer", "Memory Protection Options").
- `*.pro`, `*.dls` — 32-bit x86 DLLs exporting `T51main` (older T51/PLD algorithms,
  linked against MSVCRT40); not used by the USB `.usb` path.
- `*.BIN` (e.g. `GENERAL_.BIN`, `164CMQ64.BIN`, `RX210Q48.BIN`) — 78756 B files sent
  to the programmer as pin-driver/configuration (see §3.3).
- `5k_*.lib` — encrypted/compressed helper libraries (GIFs, XLS, licenses);
  `sp_Help.lib`, `HelpChip.lib` — help.
- `author.wls` — authorization/"author" table (16-byte XORed blocks).
- `device.wrz` — index (above).
- `xsp610p.*`, `xsp611s.*` — generated support lists (plain text/csv/htm/xlsx);
  not used by `SP6100.EXE` to load the database (documentation only).

---

## 6. Conclusions for our own update

1. **New/changed device** requires:
   - adding a record in `device.wrz` (offset in `.wls` + category + 13 B with XOR/MD5),
   - adding a TLV record to the proper `eprom/bprom/dsram/pad/mic.wls`
     (u16 length + payload),
   - an algorithm file `<name>.usb` in `algo6/algo7/algo8` (name from TLV 0x09),
   - the used pin-driver `.BIN` (78756 B, TLV 0x0e/0x0f/0x21..0x23) —
     an existing one can be reused.
2. **Own `.usb`**: unpack an existing one (16 B header + XOR), modify the ARM image,
   re-encrypt while keeping the header (`tools/usb_algo.py encrypt`).
   The application decrypts the file on the PC itself and sends the plain image to
   `0x20000000`. The programmer firmware ABI must be preserved (entry point/vectors,
   `$`-token table returned by `cmd 0x0f`, event protocol from §3.3).
3. **`USB*.DAT` containers** have a simple format (name\0 + u32 size_padded + u32 hash/CRC?
   + zero-padded data) — `tools/dat_unpack.py`; packing only needs the reverse operation
   (keep the 4-byte container header from the original).
4. **Authorization checks** (`run_init.ini [SupportID]`, `xeloem.id`) concern the
   programmer hardware and handshake (`FUN_0040a615`); they do not block adding new
   devices as long as changes stay within the existing programmer type.
5. **Risk**: the ID/checksums in TLV (tags 0x19/0x1a) and the challenge-response in
   the handshake were not fully reproduced functionally (structure and code locations
   are published); any modifications to these fields must be verified on hardware.
6. **Live verification status (SP611S, USB High-Speed)**: the entire host path works on
   stock files from the release — loading `loader.bin` + `resource180`,
   `cmd 0x0f`/`cmd 7`, `cmd 2` + `GENERAL~.BIN`, handshake `cmd 5/10/6` (1024 B),
   reloading `loader.bin` + the decrypted `.usb` image (`SYSCLK.usb`),
   algorithm `cmd 0x0f`, `cmd 2` + pin-driver, and `cmd 0x0b`/`cmd 0x0c`
   (0x29c write and valid 0x400 read-back). This confirms that a custom `.usb` image
   and/or a modified device database can be tested without changing the USB protocol.

---

## 7. Scripts

- `tools/dat_unpack.py <release_dir>` — unpacks `USBBIN/USBLIB/USBALGO*.DAT`.
- `tools/diff_releases.py <old_unpacked> <new_unpacked>` — compares releases.
- `tools/usb_algo.py info|decrypt|encrypt <file.usb>` — header, XOR decryption, ARM dump.
- `tools/xeltek_db.py list|show <USBLIB> [phrase]` — `device.wrz` + TLV from `.wls`.
- `tools/extract_windows_firmware.py` — extracts firmware sent by `SP6100.EXE`
  to `out/windows_upload_2026-01-29/` (details: `docs/en/FIRMWARE_AND_USB.md`).
- `tools/build_own_usb.py` — builds a custom `.usb` image with a new header/token
  (`out/own_usb/OWN_ALGO.usb`).
- `tools/probe_own_usb.py` — live test loading the custom `.usb`.
- `tools/rigol_cycle.py` — safe Rigol DP832 CH2 power cycle (current read, delay ≥2 s,
  current check after OFF; stop/start `rigol-overlay` before direct USBTMC).

---

## 8. Hardware architecture inferred from firmware

Conclusions from analysing the code loaded into the programmer (`loader.bin`,
`resource180`, `.usb` images); this is the **architecture as seen by firmware**,
not a complete board specification.

### 8.1 Core and built-in peripherals
- **CPU:** 32-bit ARM, little-endian, ARM mode, **ARMv5** (`blx` appears, CP15
  instructions: MMU, cache, TLB; no VFP/NEON in the analysed code) — **ARM926EJ-S** class.
- **Atmel AT91SAM9-style built-in peripherals:** AIC (`0xFFFFF000`, IRQ vector via
  `AIC_IVR` `0xFFFFF100`, IECR/IDCR/ICCR/ISCR/EOICR/SPU registers
  `0xFFFFF120..0x134`), PMC (`0xFFFFFC00`, PLLAR/PLLBR/MCKR/SR), SDRAMC
  (`0xFFFFEA00`), watchdog (`0xFFFFFD44`), PIO in the `0xFFFFFxxx` area.
  This points to **Atmel AT91SAM9G20** (ARM926EJ-S); confirmed by the public
  teardown of SuperPro 6100 (Habr 430634 — see §9).
- **Internal memory:** MMU page table and stack at `0x00300000`/`0x00301000`
  (internal SRAM); low vectors (`0x00000000`) are copied from the image at
  `0x20000020` (0x800 B), IRQ/FIQ use the AIC.
- **External SDRAM:** at `0x20000000` (CS1, cached); `resource180`/algorithm
  (`0x20000000`) and `loader.bin` (`0x20200000`) are loaded there.
- **MMU:** 1 MB section mapping: RAM `0x20000000` cached; device areas `0x10000000`
  and `0x30000000` and region `0xFFF00000` are uncached.

### 8.2 External logic (memory-mapped)
- **`0x10000000` — Philips/NXP ISP1581/ISP1582 USB controller (D14)** on EBI CS0
  (16-bit registers `D14_CNTRL_REG`):
  `+0x04` endpoint maxpacket, `+0x08` endpoint type/configuration,
  `+0x0c` mode (incl. soft-connect), `+0x18` interrupt status,
  `+0x1c` buffer length, `+0x20` data port, `+0x28` control/unlock
  (`0xAA37` in `FUN_200031a8`), `+0x2c` endpoint index (2/3 = EP1 OUT/IN,
  4/5 = EP2 OUT/IN, 6/7 = EP3 OUT/IN). Firmware configures packets depending on
  speed (512 B for EP2 at High-Speed, 64 B at Full-Speed). With ISP1582 the device
  negotiates USB 2.0 High-Speed (AT91SAM9G20 has only Full-Speed UDP).
  It is not FPGA nor an AT91 built-in controller.
- **`0x10080000`** — additional data port/FIFO used by algorithms when streaming
  programming data (halfword reads from this address; the exact layout is not
  described in public sources).
- **`0x30000000`** (and `+0x02`, originally `0x30000000..0x3000000E`) — **Xilinx
  XC2S50E FPGA** interface (pin-driver / control of the 144 socket pins through
  address registers behind a CPLD decoder marked XELTEK). The public `sded5-fpga`
  project shows that a custom XC2S50E bitstream can be loaded and custom registers
  (`0x30000010..0x30000016`) can be used.
- **`0x30040000`–`0x30040008+` and `0x30080000`–`0x30080004`** — register window of
  the MPU board logic (`AE81`): LEDs/buzzer/flags (`0x30040000`), mode/session register
  (`0x30040002`), LCD/DAC bus (`0x30040004`, `0x30040008+2*ch`), and power switch bank at
  `0x30080000`–`04`. These windows are decoded by MPU board glue logic, separate from the
  XC2S50E channel registers at `0x30000000/2`. The `0x10080000`–`06` window handles the
  CompactFlash port (`SP6K_TEST_FPGA_ANALYSIS.md`), and `0x10080002/4` is also used for
  streaming in algorithms.
- **`AE81` (`U13`), `AE801` (`U14`) and `MB85RC16` FRAM (`U9`):** full `SP6K MPU BOARD`
  component map, external T48 programmer verification of the SPI flash (100% match
  + 128 B OTP Security Register), FRAM contents explanation, and the decompiled `AE801`
  cryptographic ID protocol (`cmd 5`/`0x0a`/`0x14`/`6`, GPIO PB20–PB25/PC3, registers
  `0x30040002/4`) and its separation from the XC2S50E bitstream:
  [`SPI_FLASH_FRAM_AE801.md`](SPI_FLASH_FRAM_AE801.md) (PL: [`SPI_FLASH_FRAM_AE801_PL.md`](../SPI_FLASH_FRAM_AE801_PL.md)).

### 8.3 Firmware execution model
- Firmware is **bare-metal**: vectors + PLL/PMC, SDRAMC, MMU, AIC and external device
  initialisation, then the main loop (USB events and command dispatcher) plus
  interrupt handling through the AIC; no OS/RTOS.
- `loader.bin` (linked at `0x20200000`) handles `cmd 0x0d`/`cmd 0x0f` and jumps to
  the new image; `resource180` (base at `0x20000000`) contains the full protocol
  dispatcher and handshake; `.usb` images (also at `0x20000000`) have the common
  runtime core with shifted addresses and the algorithm code for a specific device.
- After reset the programmer has **resident boot firmware** (not present in the
  extracted files) that handles the first `cmd 0x0d` and allows loading `loader.bin`
  into SDRAM. The public 6100 description (Habr 320870/430634) says the boot chain
  lives in **SPI flash** on the MCU board: built-in ROM loads the first bootloader
  from SPI flash into internal RAM (remapped to 0), it initialises SDRAM at
  `0x20000000` and loads the second bootloader from SPI flash, which configures the
  USB controller, drives the LCD, talks to the AE801 and enters the command loop.
  (In the 6100, `loader.bin` was at `0x20020000`; in our SP611S/`nsp61x` it is at
  `0x20200000` — a version/model difference.)

### 8.4 Device database vs. programmer FPGA

- **The database (`USBLIB/device.wrz` + `*.wls`) is not sent to the programmer.**
  It is a PC-side index; `SP6100.EXE` uses it to select:
  1. the **`.usb` algorithm** (TLV tag `0x09`) — ARM firmware for the device,
  2. the **pin-driver `.BIN`** (TLV tag `0x0e`/`0x0f`/`0x21..0x23`, e.g. `general~`,
     `general_`, per-package files),
  3. parameters for the `0x29c` block (timings, pin count, zones, unit sizes,
     pin masks, memory ranges — see §3.4), sent through `cmd 0x0b`.
- **Pin-driver `.BIN` files are Xilinx FPGA bitstreams**, not raw pin data.
  All have the fixed size `0x133a4` (78756 B) and after **bit reversal in each byte**
  (firmware sends LSB-first) they start with the standard Xilinx header:
  `FF FF FF FF AA 99 55 66`, followed by configuration words
  (`0x30008001`, `0x30016001`, ...).
- Firmware `cmd 2` (`FUN_20004f0c`) receives the bitstream through `cmd 4`/PIPE00 and
  **bit-bangs it onto GPIO**: PIOA.7 = clock (SODR/CODR `0x80`, registers
  `0xFFFFF430`/`0xFFFFF434`), PIOB.6 = data (SODR/CODR `0x40`, registers
  `0xFFFFF630`/`0xFFFFF634`). After configuration the pin-driver FPGA is controlled
  through registers `0x30000000`/`0x30000002` (pin and mode selection).
- **Database influence on the FPGA is therefore two-stage:**
  - **direct:** the device entry selects a specific **FPGA pin-driver bitstream**
    (`.BIN`); changing the entry to another `.BIN` changes the FPGA logic
    configuration (pin mapping, pin-driver paths),
  - **indirect:** the selected `.usb` algorithm (ARM) implements the sequences and
    writes the FPGA control registers (`0x30000000`, `0x10080000`), while the `0x29c`
    parameter block from the database provides timings, pin count, zones and masks.
- The USB controller itself (ISP1582 at `0x10000000`) stays active while loading `.BIN`
  (`cmd 2` does not drop USB); the pin-driver FPGA (XC2S50E) is a separate device
  configured by bit-bang, not a USB controller. The public `sded5-fpga` project used
  a custom XC2S50E bitstream (ISE 10.1) and custom registers `0x30000010..16`.

---

## 9. External sources (research 2026-12-19)

The most valuable public sources about the SuperPro 6100 family (architecturally
compatible with 610P/611S; no separate project exactly for `nsp61x`/SP611S was found):

- Habr / `beketata`, **"Механизм защиты от клонирования адаптеров XELTEK"**
  (2017): <https://habr.com/ru/articles/320870>,
  EN translation: <https://sudonull.com/post/73839-XELTEK-adapter-cloning-protection-mechanism>
  — 6100 teardown, AT91SAM9G20, ISP1582, XC2S50E, AE801, boot chain,
  AE801/RSA protocol, `loader.bin` at `0x20020000`. Full implementation of this
  protocol decompiled in the SP611S resident (with GPIO pins and USB commands):
  see `SPI_FLASH_FRAM_AE801.md`.
- Habr / `beketata`, **"Создание программного модуля для программатора XELTEK
  SuperPro 6100"** (2018): <https://habr.com/ru/articles/430634>,
  EN: <https://sudonull.com/post/8042-Creating-a-software-module-for-the-programmer-XELTEK-SuperPro-6100>
  — custom algorithm firmware (C, IAR), custom C# host, custom XC2S50E FPGA
  bitstream, D14/ISP1581 and `0x300000xx` registers.
- Author repositories:
  - <https://github.com/beketata/sded5-algo> — ARM algorithm (protocol, commands,
    pin-driver bit-bang, D14),
  - <https://github.com/beketata/sded5-fpga> — Verilog/UCF/ISE for XC2S50E,
  - <https://github.com/beketata/sded5-prog> — C# host (pipes, USB structures).
  Working clones: `research/sded5-{algo,fpga,prog}/`.
- <https://proghq.org/wiki/Xeltek> — teardown of the older SuperPro 5000E
  (AT91R40008, XC2S50E, TLC7226, AE81, flash with bootloader; different models).
- <https://stevenrhine.com/?p=135889> — SuperPro 6100 teardown;
  <https://stevenrhine.com/?p=131474> — custom CX/DX adapters and "Magic Chip".
- <https://mattmillman.com/getting-rid-of-that-darn-device-information-dialogue-in-xelteks-superpro-programmer-software>
  — UI patch for `SP6100.EXE` only, not protocol/database.
- <https://github.com/jimparis/superpro280u> — Linux reader for the older 280U
  (different model/protocol).
- No confirmed public project for exactly SP611S/`nsp61x` (`.usb` XOR, `device.wrz`,
  `xeusb5.sys`) — our analysis fills this gap.

---

## 10. Our own stack `own_stack` — build and live verification (2026-12-19)

A complete custom stack was built from the `beketata/sded5-*` materials and our
findings: ARM firmware (`own_stack/fw/`, `arm-none-eabi-g++` 14.2.1), Python host
(`own_stack/host/`), `.usb` packaging (`own_stack/out/OWN_STACK.usb`, header
`5a17c0de20261220`, image 12 054 B in the 2026-12-19 build) and FPGA bitstream conversion.
*(Update 2026-12-24: added a working 20×4 HD44780 LCD driver on `0x30040004` + PA16/PA17/PA18/PB25; current `fw.bin`
is 13,674 B. Details and live results: `docs/en/LCD.md`.)*
Details: `own_stack/README.md` (Polish) / `own_stack/README.en.md` (English),
log: `own_stack/live/own_stack_test.log`.

### 10.1 Key implementation details (from tests)

- **Do not call `USB_Init()` in the algorithm image.** `loader.bin` leaves D14
  (ISP1581/1582) enumerated at High-Speed with address and endpoints set; stock
  `.usb` images only clear flags and take over handling. Our firmware clears
  `_USB_Int_Flag`/`_USB_Kernel_Flag`/`_USB_Device`, clears `D14_INT`, and **does not
  change** `D14_ADDRESS` or endpoint configuration.
- **D14 on the 16-bit EBI bus**: 8-bit registers (`D14_ENDPT_INDEX`, `D14_INT_CONFIG`)
  must be written as 16-bit (`strh`), not `strb`; this also applies to
  `D14_BUFFER_LENGTH`, `D14_DATA_PORT`. Reading `D14_INT` is 32-bit.
- **No FIQ**: instead of the FIQ vector, poll `D14_INT` directly (bit 12 = EP1 RX,
  bit 14 = EP2 RX; W1C by writing the bit) and do not wait for the EP1TX/EP2TX flag —
  the D14 FIFO holds the packet until the host IN transaction; for multiple EP2
  packets (e.g. `cmd 0x0c`: 2×512 B) add a short delay between packets.
- **MMU**: section `0xFFF00000` (index `0xFFF`, not `raw>>18`) must be mapped as
  uncached device (`0xFFF00C12`) — otherwise access to `PIO/PMC/AIC` (`0xFFFFFxxx`)
  causes a translation fault and the firmware hangs. PIOA/PIOB/PIOC: enable
  `PMC_PCER` (bit 2/3/4) before bit-banging.
- **`cmd 0x02` (XC2S50E bit-bang)**: sequence as in stock `resource180`:
  PROGRAM (PA13) low → after 10 µs PROGRAM high → **wait for INIT=1** (PC6), without
  waiting for INIT=0 (the `sded5-algo` version with `while(INIT)` hangs on SP611S).
  After 78 756 B: PA14 as input, 2× CCLK, check INIT=1 and DONE=1. Firmware returns
  in status bytes 2..3: bit0=INIT, bit1=DONE, bit4=CCLK; status `4` when INIT or
  DONE = 0.
- **Commands verified live**: `7`, `0x0f`, `0x02`, `0x0b/0x0c`, `0x05/0x06`, `0x01`
  (word write/read at `0x30000000..0xFF`). `0x0f` returns the token table in
  `sded5-algo` format (512 B).

### 10.2 Live results (SP611S, High-Speed, 2026-12-19)

- `loader.bin` → `OWN_STACK` (3× `0xfe00`): status `03`.
- `cmd 7` → `01`; `cmd 0x0f` → `Program\0Read\0Verify\0Blank_Check\0Erase\0...`
  (`own_stack/live/own_cmd0f.bin`); `cmd 0x0b/0x0c` → 0x400 read matching the 0x29c
  write (`own_stack/live/own_cmd0c.bin`); `cmd 5/0x06` → 0x400 @ `0x20040000` matches.
- `cmd 0x02` + stock `GENERAL~.BIN` (78756 B, XC2S50E): status `03`,
  `INIT=1 DONE=1`, ~124 ms. Then `cmd 0x01` on the original FPGA registers
  `0x30000000`/`0x30000002`: pin 0, `state 0→bit0=0`, `state 1→bit0=1`,
  `state 2 (pull-up input)→bit0=1` — pin-driver works.
- `cmd 0x02` + `OWN_FPGA.BIN` (conversion of `research/sded5-fpga/sded5.mcs`):
  status `04`, `INIT=1 DONE=0`. Cause: the public MCS is **69 900 B**
  (559 200 bits = XC2S50), while the board has **XC2S50E** (630 048 bits =
  78 756 B; all stock `.BIN` files are 78 756 B). `Xeltek.ipf` in the repo has
  `xc2s50`, while `xeltek_summary.html` has `xc2s50e-6ft256` (inconsistent project).
- **XC2S50E regeneration (2026-12-19):** ISE 6.3i was installed under Wine
  (`WINEPREFIX=/home/rafal/.wine-ise`, ISE in `C:\Xilinx`) and `xeltek.v`/`xeltek.ucf`
  were built for `xc2s50e-6ft256` (`own_stack/fpga/build_ise63.sh`; XST 6.3i needed
  `inout→output` for output-only ports, ngdbuild needed UCF indices `[n]→<n>`).
  `OWN_FPGA_XC2S50E.BIN` is 78 756 B, starts `FF FF FF FF 55 99 AA 66` (bit-reversed,
  SHA-256 `c87e52cc23094798af5657af224a0c4876294c9f9fc2b4453676907bc134d9ed`);
  `cmd 0x02` → status `03`, `INIT=1 DONE=1` (~125 ms); `cmd 0x01` on
  `0x30000010..16`: `addr_reg` `0xA55A→0xA55A`, `0x1234→0x1234`,
  with `enable_reg=1` writes are ignored, `0x30000014=0x0000`. Log:
  `own_stack/live/own_fpga_xc2s50e_test.log`; test:
  `own_stack/host/test_own_fpga.py`. After the test stock `GENERAL~.BIN` was restored.

### 10.3 Conclusions

- ARM + USB + protocol + `.usb` packaging + host layers all work fully (our firmware
  answered all commands and handled the pin-driver).
- **The custom XC2S50E bitstream is ready and verified live** (ISE 6.3i under Wine);
  the pin-driver from `xeltek.v` works with registers `0x30000010..16`.
- A complete update can use our own `.usb` + `OWN_FPGA_XC2S50E.BIN` instead of the
  stock `GENERAL~.BIN`.
- **ISE 10.1 (native Linux, 2026-12-21):** the `ISE_DS.tar` archive (full ISE
  Design Suite 10.1) was installed as native Linux ISE 10.1
  (`/home/rafal/ise101_inst/ISE`). `own_stack/fpga/build_ise101.sh` builds the
  **unmodified** `xeltek.v`/`xeltek.ucf` without workarounds (`inout` output
  ports and UCF `[n]` accepted); output in `own_stack/fpga/ise101/`:
  `OWN_FPGA_XC2S50E_ISE101.BIN` (78 756 B, SHA-256
  `9cc4f10aff05d129f8772de28fb64a14534b7170522704e12cd535cdb170b7be`),
  0 errors, DRC 0, routing complete. **Verified live 2026-12-23** (`cmd 2` →
  status 3, `INIT=1 DONE=1`, registers `0x30000010..16` OK; log
  `own_stack/live/pinout/ise101_test.log`); it differs in hash from the
  verified 6.3i `OWN_FPGA_XC2S50E.BIN`.
- **D14 aliasing on the EBI (2026-12-23):** the FPGA sees `NWE` also for
  writes to the USB controller D14 (`0x10000000`) performed by `own_stack` in
  every command (`INT` 0x18→A=12/13, `BUFLEN` 0x1C→A=14, `DATA` 0x20→A=16,
  `EPINDEX` 0x2C→A=22). Writable FPGA registers must avoid
  `A_i ∈ {12,13,14,16,22}`; see `own_stack/fpga/pinout/README.en.md`.
- **SP611S 48-pin socket pinout (2026-12-23):** `own_stack/fpga/pinout/` —
  `xeltek_probe` (152 FT256 inputs) identified the **48 actual socket balls**:
  `A3 A4 A5 B3 B4 B5 C1 C2 C4 C5 C6 D1 D2 D3 D5 D6 D7 E1 E2 E3 E4 E6 E7
  F1 F2 F3 F4 F5 G1 G2 G3 G4 G5 H1 H2 H3 J1 J2 J3 K1 K2 K3 L1 L2 L3 M3 N3 N5`
  (of the 40 balls in `research/sded5-fpga/xeltek.ucf` only 14 match the
  SP611S socket); `xeltek_test48` passed 48/48 lines (patterns, walking-1,
  walking OE, Hi-Z at BIAS=3.3 V); full DIP 1..48→ball map:
  `own_stack/fpga/pinout/sp611s_socket_pinmap.csv`.
- **Stock `GENERAL~` channel map (2026-12-23):** with `GENERAL~`, channels
  0..23 correspond to pins 1..24 (ascending) and channels 47..24 to pins
  25..48 (descending). Full channel→pin→ball map:
  `own_stack/fpga/pinout/stock_general_channel_map.csv`.
