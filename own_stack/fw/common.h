/*
 * own_stack firmware - common definitions for Xeltek SP611S/610P
 *
 * Based on public beketata/sded5-algo materials (AT91SAM9G20 + ISP1582 +
 * Xilinx XC2S50E) and our own reverse engineering of nsp61x (SP611S).
 * Built with arm-none-eabi-gcc/g++ (ARMv5, little-endian).
 */
#pragma once

/* The copied Atmel AT91SAM9G20.h header gates its C register definitions
 * behind this IAR macro.  We only need the plain C structs/constants. */
#ifndef __IAR_SYSTEMS_ICC__
#define __IAR_SYSTEMS_ICC__
#endif

#define alignas(n)      __attribute__((aligned(n)))
#define __packed
#define __no_init
#define __root
#define __irq
#define __fiq
#define __arm
#define __noreturn      __attribute__((noreturn))
#define __weak          __attribute__((weak))

typedef unsigned char       BYTE;
typedef unsigned short      WORD;
typedef unsigned int        DWORD;
typedef unsigned char       Byte;
typedef unsigned short      Word;
typedef unsigned int        Dword;
typedef unsigned int        UInt32;
typedef unsigned short      UInt16;
typedef unsigned char       UInt8;
typedef int                 BOOL;

#ifndef TRUE
#define TRUE  1
#endif
#ifndef FALSE
#define FALSE 0
#endif

#define sizeof_array(a) (sizeof(a) / sizeof((a)[0]))

#include "at91sam9g20/AT91SAM9G20.h"
#include "pio.h"

/* ---- board-level helpers provided by main.cpp ---------------------------- */
typedef enum {
    eLCD_LINE1 = 0x80,
    eLCD_LINE2 = 0xC0,
    eLCD_LINE3 = 0x94,
    eLCD_LINE4 = 0xD4
} eLCD_LINE;

typedef enum {
    eLED_PASS = 0,
    eLED_RUN = 1,
    eLED_ERROR = 2
} eLED;

/* ---- D14 / ISP1582 USB controller access --------------------------------- */
/* ISP1582 sits on a 16-bit EBI bus; stock firmware always uses 16-bit
 * accesses for even the 8-bit register fields (byte writes can be ignored
 * / land wrong).  Use explicit 16/32-bit helpers for all register access. */
#define D14_WR16(off, v) (*(volatile WORD  *)(0x10000000u + (off)) = (WORD)(v))
#define D14_RD16(off)    (*(volatile WORD  *)(0x10000000u + (off)))
#define D14_WR32(off, v) (*(volatile DWORD *)(0x10000000u + (off)) = (DWORD)(v))
#define D14_RD32(off)    (*(volatile DWORD *)(0x10000000u + (off)))

#define D14_OFF_ADDRESS        0x00
#define D14_OFF_MAXPKT         0x04
#define D14_OFF_EPTYPE         0x08
#define D14_OFF_MODE           0x0C
#define D14_OFF_INTCFG         0x10
#define D14_OFF_INTEN          0x14
#define D14_OFF_INT            0x18
#define D14_OFF_BUFLEN         0x1C
#define D14_OFF_DATA           0x20
#define D14_OFF_CTRLFUNC       0x28
#define D14_OFF_EPINDEX        0x2C
#define D14_OFF_CHIPID_LSB     0x70
#define D14_OFF_CHIPID_MBYTE   0x71
#define D14_OFF_CHIPID_MSB     0x72
#define D14_OFF_UNLOCK         0x7C

#define USB_ENDP_INDEX  D14_Cntrl_Reg.D14_ENDPT_INDEX
#define USB_BUF_LEN     D14_Cntrl_Reg.D14_BUFFER_LENGTH
#define USB_DATA_PORT   D14_Cntrl_Reg.D14_DATA_PORT

/* D14 endpoint indices (see D14_ENDPT_INDEX in D14.h and beketata code) */
typedef enum {
    eUSB_ENDP_EP0RX = 0,
    eUSB_ENDP_EP0TX = 1,
    eUSB_ENDP_EP1RX = 2,
    eUSB_ENDP_EP1TX = 3,
    eUSB_ENDP_EP2RX = 4,
    eUSB_ENDP_EP2TX = 5,
    eUSB_ENDP_EP3RX = 6,
    eUSB_ENDP_EP3TX = 7
} eUSB_ENDP;

