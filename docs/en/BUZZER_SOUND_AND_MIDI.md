# SP611S buzzer — sound analysis, TC0 timer and MIDI conversion in `own_stack`

Date: **2026-12-24 / 2026-12-25** (hardware validation 2026-12-24, code cleanup and converter tests 2026-12-25).

This document describes:
1. how the stock SP611S resident firmware generates sound on the piezo buzzer **SPK1** (findings from SPI flash decompilation),
2. how the hardware **TC0** timer measures microseconds and why it needed live clock calibration,
3. our sound driver in `own_stack` (`Buzzer_Tone`, 50% duty square wave, USB commands `0x31` and `0x32`),
4. the general-purpose MIDI → C converter **`tools/midi_to_c.py`** (pure Python, SMF 0/1, tempo map, monophonic reduction) and the Axel F phrase case study,
5. live test procedures on the programmer and verified hardware dependencies.

> **What is included in the PR vs kept local:** the repository receives our code (`main.cpp`,
> `proto.cpp`, `tools/midi_to_c.py`, host scripts in `own_stack/host/`), the generated melody
> table, and this documentation. The source MIDI file (`2572.mid`), board memory dumps, photos,
> and video recording **are not committed** (they stay local, covered by `.gitignore`).

---

## 1. Buzzer hardware and stock sound control (resident RE)

### Physical connection — a bus latch bit, NOT a timer PWM pin
On the **`SP6K MPU BOARD`** CPU board there is a piezoelectric buzzer **`SPK1`** (marked `+`).
It is **not** connected directly to an AT91SAM9G20 Timer Counter output pin or hardware PWM.
It is driven by **bit `0x08` (bit 3)** of the 16-bit register at MMIO address **`0x30040000`**
(EBI bus, CS2 window of the `AE81` logic):

- shared LED + buzzer register (`REG_LEDS_BUZZER`) — written with 16-bit `strh` accesses,
- the other bits of this byte drive the panel's **LEDs** (bit `0` = `0x01`, bit `2` = `0x04`),
- because it is a plain bus latch/buffer rather than a PWM generator, the CPU must **toggle this
  bit itself in software** with microsecond timing — i.e. a software square wave ("bit-bang")
  on a memory-mapped register.

### Sound functions in the decompiled SPI-flash resident (Stage 2)
Addresses are given as **SDRAM VAs** (`0x20000000` + image offset) plus logical flash offsets:

| Function | Stage 2 VA | Flash offset | Behavior |
|---|---|---|---|
| `LEDS_BEEP_Write(val)` | `0x20000BD8` | `0x1C58` | Stores a shadow byte in RAM (`*DAT_20001190`) and performs `strh` of `val` to `0x30040000`. Keeps the LED shadow byte used later by `Buzzer_Beep`. |
| `Buzzer_ModeCtrl` | `0x20000BEC` | `0x1C6C` | Selects LED state `1` or `4` via `LEDS_BEEP_Write` based on a buzzer-mode flag. |
| `Buzzer_Beep(p)` | `0x20000C18` | `0x1C98` | **200 full cycles** of: LED bits `| 0x08` (buzzer on), `WaitByTimerMks(p)`, LED bits only (buzzer off), `WaitByTimerMks(2*p)`. |
| `Buzzer_StatusBeep` | `0x20000C78` | `0x1CF8` | Status beep pattern: either single `Buzzer_Beep(100)` or double `Buzzer_Beep(200)` → `WaitByTimerMs(500)` → `Buzzer_Beep(200)`. |

**`Buzzer_Beep(p)` takes a delay unit `p`, NOT a duration in milliseconds:**
- stock waveform is **asymmetric**: on for `t(p)`, off for `t(2p)` — high-state duty factor is
  **`1/(1+2) ≈ 33.3%`** (on-time is half the off-time, not 50/50),
- one cycle takes **`3·t(p)`**, and the whole 200-cycle beep takes **`600·t(p)`** nominal time.

