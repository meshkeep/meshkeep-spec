# 0008. Depots run on small LoRa boards

- Status: Proposed
- Date: 2026-12-07

## Context

A Pi with a USB radio is easy to build on but fragile: SD card wear, power draw, slow boot after an outage. Depots will often sit at repeater sites on solar power.

## Decision

Depot firmware targets ESP32-S3 and nRF52 LoRa boards, built from the Meshkeep firmware fork. Storage is one append-only log of packets in flash or on microSD, shared by the depot's channels and indexed by hash ([depot store](../depot-store.md)).

| Board | Storage | Best for |
|---|---|---|
| LilyGo T3-S3, T-Beam Supreme | 16 MB store on microSD | Mains or event power; about 30,000 messages |
| Heltec V3/V4 | 3 MB flash partition | One area or one event; about 15,000 messages |
| RAK4631 with RAK15001 flash | 2 MB | Solar sites; about 10,000 messages; about a tenth of the ESP32's draw |

Message counts are for full-size packets and are Proposed until the store bench tests ([depot store](../depot-store.md#bench-tests)). The microSD store is bounded by start-up time and index RAM, not by the card. nRF52 boards without external flash are not depots.

The room server's 32-post RAM ring is not reused. A depot can also act as the site's repeater.

A display board without LoRa (such as a CYD) is not a depot. It could be a status display over ESP-NOW.

## Consequences

- Storage format must survive power loss: append-only log in erase-unit segments, each record checksummed and synced before its packet is announced, index rebuilt on boot. Only the unsynced record in flight may be discarded as torn; any other loss starts a new store epoch ([ADR 0017](0017-delivery-guarantee-v2.md)). Eviction is oldest segment first.
- Depots need no clock. Retention is by arrival order, and ages are counted in running time.
- The nRF52 boards lack WiFi and ESP-NOW. They are depots without a local web interface.
