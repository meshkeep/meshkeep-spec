# Bench run 2026-12-20: release gate on meshkeep-firmware f34c3934

Refs #355. The plan below was committed before the first seeded trial ([the plan commit](https://github.com/meshkeep/meshkeep-spec/commits/bench-release-gate-f34c3934)); results follow it.

- Firmware: meshkeep-firmware main `f34c39345f8499d13d3ff798841124e398356315` (checked: main's head, nothing newer). `mkhost` from meshkeep-core main `6ee625d204f0ca010061f1d6d22f194190024c99` (head), aarch64, sha256 `ad7ce16e9769c79063da638a778afe88a502cd2bdc874e2aff557defdc2bbdd3`.
- Bench settings only: 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, minimum power, the `mkhost bench` guard.

## Result in short

- **All four compat/gate runs PASS on f34c3934**: companion layout C, companion layout D, and the depot run, each PASS on the first and only run; every step passes and none was skipped. This supports the COMPAT.md records for the depot and the companion.
- **Release-style merged image reproduced byte for byte.** The workflow's `mk_companion_Heltec_v3_usb-...-merged.bin` is exactly what `esptool merge-bin` makes from its bootloader, partition table and app. The 5-trial smoke on the same bootloader and table around the bench app: **5 of 5 PASS**.
- **App-only update on the 0.2.0 table**: the companion stays off and prints `meshkeep: companion off: no mkjournal partition: flash the full image`; `mkhost` reports stock firmware.
- **100 reboots**: all 100 showed the ROM boot line, journal `d1b974a4` first 0 next 401 unchanged, faults 0x00.

## 1. Release-style merged image and smoke

The release workflow was dispatched as a dry run on main ([run 50599635678](https://github.com/meshkeep/meshkeep-firmware/actions/runs/50599635678), `release-bundle-dry-run`). Its gate logged no depot or companion record for this commit (`COMPAT.md` has none for f34c3934), which is what these runs address. Hashes from its [SHA256SUMS](release-dryrun-SHA256SUMS.txt):

| Image | sha256 |
|---|---|
| `mk_companion_Heltec_v3_ble-...-merged.bin` | `87273d6cb3755e372c04a05dfaa9259820dfbdc6cdfd94a37e97156fa9315937` |
| `mk_companion_Heltec_v3_usb-...-merged.bin` | `c979134280d976db786f6e36aa7b94edbc585f7a7f7fbffa9410321bbc6a340d` |
| `mk_companion_Heltec_v3_usb-....bin` (app only) | `e5e3652ed5c8aa7705c7afd965c7cda077bda8e1bf4567276e4c466a5c197f48` |
| `mk_depot_Heltec_v3-...-merged.bin` | `b111e41965a89d84691a6ae07a57bdefe9e038c8523c9a806924f1e7e51003c1` |

The ble and usb merged images carry the same bootloader (first 0x8000 bytes, sha256 `1f17df07...`; sha256 of the extracted bootloader file `1776e4dd...`, the one every earlier bench flash used) and the same partition table (nvs 0x9000, otadata 0xe000, app0 0x10000 3264K, app1 0x340000 3200K, mkjournal 0x660000 64K, spiffs 0x670000 1536K, coredump 0x7f0000 64K). Taking the bootloader and table out of the release usb image and merging them with its own app (`esptool --chip esp32s3 merge-bin --flash-mode dio --flash-freq 80m --flash-size 8MB`, the arguments of `merge-bin.py`) gives a file identical to the release merged image (sha256 `c9791342...`, cmp equal).

A release image boots on UK settings and fails the bench guard, and the ble image has no USB protocol to drive, so the smoke image is that same merge around the `_bench` usb app (`5621efdb66ce75ad1264566313268be77e2defa2daa6ee6eef569f43d580dcbd`): `4d9aeaf24450cacd9ce56e091b8014d201b2d99651bf924f274f041c616dfe19`. The release images themselves were not flashed (they would transmit on UK settings). Flashed with an erase first; table read back in [ptable-smoke.txt](logs/ptable-smoke.txt). The first `HELLO` 15 s after the flash got no reply (first boot after an erase), the trials that followed all connected.

Smoke, seeds 20261271 to 20261275 (offsets 199, 2153, 508, 1271, 1465 ms, from the plan), `mkhost bench c3 --rts-seed`: **5 of 5 PASS**, same journal `d1b974a4` every time, every pushed event present in order ([smoke](smoke)).

## 2. App-only update on the old table

Erase, 0.2.0 bench companion at 0x0, 0x8000, 0x10000 (table without `mkjournal`, [ptable-oldtable.txt](logs/ptable-oldtable.txt)), then only the new bench app at 0x10000. The table is unchanged ([ptable-after-apponly.txt](logs/ptable-after-apponly.txt)) and the boot output ([apponly-boot.log](logs/apponly-boot.log)) is:

```
meshkeep: bench radio 869.462 MHz, bw 62.5, sf 8, cr 4/8, tx -9 dBm, repeat off, no adverts
meshkeep: companion off: no mkjournal partition: flash the full image
```

`mkhost radio hello` answers "stock firmware: no Meshkeep ops", so the board runs as a stock companion until the merged image is written.

## 3. 100 reboots with proof

[reboots.tsv](logs/reboots.tsv): each iteration is an RTS hardware reset with the serial boot text captured; the columns are the ROM line, the reset reason, the `meshkeep:` boot line and the `HELLO` after it (no clock set, so nothing is appended). All 100 rows show `ESP-ROM:esp32s3-20210327` and `rst:0x1 (POWERON)` (so each reboot happened) and `faults 0x00 clock 0 journal d1b974a4 first sequence 0 next sequence 401`. The loop is [scripts/reboot_loop.py](scripts/reboot_loop.py).

## 4. Compat runs

Bench: `pi@radio1` (Heltec V3, Wio 1) and Wio 2 stock repeater on `pi@radio2` through a loopback line bridge and an ssh tunnel on port 7002 only (stopped afterwards). Stock: meshcore-dev `a2921870`, bench settings (Wio companion `f46cf794...`; Heltec stock companion `75bc07c8...` from the S20 bench images; Wio 2 stock repeater, repeat on). The guard confirmed 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, -9 dBm before each transmit. Dry run first in each case.

| Run | Under test | Observer | Result | Evidence |
|---|---|---|---|---|
| Companion layout C | Heltec `mk_companion_Heltec_v3_usb_bench` in the release-style merged flash (above) | Wio 1 stock companion | PASS | [runC/compat-1797755310](runC/compat-1797755310) |
| Companion layout D | Wio 1 `mk_companion_WioTrackerL1_usb_bench` `firmware.zip` (`fa9a6501...`, DFU) | Heltec stock companion (erase, then the stock images) | PASS | [runD/compat-1797755584](runD/compat-1797755584) |
| Depot | Heltec `mk_depot_Heltec_v3_bench` `firmware.bin` (`9d11b9fe...`, CI run 50593468325) with the `8mb.csv` table (`3946a1c0...`, unchanged since 542d3f26) and the 0.2.0 bench bootloader, erase first, depot claimed and added with a fresh test invite (depot 78ead4f5) | Wio 1 stock companion | PASS | [runDepot/compat-1797755853](runDepot/compat-1797755853) |

Companion C and D: 7 steps pass (stock handshake and contact sync clear of Meshkeep frames, adverts, channel messages, direct messages, path discovery and trace, Meshkeep flood relayed by the stock repeater). Depot: 16 steps pass. No step failed or was skipped in any run, and nothing was retried.

## Hashes

`mkhost` (meshkeep-core `6ee625d204f0ca010061f1d6d22f194190024c99`, aarch64) `ad7ce16e9769c79063da638a778afe88a502cd2bdc874e2aff557defdc2bbdd3`; Wio `firmware.zip` `fa9a6501fd909c989e56c6c51718d4ec1aa9a6fa93aa4b69e9f9a1dde3d3c3f6`; depot `firmware.bin` `9d11b9fe6ba4b8b56b8e322b67771184912495d7f20d10a1307400493791e1b9`; bootloader `1776e4dd896a69d0a5c2e79957b0e2a88aa4129b1381d6478683515a1f6af343`; stock Heltec companion `firmware.bin` `75bc07c848d4444dd1286c9583896b7336317b8ae78cb16bde1185c259a592af`. [sha256.txt](sha256.txt) covers this directory (`sha256sum -c`).

## Limits

- A merged flash writes 0xff over nvs and otadata (the merged image spans 0x0 to the end of the app), so settings held in nvs are wiped; records in spiffs and the journal survive.
- The release ble image was not flashed or run; it shares its bootloader and table with the usb image, which was reproduced.
- Resets, not power cuts.

## Restored afterwards

- Heltec: UK depot by `uk/go.sh` (erase and reflash, reset), read back 869.618 MHz, 62.5 kHz, SF 8, CR 8 (4/8), tx 10, repeat off, name "Meshkeep test depot" ([go.sh output](logs/heltec-uk-go.out), [readback](logs/heltec-uk-readback.log)).
- Wio 1: stock bench companion (`img/wio-companion-bench.zip`, f46cf794...), `mkhost radio hello` reports stock firmware.
- Wio 2 not flashed; the radio2 bridge and the tunnel were stopped.

## Plan

1. Release-style merged image: the `meshkeep-release` workflow was run as a dry run on main (run 50599635678); its `-merged.bin` for `mk_companion_Heltec_v3_ble` and `_usb` are the exact release images. A release image boots on UK settings and fails the bench guard, so the smoke image is the same merge (the release bootloader and partition table, taken from the release image, and `esptool merge-bin` with the flags of `merge-bin.py`) around the `_bench` app image. As proof the merge is the workflow's, the same merge around the release app image is compared byte for byte with the release merged image. Flashed with an erase. Smoke: 5 `bench c3 --rts-seed` trials, seeds 20261271 to 20261275 (offsets 199, 2153, 508, 1271, 1465 ms), no retry.
2. App-only update: erase, flash the 0.2.0 bench companion at its own table, then only the new app at 0x10000; the serial boot output is captured and the "flash the full image" line quoted.
3. 100 reboots with nothing appended, each a hardware reset with its serial boot text captured; an iteration counts only if the ROM boot line is seen, and the journal ID and next sequence are read after it.
4. Compat on this commit with `mkhost bench compat`: companion layouts C and D as in [2026-12-19-s20-compat](../2026-12-19-s20-compat/README.md), and the depot run as in [2026-12-19-depot-542d3f26](../2026-12-19-depot-542d3f26/README.md), from the `_bench` images of CI run 50593468325.

No failed run is repeated to reach a pass; at most one rerun to separate a bench fault, both reported. Restore afterwards: Heltec to the UK depot (`uk/go.sh`), Wio 1 to the stock bench companion.
