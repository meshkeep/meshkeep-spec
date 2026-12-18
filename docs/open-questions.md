# Bench tests and open questions

Bench setup and radio settings: [bench](bench.md).

The build order and progress are tracked in [the roadmap](https://github.com/meshkeep/meshkeep-spec/issues/96) and its epics.

Store bench tests (power cut, start time, index RAM, erase stall, contiguous file) are in [depot store](depot-store.md#bench-tests).

Still open in accepted records: ADR 0017's timers come from host simulation, ADR 0019's firmware decoding needs the build spike, ADR 0021 needs bench test 8, ADR 0033's PBKDF2 iterations need a timing check, and ADR 0036's timing constants need bench test 5. ADRs 0005, 0006, 0008 and 0009 stay Proposed until the bench tests and the wire format freeze settle them. ADR 0011 (ESP-NOW) is deferred past version 1.

## Bench tests

1. **Region tagging on channel data.** Send a scoped `GRP_DATA`; confirm a repeater with the region forwards it and one without drops it.
2. **Targeted local broadcast.** Send along a path ending at repeater B; confirm radios near B receive it and radios only near A do not. Confirm a connected app near A logs the hop A transmits.
3. **Duplicate suppression.** Push the same packet through A then B; confirm B drops it if it heard A. Confirm resends with a new attempt byte and distinct push symbols pass.
4. **Stock companion delivery.** Confirm a `GRP_DATA` with the admission trailer, sent with `CMD_SEND_RAW_PACKET`, reaches a stock app with the right `data_len`, live and from the offline queue, and that raw packets reach a connected app. Also zero-hop, with `path_len` 0x00: a `GRP_DATA` (header 0x1A) reaches the app as channel data and a `RAW_CUSTOM` (0x3E) as raw data, and a stock repeater in earshot forwards neither.
5. **Airtime and channel timing.** Measure a full message, an announcement and a replay on the UK preset; compare with [airtime](airtime.md). Also measure how long a stock radio takes to sense a packet on the channel after its start (carrier sense delay; the simulator assumes 20 to 30 ms, which `TURNAROUND` and `BURST_GAP` rely on), and the delay a stock repeater adds before passing on a direct packet (the simulator assumes up to 1.5 airtimes, which `BURST_GAP` spacing and `PUSH_QUIET` rely on). Settles ADR 0036's open parameters.
6. **Miss rate and reconnects.** Measure how often a station misses a flood on a realistic event layout, and how often phones drop BLE to the companion; both drive an event's airtime.
7. **2-byte path hashes.** Confirm UK repeaters in use forward raw-sent floods with `path_len` 0x40 and append 2-byte hashes.
8. **Path through a public repeater.** A station out of direct reach of the depot learns a path through an intermediate stock repeater, on firmware in use on the UK network, from an announcement sent along a provisioned area path with 2-byte hashes, then fetches along it. Include a one-way case: the station hears the repeater but the repeater does not hear the station, and the path is dropped after three unanswered requests.
9. **ESP-NOW sync.** Deferred past version 1. Between two ESP32-S3 depots and a depot and a Meshkeep companion: packets per second in a session, range with the LoRa radio transmitting beside it, a session completed by a vehicle passing at 30 mph, throughput on a channel shared with a busy WiFi network and on a companion connected to a phone over BLE, and the extra current a depot draws with `espnow` on. Sets `ESPNOW_WAIT` and `BEACON_INTERVAL` ([wire format](wire-format.md#10-esp-now-sync)).

## Questions

- Which `data_type` value, and whether upstream will register it.
- Which hop limits UK operators apply, and how many repeaters still run firmware older than 1.10 (which ignore regions).
