#!/usr/bin/env python3
import os, struct, time
import usb.core, usb.util
ROOT=os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL=os.path.join(ROOT,"nsp61x_2026-01-29","unpacked")
BIN_DIR=os.path.join(REL,"USBBIN"); LIVE=os.path.join(ROOT,"live")
EP1O,EP1I,EP2O,EP2I=0x01,0x81,0x02,0x82
def hdr(c,f,a,l): return struct.pack("<HHII",c,f,a,l)
dev=usb.core.find(idVendor=0x6022,idProduct=0x5000); assert dev is not None
print("dev",dev.bus,dev.address,flush=True)
try: print("cfg",dev.get_active_configuration().bConfigurationValue,flush=True)
except Exception as e: print("cfg err",e,flush=True); dev.set_configuration(); time.sleep(0.1)
usb.util.claim_interface(dev,0)
loader=open(os.path.join(BIN_DIR,"loader.bin"),"rb").read(); loader_pad=loader+b"\0"*(0xf800-len(loader))
fw_orig=open(os.path.join(LIVE,"resource180.bin"),"rb").read()
def wr(ep,data,timeout=30000): n=dev.write(ep,data,timeout=timeout); time.sleep(0.02); return n
def rd(ep,n,timeout=1000,label=""):
    try:
        d=bytes(dev.read(ep,n,timeout=timeout)); print(f"  rd {ep:#04x}/{n} -> {len(d)}B {d[:32].hex()} {label}",flush=True); return d
    except Exception as e:
        print(f"  rd {ep:#04x}/{n} ERR {type(e).__name__}: {e} {label}",flush=True); return None
def drain_ep1():
    while True:
        try: d=bytes(dev.read(EP1I,0x40,timeout=100)); print("  drain ep1",len(d),d[:8].hex(),flush=True)
        except Exception: break
def send_cmd0d(addr,chunks):
    total=sum(len(c) for c in chunks); print(f"upload {addr:#x} len={total:#x}",flush=True)
    wr(EP1O,hdr(0x0d,0,addr,total),1000)
    for i,c in enumerate(chunks): print("  chunk",i,len(c),flush=True); wr(EP2O,c,30000)
    st=rd(EP1I,0x40,2500,"upload status")
    if not st or st[0]!=3: print("  upload status fail",flush=True); return False
    time.sleep(0.5); return True
def test(label):
    print(f"== test {label} ==",flush=True)
    drain_ep1()
    wr(EP1O,hdr(0x0f,0,0x2000,0x200),1000)
    time.sleep(0.05)
    d=rd(EP2I,0x200,1500,"EP2 512")
    time.sleep(0.02)
    st=rd(EP1I,0x40,1500,"status")
    alive=False
    try:
        wr(EP1O,struct.pack("<H",7),500)
        r=rd(EP1I,0x40,1000,"cmd7")
        alive=bool(r and len(r)>0 and r[0]==1)
    except Exception as e: print("  cmd7 err",type(e).__name__,e,flush=True)
    print(f"RESULT {label}: got={None if d is None else len(d)} status={None if st is None else st[:4].hex()} alive={alive}",flush=True)
    return d,st,alive

print("=== switch to loader -> stock basefw ===",flush=True)
try:
    if not send_cmd0d(0x20200000,[loader_pad]): raise SystemExit("loader switch failed")
    dis=fw_orig+b"\0"*(0x2fa00-len(fw_orig))
    if not send_cmd0d(0x20000000,[dis[i:i+0xfe00] for i in range(0,0x2fa00,0xfe00)]): raise SystemExit("fw load failed")
except Exception as e:
    print("switch exception",type(e).__name__,e,flush=True); raise SystemExit(1)
print("=== trigger SET_CONFIGURATION(1) ===",flush=True)
try:
    r=dev.ctrl_transfer(0x00,0x09,1,0,None,timeout=1000); print("SET_CONFIGURATION ->",r,flush=True)
except Exception as e: print("SET_CONFIGURATION ERR",type(e).__name__,e,flush=True)
time.sleep(0.2)
d,st,alive=test("after SET_CONFIGURATION")
if alive and (d is None or len(d)==0):
    print("=== trigger SET_INTERFACE(0,0) ===",flush=True)
    try:
        r=dev.ctrl_transfer(0x01,0x0b,0,0,None,timeout=1000); print("SET_INTERFACE ->",r,flush=True)
    except Exception as e: print("SET_INTERFACE ERR",type(e).__name__,e,flush=True)
    time.sleep(0.2)
    test("after SET_INTERFACE")
print("done",flush=True)
