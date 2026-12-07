# 0005. Message format

- Status: Proposed
- Date: 2026-12-07

## Context

MeshCore channel encryption is AES-128 in ECB mode with a 2-byte MAC. Identical blocks encrypt identically, and a 2-byte MAC is forgeable by chance (1 in 65536). Stock repeaters must still carry our packets, and stock companions must still accept them.

## Decision

Each Meshkeep message is one `GRP_DATA` datagram on the channel's normal hash, with a Meshkeep `data_type`, encrypted with the channel key as usual (outer layer). The 165 data bytes carry an inner layer:

| Field | Bytes | Notes |
|---|---|---|
| version and kind | 1 | text, coded symbol, receipt, control |
| sender key prefix | 4 | |
| sequence | 4 | per sender, per channel |
| timestamp | 4 | sender's clock, display only |
| kind-specific header | 0 to 6 | for example RaptorQ source block and symbol ID |
| body | rest | |
| tag | 8 | truncated HMAC-SHA256 |

Inner keys come from HKDF-SHA256 over the channel secret. The body is encrypted with AES-128-CTR, using sender prefix and sequence as the nonce. AES and SHA-256 are already in the firmware and have hardware support on ESP32 and nRF52.

About 140 bytes of text fit in one packet.

## Consequences

- Stronger than a MeshCore private channel: no ECB patterns, 64-bit authentication.
- Any channel member can still impersonate another. Sender signatures (64 bytes) are too costly per packet; revisit for a per-session signed key.
- A `data_type` value should be registered with upstream to avoid clashes.