### Square-wave harmonics and piezo acoustics
- A 50% duty square wave (our implementation) contains **odd harmonics only** (`f`, `3f`, `5f`, ...).
  A small piezo sounder also has its own **resonant peak** (typically in the ~2–4 kHz region) —
  which is why stock beeps (~1.7–3.3 kHz nominal fundamental) sound piercingly loud, while low
  melody notes (e.g. A3 = 220 Hz) sound noticeably quieter and more raspy. That is an inherent
  transducer property and a fundamental reason a single piezo buzzer cannot sound like a
  polyphonic synthesizer.
- Stock calls `Buzzer_Beep(100)` at boot (`S2_MainInit`) and `Buzzer_Beep(200)` on error paths
  produce short, high-pitched chirps clearly distinct from musical melodies.

---

## 2. TC0 microsecond timing and live clock calibration on SP611S

### Stock microsecond delay — `WaitByTimerMks` (`0x20000B40`, flash `0x1BC0`)
Decompilation of resident `WaitByTimerMks(us)` shows a **one-shot** delay on **Timer Counter 0**
(TC0 block at `0xFFFA0000`):

1. `PMC_PCER = 0x20000` (`0xFFFFFC10`) — enables the **TC0** peripheral clock
   (`AT91C_ID_TC0 = 17`, `1 << 17 = 0x20000`).
2. Helper `TC0_DelaySetup` (`0x20000B0C`, flash `0x1B8C`):
   - writes **`2`** (`AT91C_TC_CLKDIS` — stop counter clock) to `TC_CCR` (`+0x00`),
   - disables all TC0 interrupts via `TC_IDR` = `0xFFFFFFFF`,
   - writes `TC_CMR` (`+0x04`) = literal pool value **`0x4002`** (`DAT_20001188`).
     `TCCLKS` (bits 0..2) = **`2`**, which per the Microchip SAM9G20 datasheet (`DS60001516A`)
     selects **`TIMER_CLOCK3 = MCK/32`**.
3. Compare register **`TC_RC`** (`+0x1C`) = **`(us * 31) / 20`** (unsigned division `divmod_u32_s2`
   by `0x14 = 20`; multiplier `31/20 = 1.55` timer ticks per microsecond).
4. Writes `TC_CCR` = **`5`** (`AT91C_TC_SWTRG | AT91C_TC_CLKEN` — soft trigger/reset and clock enable).
5. Polls `TC_SR` (`+0x20`) until bit **`0x10`** (`CPCS` — RC compare match) becomes `1`.

Because every call re-initializes the timer and restarts the counter with `SWTRG`, the delay is
a deterministic one-shot measurement. `WaitByTimerMs(ms)` (`0x20000BA8`) calls it in a loop with
`1000` per millisecond. Since TC0 has no output line wired to the buzzer, TC0 serves purely as the
**accurate time base**, while the CPU toggles `0x30040000` in software.

### Why the stock `31/20` constant gave an octave-too-high tone on SP611S — live measurement
The stock multiplier **`31/20 = 1.55` ticks/µs** assumes a **1.55 MHz** counter clock
(corresponding to `MCK ≈ 49.6 MHz` at the `MCK/32` prescaler).

On our SP611S unit after boot, master clock **`MCK` runs about 2× higher** (~**99.2 MHz**), so after
`MCK/32` TC0 is clocked at **~3.1 MHz** (`3.1` ticks/µs).

Live measurement (2026-12-24 — wall-clock time on USB host `time.monotonic()` around a tone of
requested `duration_ms` played by `Buzzer_Tone` via `cmd 0x31`):
- with the stock formula `TC_RC = (us * 31) / 20`, a requested **4000 ms** tone finished in **2.0088 s**
  — the requested/measured time ratio was **`1.991–1.992`** (almost exactly 2.0× too short), and
  the pitch sounded roughly one octave too high,
