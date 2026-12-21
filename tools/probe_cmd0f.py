#!/usr/bin/env python3
"""Diagnostyka: gdzie trafia odpowiedz cmd 0x0f (EP2/EP3/EP1 IN) po inicjalizacji."""
import os, struct, sys, time
import usb.core, usb.util
ROOT = os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join(ROOT, "nsp61x_2026-01-29", "unpacked")
BIN_DIR = os.path.join(REL, "USBBIN"); LIB_DIR = os.path.join(REL, "USBLIB")
LIVE = os.path.join(ROOT, "live"); os.makedirs(LIVE, exist_ok=True)
EP_DO, EP_DI, EP_CO, EP_CI, EP_IO, EP_II = 0x02,0x82,0x01,0x81,0x03,0x83
def hdr(c,f,a,l): return struct.pack("<HHII",c,f,a,l)
dev=usb.core.find(idVendor=0x6022,idProduct=0x5000)
assert dev is not None, "brak urzadzenia"
try: dev.set_configuration()
except Exception as e: print("set_configuration:",e)
usb.util.claim_interface(dev,0)
print("dev",dev.bus,dev.address,flush=True)
def wr(ep,data,t=20000):
    n=dev.write(ep,data,timeout=t); print(f"  -> wr {ep:#04x} {n}B",flush=True); time.sleep(0.02)
def rd(ep,n,t=1000,label=""):
    try:
        d=bytes(dev.read(ep,n,timeout=t)); print(f"  <- rd {ep:#04x} {len(d)}B {d[:24].hex()} {label}",flush=True); time.sleep(0.02); return d
    except Exception as e:
        print(f"  <- rd {ep:#04x} ERR {type(e).__name__}: {e} {label}",flush=True); return None
def status(what):
    st=rd(EP_CI,0x40,2000,what)
    if not st or st[0]!=3: raise SystemExit("FAIL status "+what)
# loader
loader=open(os.path.join(BIN_DIR,"loader.bin"),"rb").read()
wr(EP_CO,hdr(0x0d,0,0x20200000,0xf800)); wr(EP_DO,loader+b"\0"*(0xf800-len(loader)),30000); status("loader")
time.sleep(0.3)
# basefw
fw=open(os.path.join(LIVE,"resource180.bin"),"rb").read(); fw=fw+b"\0"*(0x2fa00-len(fw))
wr(EP_CO,hdr(0x0d,0,0x20000000,0x2fa00))
for i in range(0,0x2fa00,0xfe00): wr(EP_DO,fw[i:i+0xfe00],30000)
status("basefw"); time.sleep(0.3)
# cmd7
wr(EP_CO,struct.pack("<H",7)); rd(EP_CI,0x40,1500,"cmd7")
# pin file
pin=open(os.path.join(LIB_DIR,"GENERAL~.BIN"),"rb").read()
wr(EP_CO,hdr(2,0,0x20000,0x400)); wr(EP_DO,pin[:0xc000],30000); wr(EP_DO,pin[0xc000:],30000); status("pin")
# cmd 0x0f
print("== cmd 0x0f ==",flush=True)
wr(EP_CO,hdr(0x0f,0,0x2000,0x200))
r_ep2=rd(EP_DI,0x200,1500,"cmd0f EP2 IN")
r_ep3=rd(EP_II,0x200,1500,"cmd0f EP3 IN")
r_ep1=rd(EP_CI,0x200,1500,"cmd0f EP1 IN")
# status if not already in ep1
print("== cmd7 after ==",flush=True)
wr(EP_CO,struct.pack("<H",7)); rd(EP_CI,0x40,1500,"cmd7 po")
print("done")
