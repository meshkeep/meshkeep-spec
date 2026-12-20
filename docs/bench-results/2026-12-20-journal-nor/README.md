# Bench run 2026-12-20: companion reset trials on the reset-safe journal (S19 item 5, #355)

Refs #355. The plan below was committed before the first seeded trial ([20cc397](https://github.com/meshkeep/meshkeep-spec/commit/20cc397)); the switch positioning was amended after trials 1 to 20 and before trial 21 (last section of the plan). Results follow the plan.

## Result in short

- **Heltec V3 on the NOR journal: 40 of 40 reset trials PASS, 0 FAIL, 0 INCONCLUSIVE.** 20 plain append trials and 20 switch trials, all with a hardware reset over the RTS line in the middle of a stream of about 100 events. The S19 run on the SPIFFS journal failed 2 of 20 plus 1 of 4 probes and then stopped starting its companion. None of that recurred. Same journal ID after every reset, every pushed event present in order, no sequence reused, faults 0x00.
- **Migration from 0.2.0 works as specified.** Channel and outbox survived, one new journal ID, one GAP for the old cursor.
- **100 reboots with nothing appended: the journal ID and next sequence did not move once**, and the companion answered every time.
- **Wio (nRF52) 10 of 10 PASS** with `CMD_REBOOT`. A try with `--rts-seed` on the Wio did not say RTS does nothing (see Limits).
- Resets, not power cuts. The bench cannot cut power.

## 1. Migration check (0.2.0 to the NOR journal)

Heltec erased, then the 0.2.0 bench companion (commit `40dff76c`; bootloader, partitions and app at 0x0, 0x8000, 0x10000), channel `d4` joined, 6 messages sent. Then the merged image at 0x0 with no erase.

| | 0.2.0 (before) | new image (after) |
|---|---|---|
| Partition table | nvs 0x9000, otadata 0xe000, app0 0x10000 (3264K), app1 0x340000 (3264K), spiffs 0x670000 (1536K), coredump 0x7f0000 | app1 shrinks to 3200K, **mkjournal** (type data, subtype 0x41) 0x660000 (64K) added; spiffs and coredump unchanged ([before](logs/ptable-before.txt), [after](logs/ptable-after.txt)) |
| Journal ID | 5994b4b3, first 0, next 25 | **bdb2bcea**, first 0, next 6 |
| Outbox messages | 6 | **6** (a 7th sent afterwards, status ok) |
| Channel `d4` | joined | **survived**: the send after the flash worked |
| `HELLO` core and heap budget | core 26.0.0, 174048 | core 6.0.0 as reported, 176200 |
| Cursor from the old journal | | `radio watch --from 5994b4b3:25`: `gap: journal bdb2bcea from 0` once, then the 6 state events the new journal opened with |

Files: [before hello](logs/mig-hello-before.txt), [after hello](logs/mig-hello-after.txt), [status before](logs/mig-status-before.txt), [status after](logs/mig-status-after.txt), [watch before](logs/mig-watch-before.txt), [old cursor](logs/mig-watch-oldcursor.txt), [new journal](logs/mig-watch-newjournal.txt). The merged write puts 0xff over nvs and otadata (it spans 0x0 to the end of the app), so only the records partition is untouched; the channel and outbox are records, so they survived. Flash contents of spiffs were not hashed before and after (the second read stalled and was dropped), so "survived" rests on the channel and outbox behaving, not on a byte comparison. After a later reset the journal ID was unchanged (bdb2bcea, next 16).

## 2. Reset trials, Heltec

Harness: `mkhost bench c3 --rts-seed S`, one run per seed, S = 20261221 to 20261260, none changed or skipped, none rerun. Offsets and jitters were fixed in [seeds.txt](seeds.txt) before the run. Each trial: join, stream `ReportState` (3 small events each, 68 events per second), RTS reset (DTR low, RTS high 100 ms), reconnect, read from the starting cursor, compare with every event the companion pushed during the stream. Results: [trials](trials) (`t01` to `t40`, each with `notes.txt` and `summary.txt`; `frames.txt` is the raw frame log).

| Set | Trials | PASS | FAIL | INCONCLUSIVE |
|---|---|---|---|---|
| Plain append, trials 1 to 20 | 20 | 20 | 0 | 0 |
| Switch, trials 21 to 40 | 20 | 20 | 0 | 0 |
| Total | 40 | 40 | 0 | 0 |

