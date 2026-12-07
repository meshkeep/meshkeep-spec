# 0028. RaptorQ licensing: full RFC 6330 only, risk accepted

- Status: Accepted
- Date: 2026-12-07
- Supersedes: the Licensing section of [0019](0019-raptorq-v1.md)

## Context

[ADR 0019](0019-raptorq-v1.md) held firmware decoding until a legal opinion on whether a microcontroller decoder "fully implements" RFC 6330 ([#35](https://github.com/meshkeep/meshkeep-spec/issues/35)).

Qualcomm's IETF disclosure for RFC 6330 ([IPR 2554](https://datatracker.ietf.org/ipr/2554/), 2015-03-19, updating 1958) has these parts:

- **Non-assertion.** Qualcomm will not assert its necessary patent claims against a device that fully implements RFC 6330 and does not implement a wireless wide-area standard.
- **Licence offer for wide-area devices.** For a device that does implement a wireless wide-area standard (a mobile phone, for example), Qualcomm will offer licences on its established terms for such devices, with no added royalty for RFC 6330. That is an offer to license, not a non-assertion.
- **Defensive suspension.** The non-assertion is withdrawn against anyone who asserts patents against Qualcomm.
- **Portion thereof.** Qualcomm keeps the right to assert against any product, or portion thereof, that does not fully implement RFC 6330.

## Decision

- The owner accepts RaptorQ knowingly, without a legal opinion.
- Meshkeep uses a full RFC 6330 implementation everywhere: app, host software, depots and radios. "Full" means any Z, N and Al, K' up to 56403, the K' padding, and ISI = ESI + K' - K for repair symbols (ISI = ESI for source symbols), even where the wire format uses a subset.
- Nothing in Meshkeep's code may be a partial or modified RFC 6330: no cut-down, trimmed or altered encoder or decoder, and no use of the implementation below its full object-level interface. All encoding and decoding goes through one wrapper module in meshkeep-core. The portion-thereof clause is why: a partial piece is outside the non-assertion.
- This is locked in by the conformance suite ([#97](https://github.com/meshkeep/meshkeep-spec/issues/97)). It runs on every push to `main` and on tags; a release is not tagged unless it passed on that commit. It may not be weakened, skipped or deleted without a new record.
- Known, recorded risks the owner accepts:
  - The app on phones. A phone implements a wireless wide-area standard, so it is outside the non-assertion and under the licence offer; Meshkeep holds no such licence.
  - Small devices. Whether a decoder that is complete in code but cannot hold a large K' in memory "fully implements" the RFC.
  - The defensive suspension, should anyone involved assert patents against Qualcomm.

## Consequences

- Firmware decoding waits only on the build spike ([#34](https://github.com/meshkeep/meshkeep-spec/issues/34)). ADR 0019's Consequences still mention the legal question; this record settles it.
- A smaller or faster RaptorQ variant is ruled out, even if a board runs short of memory; such a board does not decode.
- Changing or replacing the `raptorq` crate means passing the same suite.
- If the phone risk becomes unacceptable, RaptorQ in the app is revisited with a new record.