/* USB_INTERRUPT bits (see D14.h union) */
#define eUSBMSK_BRESET_CHECK      (1u << 0)
#define eUSBMSK_SUSP_CHECK        (1u << 3)
#define eUSBMSK_RESUME_CHECK      (1u << 4)
#define eUSBMSK_HS_STAT_CHECK     (1u << 5)
#define eUSBMSK_VBUS_CHECK        (1u << 7)
#define eUSBMSK_EP0SETUP_CHECK    (1u << 8)
#define eUSBMSK_EP0RX_CHECK       (1u << 10)
#define eUSBMSK_EP0TX_CHECK       (1u << 11)
#define eUSBMSK_EP1RX_CHECK       (1u << 12)
#define eUSBMSK_EP1TX_CHECK       (1u << 13)
#define eUSBMSK_EP2RX_CHECK       (1u << 14)
#define eUSBMSK_EP2TX_CHECK       (1u << 15)
#define eUSBMSK_EP3RX_CHECK       (1u << 16)
#define eUSBMSK_EP3TX_CHECK       (1u << 17)

#define eUSBMSK_BRESET_CLEAR      (~eUSBMSK_BRESET_CHECK)
#define eUSBMSK_SUSP_CLEAR        (~eUSBMSK_SUSP_CHECK)
#define eUSBMSK_RESUME_CLEAR      (~eUSBMSK_RESUME_CHECK)
#define eUSBMSK_HS_STAT_CLEAR     (~eUSBMSK_HS_STAT_CHECK)
#define eUSBMSK_EP0SETUP_CLEAR    (~eUSBMSK_EP0SETUP_CHECK)
#define eUSBMSK_EP0RX_CLEAR       (~eUSBMSK_EP0RX_CHECK)
#define eUSBMSK_EP0TX_CLEAR       (~eUSBMSK_EP0TX_CHECK)
#define eUSBMSK_EP1RX_CLEAR       (~eUSBMSK_EP1RX_CHECK)
#define eUSBMSK_EP1TX_CLEAR       (~eUSBMSK_EP1TX_CHECK)
#define eUSBMSK_EP2RX_CLEAR       (~eUSBMSK_EP2RX_CHECK)
#define eUSBMSK_EP2TX_CLEAR       (~eUSBMSK_EP2TX_CHECK)
#define eUSBMSK_EP3RX_CLEAR       (~eUSBMSK_EP3RX_CHECK)
#define eUSBMSK_EP3TX_CLEAR       (~eUSBMSK_EP3TX_CHECK)

/* ---- host <-> programmer protocol structures ----------------------------- */
typedef struct {
    UInt16 Cmd;
    BYTE   ProgProcNum;
    BYTE   field_3;
    DWORD  BaseAddr;
    int    Size;
} CMD_PROG;                          /* 12 bytes */

typedef struct {
    BYTE field_0, field_1, field_2, field_3, field_4, field_5, field_6, field_7;
    BYTE Package;
    BYTE field_9, field_A, field_B;
    BYTE VerifyingVccCurrent_dev10;
    BYTE field_D;
    BYTE VerifyingVcc_dev10;
    BYTE VerifyingVccLow_dev10;
    BYTE VerifyingVccHight_dev10;
    BYTE field_11, field_12, field_13;
    DWORD field_14;
    BYTE field_18, field_19;
    BYTE VerifingVccMode_IsNot0;
    BYTE field_1B;
    BYTE VCC_XilinxVCCO;
    BYTE field_1D, field_1E, field_1F, field_20, field_21, field_22, field_23;
    WORD NumOfPins;
    WORD field_26, field_28, field_2A, field_2C, field_2E;
    DWORD field_30, field_34, field_38;
    WORD field_3C, field_3E, field_40, field_42;
    DWORD field_44, field_48, field_4C, field_50, field_54, field_58;
    char ProgProcedures[16];
    BYTE AlgoName[16];
    BYTE Pins[144];
    BYTE field_10C[256];
    BYTE LcdLine1[16];
    BYTE LcdLine2[16];
    DWORD field_22C, field_230, field_234, field_238, field_23C, field_240;
    DWORD field_244, field_248, field_24C, field_250, field_254, field_258;
    DWORD field_25C, field_260, field_264, field_268, field_26C, field_270;
    DWORD field_274, field_278, field_27C, field_280, field_284, field_288;
    DWORD field_28C, field_290, field_294, field_298;
} PROG_STRUC;                        /* 0x29c bytes */

/* ---- Xilinx XC2S50E pin-driver registers (own sded5-fpga bitstream) ------ */
/* The original Xeltek bitstreams use 0x30000000..0x3000000E; beketata's
 * custom bitstream (and ours adapted from it) uses 0x30000010..0x30000016. */
#define _IC_ADDR    (*(volatile WORD *)0x30000010u)
#define _IC_DATA    (*(volatile WORD *)0x30000012u)
#define _IC_CTRL    (*(volatile WORD *)0x30000014u)
#define _IC_ENABLE  (*(volatile WORD *)0x30000016u)

/* ---- types/constants from the stock sded5 material ----------------------- */
typedef enum {
    DOCH_OK = 0,
    DOCH_ATA_ERROR_ABORT = 4,
    DOCH_TimedOut = 0x102
} DOCH_Error;
