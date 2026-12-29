.syntax unified
.cpu cortex-a9
.arm
.global _start
_start:
    cpsid if
    mrs r4, cpsr
    cpsie i
    mrs r5, cpsr
    eor r5, r5, r4
    cmp r5, #128
    bne fail
    cpsid i
    mrs r5, cpsr
    eor r5, r5, r4
    tst r5, #0xff
    bne fail
    mov r4, #0
    mov r5, #0
    ldr r6, =4000000
    ldr r7, =thumb_plus
    mov r8, #0
loop:
    blx r7
    add r5, r5, #3
    cmp r5, r4
    bne fail
    cpsie i
    cpsid i
    tst r6, #63
    bne 1f
    mcr p15, 0, r8, c8, c7, 0
    dsb
    isb
1:
    subs r6, r6, #1
    bne loop
    ldr r5, =12000000
    cmp r4, r5
    bne fail
    ldr r1, =ok
    mov r0, #4
    svc 0x123456
    ldr r1, =0x20026
    mov r0, #24
    svc 0x123456
fail:
    ldr r1, =bad
    mov r0, #4
    svc 0x123456
    ldr r1, =0x20023
    mov r0, #24
    svc 0x123456
.thumb
.thumb_func
thumb_plus:
    adds r4, r4, #3
    bx lr
ok: .asciz "ARM-Thumb IRQ TLB OK\n"
bad: .asciz "FAIL\n"
