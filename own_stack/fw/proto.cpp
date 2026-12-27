/*
 * own_stack algorithm command protocol for Xeltek SP611S/610P.
 * Protocol and hardware sequences derived from beketata/sded5-algo
 * (PROG_USB.cpp / PROGPROC.cpp / SOCKET.cpp) and our nsp61x RE.
 */
#include "common.h"
#include "main.h"
#include "USB.h"
#include "kernel.h"
#include "D14.h"
#include "usb_init.h"
#include "melody_data.h"
#include "spi_probe.h"

PROG_STRUC _chipInSocket;
static BYTE _param_readback[0x400];

/* Xilinx XC2S50E configuration pins (confirmed from firmware RE). */
static const Pin _PA07_XIL_CCLK =     { (1u << 7),  AT91C_BASE_PIOA, AT91C_ID_PIOA, PIO_OUTPUT_0, PIO_DEFAULT };
static const Pin _PA13_XIL_PROGRAM =  { (1u << 13), AT91C_BASE_PIOA, AT91C_ID_PIOA, PIO_OUTPUT_0, PIO_DEFAULT };
static const Pin _PA14_XIL_DONE_Out0= { (1u << 14), AT91C_BASE_PIOA, AT91C_ID_PIOA, PIO_OUTPUT_0, PIO_DEFAULT };
static const Pin _PA14_XIL_DONE_InUp= { (1u << 14), AT91C_BASE_PIOA, AT91C_ID_PIOA, PIO_INPUT,    PIO_PULLUP  };
static const Pin _PB06_XIL_DIN =      { (1u << 6),  AT91C_BASE_PIOB, AT91C_ID_PIOB, PIO_OUTPUT_1, PIO_DEFAULT };
static const Pin _PC06_XIL_INIT =     { (1u << 6),  AT91C_BASE_PIOC, AT91C_ID_PIOC, PIO_INPUT,    PIO_PULLUP  };

/* Exactly the token list from sded5-algo/PROG_USB.cpp. */
static const char *const _progFeatureNames[] = {
    "Program", "Read", "Verify", "Blank_Check", "Erase",
    "Program_PPB", "Erase_PPB", "Test_PPB", "Program_Hi_ROM",
    "Read_Hi_ROM", "Verify_Hi_ROM", "$"
};
static const char *const _progProcTypes[] = { "prvbeperprv", "$" };

BYTE _cmd_buf[64];
WORD _cmd2_info = 0;

extern "C" void usb_poll(void) { }

static bool ep1_receive(void)
{
    DWORD raw = D14_RD32(D14_OFF_INT);
    if (!(raw & eUSBMSK_EP1RX_CHECK))
        return false;
    D14_WR32(D14_OFF_INT, eUSBMSK_EP1RX_CHECK);

    D14_WR16(D14_OFF_EPINDEX, eUSB_ENDP_EP1RX);
    WORD len = D14_RD16(D14_OFF_BUFLEN);
    if (len > sizeof(_cmd_buf))
        len = sizeof(_cmd_buf);
    for (int i = 0; i < (int)sizeof(_cmd_buf); i++)
        _cmd_buf[i] = 0;
    for (unsigned i = 0; i < len; i += 2) {
        WORD w = D14_RD16(D14_OFF_DATA);
        _cmd_buf[i] = (BYTE)(w & 0xFF);
        if (i + 1 < len)
            _cmd_buf[i + 1] = (BYTE)(w >> 8);
    }
    return true;
}

extern "C" void usb_send_status(const BYTE *pkt, int len)
{
    BYTE p[64];
    for (int i = 0; i < 64; i++)
        p[i] = 0;
    if (pkt) {
        if (len > 64) len = 64;
        for (int i = 0; i < len; i++)
            p[i] = pkt[i];
    }
    for (int i = 0; i < 32; i++)
        _usb_Buf_EP1TX[i] = (WORD)p[2 * i] | ((WORD)p[2 * i + 1] << 8);

    D14_WR16(D14_OFF_EPINDEX, eUSB_ENDP_EP1TX);
    D14_WR16(D14_OFF_BUFLEN, 64);
    for (int i = 0; i < 32; i++)
        D14_WR16(D14_OFF_DATA, _usb_Buf_EP1TX[i]);

    /* Do not block on EP1TX: D14 keeps the packet in the endpoint FIFO
     * until the host issues the IN token. */
    WaitByTimerMks(50);
}

