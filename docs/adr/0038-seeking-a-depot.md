# 0038. A sender that has never heard a depot seeks one zero-hop

- Status: Accepted
- Date: 2026-12-18
- Amends: [0017](0017-delivery-guarantee-v2.md)

## Context

A message is flooded once ([ADR 0017](0017-delivery-guarantee-v2.md)). After that the sender checks along a path to a pinned depot, and it learns a path only from an announcement. A sender that has never heard its depot therefore depends on one exchange: its flood must reach the depot and one of the depot's two announcements must come back. If either fails it has no path to check along, member sync has nowhere to list, and nothing happens until an idle announcement reaches it, up to 30 minutes later. The outbox meanwhile shows "Waiting for a depot" and, after 30 minutes, "No depot in reach", possibly beside a depot in earshot.

The app's end-to-end test with 1 packet in 5 lost showed it ([issue 236](https://github.com/meshkeep/meshkeep-spec/issues/236)): two members and a depot all in earshot, one message, 40 minutes, ten seeds fixed in advance. Seeds 8 and 9 both lost the flood on its way to the depot. The depot, holding nothing, announced nothing until its idle announcement at 30 minutes. Seed 8 lost that too and ended at "No depot in reach". Seed 9 heard it, confirmed the epoch, then lost the answer to its first check and, 3.5 minutes later, its second check; the third, backed off further, came after the run ended ([issue 242](https://github.com/meshkeep/meshkeep-spec/issues/242)). In the simulator the same case left 141 of 2001 runs not Stored after 40 minutes, and 32 of 2001 with 1 in 10 lost.

This is the sender's side of [issue 235](https://github.com/meshkeep/meshkeep-spec/issues/235). The outbox already has the means: a message waiting for a depot is resent zero-hop when the companion connects, so that a depot in earshot stores and announces it. Nothing did that on a timer.

## Decision

While a message is waiting, at least one depot is pinned and no pinned depot has a path to ask along, the outbox seeks a depot ([state machines](../state-machines.md#transitions)). A channel with no pinned depot never seeks: there is none to find.

1. It resends one piece of the oldest waiting message zero-hop: first when the message starts to wait (`CHECK0`, 3 minutes after the flood), then after `SEEK0` (60 s), doubling per resend to `ZERO_HOP_GAP` (10 minutes), with jitter. At most 6 go before `NO_DEPOT_WAIT` holds the message, and then none.
2. One packet at a time for the whole outbox: one piece, of one message. The depot's announcement gives the path, and checks then serve every piece and every message.
3. Each seeking resend carries a new attempt value. A depot ignores a packet it holds, so a resend of an attempt it holds would bring no announcement, and the case where the flood arrived and both announcements were lost would stay stuck. Seeking takes new values only while fewer than 8 of a piece's 16 are used; after that it repeats the newest.
4. It applies only when there is nowhere to ask: no path learned from any announcement, and none dropped as stale, which member sync asks along on its own timer ([ADR 0037](0037-outbox-room-and-the-not-storing-mark.md)).

Nothing changes on air or at a depot: a zero-hop resend with a new attempt value is what a depot already stores and announces.

Rejected:

- **A zero-hop list from a member that has never heard its depot.** It cannot name the depot's epoch, so the depot may only answer from its stale allowance: one status per path per 10 minutes, and every member in earshot shares the empty path. A lost status then costs 10 minutes.
- **Shorter idle announcements while a depot is young.** Helps only when the depot and its members start together, and spends the depot's airtime, and its area repeaters', whether or not anyone is waiting.
- **A depot that announces again when it hears, zero-hop, a packet it already holds.** It would need no new attempt values and store no second copy. But a depot cannot tell the sender's resend from anyone's replay of an old packet, so an outsider with one recorded packet could make a depot announce at will, and "content hash held: ignore" is what keeps that door shut ([state machines](../state-machines.md#store)). A new attempt value is something only a member can make.
- **Reusing the attempt value**, as the resend on a connect does. Simulated in the app's harness, 11 of 1000 runs were still not Stored in 40 minutes: each time the depot held the flood and the sender had missed both announcements.
- **A gap of `ZERO_HOP_GAP` throughout.** In the same harness, 3 of 2000 runs not Stored and a 99th percentile of 1420 s, against none of 5000 and 480 s with the doubling gap: one seeking round succeeds about 3 times in 4 at 1 in 5 lost, and each failure cost 10 minutes.
- **A second flood.** It alone would reach a depot beyond earshot, but it spends every repeater's airtime in the region on each sender that has no path, and most of all when there is no depot to find. Left to issue 235.
- **A longer run or other seeds in the test.** The failure is real.

## Consequences

- With 1 in 5 lost and everyone in earshot, every run is Stored inside 40 minutes: the app's seeds 1 to 10, its seeds 11 to 30, 5000 seeds of the same harness (99 in 100 within 480 s, the slowest 1250 s) and seeds 0 to 2000 of the simulator at realistic radio timing (99 in 100 within 421 s, the slowest 1283 s; before, 2156 s and 141 not Stored). The 5000 and the two rejected variants above were scratch runs of the app's harness, not kept as tests.
- A sender in earshot of its depot no longer shows "No depot in reach" because one flood or two announcements were lost.
- Airtime ([airtime](../airtime.md#a-sender-that-has-never-heard-a-depot)): on clean links nothing changes. A sender with no depot in reach sends up to 6 zero-hop packets per 30 minutes, 8.6 s at the full packet size, and no repeater passes them on. The cost is per station per start, not per event: paths are kept in memory only, so a sender that restarts with a message still waiting seeks again. The worst case is a depot that is down from the start with every sender still sending: 20 senders in earshot of one another put about 5% on the channel they share, for nothing. A sender in earshot at 1 in 5 lost spends 0.1 s more per message on average and its depot 0.4 s more, most of that announcing messages it would not otherwise have held.
- A sender beyond earshot gains nothing: its zero-hop resends reach no depot. It spends 2 to 3 s more of its own airtime per message that finds no path, and its repeaters about 1 to 2% more, since a check names every attempt sent. It is not slowed: over 1501 seeds at 1 in 5 lost, three messages, the mean time to Stored went from 3547 to 3613 s through one repeater and from 17175 to 17465 s through two, and 99 in 100 were within 27052 and 26666 s, and 102937 and 103029 s. The slowest single run of a small sample moves a good deal either way, because seeking changes the random draws of every run and the tail is long (issue 242). It still waits for an announcement along its repeater, as do members that only receive (issue 235).
- A depot may hold two attempts of one message from seeking, as it already may from resends along a path.
- Seeking uses up to 7 of a piece's 15 spare attempt values. The other 8 are kept for resends along a path.
- A stock client in earshot that holds the channel is handed each seeking resend, as it is each resend along a path it overhears.
- The custody check backoff of issue 242 is untouched. It no longer decides this case, since the announcement confirms storage before a check is needed, but a far sender under loss still waits on it.
