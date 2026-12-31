/* Stage 1 vector table for AT91SAM9G20 DataFlash boot (linked at 0x00000000).
 *
 * Boot ROM Valid Image Detection (SAM9G20 datasheet §12.4):
 * - reads the first 8 words via DataFlash 0x0B continuous array read,
 * - 7 of 8 vectors must be B or LDR PC,[PC,#off],
 * - vector 6 at 0x14 holds the image size in bytes (< 16 KiB),
 * - loads that many bytes into internal SRAM0, remaps SRAM0 to 0x0 and jumps to 0x0.
 *
 * The size word at 0x14 is patched by the build script after linking stage1.
 */
    .section .vectors, "ax"
    .arm
    .global _stage1_vectors
_stage1_vectors:
    b reset_stage1              /* 0x00 Reset */
    b .                         /* 0x04 Undefined */
    b .                         /* 0x08 SWI */
    b .                         /* 0x0C Prefetch abort */
    b .                         /* 0x10 Data abort */
    .word 0x00000000            /* 0x14 DataFlash boot image size (patched) */
    b .                         /* 0x18 IRQ */
    b .                         /* 0x1C FIQ */

    .text
    .arm
    .global reset_stage1
reset_stage1:
    msr cpsr_c, #0xD3           /* SVC, IRQ+FIQ masked */
    ldr sp, =0x00003F00         /* top of 16 KiB internal SRAM0 (after remap) */
    ldr r0, =stage1_main
    bx r0
    b .
