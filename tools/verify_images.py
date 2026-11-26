#!/usr/bin/env python3
"""Verify generated MMCE Boot card images against their inputs.

Every card must be a mirrored 128 KiB image carrying the unmodified stage 2
from frame 65 on, then the payload header frame and the unmodified payload
(the loader's program text). The cards must cover all three regions.
"""
import argparse
import re
import struct
import sys
from pathlib import Path

CARD_SIZE = 128 * 1024
FRAME = 128
FIRST_FRAME = 65                      # frame 64 is the builder's dummy frame
SIGNATURE = b'FREEPSXBOOT FASTLOAD PAYLOAD'
NAME = re.compile(r'^mmce-boot-(\d\.\d-\d{4}-\d{2}-\d{2}-([AEI])-[0-9a-f]{8})\.mcd$')


def payload_of(exe):
    if exe[:8] != b'PS-X EXE':
        raise SystemExit('payload is not a PS-X EXE')
    pc, gp, load, size = struct.unpack_from('<IIII', exe, 0x10)
    sp = sum(struct.unpack_from('<II', exe, 0x30)) or 0x801ffff0   # builder default
    body = exe[2048:2048 + size]
    if not size or len(body) != size:
        raise SystemExit('payload EXE is truncated')
    return pc, gp, sp, load, body


def images_in(directory):
    found = {}
    for path in sorted(directory.glob('mmce-boot-*.mcd')):
        match = NAME.fullmatch(path.name)
        if not match:
            raise SystemExit(f'unexpected image name: {path.name}')
        found[match.group(1)] = path
    return found


def verify(directory, payload_exe, stage2):
    pc, gp, sp, load, body = payload_of(payload_exe.read_bytes())
    stage2_image = stage2.read_bytes()
    images = images_in(directory)
    regions = {bios.rsplit('-', 2)[1] for bios in images}
    if regions != {'A', 'E', 'I'}:
        raise SystemExit(f'missing regions: {sorted({"A", "E", "I"} - regions)}')

    for bios, path in images.items():
        card = path.read_bytes()
        if len(card) != CARD_SIZE or card[CARD_SIZE // 2:] != card[:CARD_SIZE // 2]:
            raise SystemExit(f'{path.name}: not a mirrored 128 KiB card')
        at = FIRST_FRAME * FRAME
        if card[at:at + len(stage2_image)] != stage2_image:
            raise SystemExit(f'{path.name}: stage 2 differs from {stage2.name}')
        config = card.index(SIGNATURE) - 20
        fields = struct.unpack_from('<IIIII', card, config)
        if config % FRAME or fields != (pc, gp, sp, load, (len(body) + FRAME - 1) // FRAME):
            raise SystemExit(f'{path.name}: payload header frame does not match the payload')
        start = config + FRAME
        if card[start:start + len(body)] != body:
            raise SystemExit(f'{path.name}: payload differs from {payload_exe.name}')
    return len(images)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--payload', type=Path, required=True, help='payload PS-X EXE (mmce-loader.exe)')
    parser.add_argument('--stage2', type=Path, required=True, help='stage2.bin')
    args = parser.parse_args()
    count = verify(args.directory, args.payload, args.stage2)
    print(f'Verified {count} images')


if __name__ == '__main__':
    sys.exit(main())
