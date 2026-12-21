#!/usr/bin/env python3
import os, struct, time
import usb.core, usb.util
ROOT = os.environ.get("SP611_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REL = os.path.join(ROOT, "nsp61x_2026-01-29", "unpacked")
BIN_DIR = os.path.join(REL, "USBBIN"); LIVE = os.path.join(ROOT, "live")
EP1O, EP1I, EP2O, EP2I = 0x01, 0x81, 0x02, 0x82
def hdr(c,f,a,l): return struct.pack("<HHII", c, f, a, l)
def arm_mov_r0(val):
    # find rotate field 0..15 with imm8 <=255 s.t. ROR(imm8, 2*rot)==val
    for rot in range(16):
        ang=2*rot
        # ROL val by ang to get imm8
        imm=((val << ang) | (val >> ((32-ang)%32))) & 0xffffffff
        if imm <= 0xff:
            return 0xe3a00000 | (rot<<8) | (imm & 0xff) | ((imm>>8 if False else 0))
    raise ValueError(hex(val))
def arm_cmp_r4(val):
    for rot in range(16):
        ang=2*rot
        imm=((val << ang) | (val >> ((32-ang)%32))) & 0xffffffff
        if imm <= 0xff:
            return 0xe3540000 | (rot<<8) | (imm & 0xff)
    raise ValueError(hex(val))

dev = usb.core.find(idVendor=0x6022, idProduct=0x5000); assert dev is not None
print("dev",dev.bus,dev.address,flush=True)
try: print("active config", dev.get_active_configuration().bConfigurationValue, flush=True)
except Exception as e: print("config err",e,flush=True); dev.set_configuration(); time.sleep(0.1)
usb.util.claim_interface(dev,0)
loader=open(os.path.join(BIN_DIR,"loader.bin"),"rb").read(); loader_pad=loader+b"\0"*(0xf800-len(loader))
fw_orig=open(os.path.join(LIVE,"resource180.bin"),"rb").read()
def wr(ep,data,timeout=30000): n=dev.write(ep,data,timeout=timeout); time.sleep(0.02); return n
def rd(ep,n,timeout=1000,label=""):
    try:
        d=bytes(dev.read(ep,n,timeout=timeout)); print(f"  rd {ep:#04x}/{n} -> {len(d)}B {d[:48].hex()} {label}",flush=True); return d
    except Exception as e:
        print(f"  rd {ep:#04x}/{n} ERR {type(e).__name__}: {e} {label}",flush=True); return None
def drain_ep1():
    while True:
        try: d=bytes(dev.read(EP1I,0x40,timeout=100)); print("  drain ep1",len(d),d[:8].hex(),flush=True)
        except Exception: break
def send_cmd0d(addr,chunks):
    total=sum(len(c) for c in chunks); print(f"upload {addr:#x} len={total:#x}",flush=True)
    wr(EP1O,hdr(0x0d,0,addr,total),1000)
    for c in chunks: wr(EP2O,c,30000)
    st=rd(EP1I,0x40,2000,"upload status")
    if not st or st[0]!=3: print("  upload failed",flush=True); return False
    time.sleep(0.15); return True
def to_loader(): return send_cmd0d(0x20200000,[loader_pad])
def load_fw(fw):
    dis=fw+b"\0"*(0x2fa00-len(fw)); return send_cmd0d(0x20000000,[dis[i:i+0xfe00] for i in range(0,0x2fa00,0xfe00)])
def patch_len(L):
    fw=bytearray(fw_orig)
    m=arm_mov_r0(L); c=arm_cmp_r4(L//2)
    fw[0x4a5c:0x4a60]=struct.pack("<I",m)
    fw[0x4a70:0x4a74]=struct.pack("<I",c)
    print(f"patch len={L:#x} mov={m:#010x} cmp={c:#010x}",flush=True)
    return bytes(fw)
def test(L):
    print(f"== test len {L:#x} ==",flush=True)
    drain_ep1()
    wr(EP1O,hdr(0x0f,0,0x2000,0x200),1000)
    time.sleep(0.05)
    d=rd(EP2I,L,1500,"EP2 data")
    time.sleep(0.02)
    st=rd(EP1I,0x40,1500,"status")
    ok=False
    try:
        wr(EP1O,struct.pack("<H",7),500)
        r=rd(EP1I,0x40,1000,"cmd7")
        ok=bool(r and len(r)>0 and r[0]==1)
    except Exception as e: print("  cmd7 err",type(e).__name__,e,flush=True)
    print(f"RESULT L={L:#x} got={None if d is None else len(d)} status={None if st is None else st[:4].hex()} alive={ok}",flush=True)
    return ok

# current device alive (patched send64). Try switch + lengths.
for L in [0x80, 0x100, 0x1c0, 0x200]:
    try:
        if not to_loader(): print("to_loader failed",flush=True); break
        if not load_fw(patch_len(L)): print("load_fw failed",flush=True); break
    except Exception as e:
        print("switch exception",type(e).__name__,e,flush=True); break
    if not test(L):
        print("device not alive after L",hex(L),flush=True); break
print("done",flush=True)
