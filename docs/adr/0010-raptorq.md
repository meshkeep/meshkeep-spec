# 0010. RaptorQ for area pushes and long messages

- Status: Accepted; to be superseded by [0019](0019-raptorq-v1.md) (Proposed)
- Date: 2026-12-07

## Context

When a depot pushes recent traffic to an area, each listener has missed different packets. Sending specific repeats costs one packet per gap per listener, or a request from each. Long messages split across packets need an acknowledgement per piece.

## Decision

Use RaptorQ ([RFC 6330](https://www.rfc-editor.org/rfc/rfc6330)) fountain coding:

- **Area pushes.** The depot codes a batch of stored packets and sends coded symbols through the target repeater. Each listener rebuilds the batch from any sufficient set of symbols, whatever they personally missed. The depot codes over ciphertext and stays blind.
- **Long messages and files.** The sender sends a few more symbols than the message needs; receivers rebuild from any enough.

Not used for single-packet messages, one-to-one repairs, or ESP-NOW sync, where plain sends and retries are already optimal.

Decoding happens in the app with stock firmware, and in the radio with Meshkeep firmware.

## Licensing

Qualcomm's IETF disclosure for RFC 6330 ([IPR 2554](https://datatracker.ietf.org/ipr/2554/)) says Qualcomm will not assert its necessary patent claims against a device that fully implements the RFC and does not implement a wireless wide-area standard. Devices that do implement one (a mobile phone) fall under Qualcomm's standard licensing for such devices, at no extra royalty. The non-assertion is withdrawn against anyone who asserts patents against Qualcomm.

So: implement RFC 6330 in full, not a cut-down variant. Every Meshkeep RaptorQ implementation must handle any Z, N and Al, K' up to 56403, the K' padding and the ESI to ISI mapping, even though the [wire format](../wire-format.md) uses only a subset of parameters and leaves fixed OTI fields off the air. Decoding on a phone sits under the phone maker's Qualcomm licensing; note this in the app's documentation.

## Consequences

- A few bytes per symbol for source block and symbol IDs.
- Every coded symbol is a new packet, which also gets past repeaters' duplicate suppression.
