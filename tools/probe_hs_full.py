#!/usr/bin/env python3
import os, struct, time, hashlib
import usb.core, usb.util
ROOT=os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL=os.path.join(ROOT,"nsp61x_2026-01-29","unpacked")
BIN_DIR=os.path.join(REL,"USBBIN"); LIB_DIR=os.path.join(REL,"USBLIB"); LIVE=os.path.join(ROOT,"live")
ALGO=os.path.join(REL,"USBALGO8","SYSCLK.usb")
EP1O,EP1I,EP2O,EP2I=0x01,0x81,0x02,0x82
BLOCK=512
def hdr(c,f,a,l): return struct.pack("<HHII",c,f,a,l)
def load_usb_plain(path):
    data=open(path,"rb").read(); header=data[:16]; img=bytearray(data[16:])
    key=hashlib.md5(b"Hash Code(61xx) is "+header).hexdigest()[:16].encode()
    off=0x110
    for _ in range(0x250):
        for i in range(16):
            if off+i < len(img): img[off+i]^=key[i]
        off+=0x20
    return header, bytes(img)
dev=usb.core.find(idVendor=0x6022,idProduct=0x5000); assert dev is not None
print("dev",dev.bus,dev.address,"speed",getattr(dev,'speed',None),flush=True)
try: print("active config",dev.get_active_configuration().bConfigurationValue,flush=True)
except usb.core.USBError as e:
    print("no active config (%s), set_configuration()" % e,flush=True); dev.set_configuration(); time.sleep(0.1)
usb.util.claim_interface(dev,0)
loader=open(os.path.join(BIN_DIR,"loader.bin"),"rb").read(); loader_pad=loader+b"\0"*(0xf800-len(loader))
pin=open(os.path.join(LIB_DIR,"GENERAL~.BIN"),"rb").read()
def wr(ep,data,timeout=30000): n=dev.write(ep,data,timeout=timeout); time.sleep(0.01); return n
def rd_chunks(ep,total,chunk=BLOCK,per_timeout=400,total_timeout=6.0,label=""):
    out=b''; end=time.time()+total_timeout; tries=0
    while len(out)<total and time.time()<end:
        want=min(chunk,total-len(out))
        try: d=bytes(dev.read(ep,want,timeout=per_timeout))
        except usb.core.USBTimeoutError: tries+=1; time.sleep(0.005); continue
        except Exception as e:
            print(f"  rd_chunks {ep:#04x} ERR {type(e).__name__}: {e} {label}",flush=True); break
        tries+=1
        if d: out+=d; time.sleep(0.008)
        else: time.sleep(0.005)
    print(f"  rd_chunks {ep:#04x} {len(out)}/{total} (tries={tries}) {out[:32].hex()} {label}",flush=True)
    return out
def drain_ep1():
    while True:
        try: d=bytes(dev.read(EP1I,64,timeout=80)); print("  drain ep1",len(d),d[:8].hex(),flush=True)
        except Exception: break
def send_cmd0d(addr,chunks):
    total=sum(len(c) for c in chunks); print(f"upload {addr:#x} len={total:#x}",flush=True)
    wr(EP1O,hdr(0x0d,0,addr,total),1000)
    for i,c in enumerate(chunks): print("  chunk",i,len(c),flush=True); wr(EP2O,c,30000)
    st=rd_chunks(EP1I,64,chunk=64,label="upload status")
    if len(st)<64 or st[0]!=3: print("  upload status fail",flush=True); return False
    time.sleep(0.3); return True
def upload_loader(): return send_cmd0d(0x20200000,[loader_pad])
def upload_image(img,label):
    dis=img+b"\0"*(0x2fa00-len(img))
    print("== upload",label,"==",flush=True)
    return send_cmd0d(0x20000000,[dis[i:i+0xfe00] for i in range(0,0x2fa00,0xfe00)])
def cmd0f(label):
    print(f"== cmd0f [{label}] ==",flush=True); drain_ep1()
    wr(EP1O,hdr(0x0f,0,0x2000,0x200),1000); time.sleep(0.01)
    d=rd_chunks(EP2I,0x200,label=f"{label} data")
    if d: open(os.path.join(LIVE,f"cmd0f_{label}.bin"),"wb").write(d)
    st=rd_chunks(EP1I,64,chunk=64,label=f"{label} status")
    return d,st
def cmd7(label):
    wr(EP1O,struct.pack("<H",7),500); r=rd_chunks(EP1I,64,chunk=64,label=f"cmd7 {label}"); return r
print("== sanity cmd7 ==",flush=True); cmd7("current")
print("== pin file ==",flush=True)
wr(EP1O,hdr(2,0,0x20000,0x400),1000); wr(EP2O,pin[:0xc000],30000); wr(EP2O,pin[0xc000:],30000)
rd_chunks(EP1I,64,chunk=64,label="pin status")
print("== handshake ==",flush=True)
rnd=bytes((b|0xc0) if (b&0x80) else (b&0x3f) for b in os.urandom(0x1000))
wr(EP1O,hdr(5,0,0x20040000,0x1000),1000); wr(EP2O,rnd,30000); rd_chunks(EP1I,64,chunk=64,label="cmd5 status")
wr(EP1O,struct.pack("<H",0x0a),500); r10=rd_chunks(EP1I,64,chunk=64,label="cmd10 response")
wr(EP1O,hdr(6,0,0x20040000,0x400),1000); time.sleep(0.01)
r6=rd_chunks(EP2I,0x400,label="cmd6 data"); st6=rd_chunks(EP1I,64,chunk=64,label="cmd6 status")
if r6: open(os.path.join(LIVE,"cmd6_hs.bin"),"wb").write(r6)
print("== switch loader + STOCK algorithm SYSCLK.usb ==",flush=True)
if not upload_loader(): raise SystemExit("loader2 failed")
header,img=load_usb_plain(ALGO); print("algo header",header,"len",hex(len(img)),flush=True)
if not upload_image(img,"algo_SYSCLK_stock"): raise SystemExit("algo upload failed")
d,st=cmd0f("algo_hs"); cmd7("algo_hs")
print("done",flush=True)
