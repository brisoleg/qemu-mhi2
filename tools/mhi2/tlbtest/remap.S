.syntax unified
.cpu cortex-a9
.arm
.global _start
_start:
    cpsid if
    ldr sp, =0x600f0000
    ldr r4, =0x60004000
    add r11, r4, #0x1000
    mov r1, #0
    mov r2, #0
1:  str r1, [r4, r2, lsl #2]
    add r2, r2, #1
    cmp r2, #4096
    bne 1b
    ldr r2, =0x60000c02
    str r2, [r11, #0x800]
    add r2, r2, #0x100000
    str r2, [r11, #0x804]
    str r2, [r11, #0xc00]
    add r2, r2, #0x100000
    str r2, [r11, #0x808]
    mov r2, #3
    mcr p15, 0, r2, c3, c0, 0
    mcr p15, 0, r4, c2, c0, 0
    dsb
    isb
    mrc p15, 0, r0, c1, c0, 0
    orr r0, r0, #1
    mcr p15, 0, r0, c1, c0, 0
    isb
    ldr r1, =0x60100000
    ldr r2, =0x60200000
    mov r0, #17
    str r0, [r1]
    mov r0, #34
    str r0, [r2]
    ldr r3, =0x70000000
    ldr r8, =50000
    mov r9, #0
2:  tst r8, #1
    moveq r6, #17
    movne r6, #34
    moveq r7, r1
    movne r7, r2
    orr r7, r7, #0xc00
    orr r7, r7, #2
    str r7, [r11, #0xc00]
    dsb
    mcr p15, 0, r9, c8, c7, 0
    dsb
    isb
    ldr r5, [r3]
    cmp r5, r6
    bne fail
    and r10, r8, #63
    add r10, r10, #1
3:  ldr r5, [r3, r10, lsl #12]
    subs r10, r10, #1
    bne 3b
    ldr r5, [r3]
    cmp r5, r6
    bne fail
    subs r8, r8, #1
    bne 2b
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
ok: .asciz "50000 ARM page remaps OK\n"
bad: .asciz "STALE PAGE\n"
