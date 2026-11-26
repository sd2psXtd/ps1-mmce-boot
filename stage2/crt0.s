/*

MIT License

Copyright (c) 2019 PCSX-Redux authors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

*/

    .section .start, "ax", @progbits
    .set noreorder
    .align 2
    .global main
    .global _start
    .type _start, @function

_start:
    # Polling stage 2 owns SIO; do not inherit an enabled BIOS IRQ handler.
    mtc0 $zero, $12
    nop
    nop

    # Write-only red entry checkpoint, before BSS or stack use. Keep the
    # BIOS display timing until main configures the region-specific mode.
    lui   $t0, 0xbf80
    lui   $t1, 0x0100
    sw    $t1, 0x1814($t0)       # reset GP0 command FIFO
    lui   $t1, 0x0200
    ori   $t1, $t1, 0x00ff
    sw    $t1, 0x1810($t0)       # red fill
    sw    $zero, 0x1810($t0)     # VRAM origin
    lui   $t1, 0x00f0
    ori   $t1, $t1, 0x0140
    sw    $t1, 0x1810($t0)       # 320 x 240
    lui   $t1, 0x0500
    sw    $t1, 0x1814($t0)       # display origin
    lui   $t1, 0x0300
    sw    $t1, 0x1814($t0)       # display enable

    la    $t0, __bss_start
    la    $t1, __bss_end

    beq   $t0, $t1, _bss_init_skip
    nop

_bss_init:
    sw    $0, 0($t0)
    addiu $t0, 4
    bne   $t0, $t1, _bss_init
    nop

_bss_init_skip:

    j     main
    nop