How near a segment switch (a 4096-byte block fills, 219 events, ring of 16 blocks holding about 3276 events): [switch-classification.txt](logs/switch-classification.txt) gives, for each trial, the position of the last pushed event relative to the predicted switch (boot `HELLO` next plus 219). The reset lands a few milliseconds after the last pushed event and is not seen more precisely. In the 20 switch trials: the last pushed event was 1 to 7 events after the predicted switch in 6 trials (t22 to t25, t39, t40), 1 event before it in t21 (so at it), and 2 to 11 events before it in the other 13. A first sequence that moved by more than one block across the trial (t22 233, t23 318, t24 203, t39 226, t40 419) shows a switch happened in the stream as well as the boot. In the 20 plain trials no switch was reached (resets 13 to 163 events into a new block; every one of them within a stream of appends). Every trial's boot also costs a block erase (the ring is full), which is why the first sequence moves by 218 in most trials.

What the trials do not show is a reset inside the few milliseconds of a block erase or program; the positioning gets within about 10 events (150 ms) of it. Positioning used the harness's own rate (68.6 events per second from trial 1), not a measurement per trial.

## 3. 100 reboots, nothing appended

Hardware reset over RTS, 4 s wait, `mkhost radio hello --no-clock` (no clock set, so nothing appended). [reboots/loop.tsv](reboots/loop.tsv): 100 of 100 answered, every line `journal 18c25fcc first sequence 8572 next sequence 11370`, faults 0x00. No movement of the journal ID or next sequence, no eviction (first sequence fixed). This is the ADR 0039 claim that a boot with nothing appended since the last costs nothing.

## 4. Wio Tracker L1, `CMD_REBOOT`

