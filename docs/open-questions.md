# Open questions and plan

Bench setup and radio settings: [bench](bench.md).

## Plan, in order

An early field test on stock companions comes before firmware ([ADR 0029](adr/0029-early-field-test.md)); the first demo to the marshalling group runs on firmware, not a laptop ([ADR 0022](adr/0022-firmware-first-demo.md)).

1. **Protocol core and host tooling.** The Rust core ([ADR 0015](adr/0015-rust-core.md)) and host tools on stock companions, enough to run the bench tests below. Bench tests 2 to 4 first: everything rests on them.
2. **Host simulation** of the [state machines](state-machines.md) with lossy links, to set the timers and check the guarantee.
3. **Talk to upstream and UK operators**: `data_type` registration, and letting local operators know that event traffic will cross their repeaters along paths ([ADR 0021](adr/0021-public-repeaters.md)). No change is asked of them.
4. **Build spike**: the core and the `raptorq` crate linked into the fork for nRF52 and ESP32-S3, flash and RAM measured.
5. **Freeze the wire format** and generate test vectors from the core.
6. **Early field test** with members of the marshalling group on their stock companions: a test build of the app with a minimal Meshkeep channel, on a new channel, and a host depot. Needs bench test 4. Firmware work need not wait for it.
7. **Companion and depot firmware and the app**: the Meshkeep companion build (outbox and sync on the radio), depot firmware on the boards in [ADR 0008](adr/0008-depot-hardware.md), and the MeshCore Open fork with Meshkeep channels ([ADR 0025](adr/0025-app-forks-meshcore-open.md)). iOS builds need a macOS CI runner and an Apple developer account.
8. **Demo** to the marshalling group on that firmware, then **a first event trial**.

Store bench tests (power cut, start time, index RAM, erase stall, contiguous file) are in [depot store](depot-store.md#bench-tests).

Still open in accepted records: ADR 0016 needs bench test 4, ADR 0017's timers come from step 2, ADR 0019's firmware decoding needs step 4, and ADR 0021 needs bench test 8. ADRs 0005, 0006, 0008, 0009 and 0011 stay Proposed until the bench tests and the wire format freeze settle them.

## Bench tests

1. **Region tagging on channel data.** Send a scoped `GRP_DATA`; confirm a repeater with the region forwards it and one without drops it.
2. **Targeted local broadcast.** Send along a path ending at repeater B; confirm radios near B receive it and radios only near A do not. Confirm a connected app near A logs the hop A transmits.
3. **Duplicate suppression.** Push the same packet through A then B; confirm B drops it if it heard A. Confirm resends with a new attempt byte and distinct push symbols pass.
4. **Stock companion delivery.** Confirm a `GRP_DATA` with the admission trailer, sent with `CMD_SEND_RAW_PACKET`, reaches a stock app with the right `data_len`, live and from the offline queue, and that raw packets reach a connected app. Also zero-hop, with `path_len` 0x00: a `GRP_DATA` (header 0x1A) reaches the app as channel data and a `RAW_CUSTOM` (0x3E) as raw data, and a stock repeater in earshot forwards neither.
5. **Airtime.** Measure a full message, an announcement and a replay on the UK preset; compare with [airtime](airtime.md).
6. **Miss rate and reconnects.** Measure how often a station misses a flood on a realistic event layout, and how often phones drop BLE to the companion; both drive an event's airtime.
7. **2-byte path hashes.** Confirm UK repeaters in use forward raw-sent floods with `path_len` 0x40 and append 2-byte hashes.
8. **Path through a public repeater.** A station out of direct reach of the depot learns a path through an intermediate stock repeater, on firmware in use on the UK network, from an announcement sent along a provisioned area path with 2-byte hashes, then fetches along it. Include a one-way case: the station hears the repeater but the repeater does not hear the station, and the path is dropped after three unanswered requests.

9. **ESP-NOW sync.** Between two ESP32-S3 depots and a depot and a Meshkeep companion: packets per second in a session, range with the LoRa radio transmitting beside it, a session completed by a vehicle passing at 30 mph, throughput on a channel shared with a busy WiFi network and on a companion connected to a phone over BLE, and the extra current a depot draws with `espnow` on. Sets `ESPNOW_WAIT` and `BEACON_INTERVAL` ([wire format](wire-format.md#10-esp-now-sync)).

## Questions

- Which `data_type` value, and whether upstream will register it.
- Which hop limits UK operators apply, and how many repeaters still run firmware older than 1.10 (which ignore regions).
