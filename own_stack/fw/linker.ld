ENTRY(resetHandler)

SECTIONS
{
    . = 0x20000000;
    .text : {
        *(.vectors)
        *(.text .text.*)
    }
    .rodata : {
        *(.rodata .rodata.*)
    }
    .data : {
        *(.data .data.*)
    }
    .bss (NOLOAD) : ALIGN(4) {
        __bss_start = .;
        *(.bss .bss.* COMMON)
        __bss_end = .;
    }
    /DISCARD/ : {
        *(.comment .note .ARM.attributes .eh_frame .interp .dynamic .dynsym .dynstr)
    }
}
