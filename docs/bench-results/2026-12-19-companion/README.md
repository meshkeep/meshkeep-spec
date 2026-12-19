# Bench run 2026-12-19: companion bring-up and "no app" delivery (S19, #326)

Hosts `pi@radio1` (Heltec V3, Wio 1) and `pi@radio2` (Wio 2, reached through a loopback line bridge and an ssh tunnel on port 7002 only). Times UTC. Firmware: meshkeep-firmware main 76f9d975 (#38), core submodule 4edd84b. `mkhost` from meshkeep-core main 4e432bb (#107), cross-built for aarch64. Hashes: [sha256.txt](sha256.txt). Every image was a `_bench` image or the stock bench builds, so no board booted on upstream defaults. Dry runs of both scenarios were run before each `--transmit` run. Transmit was on the bench settings only: 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, -9 dBm.

## Results

| Step | Layout A (Heltec companion) | Layout B (Wio 1 companion) |
|---|---|---|
| Bring-up: boot line | Pass: heap free 241672, largest 229364, reserve 65536, budget 176136, loop stack 16384 with 13068 never used, "companion on" ([log](logs/heltec-boot.log)) | Not captured: the Wio's USB serial is not open at boot, and a CMD_REBOOT did not drop the port in time to read it. Figures from `status` only |
| `mkhost radio hello` | Pass: abi 9, core 11.0.0, roles 0x01 ([log](logs/A-bringup.log)) | Pass ([log](logs/B-wio-bringup.log)) |
| `mkhost radio status` | Pass: heap budget 176136, used 372, peak 456, faults 0 | Pass: heap budget 31364, used 372, peak 456, faults 0 |
| Stock client sees a stock companion | Not run | Not run |
| c1, no app, Stored | PASS ([run](layout-A/c1-1797661891)): Sent at seq 3, Stored (1) at seq 5, in order | PASS ([run](layout-B/c1-1797662572)): same |
| c1 observer check | Ran: the stock Wio 1 serving the host depot also logged the depot announcement, 1 packet | Did not run: no observer companion on this layout. The verdict line says PASS; the observer part is "not run" in notes.txt |
| c2, reboot after the flood | Pass: one message, Sent then Stored, announced once ([run](layout-A/c2-1797661955)) | Pass, but "announced on air once" did not run (no observer) ([run](layout-B/c2-1797662635)) |
| c2, reboot before the Send reply, resend same ref | **FAIL**: queued, never Sent, nothing on air | **FAIL**: same |

The depot in layout A was the host depot running on the stock Wio 1 (invite names depot a1b2c3d4); in layout B it was `mk_depot_Heltec_v3_bench` from the same main, claimed with a test password, depot 7ceaf1b6. Wio 2 was the stock repeater (repeat on) in both. The Heltec depot image repeats, as in COMPAT.md.

## Failure: queued message after a reboot is never sent

Filed as [#339](https://github.com/meshkeep/meshkeep-spec/issues/339). After the c2 reset-before-ack run the message is restored but stays queued on both boards: the journal has a second `queued` state and a second `queued` event for the same id, never `sent`; `try-again` is accepted and changes nothing; a fresh send on the same boot goes queued, sent, stored. Heltec boot after the restore: `records restored 7 of 96` ([log](logs/heltec-reboot-with-stuck.log)). Reboot timing on the Heltec: about 27 s from reset to "companion on", so the harness's reopen after 8 s (which resets the board again through the CP2102) lands mid-boot; the bug is in what happens afterwards, not that.

## Not done, and for Tom

- Journal power cuts, the 200-message soak, and the `compat` scenarios (S20) were not in this task.
- Phone over BLE: MTU and a full-size frame each way on the Heltec and the Wio, and a real send from Tom's phone through each companion to Stored (owner checks, #329).
- A true power cut (needs hands); a reset line toggle is a reset, not a cut.
- The Wio boot line is only readable with a serial reader open before power-up.

## Restored afterwards

- Heltec: plain UK depot again (main bf6ad8ea image, erased and reflashed): 869.618 MHz, 62.5 kHz, SF 8, CR 4/8, tx 10, repeat off, name "Meshkeep test depot", unclaimed, Wi-Fi on for 60 min from about 06:50. First boot ran on the UK defaults for about 22 s before the settings were applied, as in the earlier UK trial ([log](logs/restore-heltec.log)).
- Wio 1: stock bench companion (`img/wio-companion-bench.zip`, sha256 f46cf794...4829) by DFU.
- Wio 2 was not flashed; its bridge and the tunnel were stopped.
