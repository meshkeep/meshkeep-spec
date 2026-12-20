# Bench run 2026-12-20: release gate on meshkeep-firmware d4874392

Plan, committed before the first seeded trial. Results follow in a later commit. Refs #355. Method as in [2026-12-20-release-gate-f34c3934](../2026-12-20-release-gate-f34c3934/README.md).

- Firmware: meshkeep-firmware main `d48743921d41c279bfaa67fd4a1e2ca9033515cc` (checked at the start: main's head). `_bench` images from its "Meshkeep builds" run 50638085267 (green). Core pinned `bbe9f80`.
- `mkhost` from meshkeep-core main `8b9bb6c1652c28816fdcac8f28e8c65bafce3b26` (head), aarch64.
- Bench settings only: 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, minimum power, `mkhost bench` guard.
- 0.2.1 is firmware `d8e4a95` (release tag `meshkeep-v0.2.1-upstream-1.19.0`). Release images boot on UK settings and would transmit when provisioned, so the "0.2.1 image" below is the 0.2.1 release bootloader and partition table with the `_bench` app from the 0.2.1 commit's build (run 50603885861); the release merged images are reproduced byte for byte from their parts to show the merge is the workflow's.

## Plan

1. Release workflow dry run on main (run 50643915001); reproduce its merged usb companion and depot images with `esptool merge-bin`. Smoke: bench app in the same merge, erase, 5 trials `bench c3 --rts-seed`, seeds 20261281 to 20261285 (offsets 1841, 2400, 2080, 911, 2485 ms).
2. Upgrade from 0.2.1: erase, 0.2.1 companion merged (bench app), join channel `d4`, 6 messages, read journal; then the new merged image at 0x0 with no erase; expect channel, outbox and journal to survive with no GAP (same partition table; compared), and the NVS reset-pending flag clear (read from the boot log and from the NVS partition).
3. Depot downgrade for core #120: erase, new depot (bench app), claim, add a test invite, run the depot compat (item 4); then 0.2.1's depot merged without erase; expect it to run as a depot with the keyed record readable (`mkhost depot info`, `list`).
4. Compat on this commit: companion C, companion D, depot, as in the f34c3934 round.

No failed run is repeated to reach a pass; at most one rerun to separate a bench fault, both reported. Restore: Heltec UK depot (`uk/go.sh`), Wio 1 stock bench companion.
