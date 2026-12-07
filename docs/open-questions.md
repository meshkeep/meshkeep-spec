# Open questions and plan

Bench setup and radio settings: [bench](bench.md).

## Plan, in order

The first demo to the marshalling group runs on firmware, not a laptop ([ADR 0022](adr/0022-firmware-first-demo.md)).

1. **Protocol core and host tooling.** The Rust core ([ADR 0015](adr/0015-rust-core.md)) and host tools on stock companions ([ADR 0014](adr/0014-prototype-on-stock-companions.md)), enough to run the bench tests below. Bench tests 2 to 4 first: everything rests on them.
2. **Host simulation** of the [state machines](state-machines.md) with lossy links, to set the timers and check the guarantee.
3. **Talk to upstream and UK operators**: `data_type` and request registration, region-scoped event floods, depot traffic along paths through their repeaters, and opting in for an event day ([ADR 0021](adr/0021-public-repeaters.md)). A no from operators changes the design more than any bench result.
4. **Build spike**: the core and the `raptorq` crate linked into the fork for nRF52 and ESP32-S3, flash and RAM measured.
5. **Freeze the wire format** and generate test vectors from the core.
6. **Companion and depot firmware and the app**: the Meshkeep companion build (outbox and sync on the radio), depot firmware on the boards in [ADR 0008](adr/0008-depot-hardware.md), and the MeshCore Open fork with Meshkeep channels ([ADR 0025](adr/0025-app-forks-meshcore-open.md)). iOS builds need a macOS CI runner and an Apple developer account.
7. **Demo** to the marshalling group on that firmware, then **a first event trial**.

ADR 0016 waits on bench test 4, ADR 0017 on step 2, ADR 0019 on step 4 and the licensing question below, and ADR 0021 on bench tests 8 and 9; each stays Proposed until then.

## Bench tests

1. **Region tagging on channel data.** Send a scoped `GRP_DATA`; confirm a repeater with the region forwards it and one without drops it.
2. **Targeted local broadcast.** Send along a path ending at repeater B; confirm radios near B receive it and radios only near A do not. Confirm a connected app near A logs the hop A transmits.
3. **Duplicate suppression.** Push the same packet through A then B; confirm B drops it if it heard A. Confirm resends with a new attempt byte and distinct push symbols pass.
4. **Stock companion delivery.** Confirm a `GRP_DATA` with the admission trailer, sent with `CMD_SEND_RAW_PACKET`, reaches a stock app with the right `data_len`, live and from the offline queue, and that raw packets reach a connected app.
5. **Airtime.** Measure a full message, an announcement and a replay on the UK preset; compare with [airtime](airtime.md).
6. **Miss rate and reconnects.** Measure how often a station misses a flood on a realistic event layout, and how often phones drop BLE to the companion; both drive the event's airtime.
7. **2-byte path hashes.** Confirm UK repeaters in use forward raw-sent floods with `path_len` 0x40 and append 2-byte hashes.
8. **Opt-in region.** On a stock repeater, `region put #name` makes it forward floods scoped to that region at once, without `region save`; `region remove #name`, or a reboot, ends it. Confirm unscoped traffic is unaffected.
9. **Path through a public repeater.** A station out of direct reach of the depot learns a path through an intermediate stock repeater, on firmware in use on the UK network, from an announcement sent along a provisioned area path with 2-byte hashes, then fetches along it. Include a one-way case: the station hears the repeater but the repeater does not hear the station, and the path is dropped after three unanswered requests.

## Questions

- Which `data_type` value, and whether upstream will register it.
- Retention defaults and storage limits per board.
- Whether a microcontroller RaptorQ decoder meets the RFC 6330 licensing condition ([ADR 0019](adr/0019-raptorq-v1.md)).
- Which UK operators use regions, which hop limits apply, and how many repeaters still run firmware older than 1.10.
