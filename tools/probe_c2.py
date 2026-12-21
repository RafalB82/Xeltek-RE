#!/usr/bin/env python3
import os, struct, time
import usb.core, usb.util

ROOT = os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join(ROOT, "nsp61x_2026-01-29", "unpacked")
BIN_DIR = os.path.join(REL, "USBBIN"); LIVE = os.path.join(ROOT, "live")
EP1O, EP1I, EP2O, EP2I = 0x01, 0x81, 0x02, 0x82
def hdr(c,f,a,l): return struct.pack("<HHII", c, f, a, l)

dev = usb.core.find(idVendor=0x6022, idProduct=0x5000); assert dev is not None
print("dev", dev.bus, dev.address, flush=True)
try:
    cfg = dev.get_active_configuration(); print("active config", cfg.bConfigurationValue, flush=True)
except usb.core.USBError as e:
    print("no active config (%s), set_configuration()" % e, flush=True)
    dev.set_configuration(); time.sleep(0.1)
usb.util.claim_interface(dev, 0); print("claimed interface 0", flush=True)

loader = open(os.path.join(BIN_DIR,"loader.bin"),"rb").read()
loader_pad = loader + b"\0"*(0xf800-len(loader))
fw_orig = open(os.path.join(LIVE,"resource180.bin"),"rb").read()

def wr(ep,data,timeout=30000): n=dev.write(ep,data,timeout=timeout); time.sleep(0.02); return n
def rd(ep,n,timeout=1000,label=""):
    try:
        d=bytes(dev.read(ep,n,timeout=timeout))
        print(f"  rd {ep:#04x}/{n} -> {len(d)}B {d[:64].hex()} {label}", flush=True); return d
    except Exception as e:
        print(f"  rd {ep:#04x}/{n} ERR {type(e).__name__}: {e} {label}", flush=True); return None
def drain_ep1():
    while True:
        try:
            d=bytes(dev.read(EP1I,0x40,timeout=100)); print("  drain ep1",len(d),d[:8].hex(),flush=True)
        except Exception: break
def send_cmd0d(addr,chunks):
    total=sum(len(c) for c in chunks); print(f"upload addr={addr:#x} len={total:#x} chunks={len(chunks)}",flush=True)
    wr(EP1O,hdr(0x0d,0,addr,total),1000)
    for c in chunks: wr(EP2O,c,30000)
    st=rd(EP1I,0x40,2000,"upload status")
    if not st or st[0]!=3: print("  upload status not 03",flush=True); return False
    time.sleep(0.15); return True
def upload_loader(): return send_cmd0d(0x20200000,[loader_pad])
def upload_fw(fw):
    dis=fw+b"\0"*(0x2fa00-len(fw))
    return send_cmd0d(0x20000000,[dis[i:i+0xfe00] for i in range(0,0x2fa00,0xfe00)])
def patch_send64():
    fw=bytearray(fw_orig)
    fw[0x4a5c:0x4a60]=struct.pack("<I",0xe3a00040)
    fw[0x4a70:0x4a74]=struct.pack("<I",0xe3540020)
    print("patch send64",fw[0x4a5c:0x4a60].hex(),fw[0x4a70:0x4a74].hex(),flush=True)
    return bytes(fw)
def test_cmd0f(rdlen,label,reread=0):
    print(f"== test cmd0f [{label}] rdlen={rdlen} ==",flush=True)
    drain_ep1()
    wr(EP1O,hdr(0x0f,0,0x2000,0x200),1000)
    time.sleep(0.05)
    d=rd(EP2I,rdlen,1500,"EP2 data")
    if d is not None and len(d)==0 and reread:
        time.sleep(0.05); rd(EP2I,rdlen,1000,"EP2 data reread")
    time.sleep(0.02)
    st=rd(EP1I,0x40,1500,"status cmd0f")
    alive=False
    try:
        wr(EP1O,struct.pack("<H",7),500)
        r=rd(EP1I,0x40,1000,"cmd7 alive")
        alive = bool(r and len(r)>0 and r[0]==1)
    except Exception as e:
        print("  cmd7 write err",type(e).__name__,e,flush=True)
    return d,st,alive

print("=== boot -> loader -> basefw orig ===",flush=True)
if not upload_loader(): raise SystemExit("loader failed")
if not upload_fw(fw_orig): raise SystemExit("basefw failed")
d,st,alive = test_cmd0f(0x200,"orig read512",reread=0)
print("RESULT orig read512: len=%s status=%s alive=%s"%(None if d is None else len(d), None if st is None else st[:4].hex(), alive), flush=True)

if alive:
    print("=== switch to loader -> send64 ===",flush=True)
    try:
        if upload_loader() and upload_fw(patch_send64()):
            d2,st2,alive2 = test_cmd0f(0x40,"send64 read64",reread=1)
            print("RESULT send64 read64: len=%s status=%s alive=%s"%(None if d2 is None else len(d2), None if st2 is None else st2[:4].hex(), alive2), flush=True)
        else: print("switch failed",flush=True)
    except Exception as e:
        print("switch exception",type(e).__name__,e,flush=True)
print("done",flush=True)
