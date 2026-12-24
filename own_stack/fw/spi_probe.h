/* Read-only SPI0 flash probe for SP611S (own_stack).
 * Passive register snapshot + generic SPI read transaction with open-drain CS.
 * No flash erase/program/write-enable opcodes are ever generated here.
 */
#pragma once

#include "common.h"

struct SpiProbeParams {
    BYTE cs_port;    /* 0=PIOA, 1=PIOB, 2=PIOC, 0xFF=leave CS untouched */
    BYTE cs_pin;     /* 0..31 */
    BYTE scbr;       /* SPI baud divider MCK/SCBR (0 -> 32) */
    BYTE spi_mode;   /* 0..3 (0: CPOL=0 NCPHA=1; 3: CPOL=1 NCPHA=1) */
    DWORD n_read;    /* bytes to clock out from flash (<= 65535) */
};

/* Fills up to max_words 32-bit words with passive peripheral/PIO state.
 * Returns number of words written. Touches NO pin registers that write. */
int spi_probe_snapshot(DWORD *out_words, int max_words);

/* Runs a read-only SPI0 exchange (prefix write + dummy clock read) with
 * open-drain CS. Returns 0 on success, or negative error code on abort
 * (in which case no SPI clocking after the failing safety check occurred). */
int spi_probe_xfer(const SpiProbeParams *p, const BYTE *prefix, DWORD n_prefix, BYTE *dst);