- after changing to **`TC_RC = (us * 31u) / 10u`** (3.1 ticks/µs), the USB wall-clock duration
  matched `duration_ms` **1:1**, and musical pitch was confirmed by listening
  (user feedback: "sounds perfect" / "it's OK").

In `own_stack` code, `TC_SR` is also read before starting the counter (clearing status flags), TC0
interrupts are masked in `TC_IDR`, and the TC0 peripheral clock bit is enabled in `PMC_PCER`.

---

## 3. Our sound driver in `own_stack` (`main.cpp`, `proto.cpp`)

### Firmware API (`main.cpp` / `main.h`)
- `Buzzer_Off()` — clears bit `0x08` at `0x30040000` without touching LED bits.
- `Buzzer_Tone(freq_hz, duration_ms)` — **50% duty square wave**:
  - `freq_hz == 0` → **silence (rest)**: buzzer off for `WaitByTimerMs(duration_ms)`
    (essential for articulating repeated pitches in melodies),
  - safety clamps: `freq_hz` clamped to **`50..20000 Hz`**, `duration_ms` to **`10000 ms`**;
    `half_us = 500000 / freq_hz` (minimum `10 µs`), `period_us = 2 * half_us`,
  - full-cycle count `cycles = (duration_ms * 1000) / period_us` (minimum 1 cycle),
  - loop: write `base_leds | 0x08` (`strh` to `0x30040000`) → `WaitByTimerMks(half_us)` →
    write `base_leds` → `WaitByTimerMks(half_us)`. Calls `Buzzer_Off()` after the loop.
- **LED preservation / no spurious clicks:** LED state is kept in `_leds_beep_state` with
  `BUZZER_BIT` (`0x08`) masked out, and `LEDS_BEEP_OnOff(led)` masks that bit before writing.
  Changing LEDs never switches the buzzer on, and playing tones never flickers the LEDs.
- `Beep(ms)` — compatibility wrapper calling `Buzzer_Tone(3000, ms)` (default 60 ms for `ms <= 0`).
- `Buzzer_PlayBootChime()` — available helper for a 3-note ascending chime: **C7 (2093 Hz, 70 ms)**
  → 25 ms gap → **E7 (2637 Hz, 70 ms)** → 25 ms gap → **G7 (3136 Hz, 140 ms)**. *(In the current
  Axel F build the boot plays the full Axel F phrase instead, leaving this helper callable.)*
- `PlayAxelFSegment(start, max_count)` — plays slices of `kMelodyData[start..start+max_count)`
  (`max_count == 0` or out-of-range end = play to end). Returns the next unplayed segment index
  (returns `kMelodyDataCount` after the last segment) and silences the buzzer at the end.

### Startup behavior in `main()`
Firmware preserves `loader.bin`'s USB state (does not call `USB_Init()`, inherits the enumerated
D14 High-Speed setup). After `LCD_Init()`:
- **lines 1 and 2** of the LCD stay unchanged and permanently show `Hacked by RafalB82` and `own_stack SP611S`,
- `LCD_Status` writes **only line 3**: first `Axel F: playing...`, then `Axel F: OK` after the
  autonomous first Axel F phrase (~7.1 s) finishes,
- only afterwards does the USB command loop (`while (1) USB_ReceiveBuf_EP1RX_Parse();`) start —
  so incoming USB commands are not serviced during the ~7.1 s autonomous boot melody.

### Custom USB commands in `own_stack` (`proto.cpp`)
The numbers were chosen **outside Xeltek's stock command set** (`0..0x14`, `0x4f`, `0x88`) —
these are **`own_stack` custom extensions**, not vendor commands.

The command header layout is `<HBBII` (12 bytes, little-endian):
`u16 cmd`, `u8 subcmd`, `u8 reserved`, `u32 a1`, `u32 a2`.

The EP1 IN response is a status packet from `status_success`:
- byte **`0`** = status code (`3` = success; `4` if `_isAdapterError` is set),
- bytes **`2..3`** = `extra` (`u16` little-endian, default `0`).

