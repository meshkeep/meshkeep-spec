# 0029. Early field test on stock companions

- Status: Accepted
- Date: 2026-12-07
- Supersedes: the build order in [0022](0022-firmware-first-demo.md)

## Context

The marshalling group already carry stock companions and share an ordinary MeshCore private channel. The owner wants real use in the field before firmware, to learn early how members get on with Meshkeep channels and how often they miss and catch up. Stock companions can carry Meshkeep traffic with the app doing the work ([ADR 0007](0007-firmware-fork-policy.md), [ADR 0016](0016-keyed-admission.md)).

## Decision

Add an early field test, before firmware:

- Members install a test build of the app fork: an APK on Android, TestFlight on iOS once the Apple developer account is available. Their companions stay on stock firmware.
- The app gets a minimal Meshkeep channel: join by invite, send and receive, message states, catch-up from the depot.
- The depot is the host depot ([#57](https://github.com/meshkeep/meshkeep-spec/issues/57)) on a stock companion, run by the owner as test tooling. Organisers still get firmware depots ([ADR 0022](0022-firmware-first-demo.md)).
- Meshkeep traffic uses a new Meshkeep channel created for the test, never the group's existing channel. Meshkeep messages are group datagrams (`GRP_DATA`) with the Meshkeep data type, not group text. The companion hands them to the app as channel data, a different frame from channel text, and MeshCore Open acts only on its own data types ([firmware facts](../firmware-facts.md#meshcore-open)), so ordinary clients do not show them: on the existing channel, members on an ordinary client would silently miss what test members send. A Meshkeep channel also needs a secret issued in an invite, from which depot keys are derived ([ADR 0020](0020-event-organisers.md)). The existing channel carries on as before, best effort, as a fallback.
- On air the test uses the placeholder `data_type` 0xFF6B, in upstream's testing range ([wire format](../wire-format.md#data_type)). The upstream registration request stays parked by the owner's decision.
- The test invite has no event region. The app scopes Meshkeep floods as the companion scopes its own: the companion's default flood scope if it has one, else unscoped ([firmware facts](../firmware-facts.md#regions-flood-scopes)). Test traffic then spreads exactly as the group's ordinary traffic does. This rule is for the field test only.
- The test app and the host depot are built from one tagged meshkeep-core version, and the app shows it, because the wire format is not frozen.
- Nothing goes on air before bench test 4 (stock companion delivery) passes.
- Start small and widen from there: a few members, then the whole group, then a real event day if it goes well.

Build order:

1. Protocol core in Rust and host tooling on stock companions, enough for the bench tests and a host simulation.
2. Early field test on stock companions: the app fork with a minimal Meshkeep channel and the host depot.
3. Companion and depot firmware with the core linked in, and the full app.
4. The demo to the marshalling group on that firmware, then a first event trial.

Firmware work need not wait for the field test; its findings feed into steps 3 and 4.

## Consequences

- The app's companion engine ([#84](https://github.com/meshkeep/meshkeep-spec/issues/84)) and Android and iOS builds move earlier.
- The host depot's limits apply: packets over 173 raw bytes are not seen and replies are bounded ([bench](../bench.md#known-limits-of-the-host-depot)). Long messages and area pushes are not part of the test.
- Work is tracked in epic [#98](https://github.com/meshkeep/meshkeep-spec/issues/98).
- The demo on firmware ([ADR 0022](0022-firmware-first-demo.md)) stays.
