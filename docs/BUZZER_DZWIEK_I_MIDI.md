# Brzęczyk SP611S — analiza dźwięku, timer TC0 i konwersja MIDI w `own_stack`

Data: **2026-12-24 / 2026-12-25** (walidacja na sprzęcie 2026-12-24, porządkowanie kodu i testy konwertera 2026-12-25).

Dokument opisuje:
1. jak fabryczny firmware rezydentny SP611S wytwarza dźwięk na brzęczyku **SPK1** (wyniki z dekompilacji flasha SPI),
2. jak działa sprzętowy timer **TC0** do odmierzania mikrosekund i dlaczego wymagał kalibracji na żywo,
3. nasz sterownik dźwięku w `own_stack` (`Buzzer_Tone`, fala prostokątna 50%, komendy USB `0x31` i `0x32`),
4. uniwersalny konwerter MIDI → C **`tools/midi_to_c.py`** (czysty Python, SMF 0/1, mapa tempa, redukcja do 1 głosu) i studium przypadku frazy Axel F,
5. procedury testów na żywym programatorze i sprawdzone zależności sprzętowe.

> **Co jest w PR, a co zostaje lokalnie:** do repozytorium trafiają nasz kod (`main.cpp`,
> `proto.cpp`, `tools/midi_to_c.py`, skrypty hosta w `own_stack/host/`), tablica danych
> melodi oraz dokumentacja. Plik źródłowy MIDI (`2572.mid`), zrzuty pamięci płyty, zdjęcia
> i nagranie wideo **nie są commitowane** (pozostają lokalnie w `.gitignore`).

---

## 1. Sprzęt brzęczyka i fabryczne sterowanie dźwiękiem (RE rezydenta)

### Fizyczne połączenie — latch na magistrali, NIE kanał PWM timera
Na płycie procesorowej **`SP6K MPU BOARD`** siedzi piezoelektryczny brzęczyk **`SPK1`**
(oznaczony `+`). Nie jest podłączony bezpośrednio pod pin wyjściowy Timer Counter ani pod
sprzętowy PWM procesora AT91SAM9G20. Steruje nim **bit `0x08` (bit 3)** w rejestrze 16-bitowym
pod adresem MMIO **`0x30040000`** (magistrala EBI, okno CS2 logiki `AE81`):

- wspólny rejestr LED + brzęczyk (`REG_LEDS_BUZZER`) — zapisy 16-bitowe `strh`,
- pozostałe bity tego bajtu sterują **diadami LED** panelu (bit `0` = `0x01`, bit `2` = `0x04`),
- ponieważ jest to zwykła przerzutnia/bufor na szynie, procesor musi **sam przełączać ten bit**
  w pętli programowej z odmierzaniem czasu półokresu — to jest „bit-bang” fali prostokątnej
  na rejestrze magistrali.

### Funkcje dźwięku w dekompilacji rezydenta z flasha SPI (Stage 2)
Adresy podane jako **VA w SDRAM** (`0x20000000` + offset w obrazie) wraz z offsetem logicznym
w pliku flash:

| Funkcja | VA Stage 2 | Offset flash | Co robi |
|---|---|---|---|
| `LEDS_BEEP_Write(val)` | `0x20000BD8` | `0x1C58` | Zapisuje bajt cienia w RAM (`*DAT_20001190`) i wykonuje `strh` `val` pod `0x30040000`. Utrzymuje cień LED używany później przez `Buzzer_Beep`. |
| `Buzzer_ModeCtrl` | `0x20000BEC` | `0x1C6C` | Wybiera stan LED `1` lub `4` przez `LEDS_BEEP_Write` w zależności od flagi włączenia dźwięku w ustawieniach (adres `0x20001198` = flaga błędu/konfiguracji). |
| `Buzzer_Beep(p)` | `0x20000C18` | `0x1C98` | **200 pełnych okresów** pętli: bity LED `| 0x08` (brzęczyk włączony), `WaitByTimerMks(p)`, same bity LED (brzęczyk wyłączony), `WaitByTimerMks(2*p)`. |
| `Buzzer_StatusBeep` | `0x20000C78` | `0x1CF8` | Wzorzec sygnału statusu: pojedynczy `Buzzer_Beep(100)` lub podwójny `Buzzer_Beep(200)` → `WaitByTimerMs(500)` → `Buzzer_Beep(200)`. |

