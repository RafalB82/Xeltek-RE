#include "common.h"
#include "main.h"
#include "USB.h"
#include "kernel.h"
#include "D14.h"
#include "usb_init.h"
#include "melody_data.h"

#ifdef BOOTFLASH_STANDALONE
/* Cold-boot ISP1582 (D14) control handling without FIQ: service bus reset,
 * VBUS SoftConnect and EP0 SETUP requests while our main loop polls EP1RX.
 * Only compiled for the standalone AT45DB161E boot-flash image.
 *
 * D14 bits consumed here mirror stock USB_ISR mask 0x3FDB9 but leave EP1RX
 * (bit 12) and EP2RX (bit 14) untouched in hardware: proto.cpp polls those
 * bits directly via ep1_receive()/ep2_receive_*(), so clearing them here
 * would silently drop an incoming USB command.  EP0RX/EP0TX and TX bits are
 * accumulated/cleared here like stock so control transfer state stays sane. */
#define BOOTFLASH_USB_INT_MASK \
    (0x3FDB9u & ~((1u << 12) | (1u << 14)))

static BYTE _bootflash_usb_ready = 0;
static BYTE _bootflash_usb_in_poll = 0;

static void bootflash_usb_poll(void)
{
    if (!_bootflash_usb_ready || _bootflash_usb_in_poll) return;
    _bootflash_usb_in_poll = 1;
    D14_Cntrl_Reg.D14_UNLOCK_DEVICE = 0xAA37u;

    DWORD pending = D14_Cntrl_Reg.D14_INT.VALUE & BOOTFLASH_USB_INT_MASK;
    if (pending) {
        D14_Cntrl_Reg.D14_INT.VALUE = pending;  /* ISP1582 clears INT bits by writing 1 */
        _USB_Int_Flag.VALUE |= pending;
    }

    if (_USB_Int_Flag.BITS.BRESET) {
        _USB_Int_Flag.BITS.BRESET = 0;
        _USB_Kernel_Flag.VALUE |= 0x4000u;  /* Bus_Reset flag (USB_ISR parity) */
        if (_USB_Int_Flag.BITS.HS_STAT) {
            _USB_Int_Flag.BITS.HS_STAT = 0;
            _USB_Kernel_Flag.VALUE &= 0xFF7FFFFFu;  /* HS_FS_State=0: HIGH_SPEED */
        } else {
            _USB_Kernel_Flag.VALUE |= 0x00800000u;  /* HS_FS_State=1: FULL_SPEED */
        }
        USB_INTs_Setup();
    } else if (_USB_Int_Flag.BITS.VBUS) {
        _USB_Int_Flag.BITS.VBUS = 0;
        D14_Cntrl_Reg.D14_MODE.BITS.SOFTCT = 1;
    }

    /* Service control requests/flags even if they were latched into
     * _USB_Int_Flag by the wait loops rather than read from D14 here. */
    if (_USB_Int_Flag.BITS.EP0SETUP || _USB_Int_Flag.BITS.SUSP ||
        _USB_Int_Flag.BITS.RESUME || _USB_Int_Flag.BITS.HS_STAT) {
        USB_Debug_Mode();
    }
    _bootflash_usb_in_poll = 0;
}
#endif

BYTE _isAdapterError = 0;
BYTE _isInProgProc = 0;
WORD _usb_Buf_EP1TX[32];

/* Pins used by the stock LowLevelInit and by the Xilinx bit-bang loader. */
const Pin _PC11      = { (1u << 11),                     AT91C_BASE_PIOC, AT91C_ID_PIOC, PIO_PERIPH_A, PIO_DEFAULT };
const Pin _PC13      = { (1u << 13),                     AT91C_BASE_PIOC, AT91C_ID_PIOC, PIO_PERIPH_A, PIO_PULLUP  };
const Pin _PB14_15   = { (1u << 14) | (1u << 15),         AT91C_BASE_PIOB, AT91C_ID_PIOB, PIO_PERIPH_A, PIO_DEFAULT };

