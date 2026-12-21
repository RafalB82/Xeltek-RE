#!/usr/bin/env python3
"""Bezpieczna obsługa zasilania programatora z Rigol DP832 (/dev/usbtmc0).

Skrypt działa na Raspberry Pi (tam jest /dev/usbtmc0), uruchamiać przez sudo:
    sudo python3 rigol_cycle.py status
    sudo python3 rigol_cycle.py cycle --off-delay 2.0

Nie zmienia nastaw napięcia/prądu. W trybie cycle:
  1. odczytuje prąd pobierany przed wyłączeniem,
  2. wyłącza CH2 (:OUTP CH2,OFF),
  3. czeka co najmniej --off-delay (domyślnie 2 s) i dodatkowo odczytuje prąd
     aż spadnie <= --min-current (domyślnie 0.02 A),
  4. dopiero wtedy włącza CH2 (:OUTP CH2,ON),
  5. potwierdza stan i odczytuje prąd po włączeniu.

Uwaga: na tym sprzęcie komendy wykonawcze :OUTP nie zwracają odpowiedzi, a
select() na /dev/usbtmc0 bywa zawodny — używamy otwarcia O_NONBLOCK i pętli
odczytu po krótkim opóźnieniu.

Ważne: nie uruchamiać równolegle z usługą OBS `rigol-overlay.service`, która
ciągle trzyma /dev/usbtmc0. Przed użyciem:
    sudo systemctl stop rigol-overlay
    sudo python3 rigol_cycle.py cycle
    sudo systemctl start rigol-overlay
"""
import argparse
import errno
import os
import sys
import time

DEV = "/dev/usbtmc0"
CHANNEL = "CH2"


class Rigol:
    def __init__(self, path=DEV):
        self.fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)

    def close(self):
        try:
            os.close(self.fd)
        except OSError:
            pass

    def _read(self, timeout=2.0):
        end = time.monotonic() + timeout
        buf = b""
        while time.monotonic() < end:
            try:
                chunk = os.read(self.fd, 4096)
                if chunk:
                    buf += chunk
                    if b"\n" in buf:
                        return buf.decode("ascii", "replace").strip()
                else:
                    time.sleep(0.02)
            except OSError as e:
                if e.errno not in (errno.EAGAIN, errno.EWOULDBLOCK, errno.EINTR, errno.ETIMEDOUT):
                    raise
                time.sleep(0.02)
        return buf.decode("ascii", "replace").strip() or None

    def query(self, cmd, timeout=2.0):
        os.write(self.fd, (cmd + "\n").encode("ascii"))
        time.sleep(0.30)
        return self._read(timeout)

    def write_only(self, cmd):
        os.write(self.fd, (cmd + "\n").encode("ascii"))
        time.sleep(0.20)

    def state(self):
        return self.query(f":OUTP? {CHANNEL}")

    def meas_all(self):
        r = self.query(f":MEAS:ALL? {CHANNEL}")
        if not r:
            return None
        parts = [p.strip() for p in r.split(",")]
        try:
            vals = [float(p) for p in parts]
        except ValueError:
            return {"raw": r}
        if len(vals) >= 3:
            return {"volt": vals[0], "curr": vals[1], "pow": vals[2], "raw": r}
        return {"raw": r}

    def meas_curr(self):
        r = self.query(f":MEAS:CURR? {CHANNEL}")
        if not r:
            return None
        try:
            return float(r.split(",")[0].strip())
        except ValueError:
            return None

    def source_volt(self):
        r = self.query(f":SOUR2:VOLT?")
        return float(r) if r else None

    def source_curr(self):
        r = self.query(f":SOUR2:CURR?")
        return float(r) if r else None


def fmt_meas(m):
    if not m:
        return "brak odczytu"
    if "raw" in m:
        return m["raw"]
    return f"V={m['volt']:.4f} V, I={m['curr']:.4f} A, P={m['pow']:.3f} W"


