# Airtime

What Meshkeep costs on air, and how much an event can send. Packet sizes come from the [wire format](wire-format.md); timers from the [state machines](state-machines.md). All figures are Proposed and need bench measurement ([bench](bench.md) tests 5 and 6). They are planning information, not limits.

## What an event can expect

With a portable region-scoped repeater chain and one depot, **about 50 full messages an hour across all stations** keeps the busiest repeater at about 9% of its hour, counting 2.5% of public background traffic, and about 62 takes it to 10%. A full message is 101 characters: a checkpoint report of around 18 runner numbers. So 50 messages an hour carry about 900 runner numbers an hour. Short messages cost less but not proportionally: a 30-character message costs about three quarters of a full one, because announcements and requests do not shrink.

Those figures include stations reconnecting to their phones and one late joiner catching up every four hours. If the repeaters are already busy with participants' public traffic and stations miss more, the 10% point falls to about 28. If the event cannot use a region, every message is also carried by public repeaters across a wide area; at about 20 messages an hour that costs each of them under 1% of its hour. Nothing stops an event sending more: the figures say what it will cost.

## Radio

UK/EU Narrow: 869.618 MHz, 62.5 kHz, SF8, CR 4/8. The firmware uses a **32-symbol preamble** at SF8 and below (`RadioLibWrappers.h` L60), not 16.

Time on air for a raw packet of L bytes (Semtech SX126x, explicit header, CRC on, low data rate optimisation off):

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
| Announcement, zero-hop, 1 prefix | 40 | 0.54 |
| Announcement along 4 path bytes, 2 prefixes | 52 | 0.64 |
| Get for 1 prefix, 4-byte path | 41 | 0.54 |
| List request, 4-byte path | 41 | 0.54 |
| List reply, 4 entries, 4-byte path | 48 | 0.61 |
| Check for 1 hash, 4-byte path | 45 | 0.57 |
| Status | 34 | 0.48 |
| Replay of a full message, 4-byte path | 165 | 1.56 |
| Push batch packet, 32 prefixes | 158 | 1.49 |
| Push symbol, T 148 | 168 | 1.59 |
| Largest possible MeshCore packet | 250 | 2.25 |

## Planning information, not a limit

These figures tell an organiser what an event costs on air. They are not enforced: Meshkeep has no per-station or per-hour budget and never holds a message back for airtime, and the firmware's own airtime factor stays at its default. Courtesy to the shared network is built into the protocol instead: each message is flooded once, everything after that goes along a path, announcements are batched, fetches are suppressed when another member's fetch will do, and depots push only when asked.

As a reference point the tables below use 10% of an hour (360 s) at the busiest transmitter. That is the duty figure for this band, and on a shared LoRa channel it is also roughly where collisions start to raise the miss rate, which raises the repair traffic in turn.

## Per-message cost

For one message, at the busiest transmitter, the event repeater that relays for the other areas (R1 below):

```
A_msg = T_flood + T_ann x (2 / k) x a + r x s x (T_get + T_replay)
```

| Term | Meaning | Event value |
|---|---|---|
| T_flood | the message itself, once per repeater | 1.49 s |
| T_ann | one announcement | 0.64 s |
| 2 / k | each prefix is in 2 announcements; k prefixes per announcement | k = 2 at 50 messages an hour with a 20 s hold-off |
| a | announcement copies this repeater sends per announcement | 1: one announcement along the chain is heard in every area it passes |
| r | areas needing a repair per message, after suppression | `A (1 - (1 - q)^m)`: A areas, m stations each, q chance a station misses the flood |
| s | share of repairs that pass through this repeater | 2/3: the depot's own area is served zero-hop |
| T_get + T_replay | one request and one replay | 0.54 + 1.56 s |

Assumptions: every message is full; resends along a path are rare (a sender that heard an announcement never resends); fetch suppression works, so one replay serves an area; announcements batch two prefixes.

**Replay protection** is included above: the request tag and seen counter add 8 bytes to each request (0.06 s) and the epoch and counter 6 bytes to each announcement (0.07 s), about 0.11 s per message at R1. The confirming list after an unfamiliar epoch is rare and left out.

## Overhead per hour

Not every transmission is tied to a message:

```
O = c x S x f x s x T_list  +  j x T_catchup
```

