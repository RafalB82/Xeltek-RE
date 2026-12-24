#pragma once
#include "common.h"
#include "D14.h"

extern BYTE _isAdapterError;
extern BYTE _isInProgProc;
extern WORD _usb_Buf_EP1TX[32];
extern BYTE _cmd_buf[64];

extern "C" {
    void LowLevelInit(void);
    void SDRAM_Init(void);
    void ISR_Setup(BYTE id, DWORD smr, DWORD fn);
    void ISR_Enable(BYTE id);
    void Beep(int ms);
    void Buzzer_Off(void);
    void Buzzer_Tone(DWORD freq_hz, DWORD duration_ms);
    void Buzzer_PlayBootChime(void);
    unsigned PlayAxelFSegment(unsigned start, unsigned max_count);
    void DBGU_Init(int mr, int baud, unsigned int mck);
    void WaitByTimerMks(int us);
    void WaitByTimerMs(int ms);
    void SMC_Setup(void);
    void DisableTimer(AT91PS_TC pTC, AT91_REG tc_cmr);
    void LCD_Print(eLCD_LINE line, const char *str);
    void LCD_Init(void);
    void LCD_Status(const char *str);
    void LEDS_BEEP_OnOff(BYTE led);
    void USB_ReceiveBuf_EP1RX_Parse(void);
    void usb_poll(void);
    void usb_send_status(const BYTE *pkt, int len);
    void USB_BlockMemory_Send(void);
    void USB_BlockMemory_Receive(void);
}
