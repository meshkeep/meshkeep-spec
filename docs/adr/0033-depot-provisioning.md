# 0033. Depots are provisioned through the companion sub-protocol, behind a password

- Status: Accepted; PBKDF2 iterations open ([wire format](../wire-format.md#who-may-provision))
- Date: 2026-12-16

## Context

A depot needs one record per channel: channel hash, depot ID, three one-way keys and area paths ([wire format, section 8](../wire-format.md#8-depot-provisioning)). The organiser puts it there with the app over USB (Android, desktop, Web Serial in a browser), over BLE (iOS has no USB serial), or from the depot's own web page on ESP32. Depots built on the companion already speak companion framing; depots built on the repeater speak a text CLI on USB serial, whose 160-byte lines cannot carry a 350-byte record in one ([firmware facts](../firmware-facts.md#companion-protocol-codes)). Depots sit at repeater sites, where other people can reach the box.

## Decision

As specified in [wire format, depot provisioning](../wire-format.md#transport):

- Provisioning is seven ops appended to the Meshkeep companion sub-protocol ([ADR 0031](0031-companion-sub-protocol.md)) plus two `CONFIGURE` kinds, on every transport the build serves. Repeater-based builds also read companion frames on their serial port, starting at a `<` at the head of a line. The web page reaches the same ops through the `/mk` WebSocket, one frame per message, and its login is `UNLOCK` there.
- The app chooses the 4-byte depot ID, derives the link keys and sends the finished record, so nothing comes back but a status. The depot ID names a depot channel: sending the same record again is a no-op, and with new area paths it replaces them.
- A depot holds one provisioning password, set by whoever claims it first. Every op that adds, changes, removes or lists channels, or changes depot settings, needs a session unlocked with it. The password and the keys travel only over trusted transports: USB, BLE with upstream's passkey pairing, and the WebSocket through the radio's own WPA2 access point. Depots run no TCP companion server. One failure count, persisted, limits guessing. Keys are never read back. A forgotten password is cleared only by a wipe over USB or hardware serial, which removes every channel and the store.

## Consequences

- One codec and one set of tests cover the app, `mkhost`, the web page and every firmware build.
- A visitor at a site with the app and a cable cannot add a channel that would evict the event's traffic, redirect announcements or read channel details. They can wipe the depot or keep the organiser held off by guessing, which members see as they see one switched off, and anyone who opens the box can read its flash; one-way keys and the existing remedies (retire the depot, change the secret) cover both.
- An unclaimed depot can be claimed by anyone in reach over a trusted transport; organisers claim depots before deploying them.
- The depot build's copy of the repeater's serial loop recognises frames; no upstream file changes. A garbled frame costs a resend.
- An nRF52 depot built on the repeater cannot be provisioned from iOS; it needs Android, a computer or a Chromium browser.
- The app's web build cannot reach the web endpoint from an HTTPS origin; the depot's own page is used instead.
