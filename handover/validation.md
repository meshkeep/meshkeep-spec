# Protected local handover validation record

1 January 2027 · [Scope](README.md) · [Architecture decision](../docs/adr/0040-local-handover.md) · [Open work](https://github.com/meshkeep/meshkeep-spec/issues/380)

## What a sender can currently demonstrate

The host experiment can retain an original, recover from an interrupted reservation, match an independently verifiable site answer and retrieve one complete report from a reopened depot after the author's files are unavailable. The two visiting stations never need a direct link. The demonstration uses a scripted clock, synthetic keys, one conversation and simulated radios. It cannot set a field deadline.

| Question | Reproducible evidence | Boundary |
| --- | --- | --- |
| Can I tell why I heard nothing? | [Paired traces](https://github.com/meshkeep/meshkeep-core/tree/ef2b1f5a81275fb3d681d1b28abae333126b74d3/crates/meshkeep-handover/tests/traces) show identical sender state after lost offer and lost answer. Only the second run has a readable copy. | The missing answer alone leaves the sender uncertain. |
| Does reboot reset the send allowance? | [Writer exits](https://github.com/meshkeep/meshkeep-core/blob/ef2b1f5a81275fb3d681d1b28abae333126b74d3/crates/meshkeep-handover/src/store.rs) at four replacement boundaries for each of seven reservations preserved the committed count. | A process exit leaves the operating system running. Power loss and storage rollover still need tests. |
| Will the request fit? | [Frame sizes and vectors](https://github.com/meshkeep/meshkeep-core/blob/8592d19c9f5c4ca1cff5d9552f2fb26074bef3eb/crates/meshkeep-handover/frames.md) cover nine message types over nine paths. The independent decoder checks the received report, signed responses and one-entry inventory. | The 96-byte candidate exceeded the 169-byte design ceiling at the far end. A 93-byte sealed object retained 32 UTF-8 text bytes and arrived in 159 raw bytes. |
| Does protection survive a missed answer? | [Integrated exchange](https://github.com/meshkeep/meshkeep-core/blob/0fc7713533a390c5a2215acbd4545415258eb34b/crates/meshkeep-handover/tests/frames/journey.rs) returned 60 fewer seconds on a resupply 60 seconds later. The sender persisted the answer. Ten simulated hours later a new station retrieved one copy. | The retry used an independently available path. The fixture assumes a common time basis and a single authorised site. |
| Is ordinary traffic unaffected? | [The paired sweep](https://github.com/meshkeep/meshkeep-core/blob/a08438d01a1a28502f91ce3364a7ae451bcd3024/crates/meshkeep-handover/frames.md#sharing-a-repeater) lost an ordinary message even with presses five seconds apart. Simultaneous hidden senders lost both frames. | Repeat the timing test on hardware. A separate data type can prevent misinterpretation while both transmissions still compete for the channel. |

Check out [core a08438d](https://github.com/meshkeep/meshkeep-core/tree/a08438d01a1a28502f91ce3364a7ae451bcd3024) on Linux with Rust 1.93.1 and Python with cryptography installed. Run `cargo test --locked -p meshkeep-handover` and `python3 tools/crosscheck/handover.py`. For the original sender examples run `python3 -B -m unittest discover -s handover` in this repository. Do not pool simulated schedules with field trials or claim a success rate from exhaustive control inputs.

## Isolated senders

The [deadline comparison](https://github.com/meshkeep/meshkeep-core/blob/c0a418f7c21b5175625ae262b0b9b86775396bd0/crates/meshkeep-handover/deadlines.md) times the first qualifying signed response recorded at the sender. The simulator charges 100 ms each for local save and reservation together, site acceptance and sender recording. These successful writes are assumptions. The tests of actual host files cover different failure cases.

- On fresh seeds with two repeaters and independent 20% link loss, a single flood produced timely proof in only 526 of 2,001 cases. With an independently supplied route and up to seven attempts, 1,990 reports reached the site but only 1,765 authors had timely proof. The target was 1,801 by 30 minutes.
- On a further batch a single reply gave 1,742 timely proofs. A second signed encoding of the same commitment gave 1,929. Suppressing that second encoding when the site heard the first relay gave 1,879. Both policies met the six isolated counts on all three batches. Both also increased the site's own transmit time on the hardest path. No policy is selected.
- The [recovery controls](https://github.com/meshkeep/meshkeep-core/blob/c0a418f7c21b5175625ae262b0b9b86775396bd0/crates/meshkeep-handover/returns.md) stop automatic work after seven committed attempts or 33 minutes from submission. That search limit is experimental. Valid evidence may still arrive after search ends. Keeping the last attempt for a fresh route helped at minute 15 and cost 42 confirmations on the hardest fresh batch with two signed encodings and no new contact. A link returning silently did nothing. Discovery and shared capacity remain open.

These are paired comparisons of isolated simulations. Reproduce the commands and verify the hashes at the linked revision. The earlier Stored measure and the later reader's outcome are separate from the protected sender counts. A result with supplied routes says nothing about how often a station obtains those routes in the field.

## Key ownership and recovery to prove

These are requirements on a candidate. The public example constants are test values only. The goal is to make a lost credential, an old backup or a replacement station visible without discarding prior evidence.

| Material | Who needs it | Recovery condition |
| --- | --- | --- |
| Membership authority and successor | The offline administrator and successor each hold their own authority. Stations retain their accepted history. | Advance from an authorised predecessor. Freeze conflicting changes. Lost authority without a trusted successor calls for a new conversation and explicit handling of old history. |
| Period content key | Members authorised for that period. The depot must be able to operate without it. | Start a new period after removal. Never distribute earlier keys as a side effect of a new invite. Previous copies can survive. |
| Transport and admission credentials | Only endpoints and services permitted to participate in the selected scope. These credentials permit specific operations and carry no authority to sign a site commitment. | Check the current scope and expiry before accepting work. A policy update must not release old held tasks. Preserve access to existing commitments under the applicable prior terms. |
| Site signing identity | One named depot signs. Members pin its verification key and store generation through provisioning. | Quarantine an uncertain identity or generation. Preserve historical answers, explicitly reconcile outstanding reservations and require a newly authorised binding before a replacement can satisfy work. |
| Author stream and local journal | The originating station retains originals, immutable request bindings, budget and verified receipts. | A restored stale snapshot cannot prove current spend or time. Hold uncertain work. Use a fresh stream for new work if continuity is lost. Never silently replay the old outbox. |

A committed response must be checked against the complete sealed object, authorised site, generation, period, service and saved request. Short selectors and routing hints cannot substitute for those checks. A member's ability to author readable content is separate from site authority. The initial conversation still trusts member names.

## What remains before qualification

- Exercise key replacement, duplicate selectors, uncertain epochs, nonce allocation and use of an old backup with a candidate implementation. Show how a sender with no reliable elapsed time downgrades a previous promise. Prove that a depot with uncertain time preserves reservations without making incompatible new promises.
- Prove companion reconnect behaviour, actual application dispatch and ordinary traffic with a separate key sharing a short channel selector. Confirm the application type and actual limits for each endpoint. A disconnected host missed its raw log in the model.
- Repeat the [fixed sender deadlines](README.md#validation) under shared load, including discovery, failed reversals and simultaneous sends. Include later reads, missed history and unrelated traffic. Agree operating thresholds for the readers and other users before qualifying group service.
- Exercise real media under full and interrupted writes, then the [radio bench](https://github.com/meshkeep/meshkeep-spec/issues/378). No current result qualifies a production release, specialised firmware or automatic copying to other sites.
