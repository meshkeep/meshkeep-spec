# 0005. Message format

- Status: Proposed
- Date: 2026-12-07

## Context

MeshCore channel encryption is AES-128 in ECB mode with a 2-byte MAC. Identical blocks encrypt identically, and a 2-byte MAC is forgeable by chance (1 in 65536). Stock repeaters must still carry our packets, and stock companions must still accept them. Depots must be able to tell channel traffic from junk without reading it ([ADR 0016](0016-keyed-admission.md)).

## Decision

Each Meshkeep message is one `GRP_DATA` packet on the channel's normal hash, with a Meshkeep `data_type`, encrypted with the channel key as usual (outer layer), followed by a 16-byte admission trailer. The app builds the packet and sends it with `CMD_SEND_RAW_PACKET`. Channels use 16-byte secrets, the most the stock companion protocol carries.

The inner record is at most 125 bytes, so that the whole payload stays at 147 bytes: a host depot on a stock companion can capture it, and a replay of it fits a companion protocol frame ([wire format](../wire-format.md), section 0).

| Field | Bytes | Notes |
|---|---|---|
| version and kind | 1 | text, coded symbol, invite update |
| attempt | 1 | 0 on the flood; changes on each resend along a path; outside tag and nonce |
| sender key prefix | 4 | |
| sender epoch | 2 | random per counter, so a reset starts a new stream |
| sequence | 4 | per sender client, per channel, across versions |
| timestamp | 4 | sender's clock, display only |
| kind-specific header | 0 or 11 | coded symbols: length, piece index, message digest |
| body | rest | text or a coded symbol, AES-128-CTR |
| tag | 8 | truncated HMAC-SHA256; for single-packet kinds also the message digest |

Inner keys come from HKDF-SHA256 over the channel secret. A message is identified by sender prefix, epoch, sequence and one digest for the whole message ([ADR 0017](0017-delivery-guarantee-v2.md)).

Up to 101 bytes of text fit in one packet.

## Consequences

- Stronger than a MeshCore private channel against outsiders: no ECB patterns, 64-bit authentication.
- Any channel member can still impersonate another; version 1 makes conflicts visible instead ([roadmap](../roadmap.md) has sender authentication).
- Resends differ from the flood only in the attempt byte, so members recognise them without fetching.
- A `data_type` value should be registered with upstream.
- Channels with 32-byte secrets are not supported.
