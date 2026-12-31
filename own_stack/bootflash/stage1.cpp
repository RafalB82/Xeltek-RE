/* SP611S standalone Stage 1 bootloader for AT45DB161E (DataFlash, 528 B pages).
 *
 * Loaded by the AT91SAM9G20 internal boot ROM from DataFlash offset 0x0000 into
 * internal SRAM0 (vector 6 at 0x14 holds the image size, < 16 KiB).  Configures
 * clocks, SDRAM and SPI0, then copies our own_stack Stage 2 (linked at
 * 0x20000000) from DataFlash logical offset 0x1080 (page 8, packed address
 * 0x2000) into SDRAM and jumps to it.
 *
 * Hardware constants (PLL, SDRAM, SPI0, DataFlash 0x9F/0x0B sequence) were
 * verified against the SP611S resident Stage 1 and our live SPI0 readback.
 * No vendor binary is embedded here.
 */
#include "common.h"

#ifndef STAGE2_SIZE
#error "STAGE2_SIZE must be defined by the build script (bytes of Stage 2 image)"
#endif

#define STAGE2_SDRAM_ADDR   0x20000000u
#define STAGE2_FLASH_PACKED 0x00002000u  /* page 8 * 0x400, byte offset 0 */
#define STAGE2_ALIGNED_SIZE ((STAGE2_SIZE + 3u) & ~3u)

static inline void spi_put(BYTE b)
{
    AT91PS_SPI spi = AT91C_BASE_SPI0;
    while (!(spi->SPI_SR & AT91C_SPI_TDRE)) { }
    spi->SPI_TDR = b;
    /* Every TDR write clocks one byte into RDR; drain RDRF before the next
     * byte, matching stock S1_SPI0_Xfer. Otherwise the following spi_get()
     * reads a stale prefix byte and shifts JEDEC/payload data by one byte. */
    while (!(spi->SPI_SR & AT91C_SPI_RDRF)) { }
    (void)spi->SPI_RDR;
}

static inline BYTE spi_get(void)
{
    AT91PS_SPI spi = AT91C_BASE_SPI0;
    /* AT91 SPI clocks one byte per TDR write; a read transaction must write
     * a dummy byte to TDR before waiting for RDRF. */
    while (!(spi->SPI_SR & AT91C_SPI_TDRE)) { }
    spi->SPI_TDR = 0xFFu;
    while (!(spi->SPI_SR & AT91C_SPI_RDRF)) { }
    return (BYTE)(spi->SPI_RDR & 0xFFu);
}

/* Assert CS via hardware NPCS0: SPI_MR PCS=0b1110 selects NPCS0.
 * Each run is framed by SPI_CR LASTXFER (bit 24). */
static void df_command(const BYTE *prefix, DWORD n_prefix,
                       BYTE *dst, DWORD n_read)
{
    AT91PS_SPI spi = AT91C_BASE_SPI0;
    spi->SPI_CR = AT91C_SPI_SPIEN;
    for (DWORD i = 0; i < n_prefix; i++)
        spi_put(prefix[i]);
    for (DWORD i = 0; i < n_read; i++)
        dst[i] = spi_get();
    spi->SPI_CR = AT91C_SPI_LASTXFER | AT91C_SPI_SPIEN;
}

static void init_clocks(void)
{
    AT91PS_PMC pmc = AT91C_BASE_PMC;
    pmc->PMC_MOR = 0x4001u;
    while (!(pmc->PMC_SR & AT91C_PMC_MOSCS)) { }

    pmc->PMC_PLLAR = 0x202A3F01u;
    while (!(pmc->PMC_SR & AT91C_PMC_LOCKA)) { }

    while (!(pmc->PMC_SR & AT91C_PMC_MCKRDY)) { }
    pmc->PMC_MCKR = 0x205u;
    while (!(pmc->PMC_SR & AT91C_PMC_MCKRDY)) { }
    pmc->PMC_MCKR = 0x206u;
    while (!(pmc->PMC_SR & AT91C_PMC_MCKRDY)) { }

    /* Disable watchdog and mask all AIC interrupts while Stage 1 runs. */
    AT91C_BASE_WDTC->WDTC_WDMR = AT91C_WDTC_WDDIS;
    AT91C_BASE_AIC->AIC_IDCR = 0xFFFFFFFFu;

    /* PIOA/B/C, SPI0, TC0, SDRAMC/EBI clocks. */
    pmc->PMC_PCER = (1u << AT91C_ID_PIOA) | (1u << AT91C_ID_PIOB) |
                    (1u << AT91C_ID_PIOC) | (1u << AT91C_ID_SPI0) |
                    (1u << AT91C_ID_TC0);
}

