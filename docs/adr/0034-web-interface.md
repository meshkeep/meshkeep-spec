# 0034. The radio's web page is a small page on the WASM core, over one WebSocket

- Status: Proposed
- Date: 2026-12-16

## Context

ESP32 radios with Meshkeep firmware serve a web interface over local WiFi, from flash, with no internet ([ADR 0012](0012-local-wifi-no-ip-links.md)). A companion's page could be the app's own Flutter web build or something smaller. The page needs a transport to the radio, a password scheme, and a way to switch on WiFi at solar depots that run it only on demand. A radio has no certificate a browser trusts, so the page runs in an insecure context. MeshCore Open's web release is about 7 MB gzipped before any Meshkeep code; ESP32 depot boards have app slots of 1.25 to 6.25 MB in upstream's tables ([firmware facts](../firmware-facts.md#wifi-and-web)).

## Decision

As specified in [web interface](../web-interface.md):

- The page is small: HTML, a script and `meshkeep-wasm` built without `raptorq`, at most 256 KB gzipped, embedded in the firmware image. The app's web build is not served from the radio.
- One WebSocket carries companion protocol frames, one per message, on companions and depots alike; depots are provisioned through the same sub-protocol ([ADR 0033](0033-depot-provisioning.md)). The page has no protocol of its own. A depot page provisions as the app does: it draws the depot ID and shows the updated invite for the organiser to share again.
- The access point is WPA2 with a random password drawn at first boot, shown on the display and read or set only over USB, serial or BLE with passkey pairing. That is the only password the web interface adds: a companion's page needs no login, since upstream's TCP server already gives the network the companion protocol, and a depot's page uses the depot's provisioning password. Depots serve the page on their own access point only.
- A depot's access point and web server are on for 10 minutes after boot, after a button press or after a CLI command, and stay on while used. No schedule, since a depot has no clock, and no new on-air message. ESP-NOW does not follow this rule; it has its own setting.
- Meshkeep builds drop upstream's OTA web server. OTA is deferred past version 1; radios are updated by USB flashing. 4 MB boards use a table with one 2.94 MB app slot.

## Consequences

- Page and radio always match because they ship together. 4 MB boards depend on the measured image fitting the single slot.
- The page offers less than the app: Meshkeep channels only, invites pasted not scanned, and no long messages on a radio without RaptorQ decoding.
- On a companion's station network the page is plaintext; station networks are for networks the organiser controls.
- A depot that is not a repeater can only be woken in person.
- The web interface is not on the critical path for the first group demo, which provisions depots from the app.
