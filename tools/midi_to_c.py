#!/usr/bin/env python3
"""Konwerter pliku MIDI (SMF format 0 lub 1) na tablice melodi w czystym C
dla sterownika piezo-buzzerka Xeltek SP611S (own_stack).

Obsluguje:
- wiele sciezek (SMF 0/1) i wiele kanalow w jednej sciezce (interleaving formatu 0),
- globalna mape tempa z meta-eventow 0xFF 0x51 (takze zmiany tempa w trakcie utworu),
- note on / note off (takze velocity 0 i running status), pomija SysEx i pozostale meta-eventy,
- wybor kanalu melodycznego (--channel N, indeks kanalu 0..15) lub automatyczny wybor
  linii przewodniej (domyslny gdy nie podano --channel, lub jawnie --auto-lead):
  pomija kanal perkusyjny GM o indeksie 9 (MIDI ch 10) i punktuje liczbe nut w rejestrze
  melodycznym (pitch 45..90) oraz mediane wysokosci.

Monofoniczna redukcja dla pojedynczego buzzera (fala prostokatna, 1 ton naraz) — metoda onset-slot:
- slot rytmiczny nuty to odleglosc miedzy jej atakiem a atakiem kolejnej nuty (next_onset - onset),
- z kazdego slotu gra sie gate_ratio (domyslnie 0.85) na ton i zostawia reszte jako pauze
  artukulacyjna, dzieki czemu powtarzajace sie wysokosci dzwieczaja osobno, a krotkie gate'y
  syntezatora (np. 45%) nie rozcinaja melodi na staccato,
- akordy (nuty o atakach < 8 ms od siebie) sa redukowane do najwyzszej nuty,
- przerwy sa zapisywane jawnie jako wpisy freq_hz = 0 (cisza), a sasiednie segmenty o tej
  samej czestotliwosci sa scalane.

Opcjonalne ucinanie dlugosci melodi (--max-duration-ms) wybiera naturalna granice frazy
(pauza po dlugiej nucie lub dluga pauza) zamiast ciecia w polowie nuty.

Generuje plik .cpp z tablica `const MelodySeg kMelodyData[]` oraz plik naglowkowy .h.
"""
import argparse
import json
import math
import struct
from pathlib import Path

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_name(n):
    return f"{NOTE_NAMES[n % 12]}{n // 12 - 1}"


def note_freq(n):
    return int(round(440.0 * (2.0 ** ((n - 69) / 12.0))))


def read_vlq(buf, i):
    val = 0
    while True:
        b = buf[i]
        i += 1
        val = (val << 7) | (b & 0x7F)
        if not (b & 0x80):
            break
    return val, i


