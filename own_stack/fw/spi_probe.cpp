/* Read-only SPI0 flash probe for SP611S. See spi_probe.h for safety rules. */
#include "spi_probe.h"
#include "main.h"
#include "USB.h"
#include "kernel.h"

static AT91PS_PIO pio_from_index(BYTE port)
{
    switch (port) {
        case 0: return AT91C_BASE_PIOA;
        case 1: return AT91C_BASE_PIOB;
        case 2: return AT91C_BASE_PIOC;
        default: return (AT91PS_PIO)0;
    }
}

/* Pins that must NEVER be grabbed as a bit-banged/GPIO chip select on SP611S
 * because their role is already verified from live tests and firmware RE. */
static bool cs_pin_is_protected(BYTE cs_port, BYTE cs_pin)
{
    if (cs_port == 0) {
        if (cs_pin == 7 || cs_pin == 13 || cs_pin == 14) return true;          /* XIL CCLK/PROGRAM/DONE */
        if (cs_pin == 16 || cs_pin == 17 || cs_pin == 18) return true;         /* LCD E/RW/RS */
    } else if (cs_port == 1) {
        if (cs_pin == 6 || cs_pin == 25 || cs_pin == 14 || cs_pin == 15) return true; /* XIL DIN, LCD D7, DBGU */
    } else if (cs_port == 2) {
        if (cs_pin == 11) return true;                                        /* CS2 (NCS2) bus */
    }
    return false;
}

static void cs_release_open_drain(AT91PS_PIO pio, DWORD mask)
{
    /* Open-drain release: never drive logic high. Disable output so the pin
     * is pulled high only by internal pull-up + board pull-up resistor. */
    pio->PIO_IDR = mask;
    pio->PIO_CODR = mask;
    pio->PIO_ODR = mask;
    pio->PIO_MDDR = mask;
    pio->PIO_PPUER = mask;
    pio->PIO_PER = mask;
}

static void cs_assert_low(AT91PS_PIO pio, DWORD mask)
{
    pio->PIO_CODR = mask;   /* latch 0 BEFORE enabling output */
    pio->PIO_OER = mask;
}

int spi_probe_snapshot(DWORD *out, int max_words)
{
    int n = 0;
    #define PUT(x) do { if (n < max_words) out[n++] = (DWORD)(x); } while (0)

    PUT(0x31505346u); /* magic 'FPS1' little-endian bytes 'F','P','S','1' -> 0x31535046? use ASCII below */
    out[0] = ('F') | ('P' << 8) | ('S' << 16) | ('1' << 24); /* b'FPS1' */
    PUT(0); /* placeholder word count */
    PUT(AT91C_BASE_PMC->PMC_PCSR);
    PUT(AT91C_BASE_PMC->PMC_MCKR);
    PUT(AT91C_BASE_PMC->PMC_PLLAR);
    PUT(AT91C_BASE_PMC->PMC_SR);
    PUT(AT91C_BASE_MATRIX->MATRIX_MRCR);

    AT91PS_PIO ports[3] = { AT91C_BASE_PIOA, AT91C_BASE_PIOB, AT91C_BASE_PIOC };
    for (int i = 0; i < 3; i++) {
        AT91PS_PIO p = ports[i];
        PUT(p->PIO_PSR);     /* 1 = PIO, 0 = peripheral */
        PUT(p->PIO_ABSR);    /* 0 = Periph A, 1 = Periph B */
        PUT(p->PIO_OSR);     /* 1 = output */
        PUT(p->PIO_PDSR);    /* actual pin level */
        PUT(p->PIO_ODSR);    /* output latch value */
        PUT(p->PIO_MDSR);    /* multi-driver status */
        PUT(p->PIO_IMR);     /* interrupt mask */
        PUT(p->PIO_PPUSR);   /* pull-up status */
    }

    /* SPI register snapshots (read-only). Guard with PCSR clock bit to be safe;
     * reading SPI_SR only clears RDRF, no transfer is triggered. */
    if (AT91C_BASE_PMC->PMC_PCSR & (1u << AT91C_ID_SPI0)) {
        PUT(1); /* SPI0 clock enabled marker */
        PUT(AT91C_BASE_SPI0->SPI_MR);
        PUT(AT91C_BASE_SPI0->SPI_SR);
        for (int i = 0; i < 4; i++) PUT(AT91C_BASE_SPI0->SPI_CSR[i]);
    } else {
        PUT(0);
        for (int i = 0; i < 6; i++) PUT(0);
    }

    if (AT91C_BASE_PMC->PMC_PCSR & (1u << AT91C_ID_SPI1)) {
        PUT(1);
        PUT(AT91C_BASE_SPI1->SPI_MR);
        PUT(AT91C_BASE_SPI1->SPI_SR);
        for (int i = 0; i < 4; i++) PUT(AT91C_BASE_SPI1->SPI_CSR[i]);
    } else {
        PUT(0);
        for (int i = 0; i < 6; i++) PUT(0);
    }

    /* EBI / SMC chip-select configuration registers (read-only) */
    volatile DWORD *smc = (volatile DWORD *)0xFFFFEC00u; /* SMC CS0/CS1 setup/timing area */
    for (int i = 0; i < 32; i++) PUT(smc[i]);

    PUT(0x444F4E45u); /* 'END' marker tail */
    if (n > max_words) n = max_words;
    if (n > 1) out[1] = (DWORD)n;
    #undef PUT
    return n;
}

