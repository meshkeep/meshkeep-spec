# 0037. The outbox makes room for new messages, and its not-storing mark lapses

- Status: Accepted
- Date: 2026-12-17
- Amends: [0017](0017-delivery-guarantee-v2.md)

## Context

Two rules of the outbox turned out to cost more than they protect ([issue 231](https://github.com/meshkeep/meshkeep-spec/issues/231), [issue 234](https://github.com/meshkeep/meshkeep-spec/issues/234), found with the simulator).

**Copies.** The outbox holds 32 messages. A Stored message kept its copy until every depot holding it reported it evicted, or 30 days, so that the sender could supply a depot again if it lost its store. A checkpoint that sent 32 reports was therefore refused its 33rd, for days. Issue 231 offered three ways out: drop the oldest Stored copies, raise the limit, or keep Stored records without their payload.

**The mark.** A resend along a path counts as sent when the app hears the first repeater pass it on. After two such resends with the piece still not held, the depot was marked "not storing" and neither checked nor resent to until it confirmed a new epoch. Through two repeaters a resend is lost beyond the first hop often enough for two in a row to fail, so a healthy depot was marked, and with one pinned depot the message was held for good.

## Decision

1. **A full outbox retires its oldest Stored copy for a new message.** The retired message is unchanged for the user: it was Stored and still shows Stored. A message that is not yet Stored is never dropped for room; only when none is Stored is a send refused. The limit stays 32: it bounds memory on a radio, and a larger number only moves the day the outbox fills. Keeping records without their payload would keep the release checks but not the one thing a copy is for.
2. **The mark lapses.** It is lifted after `CHECK_MAX` (60 min), with resends to the depot counted afresh, and at once on evidence that the depot stores: its announcement in its confirmed epoch, a check answer in which it holds a piece, or a new epoch. The notice to the user is withdrawn only on that evidence, not by a lapse.
3. **A sender waiting with no live path asks for one.** Its member sync lists at once along the last path dropped, on its retry timer, instead of at the next quiet list.

## Consequences

- **The guarantee narrows in one place.** A message whose copy was retired for room cannot be supplied again if every depot holding it then loses its store: members who had not yet fetched it show a gap. Before, that held for any message older than 30 days; now also for a sender's messages beyond its newest 32. The message was Stored and acknowledged as such, so nothing the user was told becomes false; depots that keep their store, and second depots, are the cover. A sender's newest 32 messages, and every message not yet Stored, are covered as before.
- A sender is refused only with 32 messages none of which is Stored, which means no depot is in reach.
- A depot that really is not storing costs each sender at most two resends per message per hour, until attempt values run out (16 per piece). Before, it cost two in all. In return a healthy depot behind lossy hops is no longer written off: in the simulator every message of a sender behind one or two repeaters losing 1 packet in 5 ends Stored (201 of 201 seeds), where before some were held for good.
- "Depot D is not storing" can be wrong for up to an hour at a time on a lossy path. It was wrong for good.
- The outbox's checks still back off to an hour, so under loss Stored can take hours ([issue 242](https://github.com/meshkeep/meshkeep-spec/issues/242)).
