# 0016. Depots admit only keyed channel traffic

- Status: Accepted; bench test 4 (stock apps accept the trailer) passed 2026-12-17; amended by [0032](0032-content-hash.md) (what a depot stores and how a packet is named)
- Date: 2026-12-07
- Supersedes: [0004](0004-blind-depots.md), and the request method in [0014](0014-prototype-on-stock-companions.md)

## Context

ADR 0004 had depots store every `GRP_DATA` on a channel hash, because a depot without the channel key cannot tell members' packets from anyone else's. The [architecture review](../reviews/2026-12-07-architecture-review.md) (C1) showed what follows: anyone with a radio can fill a depot, make every member fetch junk, and forge a Stored mark by grinding a packet hash. Depots also needed a 64-byte signature per announcement and an ephemeral-key exchange per request.

## Decision

Depots still never hold the channel secret and never read anything. They store the channel packet exactly as heard, keyed by its MeshCore packet hash.

Each channel has a depot key K_depot, derived one-way from the channel secret. The sender appends a 16-byte trailer, an HMAC under K_depot over the channel hash and the outer ciphertext, and computes the outer 2-byte MAC over ciphertext and trailer. Stock receivers decrypt the trailer as one extra block and ignore it. A depot stores a packet only if its trailer verifies, and serves only channels it was provisioned for.

Each depot also gets per-depot link keys, derived from the channel secret and its 4-byte depot ID. All depot traffic (announcements, requests, replies) is encrypted and authenticated with them, using 8-byte MACs in place of Ed25519 signatures and anonymous requests. Depot IDs are pinned in the invite.

Layouts are in the [wire format](../wire-format.md).

## Consequences

- Junk cannot enter a depot; its set is exactly the channel's traffic. Fingerprints and the cheaper announcements and requests follow from that.
- The app must build channel packets itself and send them with `CMD_SEND_RAW_PACKET`; `CMD_SEND_CHANNEL_DATA` cannot carry the trailer. Received packets still reach stock apps normally.
- 16 bytes per message, about 0.13 s, and 16 bytes less text: 101 per packet.
- A stolen depot yields K_depot and its own link keys. The thief can inject packets other depots will store and impersonate that depot, but reads nothing. Revoking the depot in a new invite version stops members trusting it; only a new channel secret stops the injection.
- Any member can forge any depot's announcement, so Stored is trusted only as far as members are. Version 1 accepts this: members are provisioned by the organiser ([ADR 0020](0020-event-organisers.md)).
- This also replaces the ephemeral-key anonymous request described in [ADR 0014](0014-prototype-on-stock-companions.md); requests now carry no identity at all.
- Privacy is otherwise as ADR 0004: a depot learns volume and timing per channel, as any repeater does.
- Bench test 4 checks that stock apps accept the trailer on real hardware. If they do not, this record is revisited.
