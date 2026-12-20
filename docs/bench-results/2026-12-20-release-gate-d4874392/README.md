# Bench run 2026-12-20: release gate on meshkeep-firmware d4874392

Refs #355. The plan below was committed before the first seeded trial; results follow it. Method as in [2026-12-20-release-gate-f34c3934](../2026-12-20-release-gate-f34c3934/README.md).

- Firmware: meshkeep-firmware main `d48743921d41c279bfaa67fd4a1e2ca9033515cc` (checked at the start: main's head). `_bench` images from its "Meshkeep builds" run 50638085267 (green). Core pinned `bbe9f80`.
- `mkhost` from meshkeep-core main `8b9bb6c1652c28816fdcac8f28e8c65bafce3b26` (head), aarch64.
- Bench settings only: 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, minimum power, `mkhost bench` guard.
- 0.2.1 is firmware `d8e4a95` (release tag `meshkeep-v0.2.1-upstream-1.19.0`). Release images boot on UK settings and would transmit when provisioned, so the "0.2.1 image" below is the 0.2.1 release bootloader and partition table with the `_bench` app from the 0.2.1 commit's build (run 50603885861); the release merged images are reproduced byte for byte from their parts to show the merge is the workflow's.

## Result in short

- **All compat runs PASS on d4874392**: companion layout C, companion layout D (on the single rerun, see below) and the depot run. Every step passes, none skipped.
- **Release-style merged images reproduced byte for byte** (usb companion and depot, new and 0.2.1). Smoke: **5 of 5 PASS**.
- **Upgrade from 0.2.1 without erase**: channel `d4`, 6 queued messages and the journal survived; **no GAP** (same journal ID `a361be2f`, the old cursor read straight on); partition table byte-identical; NVS reset-pending flag clear.
- **Depot downgrade to 0.2.1 without erase**: still runs as a depot (same depot id `2f5e99ea`, password, channel, held record), partition table identical.

## 1. Release-style image and smoke

Dry run of the release workflow on main: [run 50643915001](https://github.com/meshkeep/meshkeep-firmware/actions/runs/50643915001) ([SHA256SUMS](release-dryrun-SHA256SUMS.txt)); new usb companion merged `e274f85153103db54c636927a3819342e6048da289f097ca881f1d5a76ec6978`, new depot merged `ee2d8c879582dce296e1685c0986258eb7b5317baa19eeef00e64cb199c9c422`. For each of those and for the 0.2.1 release usb companion and depot merged images, the bootloader and partition table cut out of the image plus its own app, through `esptool --chip esp32s3 merge-bin --flash-mode dio --flash-freq 80m --flash-size 8MB`, give a file `cmp`-identical to the release image. The new and 0.2.1 images share bootloader and table (companion and depot each). As before, the release images were not flashed (UK settings); the bench images are the same merge around the `_bench` apps: new companion `a6d08aec837d624498540341f634a87044602728e2beed324cad48bd90d81135` (app `181ea0d7...`, run 50638085267), 0.2.1 companion `5ff57121...` (app `8fa72fee...`, run 50603885861), new depot `524fc1a9...` (app `d70e06a8...`), 0.2.1 depot `640b83d9...` (app `15b1063f...`).

Smoke, erase first, seeds 20261281 to 20261285 (offsets 1841, 2400, 2080, 911, 2485 ms), `bench c3 --rts-seed`: **5 of 5 PASS** ([smoke](smoke)); table [pt-smoke.txt](logs/pt-smoke.txt).

## 2. Upgrade 0.2.1 to this commit, no erase

Erase, 0.2.1 companion image, channel `d4` joined, 6 messages sent; then the new merged image at 0x0, no erase.

| | 0.2.1 (before) | new image (after) |
|---|---|---|
| Journal | `a361be2f`, first 0, next 25 | `a361be2f`, first 0, next 37 (the boot added 12 events) |
| Outbox | 6 | 6 |
| Channel `d4` | joined | survived (send worked) |
| Cursor 25 from before | | `watch --from a361be2f:25` reads events 25 onwards, no `gap:` line ([watch](logs/up-watch-oldcursor.txt)) |
| Partition table | [before](logs/pt-up-before.txt) | [after](logs/pt-up-after.txt), `cmp` identical |
| NVS flag `mkjournal`/`reset` | none ([nvsflag.py](scripts/nvsflag.py) over the nvs partition) | none, flag clear; the merged flash wiped nvs as documented |
| Boot | | `meshkeep: records restored 9 of 96 ... companion on` ([log](logs/up-boot.log)) |

Files: [hello before](logs/up-hello-before.txt), [hello after](logs/up-hello-after.txt), [status before](logs/up-status-before.txt), [status after](logs/up-status-after.txt), [watch before](logs/up-watch-before.txt).

## 3. Depot downgrade check (core #120)

New depot image (bench app, erase, depot claimed, test invite added; depot `2f5e99ea`), the depot compat run below passing on it, so the depot never rolled back. Then 0.2.1's depot image at 0x0 with no erase: [before](logs/dg-before.txt), [after](logs/dg-after.txt), [boot](logs/dg-boot.log). After: `meshkeep: depot on, flash mkstore 3072 KB ...`, `depot 2f5e99ea hash 92 epoch 7228 held 1 ...`, password set, 1 of 9 channels: the keyed record written by the new image was read by 0.2.1. Partition table identical ([before](logs/pt-dg-before.txt), [after](logs/pt-dg-after.txt)). One difference to note: `depot info` on the new image reports `core 0.0.0`, on 0.2.1 `core 6.0.0`; the same value on the previous round's new image was 6.0.0, so the new build's version string is not set. Not a failure of any check here; for the firmware owner.

## 4. Compat runs

Bench as in the previous round (radio1 Heltec V3 and Wio 1; Wio 2 stock repeater on radio2 through a loopback bridge and tunnel on port 7002 only, both stopped afterwards; stock `a2921870`; guard confirmed 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, -9 dBm; dry runs first). `mkhost` from meshkeep-core `8b9bb6c1652c28816fdcac8f28e8c65bafce3b26`, aarch64, sha256 `abbb855a29daa911fa4776caa8a34a66bcd045c3575c7a2c58bbb4e3fbfd6423`.

| Run | Under test | Result | Evidence |
|---|---|---|---|
| Companion C | Heltec companion, merged flash | PASS | [runC/compat-1797781257](runC/compat-1797781257) |
| Companion D, first attempt | Wio 1 `firmware.zip` `9f504632...` | INCONCLUSIVE: Heltec stock companion not answering, connect timed out before anything transmitted (still booting after the erase); not a result | [runD/compat-1797781515](runD/compat-1797781515) |
| Companion D, rerun | same | PASS | [runD2/compat-1797781536](runD2/compat-1797781536) |
| Depot | Heltec `mk_depot_Heltec_v3_bench` app `d70e06a8...`, 8mb table, depot `2f5e99ea` | PASS | [runDepot/compat-1797781788](runDepot/compat-1797781788) |

The only repeat was layout D, after a connection timeout before any transmission, as with layout C in the S20 evidence. Companion runs: 7 steps pass; depot: 16.

## Hashes

[sha256.txt](sha256.txt) covers this directory (`sha256sum -c`). Scripts in [scripts](scripts).

## Restored afterwards

- Heltec: UK depot by `uk/go.sh`, read back 869.618 MHz, 62.5 kHz, SF 8, CR 8 (4/8), tx 10, repeat off, name "Meshkeep test depot" ([go.sh output](logs/heltec-uk-go.out), [readback](logs/heltec-uk-readback.log)).
- Wio 1: stock bench companion (`img/wio-companion-bench.zip`, f46cf794...); `mkhost radio hello` reports stock firmware. Wio 2 not flashed; bridge and tunnel stopped.

## Plan

1. Release workflow dry run on main (run 50643915001); reproduce its merged usb companion and depot images with `esptool merge-bin`. Smoke: bench app in the same merge, erase, 5 trials `bench c3 --rts-seed`, seeds 20261281 to 20261285 (offsets 1841, 2400, 2080, 911, 2485 ms).
2. Upgrade from 0.2.1: erase, 0.2.1 companion merged (bench app), join channel `d4`, 6 messages, read journal; then the new merged image at 0x0 with no erase; expect channel, outbox and journal to survive with no GAP (same partition table; compared), and the NVS reset-pending flag clear (read from the boot log and from the NVS partition).
3. Depot downgrade for core #120: erase, new depot (bench app), claim, add a test invite, run the depot compat (item 4); then 0.2.1's depot merged without erase; expect it to run as a depot with the keyed record readable (`mkhost depot info`, `list`).
4. Compat on this commit: companion C, companion D, depot, as in the f34c3934 round.

No failed run is repeated to reach a pass; at most one rerun to separate a bench fault, both reported. Restore: Heltec UK depot (`uk/go.sh`), Wio 1 stock bench companion.