static void init_sdram(void)
{
    /* PINS_SDRAM = PIOC bits 31:16, Periph A (2x W9825G6KH-6 = 64 MB). */
    AT91C_BASE_PIOC->PIO_PDR = 0xFFFF0000u;
    AT91C_BASE_PIOC->PIO_ABSR &= ~0xFFFF0000u;

    AT91C_BASE_MATRIX->MATRIX_EBI |= AT91C_MATRIX_CS1A_SDRAMC;

    volatile DWORD *sdram = (DWORD *)AT91C_EBI_SDRAM;
    AT91C_BASE_SDRAMC->SDRAMC_CR =
        AT91C_SDRAMC_NC_9 |
        AT91C_SDRAMC_NR_13 |
        AT91C_SDRAMC_CAS_3 |
        AT91C_SDRAMC_NB_4_BANKS |
        AT91C_SDRAMC_DBW_32_BITS |
        AT91C_SDRAMC_TWR_3 |
        AT91C_SDRAMC_TRC_8 |
        AT91C_SDRAMC_TRP_3 |
        AT91C_SDRAMC_TRCD_3 |
        AT91C_SDRAMC_TRAS_6 |
        AT91C_SDRAMC_TXSR_9;

    for (volatile int i = 0; i < 1000; i++) { }
    AT91C_BASE_SDRAMC->SDRAMC_MR = AT91C_SDRAMC_MODE_NOP_CMD;
    sdram[0] = 0;
    AT91C_BASE_SDRAMC->SDRAMC_MR = AT91C_SDRAMC_MODE_PRCGALL_CMD;
    sdram[0] = 0;
    for (volatile int i = 0; i < 10000; i++) { }
    AT91C_BASE_SDRAMC->SDRAMC_MR = AT91C_SDRAMC_MODE_RFSH_CMD;
    for (int i = 1; i <= 8; i++) sdram[i] = (DWORD)i;
    AT91C_BASE_SDRAMC->SDRAMC_MR = AT91C_SDRAMC_MODE_LMR_CMD;
    sdram[9] = 0xCAFEDEDEu;
    AT91C_BASE_SDRAMC->SDRAMC_TR = 0x2B5u;
    AT91C_BASE_SDRAMC->SDRAMC_MR = AT91C_SDRAMC_MODE_NORMAL_CMD;
    sdram[0] = 0;
}

static void init_spi0(void)
{
    /* PA0 MISO, PA1 MOSI, PA2 SPCK, PA3 NPCS0 — all four as Periph A,
     * matching stock Stage 1 S1_SPI0_Init (4-pin descriptor at flash 0xE08).
     * PA3 MUST be assigned to hardware NPCS0, otherwise SPI_MR PCS=0b1110
     * never asserts DataFlash CS and the JEDEC read hangs forever. */
    AT91C_BASE_PIOA->PIO_IDR = 0x0Fu;
    AT91C_BASE_PIOA->PIO_PPUER = 0x01u;
    AT91C_BASE_PIOA->PIO_ABSR &= ~0x0Fu;
    AT91C_BASE_PIOA->PIO_PDR = 0x0Fu;

    AT91PS_SPI spi = AT91C_BASE_SPI0;
    spi->SPI_CR = 0x80u;                 /* SPIDIS */
    spi->SPI_MR = 0x000E0011u;           /* NPCS0, master (stock Stage 1 value) */
    spi->SPI_CSR[0] = 0x0119630Au;       /* SPI mode 0, verified stock value */
    spi->SPI_CR = 0x01u;                 /* SPIEN */
}

#ifdef DIAG_BEEPS
/* Diagnostic beeps on 0x30040000 bit 3 (same latch as stock buzzer).
 * Requires SMC CS2 timing to be set first (done in init_smc()). */
#define BUZZER_PORT (*(volatile WORD *)0x30040000u)

static void beep_pulses(int n)
{
    for (int k = 0; k < n; k++) {
        BUZZER_PORT = 0x09u;             /* LED bit0 + buzzer bit3 */
        for (volatile int i = 0; i < 40000; i++) { }
        BUZZER_PORT = 0x01u;
        for (volatile int i = 0; i < 60000; i++) { }
    }
    for (volatile int i = 0; i < 150000; i++) { }
}
#endif