__noreturn
void defaultFiqHandler(void)
{
    while (1) { }
}

__noreturn
void defaultIrqHandler(void)
{
    while (1) { }
}

extern "C" {

void ISR_Setup(BYTE id, DWORD smr, DWORD fn)
{
    AT91C_BASE_AIC->AIC_IDCR = (DWORD)1 << id;
    AT91C_BASE_AIC->AIC_SMR[id] = smr;
    AT91C_BASE_AIC->AIC_SVR[id] = fn;
    AT91C_BASE_AIC->AIC_ICCR = (DWORD)1 << id;
}

void ISR_Enable(BYTE id)
{
    /* We deliberately poll the D14 USB controller from the main loop
     * instead of taking FIQ, so we never arm the FIQ input here. */
    (void)id;
}

void DBGU_Init(int mr, int baud, unsigned int mck)
{
    AT91C_BASE_DBGU->DBGU_CR = 12;
    AT91C_BASE_DBGU->DBGU_IDR = 0xFFFFFFFF;
    AT91C_BASE_DBGU->DBGU_BRGR = mck / (16u * (unsigned)baud);
    AT91C_BASE_DBGU->DBGU_MR = mr;
    AT91C_BASE_DBGU->DBGU_PTCR = 514;
    AT91C_BASE_DBGU->DBGU_CR = 80;
}

/* Hardware microsecond delay on Timer Counter 0 (TC0, 0xFFFA0000), based on
 * SP611S resident firmware WaitByTimerMks @ VA 0x20000B40 (flash offset 0x1BC0).
 * Stock sequence uses TC_CMR=0x4002 (TCCLKS=2 = MCK/32) and TC_RC=(us*31)/20,
 * which assumes 1.55 timer ticks/us. On this SP611S board TC0 actually clocks at
 * ~3.1 MHz (MCK ~99.2 MHz), verified by live USB wall-clock timing. */
extern "C" void WaitByTimerMks(int us)
{
    if (us <= 0) return;
#ifdef BOOTFLASH_STANDALONE
    /* Service USB control requests (enumeration, bus reset, EP0 SETUP) during
     * all delay loops, including piezo half-periods.  The reentrancy guard in
     * bootflash_usb_poll() allows USB_Setup() to call WaitByTimerMks(1). */
    bootflash_usb_poll();
#endif
    AT91C_BASE_PMC->PMC_PCER = (1u << AT91C_ID_TC0);
    AT91PS_TC tc = AT91C_BASE_TC0;
    tc->TC_CCR = AT91C_TC_CLKDIS;       /* 2 */
    tc->TC_IDR = 0xFFFFFFFFu;           /* disable TC interrupts */
    (void)tc->TC_SR;                    /* read status (stock sequence) */
    tc->TC_CMR = 0x4002u;               /* stock timer mode value */
    /* Tick clock of TC0 on this board (MCK/32 = 3.1 MHz) is 3.1 ticks per us.
     * Calibrated live via USB wall-clock timing (scale 1.99 measured for /20,
     * i.e. timer ran 2x too fast; /10 = 3.1 ticks/us gives exact us). */
    tc->TC_RC = (unsigned int)us * 31u / 10u;
    tc->TC_CCR = AT91C_TC_SWTRG | AT91C_TC_CLKEN; /* 5 */
    while (!(tc->TC_SR & AT91C_TC_CPCS)) { }      /* CPCS bit (0x10) */
}

extern "C" void WaitByTimerMs(int ms)
{
    for (int i = 0; i < ms; i++)
        WaitByTimerMks(1000);
}

/* Buzzer / LEDs latch on CS2 bus at 0x30040000 (16-bit strh).
 * Verified from SP611S resident firmware: Beep @ 0x20001c98, BeepCtrl @ 0x20001c58.
 * Bit 0x08 (bit 3) drives the piezo/buzzer; other bits control front LEDs. */
#define BUZZER_LEDS_PORT (*(volatile WORD *)0x30040000u)
#define BUZZER_BIT       0x08u

static BYTE _leds_beep_state = 1;  /* stock default byte after init */

extern "C" void Buzzer_Off(void)
{
    BUZZER_LEDS_PORT = (WORD)(_leds_beep_state & ~BUZZER_BIT);
}

/* Square-wave tone with 50% duty cycle on bit 0x08 of 0x30040000.
 * freq_hz == 0 produces a silence (rest) of duration_ms (useful for melodies). */
extern "C" void Buzzer_Tone(DWORD freq_hz, DWORD duration_ms)
{
    if (duration_ms == 0) return;
    if (duration_ms > 10000u) duration_ms = 10000u;
    if (freq_hz == 0) {
        Buzzer_Off();
        WaitByTimerMs((int)duration_ms);
        return;
    }
    if (freq_hz < 50u) freq_hz = 50u;
    if (freq_hz > 20000u) freq_hz = 20000u;

    DWORD half_us = 500000u / freq_hz;
    if (half_us < 10u) half_us = 10u;
    DWORD period_us = 2u * half_us;
    DWORD cycles = (duration_ms * 1000u) / period_us;
    if (cycles == 0) cycles = 1;

    WORD base_val = (WORD)(_leds_beep_state & ~BUZZER_BIT);
    WORD beep_val = (WORD)(_leds_beep_state | BUZZER_BIT);
    for (DWORD i = 0; i < cycles; i++) {
        BUZZER_LEDS_PORT = beep_val;
        WaitByTimerMks((int)half_us);
        BUZZER_LEDS_PORT = base_val;
        WaitByTimerMks((int)half_us);
    }
    Buzzer_Off();
}

extern "C" void Beep(int ms)
{
    if (ms <= 0) ms = 60;
    Buzzer_Tone(3000, (DWORD)ms);
}

/* Distinct 3-note ascending chime so custom firmware is clearly audible. */
extern "C" void Buzzer_PlayBootChime(void)
{
    Buzzer_Tone(2093, 70);
    WaitByTimerMs(25);
    Buzzer_Tone(2637, 70);
    WaitByTimerMs(25);
    Buzzer_Tone(3136, 140);
}

/* Plays embedded Axel F melody segments [start, start+max_count) from flash/RAM.
 * Returns index of next segment after playback. max_count == 0 plays to end. */
extern "C" unsigned PlayAxelFSegment(unsigned start, unsigned max_count)
{
    if (start >= kMelodyDataCount) return kMelodyDataCount;
    unsigned end = start + max_count;
    if (max_count == 0 || end > kMelodyDataCount || end < start) end = kMelodyDataCount;
    for (unsigned i = start; i < end; i++) {
        Buzzer_Tone(kMelodyData[i].freq_hz, kMelodyData[i].dur_ms);
    }
    Buzzer_Off();
    return end;
}

/* 20x4 HD44780-compatible LCD on the CS2 parallel LCD/DAC bus.
 * Verified from SP611S self-test (sp601SST) disassembly and sded5-algo LCD.cpp:
 *   data/command port: 0x30040004 (16-bit strh/ldrh, low byte D7..D0)
 *   PA16 = E (latch), PA17 = RW (0=write, 1=read), PA18 = RS (0=instr, 1=data),
 *   PB25 = D7 direction / DAC select (0 = D7 output for writes, 1 = D7 input for BF read).
 */
#define LCD_DATA_PORT   (*(volatile WORD *)0x30040004u)

static const Pin _PA16_LCD_E         = { (1u << 16), AT91C_BASE_PIOA, AT91C_ID_PIOA, PIO_OUTPUT_0, PIO_DEFAULT };
static const Pin _PA17_LCD_RW        = { (1u << 17), AT91C_BASE_PIOA, AT91C_ID_PIOA, PIO_OUTPUT_1, PIO_DEFAULT };
static const Pin _PA18_LCD_RS        = { (1u << 18), AT91C_BASE_PIOA, AT91C_ID_PIOA, PIO_OUTPUT_1, PIO_DEFAULT };
static const Pin _PB25_LCD_D7_Z      = { (1u << 25), AT91C_BASE_PIOB, AT91C_ID_PIOB, PIO_OUTPUT_1, PIO_DEFAULT };

/* If BF (bit 7) cannot be read reliably, fall back to timed writes instead of
 * permanently disabling the LCD (keeps display output guaranteed and USB non-blocking). */
static BYTE _lcd_timed_mode = 0;

static void lcd_wait_ready(void)
{
    if (_lcd_timed_mode) {
        WaitByTimerMs(2);
        return;
    }
    for (unsigned int n = 0; n < 4000; n++) {
        PIO_Set(&_PA17_LCD_RW);
        PIO_Set(&_PB25_LCD_D7_Z);
        PIO_Clear(&_PA18_LCD_RS);
        PIO_Clear(&_PA16_LCD_E);
        PIO_Set(&_PA16_LCD_E);
        WaitByTimerMks(2);
        WORD v = LCD_DATA_PORT;
        PIO_Clear(&_PA16_LCD_E);
        if ((v & 0x80u) == 0) {
            WaitByTimerMks(2);
            return;
        }
    }
    _lcd_timed_mode = 1;
    WaitByTimerMs(2);
}

static void lcd_write(BYTE val, int is_data)
{
    lcd_wait_ready();
    PIO_Clear(&_PA16_LCD_E);
    PIO_Clear(&_PA17_LCD_RW);
    if (is_data)
        PIO_Set(&_PA18_LCD_RS);
    else
        PIO_Clear(&_PA18_LCD_RS);
    PIO_Clear(&_PB25_LCD_D7_Z);
    WaitByTimerMks(2);

    PIO_Set(&_PA16_LCD_E);
    WaitByTimerMks(2);
    LCD_DATA_PORT = val;
    WaitByTimerMks(2);
    PIO_Clear(&_PA16_LCD_E);
    WaitByTimerMks(2);
}

extern "C" void LCD_Print(eLCD_LINE line, const char *str)
{
    lcd_write((BYTE)line, 0); /* eLCD_LINE values are 0x80/0xC0/0x94/0xD4 */
    for (int i = 0; i < 20; i++) {
        BYTE ch = (str && *str) ? (BYTE)*str++ : (BYTE)' ';
        lcd_write(ch, 1);
    }
}

extern "C" void LCD_Init(void)
{
    AT91C_BASE_PMC->PMC_PCER = (1u << AT91C_ID_PIOA) | (1u << AT91C_ID_PIOB);
    PIO_Configure(&_PA16_LCD_E, 1);
    PIO_Configure(&_PA17_LCD_RW, 1);
    PIO_Configure(&_PA18_LCD_RS, 1);
    PIO_Configure(&_PB25_LCD_D7_Z, 1);
    _lcd_timed_mode = 0;

    lcd_write(0x01, 0);   /* clear display */
    WaitByTimerMs(3);
    lcd_write(0x38, 0);   /* 8-bit interface, 2-line mode, 5x8 font */
    lcd_write(0x0C, 0);   /* display ON, cursor OFF */
    lcd_write(0x06, 0);   /* entry mode: address increment */

    /* Line 1 banner — must stay visible permanently. */
    LCD_Print(eLCD_LINE1, "Hacked by RafalB82");
    LCD_Print(eLCD_LINE2, "own_stack SP611S");
    LCD_Print(eLCD_LINE3, "LCD READY");
    LCD_Print(eLCD_LINE4, "20x4 HD44780");
}

extern "C" void LCD_Status(const char *str)
{
    LCD_Print(eLCD_LINE3, str);
}

extern "C" void LEDS_BEEP_OnOff(BYTE led)
{
    _leds_beep_state = (BYTE)(led & ~BUZZER_BIT);
    BUZZER_LEDS_PORT = _leds_beep_state;
}

/* SMC CS0 (ISP1582 at 0x10000000) and CS2 (FPGA at 0x30000000) timings.
 * Stock values verified from SP611S resident Stage 1 (flash offset 0x488).
 * When loaded via loader.bin over USB, the loader already configured SMC. */
extern "C" void SMC_Setup(void)
{
#ifdef BOOTFLASH_STANDALONE
    volatile DWORD *smc = (volatile DWORD *)0xFFFFEC00u;
    smc[0] = 0x00070007u; smc[1] = 0x11081108u;
    smc[2] = 0x00200020u; smc[3] = 0x00011003u;   /* CS0: ISP1582 */
    smc[8] = 0x00070007u; smc[9] = 0x11081108u;
    smc[10] = 0x00200020u; smc[11] = 0x00011003u; /* CS2: XC2S50E/AE81 */
#endif
}

extern "C" void DisableTimer(AT91PS_TC pTC, AT91_REG tc_cmr)
{
    pTC->TC_CCR = AT91C_TC_CLKDIS;
    pTC->TC_CMR = tc_cmr;
}

extern "C" void SDRAM_Init(void)
{
    static const Pin pinsSdram = PINS_SDRAM;
    volatile DWORD *pSdram = (DWORD *)AT91C_EBI_SDRAM;
    int i;

    PIO_Configure(&pinsSdram, 1);

    DWORD tmp = AT91C_BASE_MATRIX->MATRIX_EBI | AT91C_MATRIX_CS1A_SDRAMC;
    AT91C_BASE_MATRIX->MATRIX_EBI = tmp;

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

    for (i = 0; i < 1000; i++) { }
    AT91C_BASE_SDRAMC->SDRAMC_MR = AT91C_SDRAMC_MODE_NOP_CMD;
    pSdram[0] = 0x00000000;

    AT91C_BASE_SDRAMC->SDRAMC_MR = AT91C_SDRAMC_MODE_PRCGALL_CMD;
    pSdram[0] = 0x00000000;
    for (i = 0; i < 10000; i++) { }

    AT91C_BASE_SDRAMC->SDRAMC_MR = AT91C_SDRAMC_MODE_RFSH_CMD;
    pSdram[1] = 0x00000001;
    pSdram[2] = 0x00000002;
    pSdram[3] = 0x00000003;
    pSdram[4] = 0x00000004;
    pSdram[5] = 0x00000005;
    pSdram[6] = 0x00000006;
    pSdram[7] = 0x00000007;
    pSdram[8] = 0x00000008;

    AT91C_BASE_SDRAMC->SDRAMC_MR = AT91C_SDRAMC_MODE_LMR_CMD;
    pSdram[9] = 0xCAFEDEDE;

    AT91C_BASE_SDRAMC->SDRAMC_TR = 0x2B5;
    AT91C_BASE_SDRAMC->SDRAMC_MR = AT91C_SDRAMC_MODE_NORMAL_CMD;
    pSdram[0] = 0x00000000;
}

void LowLevelInit(void)
{
    BYTE i;

    AT91C_BASE_PMC->PMC_MOR = 0x4001;
    while (!(AT91C_BASE_PMC->PMC_SR & AT91C_PMC_MOSCS)) { }

    AT91C_BASE_PMC->PMC_PLLAR = 0x202A3F01;
    while (!(AT91C_BASE_PMC->PMC_SR & AT91C_PMC_LOCKA)) { }

    if (!(AT91C_BASE_PMC->PMC_SR & AT91C_PMC_LOCKB)) {
        AT91C_BASE_PMC->PMC_PLLBR = 0x103A3F11;
        while (!(AT91C_BASE_PMC->PMC_SR & AT91C_PMC_LOCKB)) { }
    }

    while (!(AT91C_BASE_PMC->PMC_SR & AT91C_PMC_MCKRDY)) { }
    AT91C_BASE_PMC->PMC_MCKR = 0x205;
    while (!(AT91C_BASE_PMC->PMC_SR & AT91C_PMC_MCKRDY)) { }
    AT91C_BASE_PMC->PMC_MCKR = 0x206;
    while (!(AT91C_BASE_PMC->PMC_SR & AT91C_PMC_MCKRDY)) { }

    AT91C_BASE_AIC->AIC_IDCR = 0xFFFFFFFF;
    AT91C_BASE_AIC->AIC_SVR[0] = (DWORD)defaultFiqHandler;
    for (i = 1; i < 31; i++)
        AT91C_BASE_AIC->AIC_SVR[i] = (DWORD)defaultIrqHandler;
    AT91C_BASE_AIC->AIC_SPU = (DWORD)USB_ISR_SPU;

    for (i = 0; i < 8; i++)
        AT91C_BASE_AIC->AIC_EOICR = 0;

    AT91C_BASE_WDTC->WDTC_WDMR = AT91C_WDTC_WDDIS;
    AT91C_BASE_MATRIX->MATRIX_MRCR = AT91C_MATRIX_RCA926I | AT91C_MATRIX_RCA926D;

    AT91C_BASE_RTTC->RTTC_RTMR &= ~(AT91C_RTTC_ALMIEN | AT91C_RTTC_RTTINCIEN);
    AT91C_BASE_PITC->PITC_PIMR &= ~AT91C_PITC_PITIEN;

    PIO_Configure(&_PC11, 1);
    PIO_Configure(&_PC13, 1);
    SMC_Setup();
    PIO_Configure(&_PB14_15, 1);
    DBGU_Init(2048, 115200, 0x5E7B800);
    SDRAM_Init();
}

extern "C" void mmu_init(void)
{
    volatile DWORD *pt = (volatile DWORD *)0x300000u;
    DWORD a;

    for (a = 0; a < 0x3FFFFF; a += 0x100000)
        pt[a >> 20] = a | 0xC1A;
    for (a = 0x20000000; a < 0x22000000; a += 0x100000)
        pt[a >> 20] = a | 0xC1A;
    for (a = 0x10000000; a < 0x100FFFFF; a += 0x100000)
        pt[a >> 20] = a | 0xC12;
    for (a = 0x30000000; a < 0x300FFFFF; a += 0x100000)
        pt[a >> 20] = a | 0xC12;

    /* Map the 0xFFF00000 section (AT91 peripherals incl. PIO/PMC/AIC at
     * 0xFFFFFxxx) as uncached device memory.  Index 0xFFF = VA>>20. */
    pt[0xFFF] = 0xFFF00C12u;
    pt[5] = 0xFFF00C12u + 0x600000u;
}

} /* extern "C" */