**Parametr `Buzzer_Beep(p)` to opóźnienie `p`, a NIE długość w milisekundach:**
- fala stockowa jest **asymetryczna**: włączony na czas `t(p)`, wyłączony na czas `t(2p)` —
  współczynnik wypełnienia stanu wysokiego wynosi **`1/(1+2) ≈ 33,3%`** (czas włączenia jest
  2× krótszy od przerwy, nie 50/50),
- długość jednego cyklu wynosi **`3·t(p)`**, a całego sygnału **`200 · 3·t(p)`**.

### Częstotliwości i harmoniczne fali prostokątnej
- Fala prostokątna o wypełnieniu 50% (nasza realizacja) ma widmo harmonicznych **nieparzystych**
  (`f`, `3f`, `5f`, ...). Brzęczyk piezoelektryczny ma ponadto **własny szczyt rezonansu**
  (typowo dla małych piezo-sygnalizatorów w okolicy ~2–4 kHz) — dlatego stockowe sygnały
  o częstotliwości podstawowej ~1,7–3,3 kHz brzmią bardzo głośno i przenikliwie, a pojedyncze
  niskie tony melodyczne (np. A3 = 220 Hz) są słyszalnie cichsze i „bardziej zgrzytliwe”.
  To naturalna właściwość akustyczna przetwornika i podstawowy powód, dla którego melodia
  na jednym buzzerze nie brzmi jak syntezator wielogłosowy.
- Stockowe wywołanie `Buzzer_Beep(100)` przy uruchomieniu (`S2_MainInit`) oraz `Buzzer_Beep(200)`
  w ścieżkach błędów dają krótkie, wysokie „piski” łatwe do odróżnienia od melodyjki muzycznej.

---

## 2. Timer TC0 do pomiaru czasu i kalibracja zegara na SP611S

### Jak stock odmierza mikrosekundy — `WaitByTimerMks` (`0x20000B40`, flash `0x1BC0`)
Zdekompilowana funkcja `WaitByTimerMks(us)` w rezydencie wykonuje jednorazowy pomiar na **Timer Counter 0**
(blok TC0 pod `0xFFFA0000`):

1. `PMC_PCER = 0x20000` (rejestr `0xFFFFF C10` → `0xFFFFFC10`) — włączenie zegara peryferium
   **TC0** (`AT91C_ID_TC0 = 17`, `1 << 17 = 0x20000`).
2. Pomocnik `TC0_DelaySetup` (`0x20000B0C`, flash `0x1B8C`):
   - zapis do rejestru sterowania `TC_CCR` (`+0x00`) wartości **`2`** (`AT91C_TC_CLKDIS` — stop zegara licznika),
   - `TC_IDR` (`+0x28`, w strukturze Atmela offset rejestru blokad przerwań) = `0xFFFFFFFF` — wyłączenie wszystkich przerwań TC0,
   - `TC_CMR` (`+0x04`) = stała z puli literałów **`0x4002`** (`DAT_20001188`).
     Pola `TCCLKS` (bity 0..2) wynoszą **`2`**, co zgodnie z datasheet Microchip SAM9G20 (`DS60001516A`)
     oznacza zegar **`TIMER_CLOCK3 = MCK/32`**.
3. Rejestr porównania **`TC_RC`** (`+0x1C`) = **`(us * 31) / 20`** (`divmod_u32_s2(0x14, us*0x1F)` —
   bez znakowe dzielenie przez `20 = 0x14`; współczynnik `31/20 = 1,55` ticka na mikrosekundę).
4. `TC_CCR` = **`5`** (`AT91C_TC_SWTRG | AT91C_TC_CLKEN` — reset/soft-trigger i start licznika).
5. Pętla oczekiwania aż w `TC_SR` (`+0x20`) zapali się bit **`0x10`** (`CPCS` — porównanie z `RC`).

Funkcja jest **jednorazowa (one-shot)** — każde wywołanie resetuje licznik i na nowo wpisuje `TC_CMR`
oraz `TC_RC`. `WaitByTimerMs(ms)` (`0x20000BA8`) woła ją w pętli z argumentem `1000` dla każdej
milisekundy. Ponieważ `TC0` nie wystawia sygnału na pinie brzęczyka, TC0 służy wyłącznie jako
**zegarek bazowy dokładności czasu**, a przełączanie poziomu na `0x30040000` robi CPU.

