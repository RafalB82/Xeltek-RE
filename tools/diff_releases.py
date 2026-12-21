#!/usr/bin/env python3
"""Porownuje dwa rozpakowane wydania (katalogi unpacked/) i wypisuje roznice."""
import hashlib
import os
import sys


def manifest(base):
    out = {}
    for root, _, files in os.walk(base):
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, base)
            out[rel] = (os.path.getsize(p), hashlib.sha256(open(p, "rb").read()).hexdigest())
    return out


def main():
    if len(sys.argv) != 3:
        print(f"uzycie: {sys.argv[0]} <unpacked_stary> <unpacked_nowy>")
        sys.exit(1)
    old, new = sys.argv[1], sys.argv[2]
    for comp in ["USBBIN", "USBLIB", "USBALGO6", "USBALGO7", "USBALGO8"]:
        po, pn = os.path.join(old, comp), os.path.join(new, comp)
        if not (os.path.isdir(po) and os.path.isdir(pn)):
            continue
        A, B = manifest(po), manifest(pn)
        only_new = sorted(set(B) - set(A))
        only_old = sorted(set(A) - set(B))
        changed = sorted(k for k in set(A) & set(B) if A[k] != B[k])
        same = len(set(A) & set(B)) - len(changed)
        print(f"=== {comp}: stare={len(A)} nowe={len(B)} bez_zmian={same} "
              f"zmienione={len(changed)} tylko_nowe={len(only_new)} tylko_stare={len(only_old)}")
        for k in only_new:
            print(f"  + {k} ({B[k][0]} B)")
        for k in only_old:
            print(f"  - {k} ({A[k][0]} B)")
        for k in changed:
            print(f"  ~ {k}: {A[k][0]} -> {B[k][0]} B ({B[k][0] - A[k][0]:+d})")


if __name__ == "__main__":
    main()
