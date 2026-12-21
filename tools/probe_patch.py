#!/usr/bin/env python3
import os, struct, time, sys
import usb.core, usb.util

ROOT = os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join(ROOT, "nsp61x_2026-01-29", "unpacked")
BIN_DIR = os.path.join(REL, "USBBIN")
LIVE = os.path.join(ROOT, "live")
EP1O, EP1I, EP2O, EP2I = 0x01, 0x81, 0x02, 0x82

def hdr(c, f, a, l):
    return struct.pack("<HHII", c, f, a, l)

def u32(off, val):
    return off, struct.pack("<I", val)

dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
assert dev is not None, "no device"
print("dev", dev.bus, dev.address, flush=True)
try:
    cfg = dev.get_active_configuration()
    print("active config", cfg.bConfigurationValue, flush=True)
except usb.core.USBError as e:
    print("no active config (%s), calling set_configuration()" % e, flush=True)
    dev.set_configuration()
    time.sleep(0.1)
usb.util.claim_interface(dev, 0)
print("claimed interface 0", flush=True)

loader = open(os.path.join(BIN_DIR, "loader.bin"), "rb").read()
loader_pad = loader + b"\0" * (0xf800 - len(loader))
fw_orig = open(os.path.join(LIVE, "resource180.bin"), "rb").read()

def wr(ep, data, timeout=30000):
    n = dev.write(ep, data, timeout=timeout)
    time.sleep(0.02)
    return n

def rd(ep, n, timeout=1000, label=""):
    try:
        d = bytes(dev.read(ep, n, timeout=timeout))
        print(f"  rd {ep:#04x}/{n} -> {len(d)}B {d[:64].hex()} {label}", flush=True)
        return d
    except Exception as e:
        print(f"  rd {ep:#04x}/{n} ERR {type(e).__name__}: {e} {label}", flush=True)
        return None

def drain_ep1():
    while True:
        try:
            d = bytes(dev.read(EP1I, 0x40, timeout=100))
            print("  drain ep1", len(d), d[:8].hex(), flush=True)
        except Exception:
            break

def send_cmd0d(addr, img, chunks):
    total = sum(len(c) for c in chunks)
    print(f"upload addr={addr:#x} len={total:#x} via {len(chunks)} chunk(s)", flush=True)
    wr(EP1O, hdr(0x0d, 0, addr, total), 1000)
    for c in chunks:
        wr(EP2O, c, 30000)
    st = rd(EP1I, 0x40, 2000, "upload status")
    if not st or st[0] != 3:
        print("  upload status not 03", flush=True)
        return False
    time.sleep(0.15)
    return True

def upload_loader_from_current():
    return send_cmd0d(0x20200000, loader, [loader_pad])

def upload_fw_from_loader(fw):
    dis = fw + b"\0" * (0x2fa00 - len(fw))
    chunks = [dis[i:i+0xfe00] for i in range(0, 0x2fa00, 0xfe00)]
    return send_cmd0d(0x20000000, fw, chunks)

def test_cmd0f(rdlen=0x200, wait=0.05):
    print(f"== test cmd0x0f (read {rdlen}) ==", flush=True)
    # do not drain EP1? drain stale EP1 safe
    drain_ep1()
    wr(EP1O, hdr(0x0f, 0, 0x2000, 0x200), 1000)
    time.sleep(wait)
    d = rd(EP2I, rdlen, 1500, "EP2 data")
    time.sleep(0.02)
    st = rd(EP1I, 0x40, 1500, "status cmd0f")
    # alive check
    try:
        wr(EP1O, struct.pack("<H", 7), 500)
        r = rd(EP1I, 0x40, 1000, "cmd7 alive")
    except Exception as e:
        print("  cmd7 write err", type(e).__name__, e, flush=True)
    return d, st

def make_patch(kind):
    fw = bytearray(fw_orig)
    if kind == "A_cfg40":
        # force bit23 set -> choose 0x40, and call FUN_20002fc0 at main startup
        fw[0x2fcc:0x2fd0] = struct.pack("<I", 0xe3e00000)  # mvn r0,#0
        fw[0x6cc:0x6d0] = struct.pack("<I", 0xeb000a3b)    # bl 0x20002fc0
    elif kind == "B_cfg200":
        fw[0x2fcc:0x2fd0] = struct.pack("<I", 0xe3b00000)  # movs r0,#0
        fw[0x6cc:0x6d0] = struct.pack("<I", 0xeb000a3b)
    elif kind == "C_send64":
        # sender: length 0x200 -> 0x40; loop count 0x100 -> 0x20 halfwords
        fw[0x4a5c:0x4a60] = struct.pack("<I", 0xe3a00040)
        fw[0x4a70:0x4a74] = struct.pack("<I", 0xe3540020)
    elif kind == "D_orig":
        pass
    else:
        raise ValueError(kind)
    print(f"patch {kind}: 2fcc={fw[0x2fcc:0x2fd0].hex()} 6cc={fw[0x6cc:0x6d0].hex()} 4a5c={fw[0x4a5c:0x4a60].hex()} 4a70={fw[0x4a70:0x4a74].hex()}", flush=True)
    return bytes(fw)

# Start from fresh bootloader ROM: upload loader then first fw.
print("=== boot -> loader -> patch A ===", flush=True)
if not upload_loader_from_current():
    raise SystemExit("loader upload failed")
if not upload_fw_from_loader(make_patch("A_cfg40")):
    raise SystemExit("fw A upload failed")
test_cmd0f(0x200)

print("=== from A -> loader -> patch B ===", flush=True)
try:
    if upload_loader_from_current() and upload_fw_from_loader(make_patch("B_cfg200")):
        test_cmd0f(0x200)
    else:
        print("switch to B failed", flush=True)
except Exception as e:
    print("B switch exception", type(e).__name__, e, flush=True)

print("=== from current -> loader -> patch C (send64) ===", flush=True)
try:
    if upload_loader_from_current() and upload_fw_from_loader(make_patch("C_send64")):
        test_cmd0f(0x40)
    else:
        print("switch to C failed", flush=True)
except Exception as e:
    print("C switch exception", type(e).__name__, e, flush=True)

print("done", flush=True)
