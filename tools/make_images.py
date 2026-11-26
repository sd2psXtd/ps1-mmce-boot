#!/usr/bin/env python3
"""Generate the MMCE Boot card images and the sd2psx SD-card package.

For every BIOS version the FreePSXBoot builder supports, two slot-1 cards are
made from the payload (ps1-exe-loader's mmce-loader.exe, which boots BOOT.EXE
from the MMCE device):

  mmce-boot-<bios>-normal.mcd     standard Sony 0x52 sector reads at reload 0x88
                                  (any memory card emulator, e.g. MiSTer)
  mmce-boot-<bios>-superfast.mcd  stage 2 with MMCE bulk reads (command 0x42)
                                  at a calibrated reload (sd2psXtd)

The sd2psx package puts one image type as numbered BootCard channels into
MemoryCards/PS1/BOOT/, labelled with console models and regions.
"""
import argparse
import configparser
import hashlib
import re
import runpy
import shutil
import struct
import subprocess
from pathlib import Path

import verify_images

REGIONS = {'A': 'NTSC-U', 'E': 'PAL', 'I': 'NTSC-J'}
PREFERRED_CHANNEL_1 = '3.0-1997-01-06-E-d786f0b9'   # SCPH-5502/5552 PAL


def check_payload(exe, layout):
    """The payload must be the high-RAM MMCE loader the stage 2 layout expects."""
    pc, gp, load, size = struct.unpack_from('<IIII', exe, 0x10)
    sp = struct.unpack_from('<II', exe, 0x30)
    if exe[:8] != b'PS-X EXE' or pc != load or load != layout['PSX_LOADER_ADDRESS'] or gp:
        raise SystemExit('payload must be mmce-loader.exe, entered at PSX_LOADER_ADDRESS')
    if load + size > layout['PSX_LOADER_REQUEST_ADDRESS'] or sp != (layout['PSX_LOADER_STACK_POINTER'], 0):
        raise SystemExit('payload does not match the loader memory layout')
    if size > 48 * 1024:
        raise SystemExit('payload must fit comfortably in one mirrored card half')


def console_labels(builder_source, bios_versions):
    """Console labels from the builder's model table (the single source)."""
    table = builder_source.read_text().split('modelToBios{', 1)[1].split('};', 1)[0]
    models = {bios: [] for bios in bios_versions}
    for model, version, date, region, crc in re.findall(
            r"\{(\d+), \{(\d+), (\d{8}), '([AEI])', 0x([0-9a-f]{8})\}\}", table):
        version = int(version)
        bios = f'{version // 10}.{version % 10}-{date[:4]}-{date[4:6]}-{date[6:]}-{region}-{crc}'
        if bios not in models:
            raise SystemExit(f'model SCPH-{model} has no generated image')
        models[bios].append('7000W' if model == '70000' else model)
    # Models with several BIOS revisions are absent from the one-to-one table.
    for bios in models:
        version, region = bios.split('-')[0], bios.rsplit('-', 2)[1]
        if version in ('2.0', '2.1', '2.2') and region in 'AE':
            revision = {'2.0': 'early', '2.1': 'middle', '2.2': 'late'}[version]
            models[bios].insert(0, f'{"1001" if region == "A" else "1002"} ({revision})')
        elif version in ('4.4', '4.5') and region in 'AE':
            revision = 'early' if version == '4.4' else 'late'
            models[bios].insert(0, f'{"101" if region == "A" else "102"} ({revision})')
    labels = {}
    for bios, consoles in models.items():
        if not consoles:
            raise SystemExit(f'no console label for {bios}')
        labels[bios] = f'SCPH-{"/".join(consoles)} {REGIONS[bios.rsplit("-", 2)[1]]}'
    if len(set(labels.values())) != len(labels):
        raise SystemExit('ambiguous console channel names')
    return labels


def write_sums(directory, files):
    (directory / 'SHA256SUMS').write_text(''.join(
        f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(directory).as_posix()}\n'
        for path in sorted(files)))