### Dlaczego stała stockowa `31/20` dała na SP611S dźwięk o oktawę za wysoki — pomiar na żywo
Współczynnik stockowy **`31/20 = 1,55` ticka/µs** zakłada zegar licznika **1,55 MHz**
(odpowiadające `MCK ≈ 49,6 MHz` dla preskalera `MCK/32`).

Na naszym egzemplarzu SP611S po starcie zegar master **`MCK` jest około 2× wyższy** (ok. **99,2 MHz**),
więc po preskalerze `MCK/32` licznik TC0 taktowany jest z częstotliwością **~3,1 MHz** (`3,1` ticka/µs).

Pomiar na żywo (2026-12-24, porównanie czasu trwania tonu odmierzonego przez `Buzzer_Tone`
z czasem ściennym na hoście USB `time.monotonic()`, komenda `cmd 0x31`):
- przy formule stockowej `TC_RC = (us * 31) / 20` zadane **4000 ms** tonu zajęło **2,0088 s**
  — stosunek oczekiwanej do zmierzonej długości wyniósł **`1,991–1,992`** (skala niemal dokładnie 2,0),
  a wysokość tonu była ~o oktawę za wysoka,
- po zmianie na **`TC_RC = (us * 31u) / 10u`** (3,1 ticka/µs) czas trwania zmierzony przez USB
  zgadza się z wartością `duration_ms` w skali **1:1**, a stroj muzyczny potwierdzono słuchem
  (ocena użytkownika: „brzmi idealnie” / „jest OK”).

W kodzie `own_stack` dodatkowo przed każdym startem TC0 czytany jest rejestr `TC_SR` (czyszczenie
flag statusu, jak w typowej sekwencji sterownika), wyłączane są przerwania przez `TC_IDR`
i włączany jest bit zegara peryferium w `PMC_PCER`.

---

## 3. Nasz sterownik dźwięku w `own_stack` (`main.cpp`, `proto.cpp`)

### API w firmware (`main.cpp` / `main.h`)
- `Buzzer_Off()` — gasi bit `0x08` w `0x30040000`, nie ruszając bitów LED.
- `Buzzer_Tone(freq_hz, duration_ms)` — generuje **falę prostokątną o wypełnieniu 50%**:
  - `freq_hz == 0` → **pauza (cisza)**: brzęczyk wyłączony przez `WaitByTimerMs(duration_ms)`
    (niezbędne do wyraźnego wydzielania powtarzających się nut w melodiach),
  - ograniczenia bezpieczeństwa zakresu: `freq_hz` ograniczane do **`50..20000 Hz`**,
    `duration_ms` do **`10000 ms`**; `half_us = 500000 / freq_hz` (minimum `10 µs`),
    `period_us = 2 * half_us`,
  - liczba pełnych okresów `cycles = (duration_ms * 1000) / period_us` (minimum 1 okres),
  - w pętli: zapis `base_leds | 0x08` (`strh` na `0x30040000`) → `WaitByTimerMks(half_us)` →
    zapis `base_leds` → `WaitByTimerMks(half_us)`. Po pętli `Buzzer_Off()`.
- **Zachowanie LED i brak przypadkowych „kliknięć”:** bajt LED jest trzymany w zmiennej
  `_leds_beep_state` z wyzerowanym bitem `BUZZER_BIT` (`0x08`), a `LEDS_BEEP_OnOff(led)` maskuje
  ten bit przed zapisem. Dzięki temu zmiana stanu LED nigdy nie włącza brzęczyka, a pisanie
  tonów nie zmienia diod.
- `Beep(ms)` — zgodnościowy wrapper wołający `Buzzer_Tone(3000, ms)` (domyślnie 60 ms dla `ms <= 0`).
- `Buzzer_PlayBootChime()` — dostępna funkcja pomocnicza trzytonowego sygnału powitalnego
  **C7 (2093 Hz, 70 ms)** → 25 ms przerwy → **E7 (2637 Hz, 70 ms)** → 25 ms przerwy →
  **G7 (3136 Hz, 140 ms)**. *(W bieżącej kompilacji z Axel F przy starcie gra pełna fraza Axel F,
  a `Buzzer_PlayBootChime` pozostaje funkcją biblioteczną dostępną do wywołania.)*
- `PlayAxelFSegment(start, max_count)` — odtwarza segmenty tablicy `kMelodyData[start..start+max_count)`
  (`max_count == 0` lub przekroczenie końca tablicy = gra do końca). Zwraca indeks następnego
  nieodtworzonego segmentu (po ostatnim segmencie zwraca `kMelodyDataCount`). Wyłącza brzęczyk na końcu.

