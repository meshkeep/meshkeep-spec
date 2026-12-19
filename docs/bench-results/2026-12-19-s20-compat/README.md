# Bench run 2026-12-19: companion compatibility, layouts C and D (S20, #327)

Second run, after the direct-message step fix (meshkeep-core PR #112, per [#348](https://github.com/meshkeep/meshkeep-spec/issues/348)): both layouts PASS. The first run, kept below as history, failed both on that step.

- `mkhost` from meshkeep-core main `35f1c17`, cross-built for aarch64 (sha256 in [sha256.txt](sha256.txt)).
- Firmware under test: meshkeep-firmware main `542d3f26b1a79212d2a460cbbc33daa3e88fdc82` (unchanged since the first run, same `_bench` images, same hashes), companion core `26b7dd2`.
- Same bench as the first run: `pi@radio1` (Heltec V3, Wio 1), Wio 2 stock repeater on `pi@radio2` through the loopback bridge and tunnel on port 7002 only. The guard confirmed 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, -9 dBm before each transmit.
- Boards were reflashed for each layout (Heltec with an erase first, Wio 1 by serial DFU); the Wio 1 channel held from the earlier runs was not in the way this time.

| Layout | Under test | Observer | Repeater | Run | Verdict |
|---|---|---|---|---|---|
| C | Heltec `mk_companion_Heltec_v3_usb_bench` | Wio 1 stock companion | Wio 2 | [run2/runC/compat-1797707770](run2/runC/compat-1797707770) | PASS |
| C, first attempt | same | same | same | [run2/runC/compat-1797707717](run2/runC/compat-1797707717) | INCONCLUSIVE: Heltec did not answer, nothing transmitted (first boot after the erase was still running); not a result |
| D | Wio 1 `mk_companion_WioTrackerL1_usb_bench` | Heltec stock companion | Wio 2 | [run2/runD/compat-1797708054](run2/runD/compat-1797708054) | PASS |

Every step passes in both layouts: stock handshake and contact sync clear of Meshkeep frames; flood adverts; channel messages (53 bytes identical); direct messages as flood with an empty path (36 payload bytes identical apart from the swapped hashes); direct messages along the learned path (Direct route, 52 payload bytes identical apart from the swapped hashes); trace packets byte-identical; Meshkeep flood relayed by the stock repeater, path c858.

Nothing was retried to reach a pass. The only repeat was layout C after a connect timeout before any transmission.

### Restored afterwards

- Heltec: plain UK depot (main bf6ad8ea image, erased and reflashed, `uk/go.sh`, then a reboot): 869.618 MHz, 62.5 kHz, SF 8, CR 4/8, tx 10, repeat off, name "Meshkeep test depot", read back after the reboot ([log](log/heltec-uk-serial-restore2.log)).
- Wio 1: stock bench companion (`img/wio-companion-bench.zip`, sha256 f46cf794...) by DFU; `mkhost radio hello` reports stock firmware.
- Wio 2 was not flashed; the radio2 bridge and the tunnel were stopped.

## First run (2026-12-19 evening, harness before the #348 fix): both layouts FAIL

Both layouts FAIL, on one step. The record in `COMPAT.md` is not written. Issue: [#348](https://github.com/meshkeep/meshkeep-spec/issues/348).

Hosts `pi@radio1` (Heltec V3, Wio 1) and `pi@radio2` (Wio 2 stock repeater, repeat on, through a loopback line bridge and an ssh tunnel on port 7002 only). Firmware: meshkeep-firmware main 542d3f26 (#43, core fieldtest-core-v14 26b7dd2), CI run 50520564662, `_bench` images only. Stock builds: Wio companion `a2921870` bench build (sha256 f46cf794..., the standing bench companion), Heltec stock companion built locally with `meshkeep/bench/build-stock-companion.sh Heltec_v3_companion_radio_usb` from main 542d3f26. `mkhost` from meshkeep-core 26b7dd2, cross-built for aarch64. Hashes: [sha256.txt](sha256.txt). Dry run of both layouts first; the guard confirmed all three radios on 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, -9 dBm before each transmit. Heltec flashed with an erase first; the Wio by serial DFU.

| Layout | Under test | Observer | Repeater | Run | Verdict |
|---|---|---|---|---|---|
| C | Heltec `mk_companion_Heltec_v3_usb_bench` | Wio 1 stock companion | Wio 2 | [runC/compat-1797704024](runC/compat-1797704024) | FAIL: direct messages |
| D | Wio 1 `mk_companion_WioTrackerL1_usb_bench` | Heltec stock companion | Wio 2 | [runD/compat-1797704376](runD/compat-1797704376) | INCONCLUSIVE: join refused, MK_ERR_FULL (the Wio still held a channel from the earlier S19 runs) |
| D, after `mkhost radio leave --channel 14` | same | same | same | [runD/compat-1797704502](runD/compat-1797704502) | FAIL: direct messages |

Per step, both failing runs: stock handshake and contact sync clear of Meshkeep frames (pass); flood adverts match stock both ways (pass); channel messages identical both ways, 53 bytes (pass); direct messages (FAIL); trace packets byte-identical (pass); Meshkeep flood from our companion relayed by the stock repeater, path c858 (pass).

## The failing step

The step expects both direct messages as flood with an empty path. The first message (stock to ours) goes flood and makes the receiver return a PATH packet, so the second sender holds a zero-hop path and sends Direct (header 0x0A, not 0x09). The payload is otherwise identical: same MAC and ciphertext, hashes swapped (layout C: `09 00 98 26 a41bd25c...` against `0a 00 26 98 a41bd25c...`; layout D: `09 00 26 eb 0507460e...` against `0a 00 eb 26 0507460e...`). The observer acked ours in layout C. This is stock path learning, in both directions of the boards, so it reads as an order-dependent step and not as a difference in our companion; it is still a failed run and stays one until the step is fixed and the run repeated. Not run again, not excused.

## Not done

- No COMPAT.md record, no firmware PR: the companion record needs a PASS.
- The stock Heltec companion in layout D was not checked with a stock client beyond the harness's own handshake.

## Restored afterwards

- Heltec: plain UK depot (main bf6ad8ea image, erased and reflashed, `uk/go.sh`, then a reboot so the radio setting applies): 869.618 MHz, 62.5 kHz, SF 8, CR 4/8, tx 10, repeat off, name "Meshkeep test depot", read back after the reboot ([log](log/heltec-uk-serial.log)).
- Wio 1: stock bench companion (`img/wio-companion-bench.zip`, sha256 f46cf794...) by DFU; `mkhost radio hello` reports stock firmware.
- Wio 2 was not flashed; the radio2 bridge and the tunnel were stopped.