static void status_success(BYTE st, WORD extra)
{
    BYTE p[64];
    for (int i = 0; i < 64; i++) p[i] = 0;
    p[0] = st;
    p[2] = (BYTE)(extra & 0xFF);
    p[3] = (BYTE)(extra >> 8);
    usb_send_status(p, 4);
}

static bool ep2_receive_chunk(BYTE *dst, int maxlen, int *got)
{
    int guard = 40000000;
    DWORD raw;
    do {
        raw = D14_RD32(D14_OFF_INT);
        if (raw & eUSBMSK_EP2RX_CHECK)
            break;
    } while (--guard > 0);
    if (!(raw & eUSBMSK_EP2RX_CHECK))
        return false;
    D14_WR32(D14_OFF_INT, eUSBMSK_EP2RX_CHECK);

    D14_WR16(D14_OFF_EPINDEX, eUSB_ENDP_EP2RX);
    WORD len = D14_RD16(D14_OFF_BUFLEN);
    if (len > maxlen)
        len = (WORD)maxlen;
    for (unsigned i = 0; i < len; i += 2) {
        WORD w = D14_RD16(D14_OFF_DATA);
        dst[i] = (BYTE)(w & 0xFF);
        if (i + 1 < len)
            dst[i + 1] = (BYTE)(w >> 8);
    }
    *got = len;
    return true;
}

static bool receive_to_memory(DWORD addr, DWORD size)
{
    BYTE *dst = (BYTE *)addr;
    DWORD done = 0;
    while (done < size) {
        int got = 0;
        int want = (int)(size - done);
        if (want > 512) want = 512;
        if (!ep2_receive_chunk(dst + done, want, &got))
            return false;
        done += got;
    }
    return true;
}

static void ep2_send_packet(const BYTE *src, int len)
{
    /* Stock firmware sends full 512-byte packets with the requested size
     * rounded up to packet boundaries (e.g. 0x400 = 2 x 512). */
    WORD w[256];
    for (int i = 0; i < 512; i++)
        ((BYTE *)w)[i] = (i < len) ? src[i] : 0;

    D14_WR16(D14_OFF_EPINDEX, eUSB_ENDP_EP2TX);
    D14_WR16(D14_OFF_BUFLEN, 512);
    for (int i = 0; i < 256; i++)
        D14_WR16(D14_OFF_DATA, w[i]);
    /* Let the host consume this packet before we reuse the FIFO for the
     * next 512-byte chunk (e.g. cmd 0x0c sends 2 x 512 bytes). */
    WaitByTimerMs(2);
}

static void send_from_memory(DWORD addr, DWORD size)
{
    const BYTE *src = (const BYTE *)addr;
    for (DWORD off = 0; off < size; off += 512)
        ep2_send_packet(src + off, (int)(size - off < 512 ? size - off : 512));
}

extern "C" void USB_BlockMemory_Receive(void)
{
    DWORD addr = ((DWORD)_cmd_buf[7] << 24) | ((DWORD)_cmd_buf[6] << 16) |
                 ((DWORD)_cmd_buf[5] << 8)  | (DWORD)_cmd_buf[4];
    DWORD size = ((DWORD)_cmd_buf[11] << 24) | ((DWORD)_cmd_buf[10] << 16) |
                 ((DWORD)_cmd_buf[9] << 8)  | (DWORD)_cmd_buf[8];
    if (!receive_to_memory(addr, size))
        _isAdapterError = 1;
}

extern "C" void USB_BlockMemory_Send(void)
{
    DWORD addr = ((DWORD)_cmd_buf[7] << 24) | ((DWORD)_cmd_buf[6] << 16) |
                 ((DWORD)_cmd_buf[5] << 8)  | (DWORD)_cmd_buf[4];
    DWORD size = ((DWORD)_cmd_buf[11] << 24) | ((DWORD)_cmd_buf[10] << 16) |
                 ((DWORD)_cmd_buf[9] << 8)  | (DWORD)_cmd_buf[8];
    send_from_memory(addr, size);
}

/* EP2 IN sender for dumps: reuses the proven 16-bit ep2_send_packet path
 * (16-bit register accesses + inter-packet delay, no 32-bit D14_INT polling). */
static bool send_mem_paced(const BYTE *src, DWORD size)
{
    for (DWORD off = 0; off < size; off += 512) {
        DWORD chunk = size - off;
        if (chunk > 512) chunk = 512;
        ep2_send_packet(src + off, (int)chunk);
    }
    return true;
}

