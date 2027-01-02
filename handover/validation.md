# Protected local handover validation record

2 January 2027 · [Scope](README.md) · [Architecture decision](../docs/adr/0040-local-handover.md) · [Open work](https://github.com/meshkeep/meshkeep-spec/issues/380)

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

## What readers can recover

A reader pins its own signed inventory boundary for a specific site generation and membership period. A [verified later item](https://github.com/meshkeep/meshkeep-core/blob/3a6d9dfa92e695b247d4f14a6dad200502c7876b/crates/meshkeep-handover/sharing.md#showing-a-later-report-with-a-gap) can appear alongside an earlier gap. It cannot advance the checked prefix across that gap. Missing fetches and explicit site expiry are separate states. A changed period starts its own counter. [The host tests](https://github.com/meshkeep/meshkeep-core/blob/3a6d9dfa92e695b247d4f14a6dad200502c7876b/crates/meshkeep-handover/tests/handover/pages.rs) cover a torn page update, a concurrent write, lost continuity and expiry of unread positions. The [radio continuation fixture](https://github.com/meshkeep/meshkeep-core/blob/3a6d9dfa92e695b247d4f14a6dad200502c7876b/crates/meshkeep-handover/frames.md#a-continuation-and-a-late-write) exercises one full signed digest per page and a separate fetch. The largest of those four packets takes 157 bytes on its first link.

The [scheduled experiment](https://github.com/meshkeep/meshkeep-core/blob/3a6d9dfa92e695b247d4f14a6dad200502c7876b/crates/meshkeep-handover/sharing.md) gave sixteen readers one hour to recover sixteen earlier reports through two repeaters. Serial individual reads needed at least 512 depot replies. Reusing signed pages and verified objects on the same last hop finished clean groups with 47 replies. No reader completed all sixteen reports at 10% or 20% independent link loss. A gap-aware view displayed more checked text without changing those completion counts.

[Adding two hidden authors](https://github.com/meshkeep/meshkeep-core/blob/3a6d9dfa92e695b247d4f14a6dad200502c7876b/crates/meshkeep-handover/mixed.md) exposed a timing problem even on clean links. For spread starts and single replies, shifting only reader slots by 15 seconds changed timely confirmations from 80 to 93 out of 100 on fresh seeds. Both missed the five-minute count of 99. Readers starting from the oldest gap saw neither new report in the lossy mixed runs. The site still had reply capacity. A single sender's confirmation score cannot qualify group service.

[Changing the request order](https://github.com/meshkeep/meshkeep-core/blob/3a6d9dfa92e695b247d4f14a6dad200502c7876b/crates/meshkeep-handover/mixed.md#can-readers-see-new-reports-sooner) helped readers recover recent items. In a separate 10% loss batch with the second signed encoding, 526 of 800 readers saw both new reports after looking for a first verified item and then prioritising recent positions. With the oldest gap always first, none did. That improvement cost earlier history. Verified earlier reader/report pairs fell from 6,048 to 4,654 of 12,800. No reader finished all earlier reports at that loss. No reader policy or service threshold has been selected.

These are controlled host comparisons with known routes, fixed membership, two repeaters, coordinated reader slots and independent losses. Use the commands, raw tables, seeds and sample sizes in the linked experiments. Whole groups are the units for paired comparisons. A verified partial history must remain distinguishable from recovery of every report.

### When readers choose their own times

The [independent timing comparison](https://github.com/meshkeep/meshkeep-core/blob/db0f5874d4afa4be1b049ee876ea635db3f9b869/crates/meshkeep-handover/mixed.md#what-changes-without-assigned-reader-slots) kept six opportunities per reader and the same author schedules. All 600 overlapping controls matched. With two signed reply encodings, the FirstRead order and a fresh timing draw each interval, 94 of 100 submissions in the fresh 20% loss batch were confirmed within thirty minutes. The assigned-slot control reached 87. The approximate paired interval for that difference includes zero.

The reader cost matters. At the same loss, earlier reports visible across the group fell from 942 to 686 of 12,800 reader/report pairs. Readers seeing both new reports fell from 243 to 209 of 800. No reader completed all earlier reports at 10% or 20% loss in the fresh batch. On clean links the fresh redraw case reached 97 timely confirmations out of 100, below the 99 required. A common start, ten-minute intervals and supplied routes remain artificial controls. Keep timing and group qualification open.

## Key ownership and recovery to prove

These are requirements on a candidate. The public example constants are test values only. The goal is to make a lost credential, an old backup or a replacement station visible without discarding prior evidence.

| Material | Who needs it | Recovery condition |
| --- | --- | --- |
| Membership authority and successor | The offline administrator and successor each hold their own authority. Stations retain their accepted history. | Advance from an authorised predecessor. Freeze conflicting changes. Lost authority without a trusted successor calls for a new conversation and explicit handling of old history. |
| Period content key | Members authorised for that period. The depot must be able to operate without it. | Start a new period after removal. Never distribute earlier keys as a side effect of a new invite. Previous copies can survive. |
| Transport and admission credentials | Only endpoints and services permitted to participate in the selected scope. These credentials permit specific operations and carry no authority to sign a site commitment. | Check the current scope and expiry before accepting work. A policy update must not release old held tasks. Preserve access to existing commitments under the applicable prior terms. |
| Site signing identity | One named depot signs. Members pin its verification key and store generation through provisioning. | Quarantine an uncertain identity or generation. Preserve historical answers, explicitly reconcile outstanding reservations and require a newly authorised binding before a replacement can satisfy work. |
| Author stream and local journal | The originating station retains originals, immutable request bindings, budget and verified receipts. | A restored stale snapshot cannot prove current spend or time. Hold uncertain work. Use a fresh stream for new work if continuity is lost. Never silently replay the old outbox. |

A committed response must be checked against the complete sealed object, authorised site, generation, period, service and saved request. Short selectors and routing hints cannot substitute for those checks. A member's ability to author readable content is separate from site authority. The packet experiments still inject membership and the identity of the caller.

## What can survive a change of authority or a restore?

Try the [offline walkthrough](https://github.com/meshkeep/meshkeep-core/tree/fdabe71bf6f1bec0586a93bc2e44d3d2c25fac20/crates/meshkeep-handover#try-the-local-walkthrough) to see what a sender and reader can tell independently. Its verification steps and clock are scripted. The following are separate host experiments.

The [signed succession tests](https://github.com/meshkeep/meshkeep-core/blob/d0d0c1d722e2855b83cda07f0f514cfb4156c3af/crates/meshkeep-handover/rotation.md) start with an independently trusted initial policy. The successor changes the membership while an author is away. East refuses the author's next attempt. A later invitation allows a new report but leaves the earlier original and spent attempts intact. Two authorities can issue different valid period-nine decisions. A receipt from the other branch fails even for a common member. Receiving both changes freezes further activity and retains both files. These tests leave distribution of member secrets and the cost of binding the radio exchange open.

The [backup experiment](https://github.com/meshkeep/meshkeep-core/blob/4417a99018028b5e4b3337569f955f7a7ec4bad7/crates/meshkeep-handover/restore.md) reproduced the same first request twice after restoring a valid old sender snapshot. Membership had never changed. A separately retained digest caught one-sided restoration. Of eight process exits across two file replacements, two recovered the previous spend, four required review and two retained the new spend. All kept the original. Restoring both files together repeated the request again. The two directories share one host. A candidate still needs independent retention, a way to reconcile mismatches and physical tests. An old inventory cannot establish free capacity.

## Which copies can a returning member open?

In the [three-period test](https://github.com/meshkeep/meshkeep-core/blob/fa0d33b73e3b38ab82a102a4798a2bf9b93c5778/crates/meshkeep-handover/rotation.md#what-can-a-rejoining-reader-actually-open), everyone gets all three sealed reports. The reader removed for period nine can still open the earlier copy and the one after rejoining. The newcomer can open only the two later reports. A continuing member can open all three. Python and Rust agree on the exact bytes. This assumes a fresh content key per period delivered confidentially to the right people. It does not show how to deliver that key or how to select the right context over a radio.

## What does reconnecting the companion recover?

The [host simulation](https://github.com/meshkeep/meshkeep-core/blob/02387842d47f50eec28da08a064bf2c081e3a7e3/crates/meshkeep-handover/frames.md#what-survives-a-companion-disconnect) uses a raw log at each endpoint and two model repeaters. Seven interrupted exchanges left identical author journals. East had stored four of the reports. Reconnecting recovered no missing log. A scheduled second attempt over a supplied route obtained a qualifying reply in all seven clean retry paths.

Seven failed local command checks during a known outage spent **zero** reservations. Seven cable losses between those checks and raw submission spent **all seven** without transmitting. Reconnection cannot renew either the budget or the deadline. These are scripted failure cases. The frequency of either pattern in service is unknown.

### Who owns the companion queue?

In the [shared-queue control](https://github.com/meshkeep/meshkeep-core/blob/f2d0dde7c41843d584806b5e03574e2dfd581f1a/crates/meshkeep-handover/frames.md#does-the-host-need-to-read-anyone-elses-messages) a previous client left 16 chats at each end. The handover client used only raw logs. It changed no slots and fetched no queued messages. All eight runs ended with proof, six via a scheduled directed retry. An unrelated channel key preserved all chats in these runs. With a shared key East lost its oldest chat in all four cases. The radio itself queued the cold offer. Its queued path descriptor preserves hash width and count but omits the hashes required to send a directed reply.

The [firmware observations](../docs/firmware-facts.md) and [group dispatch checks](https://github.com/meshkeep/meshkeep-core/blob/d92d0798805fb76143800d240fd98592ba576e90/crates/meshkeep-handover/frames.md#what-shares-the-offline-queue) explain the risk. Avoid sharing an ordinary chat slot with handover traffic. Reading the next queued message consumes it before the client learns its type. Test coexistence with private messages and hardware separately.

### Can recovery finish an earlier send?

Yes. On the same live serial connection, [recovery tests](https://github.com/meshkeep/meshkeep-core/blob/30cf5f90eab4a87314c8e5b1ed504b08eb4fa13e/crates/meshkeep-companion/tests/companion.rs) interrupt both the original command and its recovery. The model parser executed one exact command in every one of 16,109 combinations. A failed write or a missing answer cannot refund a reserved attempt. Losing the process can lose the remaining bytes too. The tests do not qualify a fresh connection after process loss.

## What remains before qualification

- Exercise key replacement, duplicate selectors, uncertain epochs, nonce allocation and use of an old backup with a candidate implementation. Show how a sender with no reliable elapsed time downgrades a previous promise. Prove that a depot with uncertain time preserves reservations without making incompatible new promises.
- Prove physical companion reconnect behaviour, actual application dispatch and ordinary traffic with a separate key sharing a short channel selector. Confirm the application type and actual limits for each endpoint. A disconnected host missed its raw log in the model.
- The [fixed sender deadlines](README.md#validation) still miss under shared load. Repeat with realistic discovery, arrivals without a common start, failed reversals, staggered groups, disappearing authors and unrelated traffic. Agree operating thresholds for the readers and other users before qualifying group service.
- Exercise real media under full and interrupted writes, then the [radio bench](https://github.com/meshkeep/meshkeep-spec/issues/378). No current result qualifies a production release, specialised firmware or automatic copying to other sites.
