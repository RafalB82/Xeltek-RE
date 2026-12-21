#include "common.h"
#include "main.h"
#include "USB.h"
#include "kernel.h"
#include "D14.h"
#include "usb_init.h"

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

static inline void delay_loop(unsigned int n)
{
    volatile unsigned int i;
    for (i = 0; i < n; i++) {
        __asm__ __volatile__("nop");
    }
}

extern "C" void WaitByTimerMks(int us)
{
    if (us > 0)
        delay_loop((unsigned int)us * 24u);
}

extern "C" void WaitByTimerMs(int ms)
{
    if (ms > 0)
        delay_loop((unsigned int)ms * 24000u);
}

extern "C" void Beep(int ms)
{
    (void)ms;
}

extern "C" void LCD_Print(eLCD_LINE line, const char *str)
{
    (void)line;
    (void)str;
}

extern "C" void LCD_Init(void) { }
extern "C" void LEDS_BEEP_OnOff(BYTE led) { (void)led; }

/* SMC CS0 (ISP1582) is already configured by the loader/resident firmware. */
extern "C" void SMC_Setup(void) { }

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

    while (1) {
        USB_ReceiveBuf_EP1RX_Parse();
    }
}