/* Receive one EP2 OUT prefix packet for cmd 0x30 using 16-bit D14 accesses.
 * Clears stale EP2RX flag BEFORE polling (host only starts EP2 OUT payload
 * several ms after the EP1 OUT header, which is already consumed). */
static bool ep2_receive_prefix(BYTE *dst, int maxlen, int *got)
{
    D14_WR16(D14_OFF_INT, (WORD)eUSBMSK_EP2RX_CHECK);
    DWORD guard = 40000000u;
    WORD raw;
    do {
        raw = D14_RD16(D14_OFF_INT);
        if (raw & eUSBMSK_EP2RX_CHECK) break;
    } while (--guard > 0);
    if (!(raw & eUSBMSK_EP2RX_CHECK)) return false;

    D14_WR16(D14_OFF_EPINDEX, eUSB_ENDP_EP2RX);
    WORD len = D14_RD16(D14_OFF_BUFLEN);
    if (len > maxlen) len = (WORD)maxlen;
    for (unsigned i = 0; i < len; i += 2) {
        WORD w = D14_RD16(D14_OFF_DATA);
        dst[i] = (BYTE)(w & 0xFF);
        if (i + 1 < (unsigned)maxlen && i + 1 < len) dst[i + 1] = (BYTE)(w >> 8);
    }
    D14_WR16(D14_OFF_INT, (WORD)eUSBMSK_EP2RX_CHECK);
    *got = len;
    return true;
}

static BYTE _spi_wr_buf[512];
static BYTE _spi_rd_buf[65536];
static DWORD _spi_snap_buf[256];

static void send_feature_names(void)
{
    BYTE buf[512];
    int p = 0;
    for (int i = 0; i < 512; i++) buf[i] = 0;
    for (int i = 0; i < (int)sizeof_array(_progFeatureNames); i++) {
        const char *s = _progFeatureNames[i];
        while (*s) {
            if (p < 511) buf[p++] = (BYTE)*s;
            s++;
        }
        if (p < 511) buf[p++] = 0;
        if (_progFeatureNames[i][0] == '$')
            break;
    }
    for (int i = 0; i < (int)sizeof_array(_progProcTypes); i++) {
        const char *s = _progProcTypes[i];
        while (*s) {
            if (p < 511) buf[p++] = (BYTE)*s;
            s++;
        }
        if (p < 511) buf[p++] = 0;
    }
    /* Send exactly one 512-byte packet. */
    ep2_send_packet(buf, 512);
}

/* Bit-bang a Xilinx XC2S50E bitstream exactly as in sded5 PROG_USB.cpp.
 * Files in USBLIB .BIN (and the converted sded5.mcs) are byte-bit-mirrored
 * and are shifted out LSB-first on DIN, clocked by CCLK. */
static bool load_xilinx_bitstream(void)
{
    const DWORD bitstream_len = 78756;

    /* Make sure PIOA/PIOB/PIOC peripheral clocks are running (FPGA bit-bang). */
    AT91C_BASE_PMC->PMC_PCER = (1u << AT91C_ID_PIOA) | (1u << AT91C_ID_PIOB) | (1u << AT91C_ID_PIOC);

    /* Match the stock SP611S/resource180 cmd2 sequence exactly: */
    PIO_Configure(&_PA13_XIL_PROGRAM, 1);       /* PROGRAM low */
    PIO_Configure(&_PA14_XIL_DONE_Out0, 1);
    PIO_Configure(&_PC06_XIL_INIT, 1);
    PIO_Configure(&_PA07_XIL_CCLK, 1);
    PIO_Configure(&_PB06_XIL_DIN, 1);
    PIO_Configure(&_PA14_XIL_DONE_InUp, 1);     /* DONE input/pull-up */

    WaitByTimerMks(10);
    PIO_Set(&_PA13_XIL_PROGRAM);                /* release PROGRAM */
    WaitByTimerMs(1);                           /* let INIT rise; do not spin if pin is low */

    DWORD done = 0;
    while (done < bitstream_len) {
        BYTE pkt[512];
        int got = 0;
        int want = (int)(bitstream_len - done);
        if (want > 512) want = 512;
        if (!ep2_receive_chunk(pkt, want, &got))
            return false;

        for (int j = 0; j < got; j += 2) {
            WORD data = (WORD)pkt[j] | ((WORD)pkt[j + 1] << 8);
            for (int k = 0; k < 16; k++) {
                AT91C_BASE_PIOA->PIO_CODR = 0x80;
                if (data & 1)
                    AT91C_BASE_PIOB->PIO_SODR = 0x40;
                else
                    AT91C_BASE_PIOB->PIO_CODR = 0x40;
                AT91C_BASE_PIOA->PIO_SODR = 0x80;
                data >>= 1;
            }
        }
        done += got;
    }

    PIO_Configure(&_PA14_XIL_DONE_InUp, 1);
    WaitByTimerMks(2);
    for (int i = 0; i < 2; i++) {
        PIO_Clear(&_PA07_XIL_CCLK);
        PIO_Set(&_PA07_XIL_CCLK);
    }

    WORD init_after = PIO_Get(&_PC06_XIL_INIT) ? 1 : 0;
    WORD done_after = PIO_Get(&_PA14_XIL_DONE_InUp) ? 1 : 0;
    _cmd2_info = (init_after ? 1 : 0) | (done_after ? 2 : 0) |
                 ((PIO_Get(&_PA07_XIL_CCLK) ? 1 : 0) << 4);
    /* Successful XC2S50E configuration requires both INIT=1 and DONE=1. */
    return init_after && done_after;
}