### Zachowanie przy starcie `main()`
Firmware nie rusza pracy USB `loader.bin` (nie woła `USB_Init()`, dziedziczy wyenumerowany stan
D14 w High-Speed). Po `LCD_Init()`:
- linie **1 i 2** LCD pozostają bez zmian i na stałe pokazują `Hacked by RafalB82` oraz `own_stack SP611S`,
- `LCD_Status` pisze wyłącznie w **linii 3** LCD: najpierw `Axel F: playing...`, po odegraniu
  automatycznej pierwszej frazy Axel F (~7,1 s) pojawia się `Axel F: OK`,
- dopiero potem startuje pętla komend USB (`while (1) USB_ReceiveBuf_EP1RX_Parse();`) —
  w trakcie autonomicznego grania na starcie pętla USB jeszcze nie przyjmuje komend (ok. 7,1 s).

### Komendy USB w `own_stack` (`proto.cpp`)
Numery wybrane **poza fabrycznym zestawem** komend Xelteka (`0..0x14`, `0x4f`, `0x88`) —
to **własne rozszerzenie `own_stack`**, nie fabryczne komendy producenta.

Nagłówek pakietu komendy ma układ `<HBBII` (12 bajtów, little-endian):
`u16 cmd`, `u8 subcmd`, `u8 reserved`, `u32 a1`, `u32 a2`.

Odpowiedź na EP1 IN to pakiet statusu z funkcji `status_success`:
- bajt **`0`** = kod statusu (`3` = sukces; `4` przy ustawionej fladze `_isAdapterError`),
- bajty **`2..3`** = pole `extra` (`u16` LE, domyślnie `0`).

| Komenda | Subkomenda | Działanie | Odpowiedź EP1 IN / LCD |
|---|---|---|---|
| **`0x31` (49)** — ton / LED | `subcmd = 0` | `a1` = `freq_hz`, `a2` = `duration_ms` → synchroniczne odtworzenie `Buzzer_Tone(a1, a2)`. **Brak danych na EP2** — komenda jest blokująca na czas trwania tonu. | Status `03`, `extra = 0`; na linii 3 LCD napis `T:<freq>Hz` (np. `T:587Hz` lub `T:0Hz` dla pauzy) |
| **`0x31` (49)** — LED | `subcmd = 1` | `a1 & 0xFF` zapisywane do rejestru LED (`LEDS_BEEP_OnOff`), z maskowaniem bitu brzęczyka | Status `03`, LCD `LED state set` |
| **`0x32` (50)** — melodia | `subcmd = 0` | Odtwarza segmenty wbudowanej tablicy od indeksu `a1` (`start`) liczbą `a2` (`max_count`, 0 = do końca tablicy) | Po odegraniu status `03`; w `extra` (bajty 2..3 statusu) **`next_index`**, lub **`0xFFFF`**, gdy dotarto do końca melodi. LCD `Axel F: OK` lub `Axel F: part OK` |
| **`0x32` (50)** — info | `subcmd = 1` | Zapytanie o rozmiar tablicy melodi | Status `03`, w `extra` liczba segmentów `kMelodyDataCount` (dla dostarczonej tablicy: **`46`**) |

Przykłady pakietów z hosta (PyUSB):
```python
import struct
# ton A4 (440 Hz) przez 200 ms — czyste nuty z pauzami przekazujemy jako freq_hz=0
wr(0x01, struct.pack("<HBBII", 0x31, 0, 0, 440, 200))   # EP1 OUT, odbiór statusu na EP1 IN (0x81)
# liczba segmentow melodi i odtworzenie calej tablicy:
wr(0x01, struct.pack("<HBBII", 0x32, 1, 0, 0, 0))
wr(0x01, struct.pack("<HBBII", 0x32, 0, 0, 0, 0))        # a1=0 start, a2=0 max -> cala melodia, extra=0xFFFF
```

