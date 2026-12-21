#!/usr/bin/env python3
import os, struct, time
import usb.core, usb.util
ROOT=os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL=os.path.join(ROOT,"nsp61x_2026-01-29","unpacked")
BIN_DIR=os.path.join(REL,"USBBIN"); LIVE=os.path.join(ROOT,"live")
EP1O,EP1I,EP2O,EP2I=0x01,0x81,0x02,0x82
def hdr(c,f,a,l): return struct.pack("<HHII",c,f,a,l)
dev=usb.core.find(idVendor=0x6022,idProduct=0x5000); assert dev is not None
print("dev",dev.bus,dev.address,"speed",getattr(dev,'speed',None),flush=True)
try:
 cfg=dev.get_active_configuration(); print("active config",cfg.bConfigurationValue,flush=True)
except usb.core.USBError as e:
 print("no active config (%s), set_configuration()" % e,flush=True); dev.set_configuration(); time.sleep(0.1); cfg=dev.get_active_configuration()
print("interfaces",[(i.bInterfaceNumber,[(hex(ep.bEndpointAddress),ep.wMaxPacketSize) for ep in i]) for i in cfg],flush=True)
usb.util.claim_interface(dev,0)
loader=open(os.path.join(BIN_DIR,"loader.bin"),"rb").read(); loader_pad=loader+b"\0"*(0xf800-len(loader))
fw_orig=open(os.path.join(LIVE,"resource180.bin"),"rb").read()
def wr(ep,data,timeout=30000): n=dev.write(ep,data,timeout=timeout); time.sleep(0.02); return n
def rd(ep,n,timeout=2000,label=""):
    try:
        d=bytes(dev.read(ep,n,timeout=timeout)); print(f"  rd {ep:#04x}/{n} -> {len(d)}B {d[:48].hex()} {label}",flush=True); return d
    except Exception as e:
        print(f"  rd {ep:#04x}/{n} ERR {type(e).__name__}: {e} {label}",flush=True); return None
def send_cmd0d(addr,chunks):
    total=sum(len(c) for c in chunks); print(f"upload {addr:#x} len={total:#x}",flush=True)
    wr(EP1O,hdr(0x0d,0,addr,total),1000)
    for i,c in enumerate(chunks): print("  chunk",i,len(c),flush=True); wr(EP2O,c,30000)
    st=rd(EP1I,0x40,3000,"upload status")
    if not st or st[0]!=3: return False
    time.sleep(0.4); return True
print("== upload loader ==",flush=True)
if not send_cmd0d(0x20200000,[loader_pad]): raise SystemExit("loader fail")
print("== upload STOCK basefw ==",flush=True)
dis=fw_orig+b"\0"*(0x2fa00-len(fw_orig))
if not send_cmd0d(0x20000000,[dis[i:i+0xfe00] for i in range(0,0x2fa00,0xfe00)]): raise SystemExit("fw fail")
print("== cmd0f stock read512 ==",flush=True)
wr(EP1O,hdr(0x0f,0,0x2000,0x200),1000); time.sleep(0.03)
d=rd(EP2I,0x200,2000,"cmd0f data")
if d: open(os.path.join(LIVE,"cmd0f_hs_stock.bin"),"wb").write(d)
st=rd(EP1I,0x40,2000,"cmd0f status")
print("== cmd7 ==",flush=True)
wr(EP1O,struct.pack("<H",7),500); rd(EP1I,0x40,1000,"cmd7")
print("done",flush=True)
