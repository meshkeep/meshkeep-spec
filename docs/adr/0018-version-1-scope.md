# 0018. Version 1 scope

- Status: Accepted
- Date: 2026-12-07

## Context

The [architecture review](../reviews/2026-12-07-architecture-review.md) found the design tried to do too much at once: direct messages had no carrier, Seen receipts did not scale, long messages could cost minutes of airtime per repeater, and LoRa depot sync was unspecified.

## Decision

Version 1 covers private channels only, for event organisers ([ADR 0020](0020-event-organisers.md)):

- text up to 101 bytes per packet, and up to 4 source symbols (359 bytes) per message, sent as one message of five pieces;
- depot storage, announcements, list, get, check and area push with feedback;
- depot comparison by fingerprint only, with ESP-NOW for actual sync at the same site.

Deferred, with their designs kept in the [roadmap](../roadmap.md): direct messages, Seen receipts, longer messages and files, LoRa depot-to-depot reconciliation, sender authentication, member repair, key ratchet.

## Consequences

- The wire format reserves kinds and ops for the deferred features; adding them is a version bump with a placeholder, not a silent gap, for older clients.
- The app shows Stored, not Seen.
