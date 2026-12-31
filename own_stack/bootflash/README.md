# Samodzielny obraz bootowy SP611S dla AT45DB161E (PL) · [EN](README.en.md)

Buduje **kompletny zastępczy flash bootowy** dla układu `AT45DB161E` (U8 na `SP6K MPU BOARD`,
16 Mbit SPI DataFlash, strony 528 B): ROM AT91SAM9G20 ładuje nasz własny Stage 1 z DataFlash
do wewnętrznego SRAM, a ten wczytuje nasz `own_stack` (Stage 2, z napisami LCD i melodią
Axel F) do SDRAM i uruchamia go — **bez potrzeby wgrywania `loader.bin` ani udziału PC**.

## Łańcuch boota

| Etap | Gdzie | Rozmiar | Co robi |
|---|---|---|---|
| ROM | wewn. ROM 64 KB | — | Czyta pierwsze 8 słów komendą DataFlash `0x0B`; wektor 6 pod `0x14` podaje rozmiar Stage 1 (<16 KiB); ładuje go do SRAM0, robi remap SRAM0 na `0x0` i skacze na `0x0` |
| Stage 1 | `stage1_vectors.S` + `stage1.cpp`, linkowany @ `0x0` | 1088 B | **wczesne wyciszenie buzerka** (`silence_buzzer_early`: zapis `7` do `0x30040000` jako pierwsza instrukcja, przed initem PLL), PMC/PLL (MCK ≈ 99,2 MHz), SDRAM (2× W9825G6KH-6), SPI0 na `PA0..PA3`/NPCS0, kontrola JEDEC (`1F 26`), potem odczyt Stage 2 komendą `0x0B` z adresu packed `0x2000` (strona 8) do SDRAM `0x20000000` i skok tam |
| Stage 2 | `../fw` z `-DBOOTFLASH_STANDALONE -DSPI_ENABLE_WRITE`, linkowany @ `0x20000000` | 18 375 B | `LowLevelInit`, MMU, timingu SMC CS0/CS2, inicjalizacja ISP1582 (D14) na zimno, napisy LCD 20×4, melodia Axel F i pętla komend USB (`0x30`/`0x31`/`0x32` itd.) |

### Układ pełnego obrazu (`SP611S_OWN_BOOTFLASH_528.BIN`, 2 162 688 B)
- `0x0000..0x107F` (strony 0–7): Stage 1 + wypełnienie `0xFF`; wektor 6 (`0x14`) = `1088` (`0x440`).
- `0x1080..0x5846` (strony 8–42): Stage 2 (`18 375` B; zapis in-circuit strony `0..42`).
- reszta: `0xFF` (skasowany DataFlash). Rejestr OTP Security Register **nie jest** uwzględniony.

## Co widać po włączeniu zasilania
- Wiersz 1 LCD: `Hacked by RafalB82`
- Wiersz 2 LCD: `own_stack SP611S`
- Wiersz 3 LCD: `Axel F: playing...` → `Axel F: OK` (46 segmentów, 7 113 ms, 220–587 Hz na `SPK1` przez `0x30040000` bit `0x08` + TC0)
- Wiersz 4 LCD: `BOOT: SPI FLASH` (albo `USB ID ERROR!` przy błędzie identyfikacji ISP1582)