static BYTE spi_exchange_byte(AT91PS_SPI spi, BYTE tx, int *ok)
{
    DWORD guard = 500000u;
    while (!(spi->SPI_SR & AT91C_SPI_TDRE)) {
        if (--guard == 0) { *ok = 0; return 0xFF; }
    }
    spi->SPI_TDR = (DWORD)tx;
    guard = 500000u;
    while (!(spi->SPI_SR & AT91C_SPI_RDRF)) {
        if (--guard == 0) { *ok = 0; return 0xFF; }
    }
    return (BYTE)(spi->SPI_RDR & 0xFFu);
}

int spi_probe_xfer(const SpiProbeParams *p, const BYTE *prefix, DWORD n_prefix, BYTE *dst)
{
    if (p->cs_port != 0xFF) {
        AT91PS_PIO cs_pio = pio_from_index(p->cs_port);
        if (!cs_pio || p->cs_pin > 31) return -1; /* invalid CS port/pin */
        if (cs_pin_is_protected(p->cs_port, p->cs_pin)) return -6; /* protected pin */
    }
    if (p->n_read > 65535u) return -8;

    /* Make sure PIO and SPI0 peripheral clocks are enabled. */
    AT91C_BASE_PMC->PMC_PCER = (1u << AT91C_ID_PIOA) | (1u << AT91C_ID_PIOB) | (1u << AT91C_ID_PIOC);
    AT91C_BASE_PMC->PMC_PCER = (1u << AT91C_ID_SPI0);
    WaitByTimerMks(5);

    AT91PS_PIO cs_pio = pio_from_index(p->cs_port);
    DWORD cs_mask = (p->cs_port != 0xFF) ? (1u << p->cs_pin) : 0u;

    if (cs_pio) {
        cs_release_open_drain(cs_pio, cs_mask);
        WaitByTimerMks(10);
        if (!(cs_pio->PIO_PDSR & cs_mask)) {
            cs_release_open_drain(cs_pio, cs_mask);
            return -7; /* CS held low externally / pin shorted to GND: do NOT clock SPI */
        }
    }

    /* Configure SPI0 pins on fixed hardware balls PA0 (MISO), PA1 (MOSI), PA2 (SPCK),
     * Periph A. CS is driven manually via GPIO open-drain, NOT hardware NPCS. */
    AT91C_BASE_PIOA->PIO_IDR = 0x7u;
    AT91C_BASE_PIOA->PIO_ABSR &= ~0x7u;
    AT91C_BASE_PIOA->PIO_PDR = 0x7u;
    AT91C_BASE_PIOA->PIO_PPUER = 0x3u; /* pull-ups on MISO + MOSI */

    AT91PS_SPI spi = AT91C_BASE_SPI0;
    spi->SPI_CR = AT91C_SPI_SPIDIS;
    spi->SPI_CR = AT91C_SPI_SWRST;
    spi->SPI_CR = AT91C_SPI_SPIDIS;

    BYTE mode = p->spi_mode & 3u;
    BYTE cpol = (mode & 2u) ? 1 : 0;
    BYTE ncpha = (mode & 1u) ? 0 : 1; /* AT91 mode0: CPOL=0, NCPHA=1 */
    DWORD scbr = p->scbr ? p->scbr : 32u;

    spi->SPI_MR = AT91C_SPI_MSTR | AT91C_SPI_MODFDIS | AT91C_SPI_PS_FIXED; /* PCS=0 -> CSR[0] */
    spi->SPI_CSR[0] = (cpol ? AT91C_SPI_CPOL : 0u) |
                      (ncpha ? AT91C_SPI_NCPHA : 0u) |
                      (scbr << 8) |
                      AT91C_SPI_BITS_8 |
                      (1u << 24); /* DLYBCT=1 clock period gap between bytes */
    spi->SPI_IDR = 0xFFFFFFFFu;
    spi->SPI_CR = AT91C_SPI_SPIEN;
    WaitByTimerMks(5);

    /* Drain any stale RDRF before starting the transaction. */
    while (spi->SPI_SR & AT91C_SPI_RDRF) { (void)spi->SPI_RDR; }

    if (cs_pio) {
        cs_assert_low(cs_pio, cs_mask);
        WaitByTimerMks(3); /* CS setup before first clock */
    }

    int ok = 1;
    for (DWORD i = 0; i < n_prefix && ok; i++) {
        (void)spi_exchange_byte(spi, prefix[i], &ok);
    }
    for (DWORD i = 0; i < p->n_read && ok; i++) {
        dst[i] = spi_exchange_byte(spi, 0xFFu, &ok);
    }

    WaitByTimerMks(1);
    if (cs_pio) {
        cs_release_open_drain(cs_pio, cs_mask); /* release CS to pull-up */
        WaitByTimerMks(2);
    }

    spi->SPI_CR = AT91C_SPI_SPIDIS;
    return ok ? 0 : -9; /* -9: SPI FIFO timeout */
}
