# 0005. Message format

- Status: Proposed
- Date: 2026-12-07

## Context

MeshCore channel encryption is AES-128 in ECB mode with a 2-byte MAC. Identical blocks encrypt identically, and a 2-byte MAC is forgeable by chance (1 in 65536). Stock repeaters must still carry our packets, and stock companions must still accept them.

## Decision

Each Meshkeep message is one `GRP_DATA` datagram on the channel's normal hash, with a Meshkeep `data_type`, encrypted with the channel key as usual (outer layer). Channels use 16-byte secrets, the most the stock companion protocol carries.

The inner record is at most 141 bytes, not the 165 MeshCore allows, so that a depot hosted on a stock companion can capture it and a fetch reply carrying it fits a companion protocol frame ([wire format](../wire-format.md), section 0). It carries:

| Field | Bytes | Notes |
|---|---|---|
| version and kind | 1 | text, coded symbol |
| attempt | 1 | changes on each retry so repeaters do not drop it as a duplicate |
| sender key prefix | 4 | |
| sequence | 4 | per sender, per channel, per version |
| timestamp | 4 | sender's clock, display only |
| kind-specific header | 0 or 5 | RaptorQ transfer length and symbol ID |
| body | rest | text with piggybacked receipts, or a coded symbol |
| tag | 8 | truncated HMAC-SHA256 |

Inner keys come from HKDF-SHA256 over the channel secret. The body is encrypted with AES-128-CTR, using sender prefix, sequence, attempt and symbol ID as the nonce. AES and SHA-256 are already in the firmware and have hardware support on ESP32 and nRF52.

Up to 118 bytes of text fit in one packet. The byte layout is in the [wire format](../wire-format.md).

## Consequences

- Stronger than a MeshCore private channel: no ECB patterns, 64-bit authentication.
- Any channel member can still impersonate another. Sender signatures (64 bytes) are too costly per packet; revisit for a per-session signed key.
- A `data_type` value should be registered with upstream to avoid clashes.
- Channels with 32-byte secrets are not supported.
- Retries are stored by depots as separate packets; members show each (sender, sequence) once.