def package_sd_card(out, images, labels, mode, boot_exe):
    package = out / 'sd2psx-sd'
    shutil.rmtree(package, ignore_errors=True)
    cards = package / 'MemoryCards' / 'PS1' / 'BOOT'
    cards.mkdir(parents=True)
    if boot_exe:
        shutil.copyfile(boot_exe, package / 'BOOT.EXE')

    order = sorted(images, key=lambda bios: (bios != PREFERRED_CHANNEL_1, bios))
    ini = ['[ChannelName]']
    table = ['| Channel | Console / region | SD path |', '|---|---|---|']
    for channel, bios in enumerate(order, 1):
        target = cards / f'BootCard-{channel}.mcd'
        shutil.copyfile(images[bios], target)
        ini.append(f'{channel}={labels[bios]}')
        table.append(f'| {channel} | {labels[bios]} | `{target.relative_to(package).as_posix()}` |')
    ini += ['', '[Settings]', f'MaxChannels={len(order)}', '', '']
    (cards / 'BootCard.ini').write_text('\n'.join(ini))
    config = configparser.ConfigParser()
    config.read(cards / 'BootCard.ini')
    assert config.getint('Settings', 'MaxChannels') == len(config['ChannelName']) == len(order)

    reads = ('standard 0x52 sector reads at reload 0x88' if mode == 'normal' else
             'MMCE bulk reads (command 0x42), calibrated from reload 0x11 down to 0x88')
    readme = [
        '# MMCE Boot SD-card package', '',
        'Copy the contents of this folder to the root of the sd2psx SD card.',
        ('`BOOT.EXE` is the program these cards start.' if boot_exe else
         'Put the program to start as `BOOT.EXE` in the SD root.'),
        'Select the channel for your console model, use memory card slot 1, enable the',
        'PS1 BootCard setting, then power on with the disc lid open and open the BIOS',
        'memory card manager.', '',
        f'All channels use the `{mode}` image type: {reads}.',
        'For models with several revisions, try the early/middle/late channels.', '',
    ] + table
    (package / 'README.md').write_text('\n'.join(readme) + '\n')
    write_sums(package, [p for p in package.rglob('*') if p.is_file()])
    return len(order)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--builder', type=Path, required=True, help='freepsxboot-builder executable')
    parser.add_argument('--builder-source', type=Path, required=True, help='builder.cc (console model table)')
    parser.add_argument('--payload', type=Path, required=True, help='mmce-loader.exe')
    parser.add_argument('--stage2', type=Path, required=True, help='stage2.bin')
    parser.add_argument('--layout', type=Path, required=True, help="ps1-exe-loader's tools/loader_layout.py")
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--sd-mode', choices=('normal', 'superfast'), default='superfast')
    parser.add_argument('--boot-exe', type=Path, help='optional program to include as BOOT.EXE')
    args = parser.parse_args()

    layout = runpy.run_path(str(args.layout), run_name='loader_layout')['LAYOUT']
    check_payload(args.payload.read_bytes(), layout)

    args.out.mkdir(parents=True, exist_ok=True)
    for old in args.out.glob('mmce-boot-*.mcd'):
        old.unlink()
    for mode in ('normal', 'superfast'):
        command = [str(args.builder), '-all', '-slot', '1', '-in', str(args.payload),
                   '-out', str(args.out / f'mmce-boot-$-{mode}.mcd')]
        if mode == 'superfast':
            command.insert(1, '-fastload')
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)

    count = verify_images.verify(args.out, args.payload, args.stage2)
    images = verify_images.images_in(args.out)
    labels = console_labels(args.builder_source, images['normal'])

    manifest = [
        '# MMCE Boot card images', '',
        'Slot-1 FreePSXBoot cards that start the MMCE loader, which boots `BOOT.EXE`',
        'from the SD root of the MMCE device. `normal` cards use standard sector reads',
        '(any card emulator); `superfast` cards use MMCE bulk reads (sd2psXtd).', '',
        '| BIOS | Consoles | Normal | Superfast |', '|---|---|---|---|',
    ] + [f'| `{bios}` | {labels[bios]} | `{images["normal"][bios].name}` | `{images["superfast"][bios].name}` |'
         for bios in sorted(images['normal'])]
    (args.out / 'IMAGES.md').write_text('\n'.join(manifest) + '\n')
    write_sums(args.out, list(args.out.glob('mmce-boot-*.mcd')) + [args.out / 'IMAGES.md'])

    channels = package_sd_card(args.out, images[args.sd_mode], labels, args.sd_mode, args.boot_exe)
    print(f'{count} BIOS versions: {2 * count} images in {args.out}, '
          f'{channels} {args.sd_mode} channels in {args.out / "sd2psx-sd"}')


if __name__ == '__main__':
    main()
