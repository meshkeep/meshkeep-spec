# 0011. ESP-NOW for close-range links

- Status: Proposed
- Date: 2026-12-07; sync format 2026-12-16

## Context

LoRa on the UK preset moves roughly one packet every two seconds. ESP-NOW moves hundreds of packets per second over tens to hundreds of metres, needs no access point, and is already in the firmware (a repeater bridge and a radio driver). The ESP-IDF that meshcore-dev builds with (v4.4.7) carries at most 250 bytes per frame, holds 20 peers, and runs ESP-NOW on the radio's one WiFi channel ([firmware facts](../firmware-facts.md#esp-now)).

## Decision

Use ESP-NOW for:

1. **A depot beside a repeater**, sharing one LoRa radio through the existing bridge. Bridged mesh packets are heard packets, admitted as from LoRa.
2. **Checkpoint sync.** A sweep vehicle's or marshal's ESP32 companion passing a checkpoint depot swaps everything outstanding in seconds.
3. **Depot to depot** at the same site or event HQ.
4. **Older history** for a member at a depot.

Uses 2 to 4 share one sync protocol ([wire format](../wire-format.md#10-esp-now-sync)):

- **Discovery.** Depots broadcast a beacon each second listing, per channel, the channel hash, depot ID and a keyed tag of the fingerprint. There is no pairing: a member already holds its pinned depots' keys, and depots of a channel share K_depot.
- **Sessions.** A hello and reply exchange fresh nonces from both sides under a key derived from the per-depot link keys (member and depot) or from K_depot (two depots). Session keys come from both nonces, so no recorded session can be replayed; frames carry a direction and sequence. ESP-NOW's own encryption is not used. A depot never holds the channel secret.
- **Reconciliation.** List by arrival index, exchange by full content hash, one stored packet per frame. Depots pull from each other with a cursor per peer, triggered when fingerprint tags differ. No RaptorQ.
- **Members.** A companion checks and puts its outbox first, then pulls what is new since its cursor, then older history. It may pull anything the depot holds for the channel. A session's summary confirms the depot's epoch and its statuses count as check answers.
- **Announcements.** A packet a depot obtains from another depot is never announced. A packet a member puts is a new arrival and is announced zero-hop.

Out of version 1: ESP-NOW long-range mode, frames over 250 bytes (ESP-NOW v2 needs a newer ESP-IDF), channel scanning, member-to-member sync, and anything on nRF52 boards or phones.

The bridge's XOR separation is not security. Meshkeep packets are already encrypted end to end, and sync frames are authenticated and encrypted with Meshkeep keys.

## Consequences

- nRF52 companions (RAK, Seeed trackers) and stock companions cannot take part; they sync over LoRa.
- ESP-NOW and WiFi share the radio's channel. A radio that joins a WiFi network moves to that network's channel, so at an HQ where depots join one, companions must be set to match. The default is channel 1, the stock bridge's default.
- Fingerprints of depots that evict at different times never match, so same-site depots sync every minute; cursors keep that to a few frames.
- Beacons show, to anyone in range, which depot IDs and channel hashes are present and when a set changes. Both are already visible on LoRa.
- Throughput, range beside a LoRa radio, and coexistence with a busy WiFi channel are bench test 9.
