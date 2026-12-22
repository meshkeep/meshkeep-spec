# Can I switch the radio off yet?

Proposed work plan, 22 December 2026. The first milestone is one reproducible experiment. Keep the existing designs as a baseline while we find out which parts need to change.

## What would convince us?

One sender and one receiver, two depots, one short synthetic report, one explicitly shared test channel. Start with empty stores and a configured pair of peers. There is no internet and there is never an end-to-end path.

| Step | What is available | What to demonstrate |
| --- | --- | --- |
| 1 | Sender and depot A | Send a report. A commits it. Once the sender sees local confirmation, shut down the sender. Recover A from disk. |
| 2 | A and depot B | Connect the depots. B commits the report. Drop the response before A sees it. Restart B and retry. B recognises the same report and can confirm it again. |
| 3 | B and receiver | Disconnect the depots. Start a receiver that missed the original transmission. It fetches exactly one copy through the usual catch-up path. |
| 4 | Sender and A, then B and receiver, with the depots still apart | Switch the sender back on long enough for A to accept a second report. B cannot see it. A successful local check must leave the freshness of the remote history unknown. |
| 5 | A and B, then B and receiver | Restore contact. The second report arrives once. Send the same words again as a new report and verify that both genuine sends survive. |

For each step capture the logical message ID, depot, local commit and receipt times, link changes, transmissions, retries and what each participant could actually know. Inspect both recovered stores and the receiver's history. A trace line saying a write succeeded is insufficient evidence of recovery.

The simplest possible control for step 4 is a run in which nobody sends the second report. B's observations should be identical in the two runs. A visible gap needs evidence such as a later sequence number. An isolated depot cannot infer a missing final report.

## Work queue

Use [the experiment tracker](https://github.com/meshkeep/meshkeep-spec/issues/371) alongside the [existing work queue](https://github.com/meshkeep/meshkeep-spec/issues/362). Link each piece of implementation work from it. Keep release work on its existing list. The five sub-issues are the checkpoints for resuming work.

1. **Can I switch off after a local receipt?** In `meshkeep-core`, exercise one host depot with its [file store](https://github.com/meshkeep/meshkeep-core/blob/ae75293d6d60b1cac161b1cef69d86c0e8dda470/crates/meshkeep-host/src/filestore.rs). Stop before commit, after commit before reply, and after reply. Reopen from disk each time. Require no false confirmation, safe retry when the outcome is unknown, and recovery of any confirmed report within retention. Include a failed write. Deliver one repeatable test and its trace.
2. **Can another depot take over?** Add the second host depot and a test link that can be switched on and off. Start with explicit transfer of one admitted record, preserving its identity through the receiving depot's normal validation and storage. No shared files, direct database copies or global clock assumption. Run the five steps above. Include a link that never comes back. Retry work must stay bounded. Record when retention has expired.
3. **Can the sender find out soon enough?** Use the existing [simulator baseline](https://github.com/meshkeep/meshkeep-spec/blob/main/docs/reviews/2026-12-21-ecosystem.md#timing-evidence). Distinguish time to discovery, first durable write, and confirmation reaching the sender. Compare the current check with sending the short report again on a known path. Measure discovery separately with no known path. Use the same seeds, both clean and lossy links, zero to two repeaters and a disconnected control. Count confirmations by the agreed deadlines, outstanding runs, and airtime per participant. Keep late and unconfirmed runs in the denominator. A slow first hop cannot be fixed by a faster link between depots.
4. **Can an ordinary DAPPS application carry the exchange?** Replace only the test link with two small host applications using the [existing DAPPS API](https://github.com/packet-net/dapps/blob/master/docs/app-developers/index.md) over simulated packet. Repeat the same failures. Distinguish the local queue accepting work, the far application acknowledging its queue after storage, and A learning that B has committed. If A needs that evidence, send a separate receipt back. Preserve the original identity across fresh submissions. Measure packet transmissions and time separately. Keep simulated results labelled.
5. **Is this useful under pressure?** Only after the single-report test passes, try several senders, a late joiner, a partition longer than retention and a full depot. Measure how many copies cross the constrained link and how much radio time catch-up takes. Make the first hardware trial about the weakest measured assumption. Verify power loss separately from restarting a host process.

## Decisions to take from the results

- If local confirmation is unsafe, fix storage and acknowledgement ordering first. If it is safe but slow, use the discovery and return-path measurements to choose the next change. Existing issues [#235](https://github.com/meshkeep/meshkeep-spec/issues/235) and [#242](https://github.com/meshkeep/meshkeep-spec/issues/242) cover different delays.
- If B has all its local history but cannot check A, retain the distinction between “checked with B” and “known through A's last exchange”. Review the [current delivery guarantee](https://github.com/meshkeep/meshkeep-spec/blob/main/docs/adr/0017-delivery-guarantee-v2.md) before changing the app. Storage, recipient receipt and human action each need their own evidence.
- If the test link works and DAPPS does too, keep the integration as an application. If it fails, reduce the failure to one reproducible example before changing DAPPS. Record how long the far copy must survive and what an expired transfer means before relying on it in practice.
- Keep the existing event and invite machinery as test setup. Once the experiment works, try a persistent channel with a membership change and a depot replacement. Decide who may copy which traffic before connecting any real networks. No automatic forwarding between services.

APRS stays a paper exercise. Ask what a stock radio could show if only the depot, only the destination station, or neither had replied. No handheld, new client or live APRS traffic is needed. Mailcast remains the example where receivers can recover data without anybody being able to assert receipt.

Defer a shared library, a new wire format, routing, a new organisation, changes to the app and firmware, and any merger of projects until a test exposes a specific need. If the useful outcome is a quicker local receipt and a small optional bridge, that is a good place to stop.

## Timing criteria

One short report after startup. For each condition, run seeds 0 through 2000 and count the fraction of all runs in which the sender observes Stored by the deadline. Apply loss independently per link and direction. Measure the two transmission confirmation modes separately. Use the [review](../reviews/2026-12-21-ecosystem.md) for the baseline model and assumptions.

| Path | Packet loss | Target |
| --- | --- | --- |
| Direct, one and two repeaters separately | None | 99% in 5 minutes |
| Two repeaters | 10% | 95% in 10 minutes |
| One repeater | 20% | 95% in 15 minutes |
| Two repeaters | 20% | 90% in 30 minutes |
| No path | Total | Bounded retries, visible pending state and no silent loss |

These are criteria for adoption. A failing baseline is worth recording. Keep correctness tests separate from measurements of experimental strategies. Report results with multiple senders, late joins, multiple depots and interrupted power before extrapolating to a field trial.

[Results and remaining questions](../reviews/2026-12-22-disconnected.md) were recorded on 22 December 2026.
