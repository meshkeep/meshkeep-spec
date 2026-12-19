# 0017. What "guaranteed" means, revised

- Status: Accepted; timer values to be set by the host simulation
- Date: 2026-12-07
- Supersedes: [0003](0003-delivery-guarantee.md)

## Context

ADR 0003's promise is right, but the [architecture review](../reviews/2026-12-07-architecture-review.md) found ways to break it silently: deduplicating on (sender, sequence) drops real messages after a counter reset or a squat (C2); "Stored" outlived a wiped or stolen depot (C3); and blind re-floods made retries a congestion risk (C4).

## Decision

Meshkeep guarantees:

1. **No silent loss.** At any moment a message is either in the sender's outbox, being sent or checked along a path, or **held by depot D in store epoch E**, as confirmed by D. A message of several pieces counts as held only when every piece is. The sender keeps its copy until every depot that holds it has evicted everything that old, or 30 days. If D confirms a new epoch or leaves the pinned depot set, the message goes back to being checked and re-supplied.
2. **Gaps are visible and repairable.** Every member checks with each pinned depot whenever its companion reconnects (an announcement showing nothing new will do), before showing the channel as up to date, and can fetch what it lacks while a depot holds it. The app shows when it last checked.
3. **Nothing is dropped as a duplicate unless it is one.** A message is identified by sender key prefix, sender epoch, sequence and one digest for the whole message, however many pieces carry it. Two different messages claiming one slot are both shown, flagged. Each sender's messages appear in order, with gaps marked and late arrivals inserted in place.

And it limits itself:

- **A message is flooded once.** Every later attempt or check goes along a path to a pinned depot, or zero-hop. A sender with no depot path waits at most 30 minutes as "Waiting for a depot", then shows "No depot in reach, message held", keeps the copy, and sends again only when a depot becomes reachable or the user asks. A depot that keeps answering "not held" is marked faulty and not resent to.
  - Note, 2026-12-19: only a flood confirmed transmitted counts. A flood restored unconfirmed after a restart is sent once more, at most once per message ([issue 339](https://github.com/meshkeep/meshkeep-spec/issues/339), [state machines](../state-machines.md#1-outbox-sender-per-message)).
- Gaps older than retention are shown as expired, never hidden.

The residual: a Stored mark taken from an announcement rests on a 4-byte prefix, so it is wrong if another admitted packet shares it, about 1 in 200 million for a depot listing 20 recent prefixes. Checks along a path use the full 8-byte hash.

The machines that implement this are in [state machines](../state-machines.md).

## Consequences

- States: Queued, Sent (transmitted, not just handed to the radio), Waiting for a depot, No depot in reach (message held), Stored (n depots), Expired.
- No failed state and no unbounded retry: an unstorable message stays visible and held until the user deletes it.
- The timer values (30 minutes, 30 days and those in the state machines) are provisional until the host simulation in [open questions](../open-questions.md) sets them.
- Outbox copies are kept for up to 30 days; the app needs the storage.
- Without senders authenticating, a member can still impersonate another. The guarantee makes that visible, not impossible.
