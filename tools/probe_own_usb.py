#!/usr/bin/env python3
import os,struct,time,usb.core,usb.util
ROOT=os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL=os.path.join(ROOT,"nsp61x_2026-01-29","unpacked")
BIN_DIR=os.path.join(REL,"USBBIN"); LIVE=os.path.join(ROOT,"live")
OWN=os.path.join(ROOT,"own_usb","OWN_ALGO.padded_2fa00.bin")
EP1O,EP1I,EP2O,EP2I=0x01,0x81,0x02,0x82
def hdr(c,f,a,l): return struct.pack("<HHII",c,f,a,l)
dev=usb.core.find(idVendor=0x6022,idProduct=0x5000); assert dev is not None
print("dev",dev.bus,dev.address,"speed",getattr(dev,'speed',None),flush=True)
try: print("active config",dev.get_active_configuration().bConfigurationValue,flush=True)
except usb.core.USBError as e:
 print("no config (%s), set_configuration()" % e,flush=True); dev.set_configuration(); time.sleep(.1)
usb.util.claim_interface(dev,0)
loader=open(os.path.join(BIN_DIR,"loader.bin"),"rb").read(); loader_pad=loader+b"\0"*(0xf800-len(loader))
own_img=open(OWN,"rb").read(); assert len(own_img)==0x2fa00
def wr(ep,data,timeout=30000): n=dev.write(ep,data,timeout=timeout); time.sleep(.01); return n
def rd(ep,n,timeout=2500,label=""):
 try:
  d=bytes(dev.read(ep,n,timeout=timeout)); print(f"  rd {ep:#04x}/{n} -> {len(d)}B {d[:64].hex()} {label}",flush=True); return d
 except Exception as e:
  print(f"  rd {ep:#04x}/{n} ERR {type(e).__name__}: {e} {label}",flush=True); return None
def upload(addr,data,chunksize):
 print(f"upload {addr:#x} len={len(data):#x}",flush=True)
 wr(EP1O,hdr(0x0d,0,addr,len(data)),1000)
 for i in range(0,len(data),chunksize):
  print("  chunk",i,flush=True); wr(EP2O,data[i:i+chunksize],30000)
 st=rd(EP1I,0x40,3000,"upload status")
 if not st or st[0]!=3: raise SystemExit("upload status fail")
 time.sleep(.3)
print("== upload loader ==",flush=True); upload(0x20200000,loader_pad,0xf800)
print("== upload OWN_ALGO.decrypted (padded) ==",flush=True); upload(0x20000000,own_img,0xfe00)
print("== own image cmd0x0f ==",flush=True)
wr(EP1O,hdr(0x0f,0,0x2000,0x200),1000); time.sleep(.02)
d=rd(EP2I,0x200,2500,"OWN cmd0x0f")
if d: open(os.path.join(LIVE,"cmd0f_own_usb.bin"),"wb").write(d)
st=rd(EP1I,0x40,2000,"OWN cmd0f status")
if d: print("TOKEN TEXT:",repr(d[:64]),flush=True)
print("== cmd7 ==",flush=True)
try:
 wr(EP1O,struct.pack("<H",7),500); rd(EP1I,0x40,1500,"cmd7")
except Exception as e: print("cmd7 err",type(e).__name__,e,flush=True)
print("done",flush=True)
