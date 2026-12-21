#!/usr/bin/env python3
import os, struct, time
import usb.core, usb.util
ROOT=os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL=os.path.join(ROOT,"nsp61x_2026-01-29","unpacked")
BIN_DIR=os.path.join(REL,"USBBIN"); LIB_DIR=os.path.join(REL,"USBLIB"); LIVE=os.path.join(ROOT,"live")
def hdr(c,f,a,l): return struct.pack("<HHII",c,f,a,l)
dev=usb.core.find(idVendor=0x6022,idProduct=0x5000); assert dev
print("dev",dev.bus,dev.address,"cfg",dev.get_active_configuration().bConfigurationValue,flush=True)
usb.util.claim_interface(dev,0)
for ep in [0x81,0x82,0x83,0x01,0x02,0x03]:
    try: dev.clear_halt(ep); print("clear_halt",hex(ep),"ok",flush=True)
    except Exception as e: print("clear_halt",hex(ep),"ERR",type(e).__name__,e,flush=True)
def wr(ep,d,t=20000): dev.write(ep,d,timeout=t); time.sleep(0.02)
def rd(ep,n,t=800,label=""):
    try:
        d=bytes(dev.read(ep,n,timeout=t)); print(f"  rd {ep:#04x}/{n} -> {len(d)}B {d[:32].hex()} {label}",flush=True); return d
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
print("== cmd0f #1 ==",flush=True)
wr(0x01,hdr(0x0f,0,0x2000,0x200))
for i in range(3): rd(0x83,64,500,f"EP3 #{i}")
rd(0x82,64,500,"EP2-64"); rd(0x82,0x200,500,"EP2-512")
rd(0x81,0x40,1000,"status#1")
wr(0x01,struct.pack("<H",7)); rd(0x81,0x40,1000,"cmd7#1")
print("== 0x90F1 na EP3 OUT ==",flush=True)
try:
    n=dev.write(0x03,b"\x90\xf1",timeout=1000); print("  wrote EP3OUT",n,flush=True)
except Exception as e: print("  EP3OUT ERR",type(e).__name__,e,flush=True)
time.sleep(0.2)
try: dev.clear_halt(0x82); print("  clear_halt 0x82 ok",flush=True)
except Exception as e: print("  clear_halt 0x82 ERR",e,flush=True)
print("== cmd0f #2 ==",flush=True)
wr(0x01,hdr(0x0f,0,0x2000,0x200))
rd(0x82,0x200,1000,"EP2-512 #2")
rd(0x83,64,500,"EP3 #2")
rd(0x81,0x40,1000,"status#2")
wr(0x01,struct.pack("<H",7)); rd(0x81,0x40,1000,"cmd7#2")
print("done")