The Wio was flashed with `mk_companion_WioTrackerL1_usb_bench` `firmware.zip` (sha256 `fa9a6501...`) by DFU, [flash log](logs/flash-wio-2.log). Its leftover channels `c1` and `cd` had to be left first: joining `d4` was refused with `MK_ERR_FULL` until then (an earlier run's channels; not a firmware fault as far as seen). Then 10 `bench c3` trials without a seed (reset by `CMD_REBOOT` after 20 commands, 60 events): **10 of 10 PASS** ([wio](wio), `w01` to `w10`). Journal ID unchanged (88ea54e2) throughout; first sequence moved from 12875 to 13244 once (a normal ring eviction). This is the same software reboot as in S19, handled between serial commands, so it says the nRF side did not regress, not that it is power-cut safe.

## Limits

- Resets, not power cuts. No reset was placed inside a block erase or program, only within about 10 events of a switch.
- `--rts-seed` on the Wio: one try (seed 20261301, [wio/rts-try](wio/rts-try)). The harness did not say the RTS line does nothing: it reported "hardware serial RTS ... offset 1700 ms", sent 0 `ReportState` commands, pulsed RTS, and ended INCONCLUSIVE "radio did not reset: HELLO after the reset still reports the clock set". So it does not report a false PASS, but its message is not the one asked for and the 0 commands sent is unexplained. Follow-up for the harness.
- The CI bench builds publish only `firmware.bin`; the merged image was assembled on the bench (see "Under test"). A release `-merged.bin` was not tested. The bootloader in it is from the 0.2.0 bench build, not rebuilt for this commit.
- Migration tested from one 0.2.0 state (6 queued messages, one channel); the 100-reboot loop and the trials ran on a fresh erase, so the reboot loop does not cover a migrated board.
- The 20 switch trials are all one journal state (ring full, partial blocks from earlier trials in the ring). A first sequence moves of 1 to 150 in some trials is an eviction of a partial block, not a loss.
- Events a trial pushed are compared with the journal only for the interval the harness streamed; events appended by the boot itself are not checked against anything.

## Restored afterwards

- Heltec: UK depot by `uk/go.sh` (erase and reflash, then a reset), read back after the reset: 869.618 MHz, 62.5 kHz, SF 8, CR 8 (4/8), tx 10, repeat off, name "Meshkeep test depot" ([go.sh output](logs/heltec-uk-go.out), [readback](logs/heltec-uk-readback.log)).
- Wio 1: stock bench companion (`img/wio-companion-bench.zip`, sha256 f46cf794...) by DFU ([log](logs/flash-wio-restore.log)); `mkhost radio hello` reports stock firmware.
- Wio 2 and the UV-K5, Tait boards and the meshkeep-proxy companion were not touched.

## Hashes of what was flashed or run

mkhost `ad7ce16e9769c79063da638a778afe88a502cd2bdc874e2aff557defdc2bbdd3`; Heltec bench app `5621efdb66ce75ad1264566313268be77e2defa2daa6ee6eef569f43d580dcbd`; merged `8efd38584dc51b2a40f4d4ca10ee8c644271ca608ae003c25fa46e620bc20c2f`; partitions `52a9e5586048c13e5d8c6cd84fe72f1220f84a1b3843f0908e3fdf47de23f9c1`; Wio `fa9a6501fd909c989e56c6c51718d4ec1aa9a6fa93aa4b69e9f9a1dde3d3c3f6`. Hashes of the files in this directory are in [sha256.txt](sha256.txt) (`sha256sum -c`). Scripts in [scripts](scripts) (`pos.py` positions the journal, `run_plain.sh` and `run_switch.sh` run the trials, `run_reboots.sh` the loop, `classify.py` the switch table).


## Under test

- Firmware: meshkeep-firmware main `f34c39345f8499d13d3ff798841124e398356315` (PR #45, ESP32 companion journal on the `mkjournal` partition via the core NOR journal). CI run 50593468325 ("Meshkeep builds") finished green; the `_bench` images from it are used: `mk_companion_Heltec_v3_usb_bench` `firmware.bin` sha256 `5621efdb66ce75ad1264566313268be77e2defa2daa6ee6eef569f43d580dcbd`, `mk_companion_WioTrackerL1_usb_bench` `firmware.zip` sha256 `fa9a6501fd909c989e56c6c51718d4ec1aa9a6fa93aa4b69e9f9a1dde3d3c3f6`.
- `mkhost` from meshkeep-core main `6ee625d204f0ca010061f1d6d22f194190024c99` (includes `bench c3` with `--rts-seed`, core #116), cross-built for aarch64, sha256 `ad7ce16e9769c79063da638a778afe88a502cd2bdc874e2aff557defdc2bbdd3`.
- CI publishes only the app image for the bench builds. The merged image was made on the bench with `esptool merge-bin` (flash mode dio, 80m, 8MB) from the bootloader of the 0.2.0 bench build (sha256 `1776e4dd...`), a partition table generated by `gen_esp32part.py` from `meshkeep/partitions/companion-8mb.csv` at the tested commit (sha256 `52a9e558...`) and the CI app image. Merged image sha256 `8efd38584dc51b2a40f4d4ca10ee8c644271ca608ae003c25fa46e620bc20c2f`.
- Bench settings only: 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, minimum power, `mkhost bench` guard.

## Plan

1. Migration: the 0.2.0 bench companion image (commit `40dff76c`, three files at 0x0, 0x8000, 0x10000) on an erased Heltec V3, provisioned (channel `d4`, 6 messages queued); then the merged image at 0x0 with no erase; read the partition table before and after; check the channel, outbox, and that a phone cursor from the old journal gets one GAP and a new journal ID.
2. 40 reset trials, `mkhost bench c3 --rts-seed S` with S = 20261220 + n for trial n (seeds 20261221 to 20261260). The offset into the stream is the harness's own draw (150 to 2500 ms). The 40 offsets, computed with the same splitmix64 draw before the run, are in [seeds.txt](seeds.txt). Trials 1 to 20 are plain append trials: the board is left as the previous trial's boot left it, so the reset lands 0 to 40 events into a fresh journal segment. Trials 21 to 40 are switch trials: before each, a positioning script streams `ReportState` commands (3 events each, about 16 events per second, 4096-byte blocks of about 218 events, measured) until the stream is predicted to reach the end of the block (segment switch) within a jitter of -8 to +8 events of the seeded reset time; the jitter for trial n is `(S mod 17) - 8` events. After each trial the first sequence is compared with the one before: a move of two blocks (about 436) instead of one means the segment switch happened during the stream.
3. 100 reboots with nothing appended (hardware reset over RTS), recording the journal ID and next sequence at each, and that the companion answers.
4. Wio: 10 `bench c3` trials with `CMD_REBOOT` (no RTS seed; a trial with `--rts-seed` is also tried once to see the harness say so).
5. Pass criteria are the harness's. A FAIL is not rerun until it passes; at most one rerun to separate a bench fault, both reported.

Restore afterwards: Heltec to the UK depot with `uk/go.sh`, Wio 1 to the stock bench companion.

## Amendment before trial 21 (switch trials), written after trials 1 to 20

The plain trials showed the harness streams about 68 events per second (3 events per `ReportState`, not the 16 per second assumed above, which was from the older harness with a `HELLO` after every command), and that a block holds 219 events (measured: the first sequence moves 219 events after the boot hello). The positioning script therefore streams until the segment is `219 - round(0.0686 * offset_ms) + jitter` events in (counted from the boot's `HELLO` next sequence), so the predicted reset is `jitter` events after the switch (negative: before). Trials 21 to 40 are run exactly so, seeds and jitter as in [seeds.txt](seeds.txt). Whether a switch was reached is read afterwards from the evidence, not assumed.