| Term | Meaning | Event value |
|---|---|---|
| c | reconnects per station per hour (phone BLE drops) | 4 |
| S | stations | 12 |
| f | share of reconnects that need a list: no announcement showing nothing new arrives within 2 minutes | 0.5 |
| s | share crossing R1 | 2/3 |
| T_list | list request and reply | 0.54 + 0.61 = 1.15 s |
| j | late joiners or cleared stations catching up over LoRa per hour | 0.25 (one per four hours) |
| T_catchup | the last 64 packets as two pushes of 32 (batch packet and 34 symbols each) plus two lists | 113 s |

Reconnect lists cost about 18 s an hour at R1 (37 s if every reconnect listed; the skip rule halves it), catch-up about 28 s: **O = 47 s an hour**. A late joiner who syncs over ESP-NOW at a depot before deploying costs nothing on LoRa.

Message rate at which a transmitter with background load B seconds an hour reaches the 10% reference point:

```
messages per hour at 10% = (360 - B - O) / A_msg
```

## Event case: organisers on a route

Twelve organiser stations: net control, nine checkpoints, two sweep vehicles. Three organiser repeaters R1 to R3 along the route, configured with the event region, so scoped floods stay on them. One depot at net control, beside R1. Four stations per repeater area. Participants carry public MeshCore radios, and R1 to R3 carry their ordinary public traffic (stock behaviour); that is the background B.

Per message at R1, with q = 10%: r = 3 (1 - 0.9^4) = 1.03 areas repaired, and

```
A_msg = 1.49 + 0.64 + (2/3) x 1.03 x (0.54 + 1.56) = 3.58 s
```

| Station miss rate q | A_msg at R1 | Messages an hour at 10%, B = 0 | B = 90 s (2.5%) | B = 180 s (5%) |
|---|---|---|---|---|
| 5% | 2.91 s | 107 | 76 | 45 |
| **10%** | **3.58 s** | **87** | **62** | **37** |
| 20% | 4.61 s | 67 | 48 | 28 |

All with O = 47 s. At 50 messages an hour, with B = 90 s, R1 transmits about 316 s, 8.8% of its hour.

The depot sends the zero-hop announcement, every replay's first hop and the chain announcement: about 2.8 s per message at q = 10%, 140 s an hour at 50 messages plus its share of O, about 5% of its hour. Each station sends its own floods and a few requests: under 1%.

An organiser can use this table to brief stations: at 12 stations, 50 messages an hour is about 4 full reports per station per hour. The app does not enforce it.

## Busy-channel case

The same event with R1 already carrying 5% of public traffic (B = 180 s) and a 20% station miss rate, because a busy channel also means collisions: R1 reaches 10% at **28 messages an hour**. An organiser who expects a crowded site should brief stations to batch more numbers per report, have late joiners sync at net control over ESP-NOW, and put a second depot at the far end of the route, which halves the repairs crossing R1.

## Without a region

If the organiser's repeaters cannot hold a region, or the event uses public repeaters, a flood goes as far as public hop limits allow (default 64 hops). Each public repeater that hears it spends 1.43 s per message: 50 messages an hour is 72 s, 2% of its hour, on every repeater reached; 20 an hour is under 1%. The courteous options are an event region on the organiser's repeaters, and public repeater owners opting in for the day ([ADR 0021](adr/0021-public-repeaters.md)), which keep the floods local; failing that, the organiser should talk to the local operators. Repeaters older than 1.10 forward scoped floods anyway (reported by operators), so a region reduces spread but may not end it.

## A standing channel between events

An organiser group keeping a channel on the national network, at 10 short messages an hour: about 9 s an hour per repeater reached, against 6.4 s for plain MeshCore channel text. The difference is the 24-byte inner header and tag and the 16-byte trailer. Announcements go along the reverse of each flood's arrival path, about 0.6 s per hop, once per hold-off.

## What would change these numbers

- Miss rate q dominates. Measure it on the bench and at a first event.
- Reconnect rate c: phones that hold BLE steadily make reconnect lists negligible.
- Path hash size: 2-byte hashes add a byte per hop to every path-routed packet, under 0.03 s.
- Short messages: a 30-character message makes T_flood 0.97 s and T_replay 1.03 s, so A_msg 2.69 s at q = 10%.
- ESP-NOW at checkpoints moves repairs and catch-up off LoRa entirely for stations that pass a depot.
