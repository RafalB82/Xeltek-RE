#!/usr/bin/env python3
import os, struct, time
import usb.core, usb.util
ROOT=os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL=os.path.join(ROOT,"nsp61x_2026-01-29","unpacked")
LIB_DIR=os.path.join(REL,"USBLIB"); LIVE=os.path.join(ROOT,"live")
EP1O,EP1I,EP2O,EP2I=0x01,0x81,0x02,0x82
def hdr(c,f,a,l): return struct.pack("<HHII",c,f,a,l)
dev=usb.core.find(idVendor=0x6022,idProduct=0x5000); assert dev is not None
print("dev",dev.bus,dev.address,flush=True)
try: print("active config",dev.get_active_configuration().bConfigurationValue,flush=True)
except Exception as e: print("cfg err",e,flush=True); dev.set_configuration(); time.sleep(0.1)
usb.util.claim_interface(dev,0)
def wr(ep,data,timeout=30000): n=dev.write(ep,data,timeout=timeout); time.sleep(0.02); return n
def rd(ep,n,timeout=2000,label=""):
    try:
        d=bytes(dev.read(ep,n,timeout=timeout)); print(f"  rd {ep:#04x}/{n} -> {len(d)}B {d[:32].hex()} {label}",flush=True); return d
    except Exception as e:
        print(f"  rd {ep:#04x}/{n} ERR {type(e).__name__}: {e} {label}",flush=True); return None
def drain_ep1():
    while True:
        try: d=bytes(dev.read(EP1I,0x40,timeout=100)); print("  drain ep1",len(d),d[:8].hex(),flush=True)
        except Exception: break
print("== cmd7 ==",flush=True); wr(EP1O,struct.pack("<H",7),500); rd(EP1I,0x40,1000,"cmd7")
print("== cmd2 + GENERAL~.BIN ==",flush=True)
pin=open(os.path.join(LIB_DIR,"GENERAL~.BIN"),"rb").read(); print("pin len",len(pin),hex(len(pin)),flush=True)
wr(EP1O,hdr(2,0,0x20000,0x400),1000)
wr(EP2O,pin[:0xc000],30000)
wr(EP2O,pin[0xc000:],30000)
st=rd(EP1I,0x40,3000,"pin status")
print("== handshake cmd5 ==",flush=True)
rnd=bytes((b|0xc0) if (b&0x80) else (b&0x3f) for b in os.urandom(0x1000))
open(os.path.join(LIVE,"rnd_chunked.bin"),"wb").write(rnd)
wr(EP1O,hdr(5,0,0x20040000,0x1000),1000)
wr(EP2O,rnd,30000)
st=rd(EP1I,0x40,2000,"cmd5 status")
print("== cmd10 ==",flush=True)
wr(EP1O,struct.pack("<H",0x0a),500)
r10=rd(EP1I,0x40,2000,"cmd10 response")
if r10: open(os.path.join(LIVE,"cmd10_chunked.bin"),"wb").write(r10)
print("== cmd6 ==",flush=True)
wr(EP1O,hdr(6,0,0x20040000,0x400),1000)
time.sleep(0.02)
r6=rd(EP2I,0x400,3000,"cmd6 data")
if r6: open(os.path.join(LIVE,"cmd6_chunked.bin"),"wb").write(r6)
st=rd(EP1I,0x40,2000,"cmd6 status")
print("== alive cmd7 ==",flush=True)
try:
    wr(EP1O,struct.pack("<H",7),500)
    rd(EP1I,0x40,1000,"cmd7 after")
except Exception as e: print("cmd7 err",type(e).__name__,e,flush=True)
print("done",flush=True)
