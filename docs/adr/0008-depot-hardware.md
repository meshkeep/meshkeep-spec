# 0008. Depots run on small LoRa boards

- Status: Proposed
- Date: 2026-12-07

## Context

A Pi with a USB radio is easy to build on but fragile: SD card wear, power draw, slow boot after an outage. Depots will often sit at repeater sites on solar power.

## Decision

Depot firmware targets ESP32-S3 and nRF52 LoRa boards, built from the Meshkeep firmware fork. Storage is a log of packets in flash or on microSD, indexed by hash.

| Board | Storage | Best for |
|---|---|---|
| LilyGo T3-S3, T-Beam Supreme | microSD | Mains or event power; millions of messages |
| Heltec V3/V4 | about 3 MB usable flash | One area or one event; about 15,000 messages |
| RAK4631 with RAK15001 flash | 2 MB | Solar sites; about a tenth of the ESP32's draw |

The room server's 32-post RAM ring is not reused. A depot can also act as the site's repeater.

A display board without LoRa (such as a CYD) is not a depot. It could be a status display over ESP-NOW.

## Consequences

- Storage format must survive power loss: append-only log, flushed before a packet is announced, index rebuilt on boot. A store that cannot be recovered starts a new store epoch ([ADR 0017](0017-delivery-guarantee-v2.md)).
- Depots need no clock. Retention is by arrival order, and ages are counted in running time.
- The nRF52 boards lack WiFi and ESP-NOW. They are depots without a local web interface.
