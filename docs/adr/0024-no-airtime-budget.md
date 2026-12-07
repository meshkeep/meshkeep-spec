# 0024. Courtesy by design, no airtime budget

- Status: Accepted
- Date: 2026-12-07
- Supersedes: the airtime part of [0020](0020-event-organisers.md)

## Context

ADR 0020 and the documents after the review response had every Meshkeep transmitter keep a rolling-hour airtime count and stop at 8%, an event message budget enforced by the app, and airtime factor 9 on organisers' repeaters. The owner does not want the design constrained by duty-cycle rules.

## Decision

- No per-station or per-hour budget, no self-imposed airtime stop, and no message held in the outbox for airtime. The firmware's airtime factor stays at its default.
- Courtesy to the shared network stays in the protocol itself: one flood per message, path-only retries and checks, batched announcements, suppressed fetches, pushes only on request, event floods kept local by a region where there is one.
- [Airtime](../airtime.md) is planning information for organisers, not a limit.
- Reply limits on depots stay, as bounds on abuse.

## Consequences

- Staying within the band's rules is the operator's responsibility, as for any MeshCore user.
- An event can send as much as it likes; the airtime figures tell the organiser what that costs the network.
