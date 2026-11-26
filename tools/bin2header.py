#!/usr/bin/env python3
"""Embed the stage 2 image in the builder: stage2.bin -> stage2-bin.h.

Checks that the image is the MMCE fast-load stage 2 this project expects:
CPU interrupts masked at entry and the direct BIOS FlushCache handoff
(stage2/handoff.s), not upstream's COP0 reboot hook.
"""
import argparse
import struct
from pathlib import Path

ENTRY_MASKS_IRQS = struct.pack('<I', 0x40806000)          # mtc0 $zero, $12
DIRECT_HANDOFF = struct.pack('<IIIII', 0x8c9f0000,         # lw $ra, 0($a0)
                             0x8c9c0004,                    # lw $gp, 4($a0)
                             0x8c9d0008,                    # lw $sp, 8($a0)
                             0x08000028,                    # j 0xa0
                             0x24090044)                    # li $t1, 0x44
COP0_BREAKPOINT = struct.pack('<I', 0xeb800000)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('header', type=Path)
    parser.add_argument('--limit', type=lambda v: int(v, 0), required=True,
                        help='size of the bootstrap window in bytes')
    args = parser.parse_args()

    image = args.binary.read_bytes()
    if not 0 < len(image) <= args.limit:
        raise SystemExit(f'stage 2 is {len(image)} bytes; the window holds {args.limit}')
    if image[:4] != ENTRY_MASKS_IRQS:
        raise SystemExit('stage 2 must mask CPU interrupts at entry')
    if DIRECT_HANDOFF not in image or COP0_BREAKPOINT in image:
        raise SystemExit('stage 2 must use the direct FlushCache handoff')

    rows = ['    ' + ', '.join(f'0x{b:02x}' for b in image[i:i + 16]) + ','
            for i in range(0, len(image), 16)]
    args.header.write_text(
        '/* Generated from stage2.bin by tools/bin2header.py. Do not edit. */\n'
        f'static const unsigned char stage2_bin[{len(image)}] = {{\n'
        + '\n'.join(rows) + '\n};\n')


if __name__ == '__main__':
    main()
