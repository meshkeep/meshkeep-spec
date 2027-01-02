# Local handover, first reference profile

[Decision](../docs/adr/0040-local-handover.md) · [Work queue](https://github.com/meshkeep/meshkeep-spec/issues/380) · [Scenarios](scenarios.json)

Alice saves a short report for Bob at East. She needs it kept through 20:00. Her task succeeds only when she durably records a checked commitment from East covering that report through at least 20:00, while time remains for the handover. Bob's station receiving a copy and Bob personally replying are independent facts. Either may happen without Alice hearing from East.

## Boundaries

- Start with one locally validated, sealed object. Test 32 UTF-8 bytes, a 12-hour requirement fixed at submission, a 24-hour reservation from durable admission, a maximum of seven automatic transmissions for the task and a 30-day comparison window retaining originals. These are experiment inputs. Reject oversize text before sending. Never shorten the requirement or delete the original on receipt.
- Each endpoint and the depot has a Linux host and a stock companion. Keep the existing MeshCore network, including unmodified repeaters. Prove coexistence, frame fit, scope and stock behaviour before any compatibility claim. No dependency on a second site.
- A depot can check authority and keep complete opaque bytes without reading the text. A member validates content. Keep report identity separate from sealed object reference, request, carrier and user command. A retry retains its report identity. A deliberate repeat has a fresh one. Quarantine conflicts.
- A membership change starts a new period. An administrator can provision members offline and name a successor. Reject conflicting authority. Withhold earlier history absent explicit permission. Removing a member cannot recall prior copies or instantly update disconnected stations.
- An authorised depot must honour promises through restarts and storage pressure. A site may still lose power, media or connectivity. Expose loss, change store generation and flag outstanding obligations on replacement. No promise of continuous access, honesty of an operator, individual authorship or physical survival.

## Evidence at the sender

1. Save the original, command, report identity, objective, permissions and fixed deadline atomically before reporting **Saved here**. Unsaved text stays visible on failure. A repeated command recovers the result.
2. Reserve the attempt and maximum cost durably before transport submission. A crash may leave an unknown outcome and a spent reservation. Never infer remote success from a carrier acknowledgement. Stop automatically when held, cancelled or out of budget, including after reboot.
3. At the depot validate permission, freshness and identity. Commit full bytes, lookup information and reserved space together before a positive reply. Recover accounting before accepting work. Refuse new work if existing reservations would be at risk. Exact retries cannot buy extra time. Keep best-effort cache eviction separate.
4. Verify site authority and bind service, site, store generation, membership period, report reference and request to the response. Persist evidence before reporting success. A cache observation, a refusal, silence and an untrusted reply all leave the objective unmet. Preserve prior evidence separately from current availability.
5. For a matched response, take the original request start plus the guaranteed remaining time at response creation, rounded down, less clock uncertainty. Start time precedes response creation, so this gives a conservative lower bound. The arrival time never moves that bound. Uncertain time removes the sender's current claim and prevents early release of depot reservations.
6. On return, a reader checks the selected site and generation, validates and deduplicates reports, preserves known history and exposes gaps. A saved history file cannot create a receipt. An empty answer describes only that site.

In the signed membership experiment, two valid policy histories can reach the same period number. Bind each task, offer, answer and history request to the complete decision digest. A period number alone is ambiguous. Keep historical evidence on a conflict and freeze new activity. The original injected profile omits the digest on both sides. Never mix the two profiles.

## First executable check

See the [validation record](validation.md) for the independent Rust tests, missed cases and remaining work.

Run `python3 -B -m unittest discover -s handover` at the repository root. The [receipt vectors](receipts.json) exercise the sender decision in S06, with times in seconds on a common sender timeline. Verification and persistence are injected facts. This check cannot establish that a real signature, clock, radio or disk works. The [scenario catalogue](scenarios.json) specifies what to observe independently. A catalogue entry alone is never a pass.

## Validation

Record a golden trace for each scenario. Compare the sender's display, reopened records, a fresh reader's history, transport bytes and the authority for each send. Keep observer-only facts out of decisions. Record build, toolchain, seeds and failure injections.

Time every valid submission until the first qualifying durable response. Require 99% within five minutes separately for clean direct, one and two repeaters, 95% within ten minutes for two repeaters with 10% loss per link, 95% within fifteen minutes for one at 20%, and 90% within thirty minutes for two at 20%. Require bounded traffic, visible hold and restart recovery for an unreachable site. Count misses without rounding and measure late reads separately. Publish results for each condition and keep the earlier Stored baseline separate.

Test a single sender first, then groups catching up at the same time. Physical storage and radio tests, including [hidden senders](https://github.com/meshkeep/meshkeep-spec/issues/378), remain outstanding.