| Command | Subcommand | Action | EP1 IN response / LCD |
|---|---|---|---|
| **`0x31` (49)** — tone | `subcmd = 0` | `a1` = `freq_hz`, `a2` = `duration_ms` → synchronous `Buzzer_Tone(a1, a2)`. **No EP2 data phase** — blocking for the duration of the tone. | Status `03`, `extra = 0`; LCD line 3 shows `T:<freq>Hz` (e.g. `T:587Hz` or `T:0Hz` for a rest) |
| **`0x31` (49)** — LED | `subcmd = 1` | Writes `a1 & 0xFF` to LED latch (`LEDS_BEEP_OnOff`), masking out the buzzer bit | Status `03`, LCD `LED state set` |
| **`0x32` (50)** — melody | `subcmd = 0` | Plays embedded table segments starting at `a1` (`start`), count `a2` (`max_count`, 0 = to end of table) | After playback, status `03` with `extra` = **`next_index`** or **`0xFFFF`** when finished (bytes 2..3 of status). LCD `Axel F: OK` or `Axel F: part OK` |
| **`0x32` (50)** — info | `subcmd = 1` | Queries total number of melody segments | Status `03`, `extra` = `kMelodyDataCount` (for the shipped table: **`46`**) |

Example host packets (PyUSB):
```python
import struct
# 440 Hz (A4) for 200 ms — rests are explicit freq_hz=0 packets
wr(0x01, struct.pack("<HBBII", 0x31, 0, 0, 440, 200))   # EP1 OUT, read status on EP1 IN (0x81)
# query segment count and play the whole table:
wr(0x01, struct.pack("<HBBII", 0x32, 1, 0, 0, 0))
wr(0x01, struct.pack("<HBBII", 0x32, 0, 0, 0, 0))        # a1=0 start, a2=0 max -> whole melody, extra=0xFFFF
```

### Memory footprint and image layout
With these additions `fw.bin` is **16,263 bytes** (SHA-256
`e9499fe8175ba03212629c43940bc1bb447fc5cdebedb1a77a72c2ef835b8d93` — a fresh `make clean && make`
from the code in this PR using `arm-none-eabi-g++ 14.2.1` produces this **exact same hash**,
proving the binary that ran on hardware is byte-identical to the committed source build).
Each `MelodySeg` is 2 × `u16` (`4 B` per segment; only 184 B for 46 segments).
`fw.bin` is loaded at **`0x20000000`** and fits comfortably below the host buffer at
`0x20040000` (used e.g. by the `AE801` protocol), making it safe with respect to shared SDRAM usage.

---

## 4. MIDI → C converter: `tools/midi_to_c.py`

Written in pure **Python 3 with zero external dependencies** (standard library only:
`argparse`, `json`, `math`, `struct`, `pathlib`). The `.mid` input is a local file only —
the converter **never copies it into the repository**.

### SMF parsing (`parse_smf`)
- Supports **Standard MIDI File format 0 and 1** (`MThd` header, `MTrk` tracks); cleanly rejects
  SMPTE time divisions with an explicit message (PPQ / ticks-per-quarter-note only).
- Handles **VLQ** delta times, **running status** (data byte without repeated status byte),
  `note on` (`0x90` with velocity > 0), `note off` (`0x80` or `0x90` with velocity = 0), skips
  `poly aftertouch`, `control change`, `program change`, `pitch bend`, meta events `0xFF`
  and SysEx `0xF0/0xF7` with correct VLQ length skipping.
- Meta event **`0xFF 0x51`** (3 bytes, microseconds per quarter note) builds a global **tempo map**
  with mid-song tempo changes. Tick-to-millisecond conversion `tick_to_ms` uses binary search
  over constant-tempo segments.
  - If no tempo meta event exists at tick 0, a default **120 BPM** (`500000 µs`/quarter) is assumed.
    An explicit tempo meta event at tick 0 — **including an explicit 120 BPM (`500000 µs`) event** —
    is **always preserved**. *(Fixed on 2026-12-25: the earlier working version had a filter bug
    that could discard the tick-0 `500000 µs` entry when later tempo changes were present — caught
    by a synthetic test before opening this PR.)*