static void init_smc(void)
{
    /* Route EBI control pins PC11/PC13 to peripheral A before touching CS2
     * (same pins configured by stock Stage 1 / Stage 2 LowLevelInit). */
    AT91C_BASE_PIOC->PIO_PDR = (1u << 11) | (1u << 13);
    AT91C_BASE_PIOC->PIO_ABSR &= ~((1u << 11) | (1u << 13));
    AT91C_BASE_PIOC->PIO_PPUER |= (1u << 13);

    /* Stock SP611S Stage 1 SMC CS0 (ISP1582) and CS2 (LCD/DAC/AE81) timings,
     * verified from resident flash offset 0x488. */
    volatile DWORD *smc = (volatile DWORD *)0xFFFFEC00u;
    smc[0] = 0x00070007u; smc[1] = 0x11081108u;
    smc[2] = 0x00200020u; smc[3] = 0x00011003u;
    smc[8] = 0x00070007u; smc[9] = 0x11081108u;
    smc[10] = 0x00200020u; smc[11] = 0x00011003u;
}

/* Silence the power-on boot squeak as early as possible.  The AE81 MPU
 * board-logic chip powers up with the piezo bit 0x08 of 0x30040000 asserted
 * (active-high) and keeps the buzzer screaming from power-on until this
 * write clears it.  Doing it here — before the redundant PLL/oscillator
 * re-init — removes the Stage 1 clock-reset latency from the squeak; the
 * ROM DataFlash boot and the AE81 power-up time remain (not firmware
 * controllable). */
static void silence_buzzer_early(void)
{
    /* PIOC clock must be on to switch PC11 (NCS2) / PC13 (NWAIT) peripherals. */
    AT91C_BASE_PMC->PMC_PCER = (1u << AT91C_ID_PIOC);
    AT91C_BASE_PIOC->PIO_PDR = (1u << 11) | (1u << 13);
    AT91C_BASE_PIOC->PIO_ABSR &= ~((1u << 11) | (1u << 13));
    AT91C_BASE_PIOC->PIO_PPUER |= (1u << 13);
    /* CS2 timing so the latch write completes cleanly even on slow MCK. */
    volatile DWORD *smc = (volatile DWORD *)0xFFFFEC00u;
    smc[8]  = 0x00070007u; smc[9]  = 0x11081108u;
    smc[10] = 0x00200020u; smc[11] = 0x00011003u;
    /* Buzzer off (bit 0x08 clear); LEDs as stock Stage 1 does (7). */
    *(volatile WORD *)0x30040000u = 7u;
}

extern "C" void stage1_main(void)
{
    silence_buzzer_early();
    init_clocks();
    init_smc();

    /* Belt-and-suspenders: stock Stage 1 mirrors this write after SMC init
     * (offset 0x8C0); idempotent with the early write above. */
    *(volatile WORD *)0x30040000u = 7u;

    init_sdram();
    init_spi0();
#ifdef DIAG_BEEPS
    beep_pulses(1);   /* clocks + SDRAM + SPI0 OK */
#endif

    /* Sanity check: AT45DB161(JEDEC 1F 26) on NPCS0. */
    BYTE jedec[4] = {0, 0, 0, 0};
    const BYTE cmd_id[1] = {0x9Fu};
    df_command(cmd_id, 1, jedec, 4);
    if (jedec[0] != 0x1Fu || jedec[1] != 0x26u) {
#ifdef DIAG_BEEPS
        beep_pulses(9);  /* JEDEC failure */
#endif
        for (;;) { }  /* wrong boot flash — do not execute SDRAM garbage */
    }
#ifdef DIAG_BEEPS
    beep_pulses(2);   /* JEDEC OK */
#endif

    /* Continuous Array Read (0x0B): 3-byte packed address + 1 dummy byte.
     * Packed address = page * 0x400 + byte_in_page; page 8 = 0x2000. */
    BYTE cmd_read[5] = {
        0x0Bu,
        (BYTE)((STAGE2_FLASH_PACKED >> 16) & 0xFFu),
        (BYTE)((STAGE2_FLASH_PACKED >> 8)  & 0xFFu),
        (BYTE)(STAGE2_FLASH_PACKED & 0xFFu),
        0x00u
    };
    BYTE *dst = (BYTE *)STAGE2_SDRAM_ADDR;
    df_command(cmd_read, 5, dst, STAGE2_ALIGNED_SIZE);
#ifdef DIAG_BEEPS
    beep_pulses(3);   /* Stage 2 copied into SDRAM */
#endif

    /* Release SPI0 / DataFlash before handing over to Stage 2. */
    AT91C_BASE_SPI0->SPI_CR = 0x80u;
    AT91C_BASE_PMC->PMC_PCDR = (1u << AT91C_ID_SPI0);

    typedef void (*entry_t)(void);
    entry_t entry = (entry_t)STAGE2_SDRAM_ADDR;
    entry();
    for (;;) { }
}
