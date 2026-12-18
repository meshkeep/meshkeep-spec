# Airtime

What Meshkeep costs on air, for design and planning. Nothing here is enforced ([ADR 0024](adr/0024-no-airtime-budget.md)). Packet sizes come from the [wire format](wire-format.md), timers from the [state machines](state-machines.md). Figures are estimates until measured ([open questions](open-questions.md), bench tests 5 and 6).

## Summary

On a route with three organiser repeaters, a region and one depot, each full message costs the busiest repeater about 3.6 s of airtime, plus about 47 s an hour of reconnects and catch-up. So 50 full messages an hour is about 6% of that repeater's hour, before any public traffic it also carries. A full message is 101 characters: a checkpoint report of around 18 runner numbers. A 30-character message costs about three quarters of a full one, because announcements and requests do not shrink.

## Radio

UK/EU Narrow: 869.618 MHz, 62.5 kHz, SF8, CR 4/8, 32-symbol preamble ([firmware facts](firmware-facts.md#uk-network)).

Time on air for a raw packet of L bytes (SX126x, explicit header, CRC on, low data rate optimisation off):

```
Tsym = 2^SF / BW                                   = 4.096 ms
Tpre = (32 + 4.25) Tsym                            = 148.5 ms
Npay = 8 + ceil((8L - 4 SF + 28 + 16) / (4 SF)) x 8
T(L) = Tpre + Npay Tsym
```

| Packet | Raw bytes | Seconds |
|---|---|---|
| Text, 0 to 5 characters | 53 | 0.64 |
| Text, 30 characters | 85 | 0.90 |
| Text, 101 characters (full), unscoped flood leaving the sender | 149 | 1.43 |
| Full text, scoped, at the first repeater (2-byte path hash) | 155 | 1.49 |
| Plain MeshCore channel text of 30 characters, for comparison | 53 | 0.64 |
| Announcement, zero-hop, 1 prefix | 44 | 0.57 |
| Announcement along 4 path bytes, 2 prefixes | 56 | 0.67 |
| Get for 1 prefix, 4-byte path | 41 | 0.54 |
| List request, 4-byte path | 41 | 0.54 |
| List reply, 4 entries, 4-byte path | 48 | 0.61 |
| Check for 1 hash, 4-byte path | 45 | 0.57 |
| Status | 34 | 0.48 |
| Replay of a full message, 4-byte path | 165 | 1.56 |
| Push batch packet, 32 prefixes | 158 | 1.49 |
| Push symbol, T 148 | 168 | 1.59 |
| Largest possible MeshCore packet | 250 | 2.25 |

## Per-message cost

At the busiest transmitter, the event repeater that relays for the other areas (R1):

```
A_msg = T_flood + T_ann x (2 / k) x a + r x s x (T_get + T_replay)
```

| Term | Meaning | Event value |
|---|---|---|
| T_flood | the message itself, once per repeater | 1.49 s |
| T_ann | one announcement | 0.67 s |
| 2 / k | each prefix is in 2 announcements; k prefixes per announcement | k = 2 at 50 messages an hour with a 20 s hold-off |
| a | announcement copies this repeater sends per announcement | 1 |
| r | areas needing a repair per message, after suppression | `A (1 - (1 - q)^m)`: A areas, m stations each, q chance a station misses the flood |
| s | share of repairs that pass through this repeater | 2/3: the depot's own area is served zero-hop |
| T_get + T_replay | one request and one replay | 0.54 + 1.56 s |

Assumptions: every message is full; a sender that heard an announcement never resends; one replay serves an area; announcements batch two prefixes.

## Overhead per hour

```
O = c x S x f x s x T_list  +  j x T_catchup
```

| Term | Meaning | Event value |
|---|---|---|
| c | reconnects per station per hour (phone BLE drops) | 4 |
| S | stations | 12 |
| f | share of reconnects that need a list | 0.5 |
| s | share crossing R1 | 2/3 |
| T_list | list request and reply | 1.15 s |
| j | late joiners catching up over LoRa per hour | 0.25 |
| T_catchup | the last 64 packets as two pushes of 32, plus two lists | 113 s |

Reconnect lists cost about 18 s an hour at R1 and catch-up about 28 s: O = 47 s an hour. A late joiner who syncs over ESP-NOW at a depot would cost nothing on LoRa; ESP-NOW sync is deferred past version 1.

## Event example

Twelve organiser stations: net control, nine checkpoints, two sweep vehicles. Three organiser repeaters R1 to R3 along the route, carrying the event region. One depot at net control, beside R1. Four stations per repeater area.

Meshkeep's share of R1's hour, `O + n x A_msg`, by station miss rate q and messages an hour n:

| q | A_msg at R1 | 20 an hour | 50 an hour | 100 an hour |
|---|---|---|---|---|
| 5% | 2.94 s | 2.9% | 5.4% | 9.5% |
| **10%** | **3.61 s** | **3.3%** | **6.3%** | **11.3%** |
| 20% | 4.64 s | 3.9% | 7.8% | 14.2% |

R1 also carries participants' public traffic. A busy channel raises the miss rate through collisions, which raises repairs in turn. On a crowded site, batch more numbers per report, have late joiners catch up at net control, and put a second depot at the far end of the route, which halves the repairs crossing R1.

A depot spaces what it sends ([sharing the channel](state-machines.md#sharing-the-channel)): that adds time, not airtime. A replay of a full message along two or more hops goes about every 9 s (its airtime and five more for the two repeaters), so a push of 16 packets takes about two and a half minutes to arrive.

The depot sends about 2.8 s per message at q = 10%. Each station sends its own floods and a few requests: under 1% of its hour.

## A sender that has never heard a depot

A message waiting with no depot path is resent zero-hop to find one ([seeking a depot](state-machines.md#transitions)): once at `CHECK0`, then at gaps doubling from 1 to 10 minutes, at most 6 times in the 30 minutes before it shows "No depot in reach", one packet at a time per sender: one piece of one message, however long the message and however many wait. That is up to 8.6 s of the sender's own airtime at the full packet size (6 x 1.43 s), 0.5% of that half hour, and none of any repeater's: nothing passes a zero-hop packet on. A sender in earshot of its depot usually needs one. Once a sender has heard a depot it does not seek again until it restarts, since paths are kept in memory only: a cost per station per start, not per message. A channel with no pinned depot never seeks.

The worst case buys nothing: the depot is down from the start, so no sender has ever heard it, and all of them keep sending. Each then seeks at the ceiling, one zero-hop packet per `ZERO_HOP_GAP`. With 20 senders in earshot of one another that is 20 x 1.43 s per 10 minutes at the full packet size, 4.8% of the channel they share (2.1% for short messages, 20 x 0.64 s), on top of their floods, and still nothing at any repeater. It ends for each sender about half an hour after its last message, when that message is held, or when a depot is heard.

Simulated, one short message, 2001 runs of 40 minutes each (seeds 0 to 2000: `seek_evidence` in the [core tests](https://github.com/meshkeep/meshkeep-core/blob/main/crates/meshkeep-sim/tests/outbox.rs) with `MK_SEEDS=2000`), average airtime per run:

| Sender | Lost per link | Sender, before to after | Repeaters | Depot |
|---|---|---|---|---|
| In earshot of the depot | none | 3.16 s, unchanged | | 5.14 s, unchanged |
| In earshot | 1 in 10 | 3.33 s, unchanged | | 5.67 to 5.75 s |
| In earshot | 1 in 5 | 3.71 to 3.80 s | | 5.97 to 6.41 s |
| No depot anywhere | all | 0.77 to 5.38 s | | |
| One repeater out | none | 2.68 s, unchanged | 6.49 s, unchanged | 5.63 s, unchanged |
| One repeater out | 1 in 5 | 3.97 to 6.07 s | 7.93 to 8.11 s | 5.80 to 5.82 s |
| Two repeaters out | 1 in 5 | 4.31 to 6.98 s | 14.49 to 14.61 s | 5.25 to 5.22 s |

The depot's rise in earshot is announcements of messages it would otherwise not have held in that time. A sender beyond earshot gains nothing from seeking and spends about 2 to 3 s on it per message that finds no path; its repeaters carry slightly longer checks, since a check names every attempt sent.

## Without a region

Without an event region, a flood goes as far as public hop limits allow (default 64 hops), and every public repeater that hears it spends 1.43 s on it: 72 s an hour at 50 messages, 2% of its hour, on every repeater reached. Path-routed traffic is unaffected: it crosses only the repeaters on its path. An event that cannot set a region on its own repeaters should talk to the local operators. Repeaters older than 1.10 forward scoped floods anyway, so a region reduces spread but may not end it.

## A standing channel between events

An organiser group keeping a channel on the national network, at 10 short messages an hour, costs about 9 s an hour per repeater reached, against 6.4 s for plain MeshCore channel text. The difference is the 24-byte inner header and tag and the 16-byte trailer.

## What moves these numbers

- Miss rate q dominates. Measure it on the bench and at a first event.
- Reconnect rate c: phones that hold BLE steadily make reconnect lists negligible.
- 2-byte path hashes add under 0.03 s per path-routed packet.
- ESP-NOW at checkpoints, deferred past version 1, would move repairs and catch-up off LoRa for stations that pass a depot.