### Układ pamięci i rozmiar obrazu
`fw.bin` po tych dodatkach ma rozmiar **16 263 B** (SHA-256
`e9499fe8175ba03212629c43940bc1bb447fc5cdebedb1a77a72c2ef835b8d93` — identyczny hash otrzymuje
świeże `make clean && make` z kodem z tego PR na kompilatorze `arm-none-eabi-g++ 14.2.1`, co dowodzi
zgodności wgranego na żywo binarnego z kodem źródłowym).
Tablica `MelodySeg` to 2 × `u16` na segment (`4 B` na segment, dla 46 segmentów tylko 184 B danych).
Obraz `fw.bin` ładowany jest pod **`0x20000000`** i mieści się z dużym zapasem poniżej obszaru bufora
hosta `0x20040000` (używanego m.in. w protokole `AE801`), co czyni go bezpiecznym przy współdzieleniu pamięci.

---

## 4. Konwerter MIDI → C: `tools/midi_to_c.py`

Narzędzie w czystym **Pythonie 3 bez zewnętrznych bibliotek** (tylko biblioteka standardowa:
`argparse`, `json`, `math`, `struct`, `pathlib`). Plik `.mid` służy wyłącznie jako dane wejściowe
lokalne — konwerter **nie kopiuje go do repozytorium**.

### Parsowanie pliku SMF (`parse_smf`)
- Obsługuje **Standard MIDI File format 0 i 1** (nagłówek `MThd`, ścieżki `MTrk`); odrzuca z
  jasnym komunikatem pliki o podziale czasu w formacie SMPTE (obsługuje PPQ / ticki na ćwierćnutę).
- Parser znaczników czasu **VLQ** (variable-length quantity), **running status** (ponowne użycie
  ostatniego bajtu statusu MIDI dla strumienia danych bez powtarzania statusu), zdarzenia
  `note on` (`0x90` z velocity > 0), `note off` (`0x80` lub `0x90` z velocity = 0), pomijanie
  `poly aftertouch`, `control change`, `program change`, `pitch bend`, zdarzeń meta `0xFF`
  oraz SysEx `0xF0/0xF7` (z poprawnym przeskokiem długości VLQ).
- Meta-event **`0xFF 0x51`** (3 bajty, mikrosekundy na ćwierćnutę) buduje globalną **mapę tempa**
  z poprawkami tempa w dowolnym momencie utworu. Konwersja ticków na milisekundy odbywa się
  przez `tick_to_ms` z wyszukiwaniem binarnym po segmentach stałego tempa.
  - Jeżeli w pliku nie ma meta-eventu tempa na ticku 0, przyjmowane jest domyślne **120 BPM**
    (`500000 µs`/ćwierćnutę). Jeżeli tempo na ticku 0 jest zapisane explicite (również jako 120 BPM),
    jest ono **zawsze zachowywane** (naprawione 2026-12-25: wcześniejsza wersja robocza miała błąd
    filtra, który przy późniejszej zmianie tempa mógł odrzucić wpis `500000 µs` na ticku 0 — błąd
    wykryty i pokryty testem syntetycznym przed publikacją PR).
- Zamknięcie nut: przy nowym `note on` dla tej samej wysokości aktywna poprzednia nuta jest zamykana,
  a pozostawione otwarte nuty bez `note off` na końcu pliku dostają domyślną długość `div/4`.
  Przy sortowaniu zdarzeń o tym samym ticku zdarzenia `off` są przetwarzane przed `on` (re-trigger).

### Wybór kanału linii melodycznej
- Jawny wybór: **`--channel N`** — podajemy **indeks kanału 0..15** (0-based; np. `--channel 5`
  oznacza kanał oznaczony w wielu programach jako „Channel 6”).
- Domyślnie (bez `--channel` lub z flagą `--auto-lead`): automatyczny wybór `choose_lead_channel`:
  - pomija kanał perkusyjny General MIDI o indeksie **`9`** (MIDI ch 10),
  - liczy nuty w typowym rejestrze melodycznym (**pitch 45..90**) i dodaje premie punktowe za
    medianę wysokości (`+10` za medianę ≥ 58, `+5` za medianę ≤ 82).

### Redukcja wielogłosu do jednego tonu — metoda *onset-slot*
Pojedynczy piezo-brzęczyk generuje jedną falę prostokątną naraz — nie potrafi grać akordów ani
nakładek echa. Zastosowana metoda różni się świadomie od naiwnego przepisywania par `note on`/`note off`:

1. **Kolizje i akordy:** zdarzenia są sortowane po czasie ataku (`-pitch` przy remisie). Wszystkie
   nuty rozpoczynające się w odstępie **< 8 ms** są traktowane jako jeden akord — zostaje tylko
   **najwyższa nuta** akordu.
