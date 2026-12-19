# Bench re-run 2026-12-19 (afternoon): companions after the Wio heap and alignment fixes (S19 addendum)

Addendum to [2026-12-19-c2-recheck](../2026-12-19-c2-recheck/README.md) (#342), for [#343](https://github.com/meshkeep/meshkeep-spec/issues/343) and [#326](https://github.com/meshkeep/meshkeep-spec/issues/326). Same hosts and layouts: `pi@radio1` (Heltec V3, Wio 1) and `pi@radio2` (Wio 2 stock repeater, repeat on, through a loopback bridge and an ssh tunnel on port 7002 only). Firmware: meshkeep-firmware main eca7398d (#42, core fieldtest-core-v13 c1d48638), CI run 50502596942, `_bench` images only. `mkhost` from meshkeep-core c1d48638, cross-built for aarch64. Hashes: [sha256.txt](sha256.txt). Dry run before the transmit runs; the guard confirmed all three radios on the bench settings every run: 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, -9 dBm. No reflash between the runs of one set.

Layout A: Heltec `mk_companion_Heltec_v3_usb_bench` under test, stock bench Wio 1 serving the host depot, observer present. Layout B: Wio 1 `mk_companion_WioTrackerL1_usb_bench` under test, Heltec `mk_depot_Heltec_v3_bench` as depot (claimed with a test password), no observer. The Wio left its old channel first, so each layout B set started with an empty outbox.

## Results

| Set | c1 | c2 reset-after-flood | c2 reset-before-ack |
|---|---|---|---|
| A, Heltec companion, main | 3 of 3 PASS | 3 of 3 pass, announced on air once | 3 of 3 pass, announced on air once |
| B, Wio companion, main | 3 of 3 PASS | 5 of 5 pass | **0 of 5**: Sent never reached in the window |
| B, Wio companion, meshkeep-firmware#43 | 3 of 3 PASS | 5 of 5 pass | 5 of 5 pass |

Runs: [runA-main](runA-main), [runB-main](runB-main), [runB-pr43](runB-pr43). Each run directory has `frames.txt`, `notes.txt` and `summary.txt`; `status-after-*.txt` is `mkhost radio status` after each run. No storage faults, panics or heap faults on either board; the Wio's heap peaked at 15241 of a 31084 budget.

## Cause of the Wio failure

The heap fix held and the restored record was read correctly. The Wio's wall clock was wrong.

MeshCore's `begin()` sets the RTC to the newest contact's time plus one second (`bootstrapRTCfromContacts`). The bench Wio still has contacts from its stock-companion days, so every boot set the RTC to 15 May 2024. The firmware's RTC wrapper counted any `setCurrentTime` since boot as a set clock, so the core started with 1715825145 as the wall clock instead of 0 (unknown). That is before the invite window, so the restored message whose flood was never confirmed waited for the window, a deadline years away, instead of flooding at boot. `SET_CLOCK` after the reconnect fixed the clock, but nothing ran the outbox until an unrelated timer fired minutes later, after the bench's window: one such message reached Stored (1) a few minutes after its run had failed. The Heltec's flash is erased when it is flashed, so it had no contacts, passed 0, and flooded at boot.

Evidence, from a diagnostic image that prints a status line every 5 s (branch `diag/343-wio-tx`, not for merge):

- [log/wio-diag-boot1.log](log/wio-diag-boot1.log): `unix 1715825145` from the first status line after boot.
- [log/wio-diag-rba1.log](log/wio-diag-rba1.log): reset before the Send reply, by hand ([log/rba.py](log/rba.py)): for 200 s after boot, no transmit, and nothing queued for output or transmit, with the clock still in 2024.

meshkeep-firmware#43 counts a set only once the companion watches the RTC, after `begin()`; the RTC still reads behind the build time, so the core gets 0 until `SET_CLOCK`. Its host test fails on the old rule. After it, `HELLO` without `SET_CLOCK` reports clock 0 at boot ([log/wio-fix-boot.log](log/wio-fix-boot.log)) and reset-before-ack passes 5 of 5.

## Second fault found on the way

[log/wio-diag-after-report.log](log/wio-diag-after-report.log): a `mkhost radio report` with 13 client references journals a 434-byte References event. On the Wio that append failed (`LFS WRITE FAILED: block=48, addr=0x30C00`), the journal fault was set, and transmits stopped (output and transmit queues stuck at 4). LittleFS hands a whole 256-byte program unit straight to `nrfx_qspi_write`, which refuses an unaligned buffer: the write side of the read fault fixed in #42. meshkeep-firmware#43 bounces writes through the aligned buffer. With it the same report with 13 references completed, and 75 s later the faults were still 0 ([runB-pr43/report.txt](runB-pr43/report.txt), [status](runB-pr43/status-after-report.txt)). The bench scenarios do not report, so this fault did not affect the results above.

## Not fixed

The core does not run the outbox when `SET_CLOCK` moves the wall clock into the invite window, so a message waiting on a wrong past clock waits for the next unrelated timer. After #43 the companion passes 0 at boot, so the bench no longer reaches this path. Noted on #343.

## Commands

On radio1 in `~/meshkeep-bench/b19`:

```
esptool -p $H erase-flash
esptool -p $H -b 921600 write-flash 0x0 bootloader.bin 0x8000 partitions.bin 0x10000 firmware.bin   # hc/ companion, hd/ depot
adafruit-nrfutil dfu serial -pkg wc/firmware.zip -p $WIO -b 115200 --touch 1200    # then again on the TRACKER_L1 port
mkhost depot claim --port $H --password-file pw.txt ; mkhost depot add --port $H --invite-file inviteB0.txt --password-file pw.txt
mkhost radio leave --port $WIO --channel 14
mkhost bench c1 --bench benchB.toml --invite-file inviteB1.txt --out runB              # dry run
mkhost bench c1 --bench benchB.toml --invite-file inviteB1.txt --out runB --transmit   # x3, then c2 x5; layout A: benchA.toml, inviteA1.txt, c1 x3, c2 x3
```

## Restored afterwards

- Heltec: plain UK depot (main bf6ad8ea image, erased and reflashed, `uk/go.sh`, then a reboot so the radio setting applies): 869.618 MHz, 62.5 kHz, SF 8, CR 4/8, tx 10, repeat off, name "Meshkeep test depot", read back after the reboot ([log](log/heltec-uk-serial.log)). First boot ran on the firmware defaults for about 45 s before the settings were applied, as before.
- Wio 1: stock bench companion (`img/wio-companion-bench.zip`, sha256 f46cf794...) by DFU; `mkhost radio hello` reports stock firmware.
- Wio 2 was not flashed; the radio2 bridge and the tunnel were stopped.
