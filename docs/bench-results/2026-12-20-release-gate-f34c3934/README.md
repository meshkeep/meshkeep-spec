# Bench run 2026-12-20: release gate on meshkeep-firmware f34c3934

Plan, committed before the first seeded trial. Results are added in a later commit. Refs #355.

- Firmware: meshkeep-firmware main `f34c39345f8499d13d3ff798841124e398356315` (checked: main's head, nothing newer). `mkhost` from meshkeep-core main `6ee625d204f0ca010061f1d6d22f194190024c99` (head), aarch64, sha256 `ad7ce16e9769c79063da638a778afe88a502cd2bdc874e2aff557defdc2bbdd3`.
- Bench settings only: 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, minimum power, the `mkhost bench` guard.

## Plan

1. Release-style merged image: the `meshkeep-release` workflow was run as a dry run on main (run 50599635678); its `-merged.bin` for `mk_companion_Heltec_v3_ble` and `_usb` are the exact release images. A release image boots on UK settings and fails the bench guard, so the smoke image is the same merge (the release bootloader and partition table, taken from the release image, and `esptool merge-bin` with the flags of `merge-bin.py`) around the `_bench` app image. As proof the merge is the workflow's, the same merge around the release app image is compared byte for byte with the release merged image. Flashed with an erase. Smoke: 5 `bench c3 --rts-seed` trials, seeds 20261271 to 20261275 (offsets 199, 2153, 508, 1271, 1465 ms), no retry.
2. App-only update: erase, flash the 0.2.0 bench companion at its own table, then only the new app at 0x10000; the serial boot output is captured and the "flash the full image" line quoted.
3. 100 reboots with nothing appended, each a hardware reset with its serial boot text captured; an iteration counts only if the ROM boot line is seen, and the journal ID and next sequence are read after it.
4. Compat on this commit with `mkhost bench compat`: companion layouts C and D as in [2026-12-19-s20-compat](../2026-12-19-s20-compat/README.md), and the depot run as in [2026-12-19-depot-542d3f26](../2026-12-19-depot-542d3f26/README.md), from the `_bench` images of CI run 50593468325.

No failed run is repeated to reach a pass; at most one rerun to separate a bench fault, both reported. Restore afterwards: Heltec to the UK depot (`uk/go.sh`), Wio 1 to the stock bench companion.