## Budowanie
```bash
make -C own_stack/bootflash
```
Wynik: `out/own_bootflash/SP611S_OWN_BOOTFLASH_528.BIN` (SHA-256
`828ef43936eac2e91a19f99cea739d0ecfbdde07dfb69e1ce63f24f5082a9ff2`).
Domyślny obraz wgrywany po USB (`own_stack/fw/fw.bin`) pozostaje bez zmian (bez flagi
`-DBOOTFLASH_STANDALONE`, bajt w bajt identyczny jak po PR #7: `7f978578…130b`).

## Zapisywanie programatorem XGecu T48
1. Wybrać układ **`AT45DB161E[Page528]@SOIC8`**, zasilanie **3,3 V**.
2. Wczytać `out/own_bootflash/SP611S_OWN_BOOTFLASH_528.BIN` (2 162 688 B).
3. **Nie programować rejestru OTP Security Register** (64 B jednorazowego zapisu użytkownika,
   obecnie `0xFF`; 64 B fabrycznego UID jest tylko do odczytu).
4. Program + Verify, zamontować U8 na `SP6K MPU BOARD` i zrobić cykl zasilania (Rigol CH2 12 V / 1 A).

## Zapis in-circuit (alternatywa dla T48)

`tools/program_bootflash.py` zapisuje obraz przez USB z `own_stack` z obsługą
zapisu uruchomionego w SDRAM. Buduje się go osobnym celem, dzięki czemu domyślny
`own_stack/fw/fw.bin` pozostaje tylko do odczytu i bez zmian:

```bash
make -C own_stack/fw fw_write.bin
sudo env PYTHONPATH=/tmp/sp611probe/pylib python3 tools/program_bootflash.py \
  --root /tmp/sp611probe \
  --fw own_stack/fw/fw_write.bin \
  --image out/own_bootflash/SP611S_OWN_BOOTFLASH_528.BIN \
  --stock /home/rafal/xeltek_dumps/AT45DB161_sp611s_bootflash.bin
```

Skrypt najpierw sonduje `cmd 0x30` subcmd 2 (strona poza zakresem), żeby odrzucić
firmware tylko do odczytu, następnie sprawdza JEDEC `1F 26`, status (gotowy,
niezabezpieczony, tryb 528 B), opcjonalnie porównuje strony stockowe i zapisuje
najpierw strony Stage 2, potem Stage 1. Każda strona jest odczytywana ponownie
komendą `0xD2`, a końcowy SHA-256 obejmuje wszystkie zapisane strony. Programowane
są tylko strony zawierające dane obrazu (`0..n_pages-1`); pozostałe strony pozostają
bez zmian.

### Aktualizacja uruchomionego obrazu samodzielnego bez T48 (po USB)

Stage 2 tego obrazu jest zbudowany z `SPI_ENABLE_WRITE` (`cmd 0x30` subcmd 2).
Jeśli wystartuje i jego USB działa poprawnie, kolejne obrazy można zapisywać
**bezpośrednio do działającego Stage 2 przez USB** (bez uploadu `loader.bin` i bez
pre-checku stocka, bo strony nie są już stockowe; flaga `--force`):

```bash
sudo env PYTHONPATH=/tmp/sp611probe/pylib python3 tools/program_bootflash.py \
  --no-boot --force --root /tmp/sp611probe \
  --fw own_stack/fw/fw_write.bin \
  --image /sciezka/do/kolejnego_SP611S_OWN_BOOTFLASH_528.BIN
```
Jeśli któraś kolejna wersja całkowicie zepsuje USB, odzyskanie ponownie przez T48
(stock albo od razu nowy obraz w U8).

## Stan i ostrzeżenie o odzyskiwaniu
- **Zweryfikowany na żywym sprzęcie (SP611S, 2026-12-31):**
  - **USB** — czysta enumeracja High-Speed (deskryptor 60 B, bez `-61`/`-71`); `cmd 7` i sonda write-capable działają,
  - **LCD** — kreślenie poprawne (`Hacked by RafalB82` / `own_stack SP611S` / status Axel F),
  - **dźwięk** — melodia Axel F odtwarzana w całości,
  - **zapis/self-update** — nowe obrazy wgrane in-circuit po USB bez T48
    (`program_bootflash.py --no-boot --force`, `FINAL VERIFY OK`).
  - Potwierdzone też: powtarzalny SHA-256, format wektorów, rozmiar Stage 1 < 16 KiB,
    mapowanie JEDEC/adresu packed, brak regresji w `own_stack/fw/fw.bin`.
- Jeśli obraz nie zbootuje albo USB nie wylicytuje, ROM **nie przejdzie do SAM-BA**
  (znajdzie poprawny obraz w DataFlash) — odzyskiwanie wymaga wymazania lub przepisania
  U8 zewnętrznie w T48 (wylutowanie / adapter SOIC-8). Przed zapisem zachować kopię
  oryginalnego zrzutu stockowego.