- Note tracking: a new `note on` for the same pitch closes a still-active previous note; notes
  left unclosed by `note off` at track end receive a default duration of `div/4`. At equal ticks,
  `off` events sort before `on` events (clean re-triggering).

### Lead channel selection
- Explicit selection: **`--channel N`** — takes a **zero-based channel index 0..15**
  (e.g. `--channel 5` is the channel labeled "Channel 6" in 1-based MIDI UIs).
- Default (when `--channel` is omitted, or with `--auto-lead`): automatic `choose_lead_channel`:
  - skips General MIDI percussion channel index **`9`** (MIDI channel 10),
  - counts notes in the typical melodic pitch register (**pitch 45..90**) and adds median pitch
    bonuses (`+10` for median ≥ 58, `+5` for median ≤ 82).

### Polyphony-to-monophony reduction — the *onset-slot* method
A single piezo buzzer produces only one square wave at a time — it cannot play chords or overlapping
echoes. The chosen method deliberately differs from naively mapping raw `note on`/`note off` pairs:

1. **Chords / collisions:** events are sorted by onset time (`-pitch` on ties). All notes starting
   within **< 8 ms** of each other are treated as a single chord — only the **highest pitch** is kept.
2. **Rhythmic slot instead of raw `note off`:** for consecutive onsets `i`, duration is
   `slot_ms = t_onset[i+1] - t_onset[i]` (for the last note, `max(min_note_ms, t_off - t_onset)`).
   Why this matters: synth-lead patches (such as saw leads) frequently use very short gate times
   (~45% of a beat) or inconsistent note lengths. Literal `note off` conversion would chop the
   melody into ragged staccato. The *onset-slot* method preserves **original onset rhythm and tempo**
   while giving a consistent, even articulation.
3. **Gate and articulation gap:** `gate_ratio * slot_ms` (`--gate-ratio`, default **`0.85`**) is
   sounded as tone, and the remainder becomes an explicit **rest** (`freq_hz = 0`) so even two
   consecutive notes of the same pitch attack distinctly. Minimum rest `min_rest_ms` (12 ms) is
   capped at `25%` of the slot on very short slots.
   - Slots shorter than `5 ms` are skipped,
   - tone length is clamped between `min_note_ms` (default `30 ms`) and `max_note_ms`
     (default `2200 ms`),
   - leading silence before the first note is automatically dropped,
   - adjacent segments with the same frequency are merged.
4. **Pitch to Hz mapping:** equal temperament `freq_hz = round(440.0 * 2^((pitch - 69)/12))`
   (A4 / MIDI 69 = 440 Hz).

### Natural phrase-boundary trimming (`--max-duration-ms`)
If total melody duration exceeds the limit, the converter searches for the **latest natural phrase
boundary** that fits within the limit — i.e. a rest segment preceded by a long tone (`≥ 600 ms`) or
a long rest (`≥ 100 ms`). The tail rest is capped to at most `150 ms` so the melody does not end
with an artificial long silence. If no phrase boundary fits, it falls back to a hard cumulative
duration cut.

### Output and usage
Header struct (`melody_data.h`):
```c
struct MelodySeg {
    unsigned short freq_hz;   /* 0 = rest / silence */
    unsigned short dur_ms;    /* duration in milliseconds */
};
```
The generated `.cpp` holds `const MelodySeg kMelodyData[]` and `const unsigned kMelodyDataCount`.

