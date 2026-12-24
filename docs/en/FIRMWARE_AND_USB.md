# Firmware uploaded by `SP6100.EXE` and our own `.usb` image

**Bilingual document: [English](FIRMWARE_AND_USB.md) · [Polish](../FIRMWARE_I_USB.md)**

Status: 2026-12-19, release `nsp61x_2026-01-29`, SP611S hardware on USB High-Speed.

## 1. What exactly the Windows application sends

`SP6100.EXE` does not use the `xeusb5.sys` driver to load firmware — it sends images
from the application layer through USB pipes (`WriteFile` / `cmd 0x0d`, `cmd 2`).

| # | Source in release | Output file | Protocol | Address / size |
|---|---|---|---|---|
| 1 | `USBBIN/loader.bin` | `01_loader.bin` | `cmd 0x0d` + data on PIPE00 | `0x20200000`, `0xf800` after zero padding |
| 2 | `SP6100.EXE`: `RT_BINARYFILE/180` | `02_resource180_basefw.bin` (runtime `bin\TEMPBIN.bin`) | `cmd 0x0d` + data | `0x20000000`, `0x2fa00` after padding |
| 3 | `USBLIB/GENERAL~.BIN` (or another pin-driver) | `03_pin_GENERAL~.BIN` | `cmd 2` + raw data | `0x133a4` B (2 writes: `0xc000` + `0x73a4`) |
| 4 | `USBALGOx/<algo>.usb` | `04_algo_SYSCLK_stock.usb` + `.decrypted.bin` | after decryption `cmd 0x0d` + data | `0x20000000`, `0x2fa00` after padding |

All these files are extracted in:
`out/windows_upload_2026-01-29/` (description + SHA-256 in `MANIFEST.md` / `manifest.json`).
Extraction is reproducible with:

```bash
python3 tools/extract_windows_firmware.py
```

Notes:
- `resource180` (`37680` B) is the **base firmware** of the programmer (complete ARM
  image with USB command dispatcher). `SP6100.EXE` writes it to `bin\TEMPBIN.bin`
  and sends it to `0x20000000`.
- `loader.bin` (`30064` B) is a small ARM loader at `0x20200000`.
- `initbin.bin` (`35708` B) and `loader_.bin` (`4472` B) **are not sent through the
  standard USB path** of `SP6100.EXE`; `initbin.bin` is used by TestSP/TTLTest/CopyCF
  tools, and `loader_.bin` appears in CF card handling code.
- `.usb` is a **16-byte ASCII header + XOR-obfuscated ARM image** (see
  `docs/en/ANALYSIS.md` §4). `SP6100.EXE` decrypts the file itself and sends the plain
  image to `0x20000000` (zero-padded to `0x2fa00`).
- Pin-driver `.BIN` is not ARM code — it is configuration data passed via `cmd 2` /
  PIPE00 to the FPGA.

## 2. Our own `.usb` image

An example fully functional custom image was built:
`out/own_usb/OWN_ALGO.usb`.

Base: `USBALGO8/SYSCLK.usb` (ARM image `0x8644` B, original header `6b206a4616082387`).

Changes:
- replaced the token returned by `cmd 0x0f`: `TEST` → `OWN!`
  (image offset `0x7bdc`, ARM address `0x20007bdc`, token pointer table at `0x20008250`),
- assigned a new 16-character ASCII-hex header: `5a17c0de20261219`
  (XOR key `MD5("Hash Code(61xx) is " + header).hexdigest()[:16]` =
  `c416b00f0dd03ffc`),
- re-encrypted the XOR region according to the `.usb` format.

Files in `out/own_usb/`:
- `OWN_ALGO.usb` — ready `.usb` file (16 B header + encrypted image), `34388` B,
  SHA-256 `1cd2a71e8e049ecf0719bc4385994db5f3f51aa33246be517bd2fdb9216d86c8`
- `OWN_ALGO.decrypted.bin` — decrypted ARM image (`0x8644` B)
- `OWN_ALGO.padded_2fa00.bin` — image zero-padded to `0x2fa00` (for direct
  `cmd 0x0d` in live tests)
