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
try: print("active config", dev.get_active_configuration().bConfigurationValue, flush=True)
except usb.core.USBError as e:
    print("no active config (%s), set_configuration()" % e, flush=True)
    dev.set_configuration(); time.sleep(0.1)
usb.util.claim_interface(dev, 0); print("claimed", flush=True)
loader=open(os.path.join(BIN_DIR,"loader.bin"),"rb").read(); loader_pad=loader+b"\0"*(0xf800-len(loader))
fw_orig=open(os.path.join(LIVE,"resource180.bin"),"rb").read()
def wr(ep,data,timeout=30000): n=dev.write(ep,data,timeout=timeout); time.sleep(0.02); return n
def rd(ep,n,timeout=1000,label=""):
    try:
        d=bytes(dev.read(ep,n,timeout=timeout)); print(f"  rd {ep:#04x}/{n} -> {len(d)}B {d[:64].hex()} {label}",flush=True); return d
    except Exception as e:
        print(f"  rd {ep:#04x}/{n} ERR {type(e).__name__}: {e} {label}",flush=True); return None
def drain_ep1():
    while True:
        try: d=bytes(dev.read(EP1I,0x40,timeout=100)); print("  drain ep1",len(d),d[:8].hex(),flush=True)
        except Exception: break
def send_cmd0d(addr,chunks):
    total=sum(len(c) for c in chunks); print(f"upload {addr:#x} len={total:#x}",flush=True)
    wr(EP1O,hdr(0x0d,0,addr,total),1000)
    for i,c in enumerate(chunks):
        print("  chunk",i,len(c),flush=True); wr(EP2O,c,30000)
    st=rd(EP1I,0x40,2000,"upload status")
    if not st or st[0]!=3: print("  upload status fail",flush=True); return False
    time.sleep(0.2); return True
def patch_chunked():
    fw=bytearray(fw_orig)
    fw[0x4a44:0x4a48]=struct.pack("<I",0xe2855040) # add r5,r5,#0x40
    fw[0x4a5c:0x4a60]=struct.pack("<I",0xe3a00040) # length 0x40
    fw[0x4a70:0x4a74]=struct.pack("<I",0xe3540020) # 0x20 halfwords
    print("patch chunked:",fw[0x4a44:0x4a48].hex(),fw[0x4a5c:0x4a60].hex(),fw[0x4a70:0x4a74].hex(),flush=True)
    return bytes(fw)

print("=== upload loader ===",flush=True)
if not send_cmd0d(0x20200000,[loader_pad]): raise SystemExit("loader upload failed")
print("=== upload chunked basefw ===",flush=True)
fw=patch_chunked(); dis=fw+b"\0"*(0x2fa00-len(fw))
chunks=[dis[i:i+0xfe00] for i in range(0,0x2fa00,0xfe00)]
if not send_cmd0d(0x20000000,chunks): raise SystemExit("fw upload failed")
print("=== test cmd0x0f read512 ===",flush=True)
drain_ep1()
wr(EP1O,hdr(0x0f,0,0x2000,0x200),1000)
time.sleep(0.05)
d=rd(EP2I,0x200,2000,"EP2 512")
if d:
    print("TEXT:",repr(d[:512]),flush=True)
time.sleep(0.02)
st=rd(EP1I,0x40,1500,"status")
try:
    wr(EP1O,struct.pack("<H",7),500)
    r=rd(EP1I,0x40,1000,"cmd7")
    print("alive",bool(r and len(r)>0 and r[0]==1),flush=True)
except Exception as e: print("cmd7 err",type(e).__name__,e,flush=True)
print("done",flush=True)