2. **Slot rytmiczny zamiast surowego `note off`:** dla kolejnych ataków `i` slot trwania to
   `slot_ms = t_onset[i+1] - t_onset[i]` (dla ostatniej nuty `max(min_note_ms, t_off - t_onset)`).
   Dlaczego to ważne: utwory z leadem syntezatorowym (np. saw lead) mają często bardzo krótki
   gate `note off` (~45% długości kwartalnej) lub nawet niespójne długości trzymania. Przepisanie
   dosłowne `note off` rozczłonkowało melodię na nierówne staccato. Metoda *onset-slot* zachowuje
   **oryginalny rytm ataków i tempo**, nadając im równą fakturę.
3. **Wypełnienie dźwiękiem i pauza artukulacyjna:** na dźwięk przeznaczane jest
   `gate_ratio * slot_ms` (`--gate-ratio`, domyślnie **`0.85`**), a pozostała część slotu staje się
   jawną **pauzą** (`freq_hz = 0`), dzięki czemu nawet dwie kolejne nuty tej samej wysokości
   wyraźnie się od siebie odbijają. Pauza ma minimum `min_rest_ms` (12 ms), ograniczone przy
   bardzo krótkich slotach do `25%` slotu.
   - Sloty krótsze niż `5 ms` są pomijane,
   - długość tonu ograniczana do zakresu `min_note_ms` (domyślnie `30 ms`) .. `max_note_ms`
     (domyślnie `2200 ms`),
   - początkowa cisza przed pierwszą nutą jest automatycznie usuwana,
   - sąsiednie segmenty o identycznej częstotliwości są scalane w jeden segment.
4. **Przeliczenie wysokości na Hz:** strojenie równomierno-temperowane
   `freq_hz = round(440.0 * 2^((pitch - 69)/12))` (A4 / MIDI 69 = 440 Hz).

### Ucinanie do limitu czasu na granicy frazy (`--max-duration-ms`)
Gdy suma czasu melodi przekracza limit, konwerter szuka **najdalszego naturalnego końca frazy**
mieszczącego się w limicie — czyli segmentu pauzy następującego po długim tonie (`≥ 600 ms`)
lub stanowiącego długą pauzę (`≥ 100 ms`). Ogon pauzy jest przy tym skracany do maksimum `150 ms`,
żeby melodia nie kończyła się sztucznym, długim „zawieszeniem”. Jeśli żadna granica frazy nie
mieści się w limicie, stosowany jest fallback prostego cięcia po sumie czasów segmentów.

### Wyjście i użycie
Struktura w nagłówku (`melody_data.h`):
```c
struct MelodySeg {
    unsigned short freq_hz;   /* 0 = pauza/cisza */
    unsigned short dur_ms;    /* czas w milisekundach */
};
```
Generowany `.cpp` zawiera tablicę `const MelodySeg kMelodyData[]` oraz `const unsigned kMelodyDataCount`.

Pełna komenda odtwarzająca dostarczoną w PR tablicę Axel F (sprawdzona: `axelf_data.cpp`, `melody_data.h`
i `axelf_summary.json` odtwarzają się **w 100% bajt po bajcie**):
```bash
python3 tools/midi_to_c.py Xeltek_test/2572.mid \
  --channel 5 --max-duration-ms 7500 \
  --out-cpp own_stack/fw/axelf_data.cpp \
  --out-h own_stack/fw/melody_data.h \
  --summary-json own_stack/fw/axelf_summary.json

# Następnie przebudowa firmware (w own_stack/fw):
make -C own_stack/fw clean && make -C own_stack/fw
```
Użycie z własnym plikiem MIDI:
```bash
# automatyczny wybor linii przewodniej i ciecie na max ~10 s na naturalnej koncowce frazy:
python3 tools/midi_to_c.py moj_utwor.mid --auto-lead --max-duration-ms 10000 \
  --out-cpp own_stack/fw/axelf_data.cpp --out-h own_stack/fw/melody_data.h \
  --summary-json own_stack/fw/axelf_summary.json
```

---

## 5. Studium przypadku: fraza Axel F z `2572.mid`

Analiza pliku wejściowego (plik pozostaje lokalnie w `Xeltek_test/`, nie jest częścią repo):

