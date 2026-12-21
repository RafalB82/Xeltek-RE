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
    time.sleep(0.4); return True
def patch(kind):
    fw=bytearray(fw_orig)
    if kind=="B_cfg200":
        fw[0x2fcc:0x2fd0]=struct.pack("<I",0xe3b00000) # movs r0,#0 -> choose 0x200
        fw[0x6cc:0x6d0]=struct.pack("<I",0xeb000a3b)   # bl 0x20002fc0
    elif kind=="E_reset_handler":
        # force bit23 clear for 0x200 then call FUN_200031a8? patch bl target
        # at 0x6cc: bl 0x200031a8 -> diff 0x200031a8-(0x6cc+8)=0x2ad4 /4=0xab5 -> eb000ab5
        fw[0x2fcc:0x2fd0]=struct.pack("<I",0xe3b00000)
        fw[0x6cc:0x6d0]=struct.pack("<I",0xeb000ab5)
    print("patch",kind,fw[0x2fcc:0x2fd0].hex(),fw[0x6cc:0x6d0].hex(),flush=True)
    return bytes(fw)
def test():
    print("== test cmd0f read512 ==",flush=True)
    drain_ep1()
    wr(EP1O,hdr(0x0f,0,0x2000,0x200),1000); time.sleep(0.05)
    d=rd(EP2I,0x200,1500,"EP2")
    time.sleep(0.02); st=rd(EP1I,0x40,1500,"status")
    alive=False
    try: wr(EP1O,struct.pack("<H",7),500); r=rd(EP1I,0x40,1000,"cmd7"); alive=bool(r and r[0]==1)
    except Exception as e: print("  cmd7 err",type(e).__name__,e,flush=True)
    print("RESULT got=",None if d is None else len(d),"status=",None if st is None else st[:4].hex(),"alive=",alive,flush=True)
for kind in ["B_cfg200"]:
    print("=== switch ->",kind,"===",flush=True)
    try:
        if not send_cmd0d(0x20200000,[loader_pad]): break
        fw=patch(kind); dis=fw+b"\0"*(0x2fa00-len(fw))
        if not send_cmd0d(0x20000000,[dis[i:i+0xfe00] for i in range(0,0x2fa00,0xfe00)]): break
    except Exception as e:
        print("switch exception",type(e).__name__,e,flush=True); break
    test()
print("done",flush=True)
