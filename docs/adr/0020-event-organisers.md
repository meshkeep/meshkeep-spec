# 0020. Built for event organisers; invites by QR

- Status: Accepted, except the airtime rules in the last bullet, superseded by [0024](0024-no-airtime-budget.md)
- Date: 2026-12-07

## Context

The owner has set who Meshkeep is for: event organisers, such as a RAYNET group marshalling a walk or run. Net control, checkpoint marshals and sweep vehicles, typically 5 to 20 stations, on kit and channels the organiser provisions. Participants are not members. If they carry public MeshCore radios, the event's repeaters carry that traffic as stock repeaters always do, and Meshkeep does nothing else for them.

## Decision

- Every Meshkeep channel belongs to an organiser, who provisions its depots and hands out its invite before the event.
- The invite is a compact QR-friendly string, `MESHKEEP:` and base32, carrying invite version, channel secret, validity window, pinned depot IDs, event region and event name ([wire format](../wire-format.md#9-invite)). It is shown as a QR code in person or shared in a closed organisers' group, never over MeshCore.
- **Anyone holding the invite is inside.** It is shared like a password.
- The organiser revokes a depot by issuing a higher invite version without it, and closes the event or locks someone out by issuing an invite with a new secret.
- The trust model assumes provisioned members and depots: members may forge Stored or impersonate each other, and the design makes that visible rather than impossible.
- Optionally, event repeaters the organiser controls carry an event region, so event floods stay on them, and airtime factor 9 as a backstop. Neither is required ([ADR 0002](0002-ride-the-existing-network.md)): without a region the channel runs on a lower message budget. What keeps every transmitter under 10% is each Meshkeep transmitter's own rolling-hour count and the event message budget ([airtime](../airtime.md)).

## Consequences

- Message volumes are an organiser's, not a crowd's: [airtime](../airtime.md) puts an event at about 50 full messages an hour.
- Lost invites matter as much as lost passwords.
- No self-service joining, no public channels, no participant features.
