ENTRY(reset_stage1)

/* AT91SAM9G20 ROM loads this image into internal SRAM0 (16 KiB) at 0x0. */
SECTIONS
{
    . = 0x00000000;
    .vectors : {
        *(.vectors)
    }
    .text : {
        *(.text .text.*)
    }
    .rodata : {
        *(.rodata .rodata.*)
    }
    .data : {
        *(.data .data.*)
    }
    .bss (NOLOAD) : ALIGN(4) {
        *(.bss .bss.* COMMON)
    }
    /DISCARD/ : {
        *(.comment .note .ARM.attributes .eh_frame .interp .dynamic .dynsym .dynstr)
    }
}