static void do_procedure(void)
{
    BYTE proc = _cmd_buf[2];
    DWORD addr = ((DWORD)_cmd_buf[7] << 24) | ((DWORD)_cmd_buf[6] << 16) |
                 ((DWORD)_cmd_buf[5] << 8)  | (DWORD)_cmd_buf[4];
    WORD data = (WORD)(((WORD)_cmd_buf[9] << 8) | (WORD)_cmd_buf[8]);

    switch (proc) {
        case 0: /* 'i' test */
            status_success(3, 0);
            break;
        case 1: /* write FPGA/IC register word */
            if (addr >= 0x30000000u && addr <= 0x300000FFu) {
                *(volatile WORD *)addr = data;
            }
            LCD_Status("cmd1: FPGA write");
            status_success(3, 0);
            break;
        case 2: /* read FPGA/IC register word -> status bytes 2..3 */
            data = (addr >= 0x30000000u && addr <= 0x300000FFu)
                   ? *(volatile WORD *)addr : 0;
            LCD_Status("cmd1: FPGA read");
            status_success(3, data);
            break;
        case 14: /* power on (no-op in own stack) */
        case 15: /* power off (no-op in own stack) */
        default:
            status_success(3, 0);
            break;
    }
}

extern "C" void USB_ReceiveBuf_EP1RX_Parse(void)
{
    if (!ep1_receive())
        return;

    WORD cmd = (WORD)_cmd_buf[0] | ((WORD)_cmd_buf[1] << 8);
    WORD extra = 0;
    _isAdapterError = 0;

    switch (cmd) {
        case 1:
            do_procedure();
            _isAdapterError = 0; /* status already sent */
            return;
        case 2:
            LCD_Status("Loading FPGA...");
            if (!load_xilinx_bitstream())
                _isAdapterError = 1;
            LCD_Status(_isAdapterError ? "FPGA CFG ERROR" : "FPGA INIT+DONE OK");
            extra = _cmd2_info;
            break;
        case 5:
            USB_BlockMemory_Receive();
            break;
        case 6:
            USB_BlockMemory_Send();
            break;
        case 7: {
            BYTE p[64];
            for (int i = 0; i < 64; i++) p[i] = 0;
            p[0] = 1;
            usb_send_status(p, 64);
            return;
        }
        case 8:
            /* Deliberately no socket power/pin-drive activity in own stack. */
            break;
        case 11: {
            DWORD size = ((DWORD)_cmd_buf[11] << 24) | ((DWORD)_cmd_buf[10] << 16) |
                         ((DWORD)_cmd_buf[9] << 8)  | (DWORD)_cmd_buf[8];
            if (size > sizeof(_chipInSocket))
                size = sizeof(_chipInSocket);
            if (!receive_to_memory((DWORD)&_chipInSocket, size))
                _isAdapterError = 1;
            break;
        }
        case 12: {
            DWORD size = ((DWORD)_cmd_buf[11] << 24) | ((DWORD)_cmd_buf[10] << 16) |
                         ((DWORD)_cmd_buf[9] << 8)  | (DWORD)_cmd_buf[8];
            for (int i = 0; i < (int)sizeof(_param_readback); i++) _param_readback[i] = 0;
            for (int i = 0; i < (int)sizeof(_chipInSocket); i++)
                _param_readback[i] = ((BYTE *)&_chipInSocket)[i];
            if (size > sizeof(_param_readback)) size = sizeof(_param_readback);
            send_from_memory((DWORD)_param_readback, size);
            break;
        }
        case 15:
            send_feature_names();
            break;
        case 48: { /* 0x30 custom read-only SPI flash dumper (never writes flash) */
            BYTE subcmd = _cmd_buf[2];
            DWORD a1 = ((DWORD)_cmd_buf[7] << 24) | ((DWORD)_cmd_buf[6] << 16) |
                       ((DWORD)_cmd_buf[5] << 8) | (DWORD)_cmd_buf[4];
            DWORD a2 = ((DWORD)_cmd_buf[11] << 24) | ((DWORD)_cmd_buf[10] << 16) |
                       ((DWORD)_cmd_buf[9] << 8) | (DWORD)_cmd_buf[8];
            if (subcmd == 0) {
                int words = spi_probe_snapshot(_spi_snap_buf, 256);
                DWORD send_n = ((DWORD)words * 4u + 511u) & ~511u;
                if (!send_mem_paced((const BYTE *)_spi_snap_buf, send_n))
                    _isAdapterError = 1;
                break;
            }
            if (subcmd == 1) {
                SpiProbeParams p;
                p.cs_port = (BYTE)(a1 & 0xFFu);
                p.cs_pin = (BYTE)((a1 >> 8) & 0xFFu);
                p.scbr = (BYTE)((a1 >> 16) & 0xFFu);
                p.spi_mode = (BYTE)((a1 >> 24) & 3u);
                p.n_read = a2 & 0xFFFFu;
                DWORD n_write = (a2 >> 16) & 0xFFu;
                DWORD send_n = (p.n_read + 511u) & ~511u;
                if (send_n == 0) send_n = 512;
                for (int i = 0; i < 65536; i++) _spi_rd_buf[i] = 0;

                int rc = 0;
                if (n_write > 0) {
                    int got = 0;
                    if (!ep2_receive_prefix(_spi_wr_buf, 512, &got) || got < (int)n_write)
                        rc = -5; /* short prefix transfer on EP2 OUT */
                }
                if (rc == 0)
                    rc = spi_probe_xfer(&p, _spi_wr_buf, n_write, _spi_rd_buf);

                if (!send_mem_paced(_spi_rd_buf, send_n))
                    rc = -10; /* EP2 IN TX timeout */
                if (rc != 0) {
                    _isAdapterError = 1;
                    extra = (WORD)(-rc);
                }
                break;
            }
#ifdef SPI_ENABLE_WRITE
            if (subcmd == 2) {
                /* In-circuit AT45DB161E page program (528 B/page, Buffer 1):
                 * a1 = page number (host restricts to our boot image pages),
                 * EP2 OUT = 1024 B (first 528 B used).
                 * Sequence per datasheet §7.1/§7.2: 0x84 Buffer 1 Write +
                 * 528 B, CS high, then 0x83 Buffer 1 -> Main Memory Page
                 * Program with Built-in Erase, then poll 0xD7 RDY/EPE.
                 * OTP / Security Register commands are never generated. */
                DWORD page = a1;
                int rc = 0;
                if (page >= 4096u) {
                    rc = -1;
                } else if (!receive_to_memory((DWORD)_spi_snap_buf, 1024u)) {
                    rc = -5;
                } else {
                    SpiProbeParams p;
                    p.cs_port = (a2 == 0u) ? 0u : (BYTE)(a2 & 0xFFu);
                    p.cs_pin  = (a2 == 0u) ? 3u : (BYTE)((a2 >> 8) & 0xFFu); /* PA3/NPCS0 */
                    p.scbr    = 32;
                    p.spi_mode = 0;
                    p.n_read  = 0;

                    /* 0x84: 14 dummy bits + 10 buffer address bits (0). */
                    _spi_rd_buf[0] = 0x84u;
                    _spi_rd_buf[1] = 0;
                    _spi_rd_buf[2] = 0;
                    _spi_rd_buf[3] = 0;
                    for (int i = 0; i < 528; i++)
                        _spi_rd_buf[4 + i] = ((BYTE *)_spi_snap_buf)[i];
                    rc = spi_probe_xfer(&p, _spi_rd_buf, 532u, _spi_rd_buf);

                    /* 0x83: 2 dummy + 12 page addr (PA) + 10 dummy bits. */
                    if (rc == 0) {
                        BYTE pg[4] = {
                            0x83u,
                            (BYTE)((page >> 6) & 0xFFu),
                            (BYTE)((page << 2) & 0xFFu),
                            0x00u
                        };
                        rc = spi_probe_xfer(&p, pg, 4u, _spi_rd_buf);
                    }

                    /* Poll status 0xD7 (2 bytes): bit7 RDY, bit1 PROTECT,
                     * byte2 bit5 EPE (erase/program error). */
                    if (rc == 0) {
                        BYTE cmd_st[1] = { 0xD7u };
                        BYTE st[2] = { 0, 0 };
                        int ready = 0;
                        for (int tries = 0; tries < 500; tries++) {
                            p.n_read = 2;
                            rc = spi_probe_xfer(&p, cmd_st, 1u, st);
                            p.n_read = 0;
                            if (rc != 0) break;
                            if (st[0] & 0x80u) { ready = 1; break; }
                            WaitByTimerMks(1000);
                        }
                        if (rc == 0 && !ready) rc = -11;
                        if (rc == 0 && (st[0] & 0x02u)) rc = -12; /* protected */
                        if (rc == 0 && (st[1] & 0x20u)) rc = -13; /* EPE */
                    }
                }
                if (rc != 0) {
                    _isAdapterError = 1;
                    extra = (WORD)(-rc);
                }
                break;
            }
#endif
            break;
        }
        case 49: { /* 0x31 buzzer / LED control for custom programs */
            BYTE bsub = _cmd_buf[2];
            DWORD a1 = ((DWORD)_cmd_buf[7] << 24) | ((DWORD)_cmd_buf[6] << 16) |
                       ((DWORD)_cmd_buf[5] << 8) | (DWORD)_cmd_buf[4];
            DWORD a2 = ((DWORD)_cmd_buf[11] << 24) | ((DWORD)_cmd_buf[10] << 16) |
                       ((DWORD)_cmd_buf[9] << 8) | (DWORD)_cmd_buf[8];
            if (bsub == 0) {
                Buzzer_Tone(a1, a2);  /* a1 = freq_hz (0 = rest), a2 = duration_ms */
                char msg[20];
                DWORD f = a1;
                int p = 0;
                msg[p++] = 'T';
                msg[p++] = ':';
                if (f == 0) {
                    msg[p++] = '0';
                } else {
                    char tmp[10];
                    int t = 0;
                    while (f > 0 && t < 10) { tmp[t++] = (char)('0' + (f % 10u)); f /= 10u; }
                    while (t > 0) msg[p++] = tmp[--t];
                }
                msg[p++] = 'H'; msg[p++] = 'z';
                msg[p] = 0;
                LCD_Status(msg);
            } else if (bsub == 1) {
                LEDS_BEEP_OnOff((BYTE)(a1 & 0xFFu));
                LCD_Status("LED state set");
            }
            break;
        }
        case 50: { /* 0x32 embedded Axel F melody player (no EP2 data, status on EP1 IN) */
            BYTE msub = _cmd_buf[2];
            unsigned a1 = ((unsigned)_cmd_buf[7] << 24) | ((unsigned)_cmd_buf[6] << 16) |
                          ((unsigned)_cmd_buf[5] << 8) | (unsigned)_cmd_buf[4];
            unsigned a2 = ((unsigned)_cmd_buf[11] << 24) | ((unsigned)_cmd_buf[10] << 16) |
                          ((unsigned)_cmd_buf[9] << 8) | (unsigned)_cmd_buf[8];
            if (msub == 0) {
                LCD_Status("Axel F: playing...");
                unsigned next_idx = PlayAxelFSegment(a1, a2);
                LCD_Status(next_idx >= kMelodyDataCount ? "Axel F: OK" : "Axel F: part OK");
                extra = (next_idx >= kMelodyDataCount) ? (WORD)0xFFFF : (WORD)next_idx;
            } else if (msub == 1) {
                extra = (WORD)kMelodyDataCount;
            }
            break;
        }
        case 18:
            break;
        case 79:
            break;
        case 136:
            break;
        default:
            break;
    }

    if (_isAdapterError)
        status_success(4, extra);
    else
        status_success(3, extra);
}
