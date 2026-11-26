# Enter the payload the way the BIOS starts a program: jump to A0h:44h
# (FlushCache) with the payload's entry point in $ra, so FlushCache "returns"
# into it with a clean instruction cache. Like tonyhax's FreePSXBoot path,
# this replaces upstream FreePSXBoot's reboot through a COP0 breakpoint.
#
# $a0 = pointer to the payload header: entry point, gp, sp (stage2.c).

    .section .text
    .global handoff
    .set noreorder

handoff:
    lw    $ra, 0x0($a0)
    lw    $gp, 0x4($a0)
    lw    $sp, 0x8($a0)
    j     0xa0
    addiu $t1, $zero, 0x44