def parse_smf(path):
    data = Path(path).read_bytes()
    if data[:4] != b"MThd":
        raise SystemExit("To nie jest plik MIDI (brak naglowka MThd)")
    fmt, ntracks, div = struct.unpack_from(">HHH", data, 8)
    if div & 0x8000:
        raise SystemExit("Division w formacie SMPTE nie jest jeszcze obslugiwane (podaj plik z PPQ)")

    all_events = []  # list of (tick, order, type, channel, a, b) ; type: 'on'/'off'
    tempos = [(0, 500000)]  # domyslne 120 BPM

    pos = 14
    for t in range(ntracks):
        if data[pos:pos + 4] != b"MTrk":
            raise SystemExit(f"Oczekiwano MTrk na pozycji {pos}")
        length = struct.unpack_from(">I", data, pos + 4)[0]
        tdata = data[pos + 8:pos + 8 + length]
        pos += 8 + length

        i = 0
        tick = 0
        running = None
        order = 0
        while i < len(tdata):
            dt, i = read_vlq(tdata, i)
            tick += dt
            st = tdata[i]
            if st == 0xFF:
                i += 1
                mt = tdata[i]
                i += 1
                ml, i = read_vlq(tdata, i)
                payload = tdata[i:i + ml]
                i += ml
                if mt == 0x51 and ml == 3:
                    us = (payload[0] << 16) | (payload[1] << 8) | payload[2]
                    tempos.append((tick, us))
                elif mt == 0x2F:
                    break
                running = None
            elif st in (0xF0, 0xF7):
                i += 1
                ml, i = read_vlq(tdata, i)
                i += ml
                running = None
            else:
                if st & 0x80:
                    status = st
                    i += 1
                    running = st
                else:
                    status = running
                typ = status & 0xF0
                ch = status & 0x0F
                if typ in (0x80, 0x90, 0xA0, 0xB0, 0xE0):
                    d1, d2 = tdata[i], tdata[i + 1]
                    i += 2
                    if typ == 0x90 and d2 > 0:
                        all_events.append((tick, order, "on", ch, d1, d2))
                    elif typ == 0x80 or (typ == 0x90 and d2 == 0):
                        all_events.append((tick, order, "off", ch, d1, d2))
                    order += 1
                elif typ in (0xC0, 0xD0):
                    i += 1
                    order += 1

    # Sortuj globalnie po tickach; przy tym samym ticku najpierw off, potem on (unikniecie uciecia re-triggera)
    prio = {"off": 1, "on": 2}
    # Mapa tempa: domyslne 120 BPM tylko gdy w pliku brak meta-eventu tempa na tick 0.
    # (Poprzedni filtr usuwal explicite tempo 120 BPM na ticku 0 przy pozniejszych zmianach tempa.)
    tempo_by_tick = {}
    for tick, us in sorted(tempos, key=lambda x: x[0]):
        tempo_by_tick[tick] = us  # kolejne meta-eventy na tym samym ticku nadpisuja poprzednie
    tempos = sorted(tempo_by_tick.items())
    if not tempos or tempos[0][0] > 0:
        tempos.insert(0, (0, 500000))
    all_events.sort(key=lambda e: (e[0], prio[e[2]], e[1]))

    # Mapa tempa: lista (tick_start, ms_start, ms_per_tick)
    tempo_map = []
    ms_acc = 0.0
    prev_tick = 0
    prev_us = tempos[0][1]
    tempo_map.append((0, 0.0, prev_us / 1000.0 / div))
    for t_tick, t_us in tempos:
        if t_tick <= 0:
            prev_us = t_us
            tempo_map[0] = (0, 0.0, prev_us / 1000.0 / div)
            continue
        if t_tick == prev_tick:
            continue
        ms_acc += (t_tick - prev_tick) * (prev_us / 1000.0 / div)
        tempo_map.append((t_tick, ms_acc, t_us / 1000.0 / div))
        prev_tick = t_tick
        prev_us = t_us

    def tick_to_ms(t):
        # binary search segment
        lo, hi = 0, len(tempo_map) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if tempo_map[mid][0] <= t:
                lo = mid
            else:
                hi = mid - 1
        tt, mstart, mpt = tempo_map[lo]
        return mstart + (t - tt) * mpt

    # Grupuj nuty per kanal: (start_tick, end_tick, pitch, vel)
    channels = {}
    for ch in range(16):
        active = {}
        notes = []
        for tick, _ord, typ, c, d1, d2 in all_events:
            if c != ch:
                continue
            if typ == "on":
                if d1 in active:
                    st, _v = active.pop(d1)
                    if tick > st:
                        notes.append((st, tick, d1, _v))
                active[d1] = (tick, d2)
            elif typ == "off" and d1 in active:
                st, _v = active.pop(d1)
                if tick > st:
                    notes.append((st, tick, d1, _v))
        for d1, (st, v) in active.items():
            notes.append((st, st + int(div / 4), d1, v))
        notes.sort()
        channels[ch] = notes

    return fmt, ntracks, div, tempo_map, tick_to_ms, channels


