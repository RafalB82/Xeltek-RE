#!/usr/bin/env python3
import os, struct, time
import usb.core, usb.util
ROOT=os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL=os.path.join(ROOT,"nsp61x_2026-01-29","unpacked")
BIN_DIR=os.path.join(REL,"USBBIN"); LIB_DIR=os.path.join(REL,"USBLIB"); LIVE=os.path.join(ROOT,"live")
def hdr(c,f,a,l): return struct.pack("<HHII",c,f,a,l)
dev=usb.core.find(idVendor=0x6022,idProduct=0x5000); assert dev
print("dev",dev.bus,dev.address,flush=True)
usb.util.claim_interface(dev,0)
# mimic FUN_0042a136: open -> write 0x90F1 to PIPE04 (EP3 OUT) -> sleep 10ms -> reset pipes 0..3
try:
    n=dev.write(0x03,b"\x90\xf1",timeout=1000); print("wrote 0x90F1 to EP3 OUT",n,flush=True)
except Exception as e: print("EP3OUT ERR",type(e).__name__,e,flush=True)
time.sleep(0.05)
for ep in [0x02,0x82,0x01,0x81]:
    try: dev.clear_halt(ep); print("reset",hex(ep),"ok",flush=True)
    except Exception as e: print("reset",hex(ep),"ERR",type(e).__name__,e,flush=True)
def wr(ep,d,t=20000): dev.write(ep,d,timeout=t); time.sleep(0.02)
def rd(ep,n,t=800,label=""):
    try:
        d=bytes(dev.read(ep,n,timeout=t)); print(f"  rd {ep:#04x}/{n} -> {len(d)}B {d[:64].hex()} {label}",flush=True); return d
    except Exception as e:
        print(f"  rd {ep:#04x}/{n} ERR {type(e).__name__} {label}",flush=True); return None
def status(what):
    st=rd(0x81,0x40,1500,what)
    if not st or st[0]!=3: raise SystemExit("FAIL "+what)
loader=open(os.path.join(BIN_DIR,"loader.bin"),"rb").read()
wr(0x01,hdr(0x0d,0,0x20200000,0xf800)); wr(0x02,loader+b"\0"*(0xf800-len(loader)),30000); status("loader"); time.sleep(0.3)
fw=open(os.path.join(LIVE,"resource180.bin"),"rb").read(); fw=fw+b"\0"*(0x2fa00-len(fw))
wr(0x01,hdr(0x0d,0,0x20000000,0x2fa00))
for i in range(0,0x2fa00,0xfe00): wr(0x02,fw[i:i+0xfe00],30000)
status("basefw"); time.sleep(0.2)
print("== cmd0f ==",flush=True)
wr(0x01,hdr(0x0f,0,0x2000,0x200))
rd(0x82,0x200,2000,"EP2 data")
rd(0x81,0x40,1500,"status")
wr(0x01,struct.pack("<H",7)); rd(0x81,0x40,1500,"cmd7")
print("done")
