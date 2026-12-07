# 0011. ESP-NOW for close-range links

- Status: Proposed
- Date: 2026-12-07

## Context

LoRa on the UK preset moves roughly one packet every two seconds. ESP-NOW moves hundreds of packets per second over tens to hundreds of metres, needs no access point, and is already in the firmware (a repeater bridge and a radio driver).

## Decision

Use ESP-NOW for:

1. **A depot beside a repeater**, sharing one LoRa radio through the existing bridge.
2. **Checkpoint sync.** A sweep vehicle's or marshal's ESP32 companion passing a checkpoint depot swaps everything outstanding in seconds.
3. **Depot to depot** at the same site or event HQ.

The bridge's XOR separation is not security. Meshkeep packets are already encrypted end to end, so nothing extra is exposed.

## Consequences

- nRF52 companions (RAK, Seeed trackers) cannot take part; they sync over LoRa.
- ESP-NOW and WiFi share the radio; channel planning needed when both run.
