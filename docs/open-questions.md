# Open questions and plan

Bench setup and radio settings: [bench](bench.md).

## Plan, in order

1. **Bench tests 2 to 4** (below). A day with two trackers; everything rests on them.
2. **Host simulation** of the [state machines](state-machines.md) with lossy links, to set the timers and check the guarantee.
3. **Talk to upstream and UK operators** before building: `data_type` and request registration, and whether region-scoped event floods and depot traffic along paths through their repeaters are acceptable. A no from operators changes the design more than any bench result.
4. **Build spike for [ADR 0015](adr/0015-rust-core.md)**: a Rust static library with the `raptorq` crate linked into the fork for nRF52 and ESP32-S3, flash and RAM measured.
5. **Freeze the wire format** and generate test vectors.
6. Host depot and client prototype ([ADR 0014](adr/0014-prototype-on-stock-companions.md)), then a trial event.

ADR 0016 waits on bench test 4, ADR 0017 on step 2, and ADR 0019 on step 4 and the licensing question below; each stays Proposed until then.

## Bench tests

1. **Region tagging on channel data.** Send a scoped `GRP_DATA`; confirm a repeater with the region forwards it and one without drops it.
2. **Targeted local broadcast.** Send along a path ending at repeater B; confirm radios near B receive it and radios only near A do not. Confirm a connected app near A logs the hop A transmits.
3. **Duplicate suppression.** Push the same packet through A then B; confirm B drops it if it heard A. Confirm resends with a new attempt byte and distinct push symbols pass.
4. **Stock companion delivery.** Confirm a `GRP_DATA` with the admission trailer, sent with `CMD_SEND_RAW_PACKET`, reaches a stock app with the right `data_len`, live and from the offline queue, and that raw packets reach a connected app.
5. **Airtime.** Measure a full message, an announcement and a replay on the UK preset; compare with [airtime](airtime.md).
6. **Miss rate and reconnects.** Measure how often a station misses a flood on a realistic event layout, and how often phones drop BLE to the companion; both set the event ceiling.
7. **2-byte path hashes.** Confirm UK repeaters in use forward raw-sent floods with `path_len` 0x40 and append 2-byte hashes.
8. **Dispatcher budget.** Confirm on air that a quiet node at factor 9 can send about 20% in its first hour, so nobody mistakes the factor for compliance.

## Questions

- Which `data_type` value, and whether upstream will register it.
- Retention defaults and storage limits per board.
- Whether a microcontroller RaptorQ decoder meets the RFC 6330 licensing condition ([ADR 0019](adr/0019-raptorq-v1.md)).
- Which UK operators use regions, which hop limits apply, and how many repeaters still run firmware older than 1.10.
