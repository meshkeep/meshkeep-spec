# 0003. What "guaranteed" means

- Status: Accepted; to be superseded by [0017](0017-delivery-guarantee-v2.md) (Proposed)
- Date: 2026-12-07

## Context

No mesh can deliver to a radio that never comes back into range, or after storage has expired. A promise that hides this is worse than none.

## Decision

Meshkeep guarantees:

1. **No silent loss.** At any moment a message is either in the sender's outbox being retried, or held by at least one depot that has announced it.
2. **Gaps are visible and repairable.** Every member can detect a missing message and fetch it while depots still hold it.
3. **Exactly-once display, in order per sender.**

The limit is depot retention. A gap older than retention is shown as a gap, never hidden.

The pattern is custody transfer, as in delay-tolerant networking: responsibility passes from sender to depot only when the depot confirms it holds the message. Prior art: DTN Bundle Protocol custody, Usenet message-ID flooding, Reticulum LXMF propagation nodes.

## Consequences

- The app needs honest states: Queued, Sent, Stored, Seen.
- Retention is a property of each depot and must be visible to members.
