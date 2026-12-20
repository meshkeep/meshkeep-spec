# Bench run 2026-12-19/20: companion interruption, soak and layout B observer (S19 remainder, #326)

Finishes what was left of S19 after [2026-12-19-companion](../2026-12-19-companion/README.md), [c2-recheck](../2026-12-19-c2-recheck/README.md) (#342) and [c2-wio](../2026-12-19-c2-wio/README.md) (#345): the reset trials, the 200-message soak, and the layout B observer check. Refs #326. The true power cut and the phone checks stay with the owner.

## Result in short

- **The Heltec (ESP32) companion fails the interruption test.** Resets during journal appends sometimes leave a journal that the next boot accepts but cannot be read past the reset (2 of 20 seeded trials, plus 1 in 4 unseeded probes), and one reset lost events the host had already seen. After the resets of the first rotation attempt the board stopped starting its companion at all (`companion off: core init failed (-7)`, one such boot is logged; four more resets in the next trials are recorded only as "did not answer") until the flash was erased. Details and evidence below. This is a FAIL, not a pass with notes.
- **The Wio (nRF52) companion passes**: 40 of 40 trials. This is a weaker test than the Heltec's: the Wio reset is a software `CMD_REBOOT`, which the firmware handles between serial commands.
- **Soak, both platforms**: 200 messages sent at 15 s spacing; the heap peak stayed well below the budget, no faults. Figures below.
- **Layout B observer check was run** (it had been recorded as "not run" with a PASS verdict). The planned layout B has no third companion radio, so it cannot run there; it was run on a variant with the Heltec as a stock companion serving the host depot, and passed.
- These are resets, not power cuts. The bench cannot cut power.

## Setup

- Hosts `pi@radio1` (Heltec V3, Wio 1) and `pi@radio2` (Wio 2 stock repeater through a loopback line bridge and an ssh tunnel on port 7002 only). Times UTC. Bench settings only: 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, -9 dBm, with the `mkhost bench` guard before every transmit.
- Firmware under test: meshkeep-firmware tag `meshkeep-v0.2.0-upstream-1.19.0`, commit `40dff76c`. The release assets are not bench builds (they would boot on the UK defaults), so the images are the `_bench` builds from CI run 50532108283 on that commit: `mk_companion_Heltec_v3_usb_bench`, `mk_companion_WioTrackerL1_usb_bench`, `mk_depot_Heltec_v3_bench`.
- `mkhost` from meshkeep-core main `35f1c17a4408a6db624570609d5864d6aa1299d3`, cross-built for aarch64. Hashes of the files in this directory are in [sha256.txt](sha256.txt) (`sha256sum -c`). Hashes of what was flashed or run: mkhost `05833577c03e8f31d77ca13970149c68d7925be431a0b1d1c17bbdb5fe00be4d`; `mk_companion_Heltec_v3_usb_bench/firmware.bin` `ea7628365bd730a8a2352f8a9bcf86ea1c495a3e644e925502062fa91ec4387a`; `mk_companion_WioTrackerL1_usb_bench/firmware.zip` `5252d1865f0372c2f98d466080e39c9fd3c96d4f7e93580d48fe495fbdc312a0`; `mk_depot_Heltec_v3_bench/firmware.bin` `f76cebd8bd84ac08cead4ce49cbab11866b4699b9f06d12c4813e95d40733f2c`; stock Heltec companion `firmware.bin` `75bc07c848d4444dd1286c9583896b7336317b8ae78cb16bde1185c259a592af`; stock Wio bench companion zip starts `f46cf794`. The depot image needs the Meshkeep partition table (the first flash without it booted with `depot off`).
- Harness for the reset trials and the soak is in [scripts](scripts): `trial.py` (one trial), `jlib.py`, `runtrials2.sh`, `cal.py` (calibration), `soak.py`, `hreset.py` and `wboot.py` (reset and capture the boot line). Reset times and the plan were committed before the first seeded trial ([39a6ff9](https://github.com/meshkeep/meshkeep-spec/commit/39a6ff9)); [draw-times.py](draw-times.py) with seed 20261219 produced [times.txt](times.txt).

## Boot lines and figures

| | Heltec V3 companion | Wio Tracker L1 companion |
|---|---|---|
| Heap free | 239776 | 47476 |
| Largest block | 221172 | 47476 |
| Reserve | 65536 | 16384 |
| Budget | 174240 | 31092 |
| Loop stack | 16384, 12956 never used on an empty journal; at least 6620 never used on a full journal (48 boots) | 16384, 7628 never used (40 boots) |
| Journal size | 65536 bytes (two files of 32768) | 32768 bytes (two files of 16384) |
| Heap after the soak (`STATUS`) | used 51454, peak 53835 of 174048 | used 17517, peak 19898 of 31092 |

Logs: [Heltec boot](logs/A-heltec-boot.log), [Heltec boot after erase](logs/A2-heltec-boot-after-erase.log), [Wio boot](logs/B-wio-boot.log), [Wio boot after the soak](logs/B-wio-boot-after-soak.log). The heap free, largest block and budget are identical on every boot; the stack figure is the boot-time high-water mark and depends on how full the journal is, so the number to carry into the open parameter is the minimum, 6620 never used on the Heltec and 7628 on the Wio. The firmware reports no running minimum of the system heap, only the core's budget use (`STATUS` heap used and peak), so "low-water mark above the reserve" is shown as peak below budget.

## c1 and c2 on the release firmware

| Layout | c1 | c2 (both parts) | Observer | Runs |
|---|---|---|---|---|
| A, Heltec companion, stock Wio 1 serving the host depot, Wio 2 repeater | 3 of 3 PASS | 3 of 3 PASS | present, ran | [layout-A/runA](layout-A/runA) |
| B as planned, Wio 1 companion, `mk_depot_Heltec_v3_bench`, Wio 2 repeater | 3 of 3 PASS | 5 of 5 PASS | none: "not run" in every notes.txt, verdict still says PASS; the "0 raw packets heard" line there is an empty check, not evidence | [layout-B/runB](layout-B/runB) |
| B with observer, Wio 1 companion, Heltec stock companion serving the host depot, Wio 2 repeater | 3 of 3 PASS, announcement heard by the observer each time | 3 of 3 PASS, "announced on air once" passed in both parts | ran | [layout-B/runO](layout-B/runO) |

Why the planned layout B cannot run the observer: the observer must be a stock companion with an rx log, the bench has exactly three boards, and in layout B they are the Wio companion under test, the Heltec firmware depot and the stock repeater (the harness needs a repeater role). So layout B as planned records "not run" and the PASS verdict there does not cover the observer. The variant swaps the Heltec depot for a Heltec stock companion (the build used for S20 layout D, [sh/firmware.bin](sha256.txt)) serving a host depot, which is then the observer too; the Wio companion under test and its path are the same. The harness verdict should not say PASS when a check was not run (follow-up for the harness, not done here).

## Interruption trials

Plan and procedure are in the first commit of this PR and in [Plan](#plan-as-committed-before-the-run) below. Per trial: read `HELLO` (journal ID, first sequence, next sequence), keep cursor C = next sequence, stream `ReportState` commands (about 19 events each on the Heltec, 7 on the Wio, no radio traffic), reset at the drawn time, wait for the boot, read `HELLO` again, then `mkhost radio watch --from <journal>:C`. Pass: same journal ID with next sequence not lower, no GAP for a cursor the journal still holds and every event from C to next minus 1 read in order, or a new journal ID with GAP for the old cursor (the spec's recovery); and faults 0x00, last error 0 afterwards.

### Heltec V3, hard reset by the CP2102 RTS line

Append trials, 20 seeded: **18 PASS, 2 FAIL**, `heltec-app-02` ended on a new journal ID, but that is not counted as a recovery: it most likely came from the damaged journal left by `heltec-app-01` being rejected at the next boot, not from a torn tail of its own reset. In the same way the idle reset before `heltec-app-05` discarded `heltec-app-04`'s damaged journal (new ID, next sequence 16). Both damaged journals were discarded whole at the next boot, as in the probe. [summary](interruption/summary-heltec-append.md), files in [interruption/trials-heltec-pass1](interruption/trials-heltec-pass1) (`heltec-app-*`).

The 2 FAILs (`heltec-app-01`, `heltec-app-04`): same journal ID and the next sequence counted the events, but `READ_EVENTS` returned nothing for the events appended after the reset, so the cursor stopped at the first post-reset event (it never advanced from 45 and 121 respectively, ten seconds and four attempts each). Reproduced once in an unseeded probe (reset 1700 ms into a stream, journal `edb6779d`, events 144 to 151 unreadable): reading from 143 returned only event 143, and the next clean reset started a new journal (`df48550e`), so the journal had become invalid on flash without the boot noticing. Probes 1450, 900 and 1500 ms passed (the first with a new journal ID). The probe result files were deleted by mistake; the numbers are in this paragraph. A plausible cause, not proven: the ESP32 journal is on SPIFFS, which is not reset-safe, and a reset inside a flash write leaves a state that passes the core's boot check but not a later read. It needs the firmware owner's look.

The first four trials ran without the pre-trial idle reset described below (it was added after the first failure, to keep one trial's damage out of the next); trials 5 to 20 ran with it, and all of those passed. The two failing trials are not rerun: the probe reproduced the fault, so it is not a bench fault.

Rotation trials, first attempt, 9 trials: [summary](interruption/summary-heltec-rotation-first-attempt.md), files in [interruption/trials-heltec-pass1](interruption/trials-heltec-pass1) (`heltec-rot-*`). 4 PASS, 1 FAIL and 4 not run:

- `heltec-rot-05` FAIL: same journal ID, but next sequence went from 1578 to 1568 across the reset: 10 events that `HELLO` had reported before the stream were gone, and the cursor 1578 got GAP from a journal that did not reach it. Events lost without a new journal ID.
- `heltec-rot-06` to `-09` not run: the radio did not answer after the next idle reset. The boot log shows `meshkeep: companion off: core init failed (-7)` ([log](logs/heltec-boot-core-init-failed.log)), which is `MK_ERR_STORAGE` from opening the journal. The trials after it only recorded that the radio did not answer. The only way out was `esptool erase-flash` and a reflash, which lost the channel, the outbox and the journal.
- In this attempt the journal was positioned too far from a file switch (the stream only appends about 6 events per second, so a reset within 2.5 s reaches events well short of a rotation), so these were not rotation trials in the sense of the plan, just trials with the journal in the same state as before. Calibration of the file switch is in [probes-heltec-calib1](interruption/probes-heltec-calib1): the first sequence moves by about 575 events (Heltec, with this outbox) at each switch, which happens when next minus first reaches about 1150.

Rotation trials, official set, 20 seeded, on the freshly erased and reflashed board with a rebuilt outbox of 8 messages: **20 PASS**, 0 recoveries. [summary](interruption/summary-heltec-rotation.md), files in [interruption/trials-final](interruption/trials-final) (`heltec-rot-*`). The journal was positioned 2 to 21 events short of a file switch before each stream, but the stream's rate means only 2 of the 20 resets came after the file switch (`heltec-rot-04` and `-07`, marked "file switch seen"). So the mid-rotation case itself was reached twice at most, and no reset landed in the few milliseconds of the switch that is known. Two attempts at positioning closer by finer steps failed because the smallest command that appends events appends 19.

Also kept: [probes-heltec-calib1](interruption/probes-heltec-calib1) (two trials with an unknown file-switch point), [trials-heltec-rot-pass2](interruption/trials-heltec-rot-pass2) (one survivor of a second positioning attempt, whose other files were overwritten by a `mv` mistake; they had all passed with no file switch) and [trials-heltec-rot-pass3-partial](interruption/trials-heltec-rot-pass3-partial) (7 trials stopped to change the positioning window, all PASS, no file switch).

### Wio Tracker L1, `CMD_REBOOT`

Append trials, 20 seeded: **20 PASS**, 7 with a file switch in the stream. [summary](interruption/summary-wio-append.md). `wio-app-03` and `-04` crashed the harness before producing a result (an exception from the serial port when the Wio re-enumerated, [trials-rerun](interruption/trials-rerun)); they were run again once each with the same seeded delay and passed, and are in the summary.

Rotation trials, 20 seeded: **20 PASS**, every one with a file switch in the stream. [summary](interruption/summary-wio-rotation.md). Never a new journal ID, never a lost event.

The Wio reboot is handled by the firmware between serial commands, so it never lands inside a journal write; the Wio result shows the journal survives clean restarts under load, and says nothing about torn writes on the QSPI flash. The Wio has no reset line the host can reach and its USB power is not switched.

### Limits of the harness

- The pass check reads only events from the starting cursor C up to next sequence, and it never reads the events pushed during the stream. It sends `ReportState` without waiting for replies. So a loss of events appended during the stream cannot be detected. `heltec-rot-04` kept none of the events of its 20 commands (next sequence after the reset is next before plus 8, the boot's own events, against 40 to 65 for its neighbours) yet scored PASS: a possible missed loss, unexplained.
- Passing trials keep only the first and last 3 watch lines; "every event read in order" for them rests on the harness JSON.
- Before erasing the broken Heltec the SPIFFS partition should have been read with `esptool read_flash`; it was not, so the cause cannot be confirmed from the bench now.

## Soak

200 messages, one every 15 s (about 1.4 s of airtime each, so inside a 10% duty cycle), through `mkhost radio send`, a unique reference each, with the events read back every 10 sends and `STATUS` read at the same points. Script [scripts/soak.py](scripts/soak.py).

| | Layout B: Wio companion, Heltec firmware depot | Layout A: Heltec companion, stock Wio serving the host depot |
|---|---|---|
| Sends accepted | 200 of 200, no errors | 200 of 200, no errors |
| Stored events seen | 198 of 200 at the last read (the last two were still being stored) | 198 of 200 at the last read (the last two were still being stored) |
| Heap budget | 31092 | 174048 |
| Heap used at the end | 17517 | 51454 |
| Heap peak | 19898 (11194 below the budget, 64% used) | 53835 (120213 below the budget, 31% used) |
| Faults, last error | 0x00, 0 | 0x00, 0 |

Logs: [soakB](soak/soakB), [soakA](soak/soakA), [status before and after](logs/B-status-after-soak.txt). The peak stopped rising after about message 90 on the Wio (17517 used, 19898 peak) and after about message 130 on the Heltec (51454 used, 53835 peak). The Heltec's rise from 20964 to 51454 tracks the outbox filling to `OUTBOX_MAX` (32 messages); both plateau, so there is no growth with messages sent. After the soak the Heltec boot line is unchanged except loop stack 6620 never used with the journal full ([log](logs/A-heltec-boot-after-soak.log)).

Release blocker: meshkeep/meshkeep-spec#355.

## Not done, and for Tom

- A true power cut on either board.
- Phones over BLE (#329).
- Layout A observer on the soak (the soak does not need one).
- Heltec rotation: only 2 of 20 resets landed after a file switch, none inside it. A harness that appends smaller steps, or that watches `first sequence` while streaming, would hit it more often.
- Wio resets are software reboots (above).

## Follow-up PRs

- meshkeep-firmware: the Heltec journal failure (post-reset events unreadable, lost durable events, `core init failed (-7)` until erase) needs an issue and a fix, probably a journal on LittleFS or a store that survives a reset inside a write. Not filed from here.
- meshkeep-core: the harness should fail a layout whose observer check did not run, and the open question of what the core does when `Journal::open` returns a store error (the companion stays off).
- `docs/core-interface.md` open parameters: heap reserve 65536 (Heltec) and 16384 (Wio) held, loop stack 16384 with at least 6620 (Heltec) and 7628 (Wio) never used at boot; peak core heap in the soak 19898 of 31092 on the Wio, 53835 of 174048 on the Heltec.
- `SIZES.md`: the same figures, from the boot lines and the `STATUS` reads above.

## Restored afterwards

- Heltec: plain UK depot (`uk/go.sh`, erase and reflash, then a reset), read back after the reset: 869.618 MHz, 62.5 kHz, SF 8, CR 4/8, tx 10, repeat off, name "Meshkeep test depot" ([log](logs/heltec-uk-readback.log), [go.sh output](logs/heltec-uk-go.out)).
- Wio 1: stock bench companion (`img/wio-companion-bench.zip`, sha256 f46cf794...) by DFU; `mkhost radio hello` reports stock firmware.
- Wio 2 was not flashed; the radio2 bridge and the tunnel were stopped, and the host depot daemon was stopped.

## Plan, as committed before the run

- Seed 20261219. [draw-times.py](draw-times.py) draws the 80 reset times, [times.txt](times.txt) is its output. Heltec append x20, Heltec rotation x20, Wio append x20, Wio rotation x20, in that order, each run once. No seed or time is changed after the run.
- Append trial: stream `ReportState` commands at the companion and reset at the drawn time, 150 to 2500 ms after the first command.
- Rotation trial: first stream until the journal is a few events short of a file switch, then stream and reset at the drawn time, 200 to 2500 ms.
- Pass criteria and "a FAIL is not rerun to make it pass; at most one rerun to separate a bench fault, with both reported" as above.
- Soak: 200 messages, one every 15 s, a depot serving them.

Departures from the plan as committed, all stated above: a pre-trial idle reset from trial 5 on; the rotation set repeated after the first attempt was badly positioned and then broke the board (the first attempt is reported in full); the Wio rotation threshold and the Heltec one were measured by calibration runs (`cal.py`) because the file switch depends on event sizes; the rotation positioning window was changed twice while the board was idle.