- `OWN_ALGO.manifest.json` / `OWN_ALGO.README.md` — metadata and checksum

Build:

```bash
python3 tools/build_own_usb.py \
  --base nsp61x_2026-01-29/unpacked/USBALGO8/SYSCLK.usb \
  --name OWN_ALGO --token 'OWN!' --header 5a17c0de20261219
```

### Live test

On SP611S (USB High-Speed, `dev.speed == 3`):
1. `loader.bin` → `0x20200000`,
2. `OWN_ALGO.padded_2fa00.bin` → `0x20000000` (3× `0xfe00`),
3. `cmd 0x0f` → 512 B: starts with `4f 57 4e 21 00 24 00 6f 00 24 00...`
   = `"OWN!\0$\0o\0$\0..."` (instead of `"TEST\0..."`),
4. status `03`, `cmd 7` → `01` (device alive).

Response saved: `live/cmd0f_own_usb.bin`.
Test script: `tools/probe_own_usb.py`.

### Use in an update / release

- `OWN_ALGO.usb` can be placed in the `USBALGO6/7/8` directory (or replace an existing
  `<algo>.usb`) and referenced by name in TLV tag `0x09` of a device record in `.wls`.
- `SP6100.EXE` decrypts the file based on its 16-byte header, so a new header is
  accepted without changes to the EXE.
- When packing back into `USB*.DAT` containers, the container format has to be
  reproduced (`tools/dat_unpack.py` / inverse operation).
- Changing the base firmware (`resource180`) requires replacing resource
  `RT_BINARYFILE/180` in the PE `SP6100.EXE` (or distributing a custom client);
  the `.usb` algorithm can be replaced independently as a data file.

## 3. Our own stack `own_stack` (2026-12-19)

- Sources: `own_stack/fw/`, host: `own_stack/host/`, documentation:
  `own_stack/README.md` (PL) / `own_stack/README.en.md` (EN).
- Built firmware: 12 054 B originally (2026-12-19); **13 674 B (`0x356a`) after adding the 20×4 LCD driver
  (2026-12-24, see `docs/en/LCD.md`)**, linked at `0x20000000`.
- `.usb`: `own_stack/out/OWN_STACK.usb` (header `5a17c0de20261220`, XOR key
  `12566024b2e12f0a`, size 13,690 B, SHA-256 of current LCD build
  `91aaae9037d19182e22e72d74ef5fd4bba93e00851330edb60fe4da499cd5132`).
- Live test (SP611S High-Speed): `loader.bin` → `OWN_STACK` → `cmd 7`,
  `cmd 0x0f` (512 B token table), `cmd 0x0b/0x0c`, `cmd 5/0x06`,
  `cmd 2` + stock `GENERAL~.BIN` (`INIT=1 DONE=1`), `cmd 1` (FPGA register
  read/write `0x30000000/2` — pin 0 state 0/1/2 returns bit0 0/1/1).
- `cmd 2` + `OWN_FPGA.BIN` (from `sded5.mcs` 69 900 B) gives `INIT=1 DONE=0`:
  the public MCS is for XC2S50, while the board has XC2S50E (78 756 B).
- Regenerated XC2S50E bitstream (`own_stack/fpga/OWN_FPGA_XC2S50E.BIN`; ISE 6.3i
  under Wine, target `xc2s50e-6ft256`): `cmd 2` → status `03`, `INIT=1 DONE=1`;
  `cmd 1` on `0x30000010..16` works (`0xA55A→0xA55A`, `0x1234→0x1234`,
  `enable_reg=1` blocks writes; `0x30000014=0x0000`).
  Log: `own_stack/live/own_fpga_xc2s50e_test.log`; see
  `own_stack/fpga/README.en.md` and `docs/en/ANALYSIS.md` §10.
- Log: `own_stack/live/own_stack_test.log`; dumps `own_stack/live/own_cmd0f.bin`,
  `own_stack/live/own_cmd0c.bin`.
