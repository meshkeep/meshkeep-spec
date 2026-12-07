# 0019. RaptorQ in version 1

- Status: Accepted; Licensing section superseded by [0028](0028-raptorq-licensing.md); firmware decoding waits on the build spike
- Date: 2026-12-07
- Supersedes: [0010](0010-raptorq.md)

## Context

ADR 0010 chose RaptorQ for area pushes and long messages. The [architecture review](../reviews/2026-12-07-architecture-review.md) (S7) found pushes padded every symbol to the largest packet, had no feedback so the depot could not size repairs, were useless to a listener who missed the batch header, and lost to plain replays for a listener missing most of a batch. Long messages of up to 65 KB could cost minutes of airtime on every repeater.

## Decision

Use RaptorQ ([RFC 6330](https://www.rfc-editor.org/rfc/rfc6330)), always as a full implementation:

- **Area pushes**, only when asked: by a member's push request or by need reports. Symbol size is set per batch from the largest packet in it. Every symbol carries K and T. Listeners report how many symbols they still need, with random backoff and suppression. With one listener the depot sends exactly the source symbols it lacks, which are plain replays; with several it sends repair symbols sized from the reports.
- **Short long messages**, at most 4 source symbols, flooded with one repair symbol. A long message is one message: one sequence number and one digest; its pieces are indexed by ESI.
- Not for single packets, one-to-one repairs or ESP-NOW.

## Licensing

Qualcomm's IETF disclosure for RFC 6330 ([IPR 2554](https://datatracker.ietf.org/ipr/2554/)) says Qualcomm will not assert its necessary patent claims against a device that fully implements the RFC and does not implement a wireless wide-area standard. Devices that do (a mobile phone) fall under Qualcomm's standard licensing for such devices, at no extra royalty. The non-assertion is withdrawn against anyone who asserts patents against Qualcomm.

So every Meshkeep implementation handles any Z, N and Al, K' up to 56403, the K' padding and the ESI to ISI mapping, even though the wire format uses a subset. Whether a microcontroller that cannot hold a large K' in memory "fully implements" the RFC needs a proper legal opinion before firmware ships; until then decoding on depots and radios waits ([roadmap](../roadmap.md)).

## Consequences

- Push feedback costs a small request per listener area, against far fewer wasted symbols.
- Long messages stay rare and short in version 1.
- Until the legal question above and the build spike are settled, pushes and long messages are decoded only in apps and host software.
- The `raptorq` crate needs a heap; whether it fits nRF52 and ESP32-S3 depots is checked in a build spike ([ADR 0015](0015-rust-core.md)).