Exact command that reproduces the Axel F table shipped in this PR (verified: `axelf_data.cpp`,
`melody_data.h` and `axelf_summary.json` are reproduced **100% byte-for-byte**):
```bash
python3 tools/midi_to_c.py Xeltek_test/2572.mid \
  --channel 5 --max-duration-ms 7500 \
  --out-cpp own_stack/fw/axelf_data.cpp \
  --out-h own_stack/fw/melody_data.h \
  --summary-json own_stack/fw/axelf_summary.json

# Then rebuild firmware (in own_stack/fw):
make -C own_stack/fw clean && make -C own_stack/fw
```
Using your own `.mid` file:
```bash
# auto lead-channel selection and cut to max ~10 s at a natural phrase boundary:
python3 tools/midi_to_c.py my_song.mid --auto-lead --max-duration-ms 10000 \
  --out-cpp own_stack/fw/axelf_data.cpp --out-h own_stack/fw/melody_data.h \
  --summary-json own_stack/fw/axelf_summary.json
```

---

## 5. Case study: the Axel F phrase from `2572.mid`

Facts about the source file (kept locally in `Xeltek_test/`, not part of the repo):

| Property | Value |
|---|---|
| SMF format | **0** (single `MTrk` track with interleaved MIDI channels) |
| Division | **384 TPQ** (ticks per quarter note) |
| Initial tempo (`0xFF 0x51`) | **`454545 µs`** per quarter = **132.0 BPM** (`1 tick ≈ 1.1837 ms`) |
| Lead channel | **channel index 5** (`--channel 5`): **138 notes** in D minor (General MIDI program 81 — *sawtooth lead*) |
| Echo channels (indices) | Indices **6** and **7** carry echo copies of the same lead delayed by **96** and **192 ticks** — i.e. **+113.6 ms** and **+227.3 ms** at 132 BPM |

Why automatic channel selection was overridden here: channels 6 and 7 carry the same notes delayed
by 113.6 and 227.3 ms. Mixing them or picking an echo channel would create audible echo cascades and
overlapping onsets. Explicit `--channel 5` selects the clean, echo-free lead line.

Result after onset-slot reduction (`gate_ratio = 0.85`) and `--max-duration-ms 7500` phrase-boundary cut:
- **46 segments = 23 tones + 23 rests**,
- total duration: **`7,113 ms`** (~**7.1 s**),
- pitch range: **220–587 Hz (A3 to D5)**,
- opening motif: D4 (294 Hz, 386 ms), 68 ms rest, F4 (349 Hz, 290 ms), 51 ms rest, D4 (193 ms),
  D4 (97 ms), G4 (392 Hz), C4 (262 Hz), A4 (440 Hz), etc.,
- natural phrase ending: final **D4 (294 Hz) held for 1739 ms** + **150 ms** closing rest (tail
  capped by converter at `≤ 150 ms`). The user approved this version as final ("it's perfect now",
  "keep the original, it's OK").

---

## 6. Host tools, runtime environment and live validation

### Host scripts (in `own_stack/host/`, run locally on a Raspberry Pi attached to the programmer)
All require local **PyUSB** access to USB device `6022:5000` and enforce **USB High-Speed**
(`dev.speed == 3`, raising `SystemExit` on Full-Speed).

1. **`test_buzzer_live.py`** — sound driver test over command `0x31`:
   - uploads `loader.bin` (at `0x20200000`, `cmd 0x0d` block padded to `0xF800`) and `fw.bin`
     (at `0x20000000`, `cmd 0x0d` packet padded to `0x2FA00` in `0xFE00` chunks, checking status `03`),
   - after `own_stack` starts, waits for the autonomous Axel F boot phrase (~7.1 s; `--skip-upload`
     skips uploading if our firmware is already in RAM — note that in that case the boot melody
     will not play again),
   - `cmd 7` sanity check (expects status `01`),
   - part 1/3: short double beeps at 1600 Hz and 3200 Hz to compare against stock beep character,
   - part 2/3: scale C5→C6 (523..1047 Hz) with short 35 ms rests sent as separate `freq_hz=0`
     commands (demonstrating host-driven melody playback via `0x31` without an embedded table),
   - part 3/3: opening motif of Beethoven's *Für Elise* (public-domain composition) with 40 ms
     rests, ending with status `03` and `T:0Hz` on LCD line 3.
