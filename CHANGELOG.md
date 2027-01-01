# Changelog

## 1.1.0 (2027-01-01)

- `BOOT.EXE` loads at the fastest rate the console and its controllers allow
  (ps1-exe-loader 1.1.0), not at the standard rate any more: four seconds instead of 24
  for the 404 KB of the MMCE Launcher, measured on one PAL console.
- A damaged `BOOT.EXE` is reported if the file has a checksum.
- Built with ps1-mmce 1.1.0, which copes better with an SD card that is slow for a moment.

## 1.0.0 (2026-12-10)

First release.

- FreePSXBoot memory card images for every supported BIOS revision that start
  ps1-exe-loader, which boots `BOOT.EXE` from the SD card of an MMCE device.
- Stage 2 loads the loader with MMCE bulk reads (command 0x42).
- `sd2psx-sd/` package with the card images in the sd2psXtd folder layout.
- Requires ps1-mmce 1.x and ps1-exe-loader 1.x; the build checks both.
- Docker build and GitHub Actions CI.
