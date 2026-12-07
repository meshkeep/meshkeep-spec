# Airtime

What Meshkeep costs on air, and how much an event can send. Packet sizes come from the [wire format](wire-format.md); timers from the [state machines](state-machines.md). All figures are Proposed and need bench measurement ([bench](bench.md) test 5).

## What an event can expect

With a portable region-scoped repeater chain and one depot, an event can plan on **about 60 full messages an hour across all stations**, and the hard ceiling is about 75. A full message is 101 characters: a checkpoint report of around 18 runner numbers. So 60 messages an hour carry about 1,000 runner numbers an hour. Short messages cost less but not proportionally: a 30-character message costs about three quarters of a full one, because announcements and requests do not shrink.

If the repeaters are already busy with participants' public traffic the ceiling falls to about 50. If the event cannot use a region, every message is carried by public repeaters across a wide area, and the event should stay under about 20 messages an hour.

## Radio and duty cycle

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
| Check for 1 hash, 4-byte path | 45 | 0.57 |
| Status | 34 | 0.48 |
| Replay of a full message, 4-byte path | 165 | 1.56 |
| Largest possible MeshCore packet | 250 | 2.25 |

Duty limits, per transmitter:

- **Law.** 869.40 to 869.65 MHz allows 10% duty: **360 s in any hour** for each transmitter (each station, depot and repeater separately).
- **Stock firmware does not hold anyone to 10%.** Repeaters and companions both default to an airtime factor of 1.0 (`simple_repeater/MyMesh.cpp` L1027, `companion_radio/MyMesh.cpp` L904), which the dispatcher turns into a **50%** budget per hour (`Dispatcher.cpp` L25-27, window `Dispatcher.h` L174). Factor 9 gives 10%.
- **So Meshkeep limits itself.** The app sets factor 9 on its companion (`CMD_SET_TUNING_PARAMS`). Depots keep their own rolling-hour count and stop at 8%, leaving margin. Organisers set factor 9 on their own repeaters. Meshkeep cannot set anyone else's repeater, so it budgets the repeaters it uses as if they were limited to 10% and leaves room for their other traffic.

## Per-message cost

For one message, at the busiest transmitter, the event repeater that relays for the other areas (R1 below):

```
A_msg = T_flood + T_ann x (2 / k) x a + r x s x (T_get + T_replay)
```

| Term | Meaning | Event value |
|---|---|---|
| T_flood | the message itself, once per repeater | 1.49 s |
| T_ann | one announcement | 0.64 s |
| 2 / k | each prefix is in 2 announcements; k prefixes per announcement | k = 2 at 60 messages an hour with a 20 s hold-off |
| a | announcement copies this repeater sends per announcement | 1: one announcement along the chain is heard in every area it passes |
| r | areas needing a repair per message, after suppression | `A (1 - (1 - q)^m)`: A areas, m stations each, q chance a station misses the flood |
| s | share of repairs that pass through this repeater | 2/3: the depot's own area is served zero-hop |
| T_get + T_replay | one request and one replay | 0.54 + 1.56 s |

Assumptions: every message is full; retries along a path are rare (a sender that heard an announcement never resends); fetch suppression works, so one replay serves an area; announcements batch two prefixes.

Ceiling at a transmitter with background load B seconds an hour:

```
messages per hour <= (360 - B) / A_msg
```

## Event case: organisers on a route

Twelve organiser stations: net control, nine checkpoints, two sweep vehicles. Three organiser repeaters R1 to R3 along the route, configured with the event region and factor 9, so scoped floods stay on them. One depot at net control, beside R1. Four stations per repeater area. Participants carry public MeshCore radios, and R1 to R3 carry their ordinary public traffic (stock behaviour); that is the background B.

Per message at R1, with q = 10%: r = 3 (1 - 0.9^4) = 1.03 areas repaired, and

```
A_msg = 1.49 + 0.64 + (2/3) x 1.03 x (0.54 + 1.56) = 3.58 s
```

| Station miss rate q | A_msg at R1 | Ceiling, B = 0 | B = 90 s (2.5%) | B = 180 s (5%) |
|---|---|---|---|---|
| 5% | 2.91 s | 123 | 92 | 61 |
| **10%** | **3.58 s** | **100** | **75** | **50** |
| 20% | 4.61 s | 78 | 58 | 39 |

The depot sends the zero-hop announcement, every replay's first hop and the chain announcement: about 2.8 s per message at q = 10%, 170 s an hour at 60 messages, 4.7%. Each station sends its own floods and a few requests: under 1%.

The app enforces the event budget. The organiser sets the channel's message budget from this table (60 by default); each station's app shows its share (5 an hour for 12 stations, shared unevenly if net control needs more) and holds messages over it in the outbox as Queued, visibly.

## Busy-channel case

The same event with R1 already carrying 5% of public traffic (B = 180 s) and a 20% station miss rate, because a busy channel also means collisions: the ceiling is **39 messages an hour**. An organiser who expects a crowded site should plan on 30 to 40 and put a second depot at the far end of the route, which halves the repairs crossing R1.

## Without a region

If the organiser's repeaters cannot hold a region, or the event uses public repeaters, a flood goes as far as public hop limits allow (default 64 hops). Each public repeater that hears it spends 1.43 s per message, all for traffic it has no reason to carry: 60 messages an hour is 86 s, 2.4% of its legal hour, on every repeater reached. Meshkeep then caps the channel at **20 messages an hour** (0.8% per repeater reached) and the organiser should ask the local operators first. Repeaters older than 1.10 forward scoped floods anyway (reported by operators), so a region reduces spread but may not end it.

## A standing channel between events

An organiser group keeping a channel on the national network, at 10 short messages an hour: about 9 s an hour per repeater reached, against 6.4 s for plain MeshCore channel text. The difference is the 24-byte inner header and tag and the 16-byte trailer. Announcements go along the reverse of each flood's arrival path, about 0.6 s per hop, once per hold-off.

## What would change these numbers

- Miss rate q dominates. Measure it on the bench and at a first event.
- Path hash size: 2-byte hashes add a byte per hop to every path-routed packet, under 0.03 s.
- Short messages: a 30-character message makes T_flood 0.97 s and T_replay 1.03 s, so A_msg 2.69 s at q = 10%.
- ESP-NOW at checkpoints moves repairs off LoRa entirely for stations that pass a depot.