2. **`play_axelf_live.py`** — embedded table and `0x32` command test:
   - uploads `loader.bin` + `own_stack` (or `--no-upload` if already in RAM),
   - after the autonomous boot melody, checks `cmd 7` (`status = 1`), queries segment count via
     `0x32 subcmd=1` (expects `count = 46`, status `03`), and after 1.5 s replays the full melody
     via `0x32 subcmd=0`, timing wall-clock `dt` on the host and asserting `status = 3` and
     `next_marker = 0xFFFF` (bytes 2..3 of EP1 IN status).
3. **`record_axelf_sequence.py`** — full power-cycle sequence for video recording (power via
   **Rigol DP832 CH2 12 V**):
   - countdown (default 6 s), **CH2 OFF** (programmer powers down), 4 s off period with current
     measurements logged, **CH2 ON** to start the stock factory boot,
   - accesses Rigol via **`/dev/usbtmc0` opened with `O_NONBLOCK`** — requires stopping
     `rigol-overlay.service` on the Pi during script execution (restart it afterwards if needed),
   - waits for USB High-Speed re-enumeration after stock boot; unbinds `usbip-host` on the Pi
     if the auto-attach service already claimed the device (`usbip unbind -b <busid>`),
   - calls `dev.set_configuration()` **only before uploading `loader.bin`** (while stock
     firmware, which implements EP0 configuration requests, is running), then retries
     `claim_interface(0)`,
   - uploads `loader.bin` → `0x20200000` and `fw.bin` → `0x20000000`, then the autonomous Axel F phrase plays.

### Important operational rules (learned from live D14/ISP1582 testing)
- **Once `own_stack` is running, do not issue EP0 `set_configuration()` to it.** It intentionally
  omits `USB_Init()` and has no full USB configuration state machine — it inherits the link from
  `loader.bin`. Therefore do **not** let the Pi's Linux kernel re-claim/reconfigure it or try to
  re-upload `loader.bin` over a live `own_stack` session. To start from a clean slate, do a **power
  cycle CH2 OFF → ON** (4 seconds off is sufficient).
- When talking to an already-running `own_stack`, use plain bulk writes/reads on **EP1 OUT (`0x01`),
  EP1 IN (`0x81`) and EP2 (`0x02/0x82`)** without calling `set_configuration()`.
- Typical current draw from Rigol CH2 12 V is ~0.17 A; USB stays stable during buzzer playback.

### Live hardware validation results (2026-12-24, SP611S, USB High-Speed)
- `test_buzzer_live.py`: full USB sequence passed with status `03` on every `0x31` command and `01`
  on `cmd 7`; the C5–C6 scale, intervals and *Für Elise* motif played clearly on the buzzer.
- TC0 calibration via USB: confirmed scale ratio `1.991–1.992` (`4000 ms` → `2.0088 s`) before the
  fix, and 1:1 duration / pitch match after `TC_RC = us*31/10`; positive listening feedback from the user.
- `play_axelf_live.py`: confirmed both autonomous playback after upload and USB replay via `cmd 0x32`
  (`status = 3`, `extra = 0xFFFF`, `cmd 0x32 subcmd=1` → `46` segments); LCD lines 1–2 banner unchanged,
  line 3 `Axel F: OK`.
- Full power-cycle video (`record_axelf_sequence.py`: CH2 OFF 4 s → CH2 ON → `loader.bin` + `fw.bin`
  upload → autonomous melody) was recorded and accepted by the user as working ("it's OK").
- Additional converter verification before PR (2026-12-25): automated synthetic SMF 1 tests
  (preserving tick-0 120 BPM tempo when later tempo changes exist, tempo map / `tick_to_ms` math,
  running status, velocity-0 note-off, chord reduction to highest note, skipping GM percussion
  channel index 9 in `--auto-lead`) plus 1:1 byte-identical reproduction of `axelf_data.cpp` from `2572.mid`.
