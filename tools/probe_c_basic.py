#!/usr/bin/env python3
import os, struct, time
import usb.core, usb.util

ROOT = os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join(ROOT, "nsp61x_2026-01-29", "unpacked")
BIN_DIR = os.path.join(REL, "USBBIN")
LIVE = os.path.join(ROOT, "live")
EP1O, EP1I, EP2O, EP2I = 0x01, 0x81, 0x02, 0x82

def hdr(c, f, a, l): return struct.pack("<HHII", c, f, a, l)

dev = usb.core.find(idVendor=0x6022, idProduct=0x5000)
assert dev is not None, "no device"
print("dev", dev.bus, dev.address, flush=True)
try:
    cfg = dev.get_active_configuration(); print("active config", cfg.bConfigurationValue, flush=True)
except usb.core.USBError as e:
    print("no active config (%s), calling set_configuration()" % e, flush=True)
    dev.set_configuration(); time.sleep(0.1)
usb.util.claim_interface(dev, 0)
print("claimed interface 0", flush=True)

loader = open(os.path.join(BIN_DIR, "loader.bin"), "rb").read()
loader_pad = loader + b"\0" * (0xf800 - len(loader))
fw_orig = open(os.path.join(LIVE, "resource180.bin"), "rb").read()

def wr(ep, data, timeout=30000):
    n = dev.write(ep, data, timeout=timeout); time.sleep(0.02); return n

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
        except Exception: break

def send_cmd0d(addr, chunks):
    total = sum(len(c) for c in chunks)
    print(f"upload addr={addr:#x} len={total:#x} via {len(chunks)} chunk(s)", flush=True)
    wr(EP1O, hdr(0x0d, 0, addr, total), 1000)
    for c in chunks: wr(EP2O, c, 30000)
    st = rd(EP1I, 0x40, 2000, "upload status")
    if not st or st[0] != 3:
        print("  upload status not 03", flush=True); return False
    time.sleep(0.15); return True

def upload_loader():
    return send_cmd0d(0x20200000, [loader_pad])

def upload_fw(fw):
    dis = fw + b"\0" * (0x2fa00 - len(fw))
    return send_cmd0d(0x20000000, [dis[i:i+0xfe00] for i in range(0, 0x2fa00, 0xfe00)])

def patch_send64():
    fw = bytearray(fw_orig)
    fw[0x4a5c:0x4a60] = struct.pack("<I", 0xe3a00040)  # length 0x40
    fw[0x4a70:0x4a74] = struct.pack("<I", 0xe3540020)  # 0x20 halfwords
    print("patch send64:", fw[0x4a5c:0x4a60].hex(), fw[0x4a70:0x4a74].hex(), flush=True)
    return bytes(fw)

def test_cmd0f(label, chunk=64):
    print(f"== test cmd0x0f [{label}] chunk={chunk} ==", flush=True)
    # check whether EP2 IN is already parked / returns ZLP without command
    try:
        d0 = bytes(dev.read(EP2I, chunk, timeout=300))
        print("  EP2 IN before cmd (no request): got", len(d0), d0[:16].hex(), flush=True)
    except Exception as e:
        print("  EP2 IN before cmd:", type(e).__name__, e, flush=True)
    drain_ep1()
    wr(EP1O, hdr(0x0f, 0, 0x2000, 0x200), 1000)
    time.sleep(0.05)
    d = rd(EP2I, chunk, 1500, "EP2 first chunk")
    if d and len(d) == 0:
        print("  first read was ZLP; try second read after 50ms", flush=True)
        time.sleep(0.05)
        rd(EP2I, chunk, 800, "EP2 second")
    elif d is not None and len(d) > 0 and chunk == 64:
        # try to read remaining up to 512 total in 64B chunks
        total = len(d)
        for i in range(2, 9):
            more = rd(EP2I, 64, 500, f"EP2 chunk {i}")
            if more is None or len(more) == 0: break
            total += len(more)
        print("  total EP2 bytes read:", total, flush=True)
    time.sleep(0.02)
    st = rd(EP1I, 0x40, 1500, "status cmd0f")
    try:
        wr(EP1O, struct.pack("<H", 7), 500)
        rd(EP1I, 0x40, 1000, "cmd7 alive")
    except Exception as e:
        print("  cmd7 write err", type(e).__name__, e, flush=True)

print("=== boot -> loader -> basefw original ===", flush=True)
if not upload_loader(): raise SystemExit("loader upload failed")
if not upload_fw(fw_orig): raise SystemExit("basefw upload failed")
test_cmd0f("orig read64", 64)

print("=== switch to loader -> patched send64 ===", flush=True)
try:
    if upload_loader() and upload_fw(patch_send64()):
        # clear halt on EP2 IN before test maybe? skip first
        test_cmd0f("send64 read64", 64)
    else:
        print("switch failed", flush=True)
except Exception as e:
    print("switch exception", type(e).__name__, e, flush=True)

print("done", flush=True)