def print_status(rg):
    print("OUTP?", rg.state())
    print("MEAS:ALL?", fmt_meas(rg.meas_all()))
    print("SET:", f"V={rg.source_volt()} V, I={rg.source_curr()} A (tylko odczyt)")


def cycle(rg, off_delay, min_current, current_timeout, post_on_delay):
    print("== stan poczatkowy ==")
    print_status(rg)
    pre_meas = rg.meas_all()
    pre_curr = rg.meas_curr()
    if pre_curr is None and pre_meas and "curr" in pre_meas:
        pre_curr = pre_meas["curr"]
    if pre_curr is not None:
        print(f"Prad przed wylaczeniem: {pre_curr:.4f} A")

    print("== wylaczam CH2 ==")
    rg.write_only(f":OUTP {CHANNEL},OFF")
    t_off = time.monotonic()
    st = rg.state()
    print("OUTP?", st)
    if st != "OFF":
        print("BLAD: kanal nie zgłosił OFF — przerywam bez ponownego wlaczania.", file=sys.stderr)
        return 2

    # Wymagana zwloka + kontrola spadku pobieranego pradu.
    deadline = time.monotonic() + max(off_delay, 0.0) + max(current_timeout, 0.0)
    last_curr = None
    while True:
        elapsed = time.monotonic() - t_off
        last_curr = rg.meas_curr()
        if last_curr is not None:
            print(f"  OFF t={elapsed:.2f}s, I={last_curr:.4f} A")
        if elapsed >= off_delay and last_curr is not None and last_curr <= min_current:
            break
        if time.monotonic() >= deadline:
            print(
                f"BLAD: po {elapsed:.2f}s prad nie spadl <= {min_current} A "
                f"(ostatni={last_curr}); nie wlaczam ponownie.",
                file=sys.stderr,
            )
            return 3
        time.sleep(0.20)

    remaining = off_delay - (time.monotonic() - t_off)
    if remaining > 0:
        time.sleep(remaining)

    print("== wlaczam CH2 ==")
    rg.write_only(f":OUTP {CHANNEL},ON")
    time.sleep(0.30)
    st_on = rg.state()
    print("OUTP?", st_on)
    if st_on != "ON":
        print("BLAD: kanal nie zgłosił ON.", file=sys.stderr)
        return 4
    if post_on_delay > 0:
        time.sleep(post_on_delay)
    post_meas = rg.meas_all()
    print("Po wlaczeniu:", fmt_meas(post_meas))
    print("SET po cyklu:", f"V={rg.source_volt()} V, I={rg.source_curr()} A (tylko odczyt)")
    total_off = time.monotonic() - t_off
    print(f"OFF->ON: co najmniej {total_off:.2f}s (wymagane >= {off_delay:.2f}s)")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_st = sub.add_parser("status", help="odczyt stanu CH2, pomiaru i nastaw (bez zmian)")
    p_st.set_defaults(func=lambda a: (print_status(a.rg) or 0))
    p_cy = sub.add_parser("cycle", help="bezpieczny OFF -> zwloka/kontrola pradu -> ON")
    p_cy.add_argument("--off-delay", type=float, default=2.0, help="minimalna zwloka OFF->ON [s] (domyslnie 2.0)")
    p_cy.add_argument("--min-current", type=float, default=0.02, help="prog pradu po OFF [A] (domyslnie 0.02)")
    p_cy.add_argument("--current-timeout", type=float, default=5.0, help="maks. czas oczekiwania na spadek pradu [s]")
    p_cy.add_argument("--post-on-delay", type=float, default=0.5, help="zwloka po ON przed odczytem [s]")
    p_cy.set_defaults(func=lambda a: cycle(a.rg, a.off_delay, a.min_current, a.current_timeout, a.post_on_delay))

    args = ap.parse_args()
    rg = Rigol()
    args.rg = rg
    try:
        rc = args.func(args)
    finally:
        rg.close()
    sys.exit(0 if rc is None else rc)


if __name__ == "__main__":
    main()
