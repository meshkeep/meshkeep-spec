# Disconnected delivery experiments, 22 December 2026

[Plan](../plans/disconnected.md) · [Tracker](https://github.com/meshkeep/meshkeep-spec/issues/371) · [Core under test](https://github.com/meshkeep/meshkeep-core/tree/1634004b90c1c1b1b67f8deea62dacf531801293)

**The disconnected exchange worked. Local confirmation still misses the agreed deadlines.** Keep the packet exchange as an optional application experiment. Prioritise local discovery, collision recovery and the return path before putting more features on the critical path between sending a report and switching off.

These are simulator and host results. No field deployment, hardware power cut, design change to the on-air protocol or general delivery guarantee follows from them.

## 1. When can the sender switch off?

Across [eight host scenarios](https://github.com/meshkeep/meshkeep-core/blob/1634004b90c1c1b1b67f8deea62dacf531801293/crates/meshkeep-host/tests/e2e/custody.rs), interrupt delivery either before arrival or after the depot stores a report with the return path down. Reopen the depot at 60 seconds. At that point the sender has no receipt in either case. Restore the link. In all eight, the sender observes Stored between 209 and 211 simulated seconds after submission, sampled at one-second intervals. Turn off the sender and reopen the depot again. The returning member sees one report in its live and saved history. A [separate write failure](https://github.com/meshkeep/meshkeep-core/blob/1634004b90c1c1b1b67f8deea62dacf531801293/crates/meshkeep-host/tests/filestore.rs) on the model device preserves a previous record and permits retry after reopening.

In the four lost-reply cases the retry produces two stored packets for one logical report. A bridge can suppress repeats of the same packet. A blind depot cannot assume it can recognise two different attempts as the same text. Keep logical deduplication at the member. Sending the same words again deliberately must create a second report.

## 2. What can a disconnected station know?

Two independent simulated networks share a test channel but pin different local depots. A test link carries a canonical record. The receiving host rejects a damaged copy. After a successful write, lose the response, reopen the far depot and repeat the offer. There is one stored record. With the link gone, a late receiver fetches one report. A new send of the same text eventually gives it two.

During the partition, a second run in which the sender stays off produces the same local radio trace at the receiver as a run in which the sender submits a new report. A successful check with B cannot establish that A has nothing new. Preserve the scope of the observation in any user interface. A last local check and a last completed exchange with a peer are different facts. No claim of a global history being current is justified by either one.

## 3. How much of the wait can one early resend remove?

[Method, measured airtime, both transmission modes and an unapplied patch](https://github.com/meshkeep/meshkeep-core/tree/1634004b90c1c1b1b67f8deea62dacf531801293/spikes/confirmation).

Host mode. Each cell counts the fraction of all 2,001 runs where the sender saw Stored by the deadline. Cold means five seconds after startup. For the known-path control, let the station learn the route and store epoch on clean links first. Then apply the specified independent per-link loss in both directions. This control excludes the cost of that prior contact.

| Path | By | Target | Cold, either | Known path, current | Known path, early resend |
| --- | --- | --- | --- | --- | --- |
| Direct, clean | 5 min | 99% | 100% | 100% | 100% |
| One repeater, clean | 5 min | 99% | 99.8% | 100% | 100% |
| Two repeaters, clean | 5 min | 99% | 99.8% | 100% | 100% |
| Two repeaters, 10% loss | 10 min | 95% | 67.3% | 82.2% | 85.3% |
| One repeater, 20% loss | 15 min | 95% | 54.3% | 75.7% | 79.1% |
| Two repeaters, 20% loss | 30 min | 90% | 37.0% | 58.9% | 63.0% |

In the last cold row the depot held 1,058 reports and only 741 senders knew. Of 1,260 senders without confirmation, 719 had no observed path and 317 already had a copy at the depot. These categories overlap. Even the best of the last row's known-path variants only stored 1,546 reports, short of the 1,801 confirmations needed. Faster receipts alone cannot close the gap.

With every packet lost the sender reached Held and transmitted nothing further during the following simulated hour. Keep that bound as a control. The directed experiment adds one resupply on a known path. It leaves receipt handling and first contact unchanged. It does not test a combined write-and-receipt protocol.

## 4. Can DAPPS carry it?

[Reproduce with the pinned DAPPS testbed](https://github.com/meshkeep/meshkeep-core/tree/1634004b90c1c1b1b67f8deea62dacf531801293/spikes/disconnected). Two DAPPS daemons, LinBPQ and simulated AFSK 1200 carried a 67-byte report and an eight-byte application receipt in 11.26 and 11.08 seconds in two runs. Observed airtime was 6.90 and 5.78 seconds respectively. Both daemons stopped before the late receiver powered on. It recovered one copy.

The consumer restarted the far depot before acknowledging the inbound DAPPS queue and processed that item again. The DAPPS daemons stayed up during that restart. Queue acceptance, remote storage and recipient delivery are three different observations. The return value correlates a test packet. It is insufficient as evidence of authenticated custody in production. A live bridge would also need explicit forwarding permission, a retention policy and recovery after losing a return message. Keep the existing application interface and compatibility while investigating those questions.

## 5. What breaks first?

The [load and retention tests](https://github.com/meshkeep/meshkeep-core/blob/1634004b90c1c1b1b67f8deea62dacf531801293/spikes/confirmation/LOAD.md) put two hidden senders behind the same pair of repeaters. With simultaneous submission and zero random loss, all 402 first transmissions collided at the first repeater. At 30 minutes the depot had no reports. Left connected, both senders got confirmation by 40 minutes in 182 of 201 runs and by four hours in all 201. With 20% loss only 89 pairs had both confirmations at four hours.

A one-second offset produced 402 confirmations on clean links and 148 at 20% loss by the 30-minute cutoff. Treat the offset as a diagnostic control. The safe timing on hardware is unknown. The earlier clean single-sender result cannot be applied to two stations that cannot hear each other.

A separate five-block depot retained 110 of 194 records after filling up during a partition. The returning member reported the missing sequence when it learned of its successor. If no later evidence arrives, it cannot infer the missing tail.

## Next decision

Run [the hidden-sender bench test](https://github.com/meshkeep/meshkeep-spec/issues/378) before choosing contention parameters. In the simulator, evaluate discovery [#235](https://github.com/meshkeep/meshkeep-spec/issues/235) and custody retries [#242](https://github.com/meshkeep/meshkeep-spec/issues/242) against both the single-sender deadlines and simultaneous reports. Require a visible pending state and bounded airtime when there is no route.

The experiment used an invite to set up the shared channel. No organiser was online during replication. Persistent membership changes, depot replacement, cross-network forwarding permissions and wider routing remain open. APRS stays a paper comparison. A future adapter would have to distinguish the mailbox accepting responsibility from the addressed station replying. No APRS hardware or service was used.

## Reproduce the local custody cases

From the pinned core checkout run

```sh
cargo test --release --locked -p meshkeep-host --test e2e custody -- --nocapture
cargo test --release --locked -p meshkeep-host --test filestore failed_report
```

The linked experiment directories contain the remaining commands. The optional packet test requires Docker and a separate DAPPS checkout.
