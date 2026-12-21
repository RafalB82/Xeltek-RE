#!/usr/bin/env python3
"""Diagnostyka odczytu bulk IN: dlugosci 64/512 i endpointy EP2/EP3 po inicjalizacji."""
import os, struct, time
import usb.core, usb.util
ROOT=os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL=os.path.join(ROOT,"nsp61x_2026-01-29","unpacked")
BIN_DIR=os.path.join(REL,"USBBIN"); LIB_DIR=os.path.join(REL,"USBLIB"); LIVE=os.path.join(ROOT,"live")
def hdr(c,f,a,l): return struct.pack("<HHII",c,f,a,l)
dev=usb.core.find(idVendor=0x6022,idProduct=0x5000); assert dev
try: dev.set_configuration()
except Exception as e: print("set_cfg",e)
usb.util.claim_interface(dev,0)
print("dev",dev.bus,dev.address,flush=True)
def wr(ep,d,t=20000): dev.write(ep,d,timeout=t); time.sleep(0.02)
def rd(ep,n,t=800,label=""):
    try:
        d=bytes(dev.read(ep,n,timeout=t)); print(f"  rd {ep:#04x}/{n} -> {len(d)}B {d[:16].hex()} {label}",flush=True); return d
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
status("basefw"); time.sleep(0.3)
wr(0x01,struct.pack("<H",7)); rd(0x81,0x40,1200,"cmd7 pre-pin")
pin=open(os.path.join(LIB_DIR,"GENERAL~.BIN"),"rb").read()
wr(0x01,hdr(2,0,0x20000,0x400)); wr(0x02,pin[:0xc000]); wr(0x02,pin[0xc000:]); status("pin")
print("== cmd0f ==",flush=True)
wr(0x01,hdr(0x0f,0,0x2000,0x200))
# try EP2 IN in 64-byte chunks up to 8 times; if first returns 0 keep trying a couple
for i in range(8):
    d=rd(0x82,64,500,f"EP2-64 #{i}")
    if d is None or len(d)==0:
        if i>=1: break
# after that try EP2 512 once more
rd(0x82,0x200,500,"EP2-512")
# try EP3 IN 64 chunks a few times
for i in range(3):
    rd(0x83,64,400,f"EP3-64 #{i}")
# status
rd(0x81,0x40,1200,"status")
# check alive
wr(0x01,struct.pack("<H",7)); rd(0x81,0x40,1200,"cmd7")
print("done")