| Cecha pliku źródłowego | Wartość |
|---|---|
| Format SMF | **0** (jedna ścieżka `tracks=1` z przeplatanymi kanałami MIDI) |
| Podział `division` | **384 TPQ** (ticków na ćwierćnutę) |
| Tempo początkowe (`0xFF 0x51`) | **`454545 µs`** na ćwierćnutę = **132,0 BPM** (`1 tick ≈ 1,1837 ms`) |
| Kanał przewodni | **indeks kanału 5** (`--channel 5`): **138 nut** w D-moll (program General MIDI 81 — *sawtooth lead*) |
| Kanały 6 i 7 (indeksy) | Kopie echa tej samej linii melodycznej opóźnione o **96** i **192 ticki** — odpowiednio **+113,6 ms** i **+227,3 ms** przy 132 BPM |

Dlaczego nie użyć automatycznego wyboru kanału w tym konkretnym pliku: kanały 6 i 7 niosą te same
nuty z przesunięciem 113,6 i 227,3 ms. Ich zmieszanie lub wybór innego kanału utworzyłoby słyszalne
pojedyncze „echo-kaskady” i nakładanie się ataków w oknach <8 ms / slotach. Jawne `--channel 5`
biera czystą linię przewodnią bez ech.

Wynik po redukcji onset-slot (`gate_ratio = 0,85`) i ucięciu `--max-duration-ms 7500` na granicy frazy:
- **46 segmentów = 23 tony + 23 pauzy**,
- całkowity czas trwania: **`7 113 ms`** (~**7,1 s**),
- zakres wysokości tonów: **220–587 Hz (od A3 do D5)**,
- motyw otwierający tablicy: D4 (294 Hz, 386 ms), pauza 68 ms, F4 (349 Hz, 290 ms), pauza 51 ms,
  D4 (193 ms), D4 (97 ms), G4 (392 Hz), C4 (262 Hz), A4 (440 Hz) itd.,
- naturalne zakończenie frazy: ostatni ton **D4 (294 Hz) trzymany 1739 ms** + końcowa pauza **150 ms**
  (skrócona przez konwerter z limitu `tail ≤ 150 ms`). Użytkownik zaakceptował tę wersję jako
  ostateczną („teraz jest idealnie”, „zostaw pierwotną, jest OK”).

---

## 6. Narzędzia hosta, środowisko uruchomieniowe i testy na żywo

### Skrypty hosta (w `own_stack/host/`, uruchamiane lokalnie na Pi z programatorem)
Wszystkie wymagają lokalnego dostępu **PyUSB** do urządzenia USB `6022:5000` i wymuszają
pracę w **USB High-Speed** (`dev.speed == 3`, błąd `SystemExit` przy Full-Speed).

1. **`test_buzzer_live.py`** — test sterownika brzęczyka komendą `0x31`:
   - wgrywa `loader.bin` (pod `0x20200000`, blok `cmd 0x0d` dopełniony do `0xF800`) i `fw.bin`
     (pod `0x20000000`, `cmd 0x0d`, paczka do `0x2FA00` w kawałkach `0xFE00`, weryfikacja statusu `03`),
   - po starcie `own_stack` odczekuje autonomiczną frazę Axel F (~7,1 s; flaga `--skip-upload` pomija
     wgrywanie, gdy nasze firmware jest już w RAM — uwaga: wtedy autonomiczna fraza przy starcie
     już nie zagra ponownie),
   - test sanitarny `cmd 7` (oczekiwane status `01`),
   - część 1/3: krótkie podwójne beepy 1600 Hz i 3200 Hz do porównania z charakterem pisków stockowych,
   - część 2/3: gama C5→C6 (523..1047 Hz) z krótkimi pauzami 35 ms wysyłanymi jako osobne komendy
     `freq_hz=0` (pokazuje, jak budować melodię z hosta przez `0x31` bez tablicy w firmware),
   - część 3/3: motyw otwierający *Für Elise* (Beethovena — melodia historyczna) i pauzy 40 ms,
     na końcu status `03` i napis `T:0Hz` na linii 3 LCD.
2. **`play_axelf_live.py`** — test wbudowanej tablicy i komendy `0x32`:
   - wgrywa `loader.bin` + `own_stack` (lub `--no-upload` dla już działającego stacka w RAM),
   - po autonomicznym odtworzeniu przy starcie sprawdza `cmd 7` (`status = 1`), pyta o liczbę
     segmentów przez `0x32 subcmd=1` (oczekuje `count = 46` i status `03`), po 1,5 s odpala całą
     melodię przez `0x32 subcmd=0` mierząc czas ściany `dt` na hoście i sprawdzając powrót
     `status = 3` oraz `next_marker = 0xFFFF` (bajty 2..3 statusu EP1 IN).