def choose_lead_channel(channels):
    best = None
    for ch, notes in channels.items():
        if ch == 9 or not notes:  # GM ch 10 (indeks 9) = perkusja
            continue
        in_reg = sum(1 for n in notes if 45 <= n[2] <= 90)
        pitches = [n[2] for n in notes]
        med = sorted(pitches)[len(pitches) // 2]
        # Punktacja: liczba nut w rejestrze melodycznym (45..90) + bonus za mediane wysokosci
        score = in_reg + (10 if med >= 58 else 0) + (5 if med <= 82 else 0)
        if best is None or score > best[0]:
            best = (score, ch)
    return best[1] if best else None


def build_segments(notes, tick_to_ms, min_note_ms=30, min_rest_ms=12, gate_ratio=0.85, max_note_ms=2200):
    """Monofoniczne przeliczenie metoda onset-slot: slot nuty to odleglosc miedzy atakami
    kolejnych nut (next_onset - onset). Z slotu gra sie gate_ratio na ton i zostawia reszte
    na pauze artukulacyjna. Zachowuje rytm i tempo, a nieprawidlowosci skroconego note-off
    (typowe ok. 45% gate w MIDI synth lead) nie rozcinaja melodi na krotkie staccato."""
    ev = []
    for st, en, pitch, _vel in notes:
        t0 = tick_to_ms(st)
        t1 = max(t0 + 1.0, tick_to_ms(en))
        ev.append([t0, t1, pitch])
    ev.sort(key=lambda e: (e[0], -e[2]))

    # Monofoniczna redukcja akordow przy tym samym onsecie: bierz najwyzsza nuty
    mono = []
    for e in ev:
        if mono and abs(e[0] - mono[-1][0]) < 8.0:
            if e[2] > mono[-1][2]:
                mono[-1] = e
        else:
            mono.append(e)

    segs = []
    for i, (t0, t1, pitch) in enumerate(mono):
        next_t0 = mono[i + 1][0] if i + 1 < len(mono) else max(t0 + min_note_ms, t1)
        slot_ms = next_t0 - t0
        if slot_ms < 5.0:
            continue
        tone_ms = slot_ms * gate_ratio
        rest_ms = slot_ms - tone_ms
        if rest_ms < min_rest_ms:
            rest_ms = min(min_rest_ms, slot_ms * 0.25)
            tone_ms = slot_ms - rest_ms
        if tone_ms < min_note_ms:
            tone_ms = min(min_note_ms, slot_ms)
        if tone_ms > max_note_ms:
            tone_ms = max_note_ms
            rest_ms = slot_ms - tone_ms
        segs.append([note_freq(pitch), float(round(tone_ms))])
        if rest_ms >= 1.0:
            segs.append([0, float(round(rest_ms))])

    merged = []
    for f, d in segs:
        di = int(round(d))
        if di < 1:
            continue
        if merged and merged[-1][0] == f:
            merged[-1][1] += di
        else:
            merged.append([f, di])
    return merged


def main():
    ap = argparse.ArgumentParser(
        description="Konwertuje plik MIDI (SMF 0/1) do tablicy melodi C dla piezo-buzzerka own_stack SP611S."
    )
    ap.add_argument("midi", help="Sciezka do pliku .mid (zostaje lokalnie, nie jest kopiowany do repo)")
    ap.add_argument("--channel", type=int, default=None,
                    help="Indeks kanalu MIDI 0..15 (indeks 0-based: np. 5 = szosty kanal); domyslnie auto-wybor")
    ap.add_argument("--auto-lead", action="store_true",
                    help="Jawnie wlacz automatyczny wybor linii przewodniej (jest on domyslny bez --channel)")
    ap.add_argument("--gate-ratio", type=float, default=0.85,
                    help="Udzial tonu w slocie rytmicznym (0..1, domyslnie 0.85); reszta to pauza artukulacyjna")
    ap.add_argument("--min-note-ms", type=int, default=30, help="Minimalna dlugosc tonu w ms (domyslnie 30)")
    ap.add_argument("--max-note-ms", type=int, default=2200, help="Maksymalna dlugosc pojedynczego tonu w ms (domyslnie 2200)")
    ap.add_argument("--max-duration-ms", type=int, default=0,
                    help="Max calkowity czas melodi w ms (0 = bez limitu); ucina na naturalnej granicy frazy")
    ap.add_argument("--out-cpp", required=True, help="Sciezka wyjsciowa tablicy .cpp")
    ap.add_argument("--out-h", required=True, help="Sciezka wyjsciowa naglowka .h")
    ap.add_argument("--summary-json", default=None, help="Opcjonalna sciezka podsumowania JSON")
    args = ap.parse_args()

    fmt, ntracks, div, tempo_map, tick_to_ms, channels = parse_smf(args.midi)
    ch = args.channel if args.channel is not None else choose_lead_channel(channels)
    if ch is None or ch not in channels:
        raise SystemExit("Nie znaleziono kanalu melodycznego z nutami (sprawdz --channel).")

    notes = channels.get(ch, [])
    if not notes:
        raise SystemExit(f"Kanal {ch} nie ma nut!")

    segs = build_segments(notes, tick_to_ms, args.min_note_ms, 12, args.gate_ratio, args.max_note_ms)
    # Pomiń ciszę na początku
    while segs and segs[0][0] == 0:
        segs.pop(0)

    if args.max_duration_ms > 0 and sum(d for _, d in segs) > args.max_duration_ms:
        # Szukaj ostatniej naturalnej granicy frazy (pauza po dlugiej nucie lub dluga pauza)
        # takiej, ze calkowity czas bez ogona pauzy <= max_duration_ms.
        cum = 0
        best_end_idx = None  # lista segmentow po odcieciu (koniec tonu)
        best_trimmed_ms = 0
        for i, (f, d) in enumerate(segs):
            cum += d
            if cum > args.max_duration_ms:
                break
            # Sprawdz czy segment i jest REST i poprzedzajacy go TONE to naturalna koncowka frazy
            if f == 0 and i > 0 and segs[i - 1][0] > 0:
                prev_tone_d = segs[i - 1][1]
                if prev_tone_d >= 600 or d >= 100:
                    tone_cum = cum - d
                    tail = min(d, 150)
                    total_if_cut = tone_cum + tail
                    if total_if_cut <= args.max_duration_ms and (best_end_idx is None or total_if_cut > best_trimmed_ms):
                        # Otnij od segmentu i (REST) i skroc pauze do `tail`
                        trimmed = [list(x) for x in segs[:i]]
                        if tail > 0:
                            trimmed.append([0, tail])
                        best_end_idx = trimmed
                        best_trimmed_ms = total_if_cut
        if best_end_idx is not None:
            segs = best_end_idx
        else:
            # Fallback: proste ograniczenie sumarycznego czasu do limitu
            out = []
            s = 0
            for f, d in segs:
                if s + d > args.max_duration_ms:
                    break
                out.append([f, d])
                s += d
            segs = out

    total_ms = sum(d for _, d in segs)
    tones = sum(1 for f, _ in segs if f > 0)
    hz_min = min(f for f, _ in segs if f > 0)
    hz_max = max(f for f, _ in segs if f > 0)

    arr_lines = []
    for i, (f, d) in enumerate(segs):
        nm = note_name(freq_to_midi(f)) if f > 0 else "rest"
        arr_lines.append(f"    {{{f}, {d}}},  /* {i}: {nm} */")
    arr_text = "\n".join(arr_lines)

    Path(args.out_cpp).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_cpp).write_text(
        f"/* Wygenerowano automatycznie przez tools/midi_to_c.py — NIE edytuj recznie. */\n"
        f"#include \"melody_data.h\"\n\n"
        f"const MelodySeg kMelodyData[] = {{\n{arr_text}\n}};\n\n"
        f"const unsigned kMelodyDataCount = sizeof(kMelodyData) / sizeof(kMelodyData[0]);\n",
        encoding="utf-8",
    )
    Path(args.out_h).write_text(
        "#pragma once\n\n"
        "struct MelodySeg {\n"
        "    unsigned short freq_hz;   /* 0 = pauza/cisza */\n"
        "    unsigned short dur_ms;    /* czas w milisekundach */\n"
        "};\n\n"
        "extern const MelodySeg kMelodyData[];\n"
        "extern const unsigned kMelodyDataCount;\n",
        encoding="utf-8",
    )

    summary = {
        "source": Path(args.midi).name,
        "format": fmt,
        "tracks": ntracks,
        "division_tpq": div,
        "initial_tempo_us_per_quarter": int(round(tempo_map[0][2] * 1000.0 * div)),
        "initial_bpm": round(60000000.0 / (tempo_map[0][2] * 1000.0 * div), 2),
        "selected_channel": ch,
        "source_notes": len(notes),
        "melody_segments": len(segs),
        "tone_segments": tones,
        "rest_segments": len(segs) - tones,
        "total_duration_ms": total_ms,
        "freq_hz_min": hz_min,
        "freq_hz_max": hz_max,
        "first_16_segs": segs[:16],
    }
    if args.summary_json:
        Path(args.summary_json).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


def freq_to_midi(f):
    if f <= 0:
        return 0
    return int(round(69 + 12 * math.log2(f / 440.0)))


if __name__ == "__main__":
    main()
