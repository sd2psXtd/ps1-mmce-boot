# ps1-mmce-boot

**FreePSXBoot memory card images that boot `BOOT.EXE` from the SD card of an MMCE device.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Target: PlayStation](https://img.shields.io/badge/target-PlayStation-lightgrey)

Insert the card image in memory card slot 1, power on the console with the
disc lid open and open the BIOS memory card manager. The
[FreePSXBoot](https://github.com/brad-lin/FreePSXBoot) exploit starts the MMCE
loader, which reads `BOOT.EXE` from the SD root of the MMCE device (for example
an sd2psXtd) and runs it. No disc, modchip or cheat cartridge is needed.

## How it works

```
BIOS memory card manager
  └─ FreePSXBoot exploit (card directory)
       ├─ normal:    BIOS sector reads load the MMCE loader       (any card emulator)
       └─ superfast: stage 2 loads it with MMCE bulk reads         (sd2psXtd)
            └─ MMCE loader (ps1-exe-loader) at 0x801f1000
                 └─ opens BOOT.EXE through MMCE FS, restores the BIOS kernel, starts it
```

Two image types are built for every console BIOS that FreePSXBoot supports:

| Image | Loads the MMCE loader with | Use with |
|---|---|---|
| `normal` | Standard Sony sector reads (`0x52`, reload `0x88`) | Any memory card emulator, e.g. MiSTer |
| `superfast` | Stage 2: MMCE bulk reads (`0x42`) at a calibrated reload, starting at `0x11` | sd2psXtd |

The superfast stage 2 finds its header with standard reads, verifies each
candidate reload by reading the header twice, and enters the loader through
BIOS FlushCache. It shows its progress as full-screen colours (see
`stage2/stage2.c`).

## Building

Place the dependencies beside this repository:

```
ps1-mmce/          https://github.com/sd2psXtd/ps1-mmce
ps1-exe-loader/    https://github.com/sd2psXtd/ps1-exe-loader
ps1-mmce-boot/
```

Requirements: CMake 3.20+, Python 3, a host C++17 compiler and a MIPS cross GCC
(`mipsel-linux-gnu-gcc`; set `-DMIPS_PREFIX=mipsel-none-elf-` for a bare-metal
toolchain).

```sh
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure
```

Or with Docker, from this directory:

```sh
docker build -t ps1-mmce-boot-builder .
docker run --rm -v "$PWD/..:/work" ps1-mmce-boot-builder
```

### Options

| CMake variable | Default | Meaning |
|---|---|---|
| `MMCE_BOOT_SD_MODE` | `superfast` | Image type placed in the sd2psx package |
| `MMCE_BOOT_EXE` | — | Program to include as `BOOT.EXE` in the sd2psx package |
| `LOADER_ROOT`, `SDK_ROOT` | `../ps1-exe-loader`, `../ps1-mmce` | Dependency checkouts |
| `MIPS_PREFIX` | `mipsel-linux-gnu-` | Cross toolchain prefix |

## Output

Everything is written to `build/images/`:

- `mmce-boot-<bios>-normal.mcd` and `mmce-boot-<bios>-superfast.mcd`: 128 KiB
  slot-1 card images for each of the 22 supported BIOS versions.
- `IMAGES.md`: which BIOS version belongs to which console models.
- `sd2psx-sd/`: ready-to-copy SD card contents for sd2psXtd. The images are
  numbered BootCard channels in `MemoryCards/PS1/BOOT/` with console names in
  `BootCard.ini`, plus a README listing the channels.
- `SHA256SUMS` for the images and for the package.

## Using the images

1. Back up the virtual card first: installing an image replaces the whole card.
2. Find your console's BIOS in `IMAGES.md` (on sd2psXtd, copy `sd2psx-sd/` to
   the SD root and pick the channel for your console model instead).
3. Put the program to start in the SD root as `BOOT.EXE`. It must be a PS-X
   EXE loading between `0x80010000` and `0x801f1000`; the loader rejects others.
4. Use the card in **slot 1**, with a standard controller in port 1. Power on
   with the disc lid open and enter the memory card manager.

## Repository layout

| Path | Content |
|---|---|
| `builder/` | FreePSXBoot card image builder (host C++); `stage2-bin.h` is generated |
| `stage2/` | Fast-load stage 2 (MIPS-I) with its own CMake build |
| `tools/` | `bin2header.py`, `make_images.py` (images and SD package), `verify_images.py` |
| `cmake/` | Toolchain file for the stage 2 cross build |

Every address comes from `ps1-exe-loader`'s memory layout (`src/loader_layout.h`):
stage 2 is linked at `PSX_BOOTSTRAP_ADDRESS`, and the linker script and the
generator check the limits. `verify_images.py` (also run by CTest) checks that
every card carries the unmodified stage 2 and loader.

## Credits and licenses

MIT, see [LICENSE](LICENSE). Based on:

- [FreePSXBoot](https://github.com/brad-lin/FreePSXBoot) by brad-lin (exploit)
  and Nicolas "Pixel" Noble (builder), MIT, see [LICENSE.freepsxboot](LICENSE.freepsxboot).
- The sd2psXtd fast-load fork,
  [Freesd2psXtdBoot](https://github.com/sd2psXtd/FreePSXBoot/tree/Freesd2psXtdBoot)
  (commit `aec6aeb`), from which stage 2 is derived. Local changes: high-RAM
  placement, the direct FlushCache handoff, the calibrated bulk reload and the
  progress colours.
- Hardware headers, the startup code and the linker script from
  [PCSX-Redux](https://github.com/grumpycoders/pcsx-redux) (MIT; notices in the files).
- The FlushCache handoff follows [tonyhax](https://github.com/socram8888/tonyhax).
