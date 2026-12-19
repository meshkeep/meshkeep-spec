# Bench re-run 2026-12-19: c2 after the #339 fix (S19 addendum)

Addendum to [2026-12-19-companion](../2026-12-19-companion/README.md) (#340). Same hosts, same bench: `pi@radio1` (Heltec V3, Wio 1) and `pi@radio2` (Wio 2 stock repeater, via a loopback line bridge and an ssh tunnel on port 7002 only). Firmware: meshkeep-firmware main 26396f46 (#40, core fieldtest-core-v12, 34136fd), CI run 50466459574, `_bench` images only. `mkhost` from meshkeep-core 34136fd, cross-built for aarch64. Hashes: [sha256.txt](sha256.txt). Dry run before every `--transmit` run. Transmit on the bench settings only: 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, -9 dBm; the guard confirmed all three radios each run.

Layout A: Heltec `mk_companion_Heltec_v3_usb_bench` under test, stock bench Wio 1 serving the host depot, observer present. Layout B: Wio 1 `mk_companion_WioTrackerL1_usb_bench` under test, Heltec `mk_depot_Heltec_v3_bench` as depot (claimed with a test password, no observer).

## Results

| Run | Layout A (Heltec companion) | Layout B (Wio 1 companion) |
|---|---|---|
| c2 reset-before-ack, resend same ref (#339) | PASS twice: Sent then Stored (1), announced on air once | 1 of 5 pass; failures below |
| c2 reset-after-flood | PASS twice | 3 of 5 pass (2 FAIL: no message, then no Stored) |
| c1 | PASS on a freshly flashed board; FAIL (Sent, no Stored) on 3 repeat runs on the same board | PASS on a freshly flashed board |

Per run: A c2 [535](runA/c2-1797670535) PASS, [956](runA/c2-1797670956) PASS. A c1 [656](runA/c1-1797670656) FAIL, [726](runA/c1-1797670726) FAIL, [840](runA/c1-1797670840) PASS (fresh flash), [901](runA/c1-1797670901) FAIL. B c1 [255](runB/c1-1797671255) PASS. B c2 [316](runB/c2-1797671316) FAIL, [446](runB/c2-1797671446) PASS, [582](runB/c2-1797671582) INCONCLUSIVE (resend refused MK_ERR_INPUT), [668](runB/c2-1797671668) FAIL, [836](runB/c2-1797671836) FAIL (after a depot reset and re-add).

## Reading

- The #339 symptom is gone: in every completed reset-before-ack run the resend reached Sent. Before the fix it stayed queued and nothing went on air.
- Layout A, the Heltec companion, passes both c2 runs twice with the observer confirming one announcement.
- Layout B is not clean. Failures are all "Sent, but no Stored in the window"; the Heltec depot did hold the messages (held count checked after the run), so the confirmation did not reach or was not applied by the Wio. One run was refused with MK_ERR_INPUT at the resend (flood "not seen sent", 0 events replayed from cursor 159) after several runs on the same Wio. Repeated runs on one board degrade on both layouts (A: c1 after the first c1 or c2; B: c2 after the first runs), which a fresh flash cleared on A. Not diagnosed; the pattern suggests state building up on the board rather than a random radio loss.
- Not done: power cuts, the soak, observer check on layout B, phone checks.

## Commands

On radio1 in `~/meshkeep-bench/c2fix` (images from the CI run artifacts, bootloader and partitions from the S19 set, unchanged hashes):

```
esptool -p $H erase-flash
esptool -p $H -b 921600 write-flash 0x0 hc/bootloader.bin 0x8000 hc/partitions.bin 0x10000 hc/firmware.bin   # layout A companion (hd/ for the layout B depot)
adafruit-nrfutil dfu serial -pkg wc/firmware.zip -p $WIO -b 115200 --touch 1200    # then again on the TRACKER_L1 port
mkhost depot claim --port $H --password-file pw.txt ; mkhost depot add --port $H --invite-file inviteB0.txt --password-file pw.txt   # layout B, prints the reissued invite
mkhost bench c2 --bench benchA.toml --invite-file inviteA1.txt --out runA            # dry run
mkhost bench c2 --bench benchA.toml --invite-file inviteA1.txt --out runA --transmit
mkhost bench c1 ... (same shape); layout B uses benchB.toml and inviteB1.txt / inviteB2.txt
```

## Restored afterwards

- Heltec: plain UK depot (main bf6ad8ea image, erased and reflashed, `uk/go.sh`): 869.618 MHz, 62.5 kHz, SF 8, CR 4/8, tx 10, repeat off, name "Meshkeep test depot" ([log](log/restore-heltec.log)). First boot ran on the firmware defaults for about 45 s before the settings were applied, as before.
- Wio 1: stock bench companion (`img/wio-companion-bench.zip`, sha256 f46cf794...) by DFU.
- Wio 2 was not flashed; the radio2 bridge and the tunnel were stopped.
