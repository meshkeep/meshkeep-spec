# 0017. What "guaranteed" means, revised

- Status: Accepted
- Date: 2026-12-07
- Supersedes: [0003](0003-delivery-guarantee.md)

## Context

ADR 0003's promise is right, but the [architecture review](../reviews/2026-12-07-architecture-review.md) found ways to break it silently: deduplicating on (sender, sequence) drops real messages after a counter reset or a squat (C2); "Stored" outlived a wiped or stolen depot (C3); and blind re-floods made retries a congestion risk (C4).

## Decision

Meshkeep guarantees:

1. **No silent loss.** At any moment a message is either in the sender's outbox, being sent or checked along a path, or **held by depot D in store epoch E**, as confirmed by D. The sender keeps its copy until the depots that hold it would have expired it anyway. If D changes epoch or leaves the pinned depot set, the message goes back to being checked.
2. **Gaps are visible and repairable.** Every member checks with each pinned depot whenever its companion reconnects, before showing the channel as up to date, and can fetch what it lacks while a depot holds it. The app shows when it last checked.
3. **Nothing is dropped as a duplicate unless it is one.** A message is identified by sender key prefix, sender epoch, sequence and content tag. Two different messages claiming one slot are both shown, flagged. Each sender's messages appear in order, with gaps marked and late arrivals inserted in place.

And it limits itself:

- **A message is flooded once.** Every later attempt or check goes along a path to a pinned depot, or zero-hop. A sender with no depot path waits, visibly, as "Waiting for a depot".
- Gaps older than retention are shown as expired, never hidden.

The residual: a Stored mark taken from an announcement rests on a 4-byte prefix, so it is wrong if another admitted packet shares it, about 1 in 200 million for a depot listing 20 recent prefixes. Checks along a path use the full 8-byte hash.

The machines that implement this are in [state machines](../state-machines.md).

## Consequences

- States: Queued, Sent (transmitted, not just handed to the radio), Waiting for a depot, Stored (n depots), Expired.
- No failed state: an unstorable message stays visible until the user deletes it.
- Outbox copies are kept for up to 30 days; the app needs the storage.
- Without senders authenticating, a member can still impersonate another. The guarantee makes that visible, not impossible.