extern "C" int main(void)
{
    extern unsigned __bss_start[], __bss_end[];
    unsigned *p;
    for (p = __bss_start; p < __bss_end; p++)
        *p = 0;

    /* Inherit the ISP1582 state from loader.bin: it has already enumerated
     * the device at High-Speed and configured EP0/EP1/EP2/EP3 and the USB
     * address.  Only clear our software state and pending D14 interrupts. */
    _USB_Int_Flag.VALUE = 0;
    _USB_Kernel_Flag.VALUE = 0;      /* HS_FS_State = HIGH_SPEED (0) */
    _USB_Device.VALUE = 0;
    _USB_Device_Request.bmRequestType = 0;
    _USB_Device_Request.bRequest = 0;
    _USB_Device_Request.wValue = 0;
    _USB_Device_Request.wIndex = 0;
    _USB_Device_Request.wLength = 0;

    D14_WR32(D14_OFF_INT, 0xFFFFFFFFu); /* clear pending D14 status bits */
#ifdef BOOTFLASH_STANDALONE
    Buzzer_Off();      /* ensure the piezo latch is off on cold boot */
#endif

    LCD_Init();
#ifdef BOOTFLASH_STANDALONE
    LCD_Print(eLCD_LINE4, "BOOT: SPI FLASH");
    USB_Init();    /* cold-boot ISP1582 init (may overwrite line4 with USB ID ERROR!) */
    _bootflash_usb_ready = 1;
#endif
    LCD_Status("Axel F: playing...");
    PlayAxelFSegment(0, 0);
    LCD_Status("Axel F: OK");

    while (1) {
#ifdef BOOTFLASH_STANDALONE
        bootflash_usb_poll();   /* keep control endpoint alive while idle */
#endif
        USB_ReceiveBuf_EP1RX_Parse();
    }
}
