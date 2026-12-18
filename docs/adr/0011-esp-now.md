# 0011. ESP-NOW for close-range links

- Status: Proposed; deferred past version 1
- Date: 2026-12-07; sync format 2026-12-16

## Context

LoRa on the UK preset moves roughly one packet every two seconds. ESP-NOW moves hundreds of packets per second over tens to hundreds of metres, needs no access point, and is already in the firmware (a repeater bridge and a radio driver). The ESP-IDF that meshcore-dev builds with (v4.4.7) carries at most 250 bytes per frame, holds 20 peers, and runs ESP-NOW on the radio's one WiFi channel ([firmware facts](../firmware-facts.md#esp-now)).

## Decision

Use ESP-NOW for:

1. **Checkpoint sync.** A sweep vehicle's or marshal's ESP32 companion passing a checkpoint depot swaps everything outstanding in seconds.
2. **Depot to depot** at the same site or event HQ.
3. **Older history** for a member at a depot.

All three share one sync protocol ([wire format](../wire-format.md#10-esp-now-sync)):

- **When it listens.** ESP-NOW needs the WiFi radio in station mode, not the access point. Depots listen whenever they are on, under a depot setting `espnow` (default on); that costs an estimated 100 mA, about 8 Wh a day, so a solar depot that must sync is sized for it, or has `espnow` turned off and syncs over LoRa only. Companions listen only when the member turns ESP-NOW on.
- **Channel.** A depot-wide setting, default 1, set with the depot settings; the invite may carry it so companions learn it.
- **Discovery.** Depots broadcast a beacon each second listing, per channel, the channel hash, depot ID and a keyed tag of the fingerprint. There is no pairing: a member already holds its pinned depots' keys, and depots of a channel share K_depot.
- **Sessions.** A hello and reply exchange fresh nonces from both sides under a key derived from the per-depot link keys (member and depot) or from K_depot (two depots). Session keys come from both nonces, so no recorded session can be replayed; frames carry a direction and sequence. ESP-NOW's own encryption is not used. A depot never holds the channel secret.
- **Reconciliation.** List by arrival index, exchange by full content hash, one stored packet per frame. Depots pull from each other with a cursor per peer, triggered when fingerprint tags differ. No RaptorQ.
- **Retries.** A failed attempt is retried after 10 s, doubling, at most once a sync gap; a completed one waits the full gap.
- **Members.** A companion checks and puts its outbox first, then pulls what is new since its cursor, then older history. It may pull anything the depot holds for the channel. A session's summary confirms the depot's epoch and its statuses count as check answers. A put is the resend: it reuses the newest attempt value and does not count towards the LoRa resend limit.
- **Announcements.** A packet a depot obtains from another depot is never announced, and keeps its age from the peer. A packet a member puts is a new arrival and is announced zero-hop.

Out of version 1: upstream's stock ESP-NOW bridge (a depot beside a bridging repeater uses another channel, and Meshkeep never uses the bridge secret), ESP-NOW long-range mode, frames over 250 bytes (ESP-NOW v2 needs a newer ESP-IDF), channel scanning, member-to-member sync, and anything on nRF52 boards or phones.

Sync frames are authenticated and encrypted with Meshkeep keys; packets are already encrypted end to end.

## Consequences

- nRF52 companions (RAK, Seeed trackers) and stock companions cannot take part; they sync over LoRa.
- ESP-NOW and WiFi share the radio's channel. Depots join no WiFi network, so they stay on their channel setting; a companion that joins one moves to that network's channel.
- Listening all the time costs a depot power; solar depots are sized for it or run without ESP-NOW.
- Fingerprints of depots that evict at different times never match, so same-site depots sync every minute; cursors keep that to a few frames.
- Beacons show, to anyone in range, which depot IDs and channel hashes are present, as LoRa already does, and when a depot's set changes, which on LoRa shows only as arrivals.
- Throughput, range beside a LoRa radio, coexistence with busy WiFi and BLE, and current draw are bench test 9.