3. **`record_axelf_sequence.py`** — pełna sekwencja do nagrania wideo (zasilanie **Rigol DP832 CH2 12 V**):
   - odliczanie (domyślnie 6 s), wyłączenie kanału **CH2 OFF** (programator gaśnie), przerwa 4 s
     z logowaniem pomiaru prądu, ponowne włączenie **CH2 ON** i start fabrycznego bootu,
   - dostęp do Rigola przez **`/dev/usbtmc0` otwierane z `O_NONBLOCK`** — wymaga **zatrzymanego
     `rigol-overlay.service`** na Pi przez czas trwania skryptu (po skrypcie można przywrócić usługę),
   - czekanie na re-enumerację USB HS po starcie stocku; odbindownie `usbip-host` na Pi, jeśli
     system zdążył automatycznie załączyć usługę `usbip-host` (`usbip unbind -b <busid>`),
   - próba `set_configuration()` wykonywana jest **tylko przed wgraniem `loader.bin`** (na żywym
     fabrycznym firmware, które obsługuje EP0), a następnie `claim_interface(0)` w pętli retry,
   - wgranie `loader.bin` → `0x20200000` i `fw.bin` → `0x20000000` → autonomiczne granie Axel F.

### Ważne zasady operacyjne (znane z żywych testów D14/ISP1582)
- **`own_stack` nie obsługuje EP0 `set_configuration()` po swoim starcie** (celowo nie wywołuje
  `USB_Init()` i nie ma pełnej maszyny stanów konfiguracji USB — dziedziczy połączenie od `loader.bin`).
  Dlatego **nie wolno** podłączać go ponownie do jądra Linux na Pi z `set_config()` ani próbować
  wgrywać `loader.bin` na żywo bez zrzucenia zasilania po unbindzie `usbip-host`. Do ponownego
  wgrania z czystej karty używamy **cyklu zasilania CH2 OFF → ON** (4 s przerwy jest wystarczające).
- Podczas normalnej komunikacji z wgranym już `own_stack` używamy zwykłych zapisów/odczytów bulk
  na **EP1 OUT (`0x01`), EP1 IN (`0x81`) i EP2 (`0x02/0x82`)** bez wywoływania `set_configuration()`.
- Prąd zasilania SP611S po CH2 12 V wynosi typowo ~0,17 A (w czasie gry na brzęczyku obserwowano
  stabilną pracę programatora, bez spadków USB).

### Wyniki walidacji na sprzęcie (2026-12-24, SP611S, USB High-Speed)
- `test_buzzer_live.py`: cała sekwencja przeszła po USB ze statusem `03` na każdej komendzie `0x31`,
  `cmd 7` zwracało `01`; brzęczyk wyraźnie grał skalę C5–C6, interwały i motyw *Für Elise*.
- Kalibracja TC0 przez USB: potwierdzony błąd skali `1,991–1,992` (`4000 ms` → `2,0088 s`) przed
  poprawką i zgodność czasu/częstotliwości po zmianie `TC_RC = us*31/10`; słuchowa ocena użytkownika
  pozytywna („brzmi idealnie”).
- `play_axelf_live.py`: potwierdzone autonomiczne granie po wgraniu oraz powtórne odtworzenie z USB
  komendą `0x32` (`status = 3`, `extra = 0xFFFF`, `cmd 0x32 subcmd=1` → `46` segmentów); LCD wiersz 1–2
  z banerem bez zmian, wiersz 3 `Axel F: OK`.
- Nagranie wideo pełnego cyklu (`record_axelf_sequence.py`: CH2 OFF 4 s → CH2 ON → upload
  `loader.bin` + `fw.bin` → autonomiczna melodia) zostało wykonane i zaakceptowane przez użytkownika
  jako w pełni działające („jest OK”).
- Dodatkowa weryfikacja konwertera przed PR (2026-12-25): testy automatyczne na syntetycznym SMF 1
  (zachowanie tempa 120 BPM na ticku 0 przy późniejszej zmianie tempa, mapa tempa i `tick_to_ms`,
  running status, `note on` velocity 0, redukcja akordu do najwyższej nuty, pominięcie perkusji GM
  na kanale indeks 9 przez `--auto-lead`) oraz reprodukcja `axelf_data.cpp` z `2572.mid` 1:1.
