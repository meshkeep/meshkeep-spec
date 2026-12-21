# Meshkeep ecosystem review, 2026-12-21

## Field trial decision

Use a supervised trial with a voice fallback. Test every checkpoint with the intended radio, repeater path and depot before the event. Send a report, check that a depot confirms it, then reconnect a second station that missed the broadcast and check that the report appears. Measure both delays. If a location misses the group's reporting deadline, move the station or add coverage before relying on it.

A depot receipt confirms custody. It says nothing about when a particular marshal will see the message. The most significant finding is how long a sender can wait for that receipt even when a path exists.

## Timing evidence

The [sender simulation](https://github.com/meshkeep/meshkeep-core/blob/ae75293d6d60b1cac161b1cef69d86c0e8dda470/crates/meshkeep-sim/tests/outbox.rs) sent one short report after startup. The depot had an area path for the repeater cases. Each row used seeds 0 through 2000 and ran for 40 simulated minutes. Loss applies independently on each link in each direction. The table counts runs that reached Stored by the cutoff.

| Stock repeaters between sender and depot | Clean links | 20% loss per link | Still unconfirmed at 40 min with loss |
|---|---:|---:|---:|
| None | 2001/2001 | 2001/2001 | 0 |
| One | 2001/2001 | 1335/2001 | 666 |
| Two | 2001/2001 | 904/2001 | 1097 |

An unconfirmed message may already be on the depot. The zero-hop search can reach a nearby depot directly. Beyond earshot, a sender that has never learned a path can spend much of the trial waiting for an announcement. Once it knows a path, missed checks can stretch the interval from three minutes to an hour. See [path acquisition](https://github.com/meshkeep/meshkeep-spec/issues/235) and [custody checks](https://github.com/meshkeep/meshkeep-spec/issues/242).

A separate test sent three reports a minute apart and allowed 48 hours after the send loop. With 20% loss, all 201 seeds reached Stored through one and two repeaters in both transmission confirmation modes. The longest two-repeater delay was 115887 seconds, over 32 hours. This shows why an eventual success assertion can pass while a trial misses its deadline.

Receiver recovery has its own delay. In the [catch-up sweep](https://github.com/meshkeep/meshkeep-core/blob/ae75293d6d60b1cac161b1cef69d86c0e8dda470/crates/meshkeep-sim/tests/timing.rs), four returning stations behind two repeaters each lacked five reports. All four caught up within four simulated hours in 195 of 201 runs at 20% loss. These are deterministic model results. Real-world rates need measurements on the intended network.

For the next timing change, compare the fraction confirmed by the event deadline, the fraction of returning stations caught up by that deadline and the extra transmissions per repeater on the same seeds. Record time to first usable path separately from time waiting for custody. Changing both backoffs at once would obscure which mechanism helped.

## State and recovery

- **A sender backup is bounded.** When the outbox fills, the oldest Stored copy can give way to a new message. A sender that has retired its backup cannot restore it after every depot loses that message. Keep a second depot where that matters. The app now shows Stored without a number when the core no longer supplies a count, and Expired when eviction is confirmed. See [ADR 0037](../adr/0037-outbox-room-and-the-not-storing-mark.md) and [app #78](https://github.com/meshkeep/meshkeep-app/pull/78).
- **A reboot can erase the distinction between retirement and discard.** The [client reference contract](../companion-protocol.md#client-references) calls for the last state on a duplicate send. Class 9 persists the reference and identity. When the outbox record is gone and no state remains in memory, [the radio answers Discarded](https://github.com/meshkeep/meshkeep-core/blob/ae75293d6d60b1cac161b1cef69d86c0e8dda470/crates/meshkeep-ffi/src/node.rs#L1137-L1149). The duplicate is suppressed, but the answer can misdescribe a previously Stored message. Resolve [#336](https://github.com/meshkeep/meshkeep-spec/issues/336) before freezing the contract. Test a lost reply followed by retirement, reboot and retry, then repeat with an explicit discard. Require one transmission identity and an accurate answer for each case.
- **Stock and Meshkeep companions have different owners of pending work.** Keep the phone connected for stock operation. A Meshkeep radio runs its own outbox. If the user changes radios and manually sends again, both may transmit. Test the radio handoff with a real phone, including a disconnected radio that later returns. A simulated journal replay alone cannot establish this behaviour on a handset.
- **The proxy is a separate best-effort service.** The SQLite history survives a restart, while the queue and acknowledgement timers are in memory. [Proxy #2](https://github.com/meshkeep/meshkeep-proxy/pull/2) changes interrupted sends to Not confirmed and preserves late acknowledgements. Restart recovery never automatically resends the message.

## Repositories and compatibility

The starting points were the default branches below. The OpenRQ fork was outside the review. Review focused on Meshkeep application paths, the shared core and its consumers, deployment instructions and the evidence behind user-visible claims. Inherited upstream features were covered by available suites and selected integration checks. No live radios were exercised in this review.

| Repository | Start | Findings and changes |
|---|---|---|
| meshkeep-spec | 5c67c61 | [#369](https://github.com/meshkeep/meshkeep-spec/pull/369) aligns the overview with restart repeats, confirmed epochs and regional forwarding. |
| meshkeep-core | 516447a | [#125](https://github.com/meshkeep/meshkeep-core/pull/125) fixes a depot-only stack estimate. The ESP32-S3 path through mk_proto_rx changed from 5824 to 3520 bytes after excluding member methods. The Thumb result stayed at 3192 bytes. These estimates do not include every indirect call. |
| meshkeep-firmware | ffafc8d | [#50](https://github.com/meshkeep/meshkeep-firmware/pull/50) distinguishes stock, companion and depot images. The pinned core is 516447a. The stack tool change takes effect at the next core update. |
| meshkeep-app | f6ceba7 | [#77](https://github.com/meshkeep/meshkeep-app/pull/77) syncs generated titles and corrects the application ID checklist. [#78](https://github.com/meshkeep/meshkeep-app/pull/78) fixes the receipt label. The app pins core 8b9bb6c and limits text to 101 bytes. The design's 359-byte coded limit is not the app's composer limit. |
| meshkeep-proxy | d09e5f7 | [#2](https://github.com/meshkeep/meshkeep-proxy/pull/2) adds a persistent-store restart test and recovery. |
| meshkeep.github.io | 2a7aa9c | [#19](https://github.com/meshkeep/meshkeep.github.io/pull/19) and [#20](https://github.com/meshkeep/meshkeep.github.io/pull/20) cover radio selection, message labels and backup limits. The console archive digest matched the pinned fieldtest-v0.2.8 release. |

The [0.2.2 firmware pre-release](https://github.com/meshkeep/meshkeep-firmware/releases/tag/meshkeep-v0.2.2-upstream-1.19.0) distinguishes the Heltec V3 USB companion from the Bluetooth image. The latter and the 4 MB companion partition layout still need hardware evidence. See the [bench setup and results](../bench-results/2026-12-20-release-gate-d4874392/README.md) for the difference between bench and release images. Merging source changes does not update a field installation.

## Reproduction

Run in meshkeep-core at ae75293 with Rust 1.93.1.

```sh
cargo test --locked --workspace --all-features
cargo test --locked -p meshkeep-core --no-default-features --features alloc
cargo test --locked -p meshkeep-ffi --no-default-features
crates/meshkeep-ffi/tests/c/run.sh
cargo test --release --locked --all-features -p meshkeep-sim -- --ignored --nocapture
MK_SEEDS=2000 cargo test --release --locked -p meshkeep-sim --test outbox seek_evidence -- --ignored --nocapture
python3 -m doctest tools/stack-report.py
```

Local checks also covered the firmware host suites, Rust bridge, Flutter analysis, app CI test selection and the separately excluded copy test, the Meshkeep app tests after the receipt fix, proxy formatting, Clippy and tests, and internal links and HTML validation on all 14 pages. The simulator sweeps print evidence tables even when a scenario misses its cutoff. Inspect the recovered counts alongside the test exit status.
