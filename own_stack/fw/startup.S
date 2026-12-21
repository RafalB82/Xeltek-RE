/* own_stack firmware startup for AT91SAM9G20, linked at 0x20000000.
 * Modeled on the stock Xeltek algorithm prefix / beketata sded5.s.
 */
    .section .vectors, "ax"
    .arm
    .global _vectors
    .global resetHandler

_vectors:
    b resetHandler
    b .
    b .
    b .
    b .
    b .
    b .
    b .

    ldr pc, [pc, #0x18]
    ldr pc, [pc, #0x18]
    ldr pc, [pc, #0x18]
    ldr pc, [pc, #0x18]
    ldr pc, [pc, #0x18]
    nop
    ldr pc, [pc, #-0xF20]
    ldr pc, [pc, #-0xF20]

    .word resetHandler
    .word undefVector
    .word swiVector
    .word prefetchAbortVector
    .word dataAbortVector

    b resetHandler
undefVector:
    b undefVector
swiVector:
    b swiVector
prefetchAbortVector:
    b prefetchAbortVector
dataAbortVector:
    b dataAbortVector
    b .
    b irqWrapper
    b fiqWrapper

irqWrapper:
    sub lr, lr, #4
    stmfd sp!, {lr}
    mrs lr, spsr
    stmfd sp!, {r0, lr}
    ldr lr, =0xFFFFF000
    ldr r0, [lr, #0x100]
    str lr, [lr, #0x100]
    msr cpsr_c, #0x13
    stmfd sp!, {r1-r3, r12, lr}
    mov lr, pc
    bx r0
    ldmfd sp!, {r1-r3, r12, lr}
    msr cpsr_c, #0x92
    ldr lr, =0xFFFFF000
    str lr, [lr, #0x130]
    ldmfd sp!, {r0, lr}
    msr spsr_cxsf, lr
    ldmfd sp!, {pc}^

fiqWrapper:
    b fiqWrapper

    .text
    .arm
    .global resetHandler
resetHandler:
    ldr r0, =_vectors
    msr cpsr_c, #0xD3
    ldr sp, =0x301000
    stmfd sp!, {r0}

    ldr r0, =LowLevelInit
    mov lr, pc
    bx r0

    ldmfd sp!, {r0}
    ldr r0, =_vectors
    mov r1, #0
    mov r2, #0x200
copy_vectors:
    cmp r1, r2
    ldrcc r3, [r0], #4
    strcc r3, [r1], #4
    bcc copy_vectors

    mov r0, #0x2000
    msr cpsr_c, #0xD1
    mov sp, r0
    sub r0, r0, #0x34
    msr cpsr_c, #0xD2
    mov sp, r0
    sub r0, r0, #0x60
    msr cpsr_c, #0xD7
    mov sp, r0
    sub r0, r0, #4
    msr cpsr_c, #0xDB
    mov sp, r0
    sub r0, r0, #4
    msr cpsr_c, #0x13
    mov sp, r0

    ldr r0, =mmu_init
    mov lr, pc
    bx r0

    mov r0, #0
    mcr p15, 0, r0, c7, c7, 0
    mcr p15, 0, r0, c7, c10, 4
    mcr p15, 0, r0, c8, c7, 0
    mov r0, #0x300000
    mcr p15, 0, r0, c2, c0, 0
    mvn r0, #0
    mcr p15, 0, r0, c3, c0, 0
    mrc p15, 0, r0, c1, c0, 0
    orr r0, r0, #4
    orr r0, r0, #0x1000
    orr r0, r0, #1
    mcr p15, 0, r0, c1, c0, 0
    nop
    nop
    nop

    ldr r0, =main
    mov lr, pc
    bx r0
hang:
    b hang
