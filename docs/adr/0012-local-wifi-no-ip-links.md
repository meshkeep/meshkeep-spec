# 0012. Local WiFi for interfaces only; no IP between nodes

- Status: Accepted
- Date: 2026-12-07

## Context

A web interface on the radio means any phone or laptop can use it without an app install. But Meshkeep must not depend on internet or IP links between nodes.

## Decision

- Meshkeep firmware on ESP32 serves a web interface over WiFi, as an access point and on an existing network at the same time.
- WiFi serves only the local user interface and the companion protocol. Nodes never exchange Meshkeep traffic over IP.
- "Ad hoc" between radios means ESP-NOW ([ADR 0011](0011-esp-now.md)); the ESP32 has no true ad hoc WiFi mode.

## Consequences

- WiFi costs power: about 100 mA as an access point. Solar depots should run it only on demand.
- The web interface must be served from flash and work with no internet (no external fonts or scripts).
