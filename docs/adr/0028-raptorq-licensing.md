# 0028. RaptorQ licensing: full RFC 6330, enforced by tests

- Status: Accepted
- Date: 2026-12-07
- Supersedes: the Licensing section of [0019](0019-raptorq-v1.md)

## Context

[ADR 0019](0019-raptorq-v1.md) held firmware decoding until a legal opinion on whether a microcontroller decoder "fully implements" RFC 6330 ([#35](https://github.com/meshkeep/meshkeep-spec/issues/35)). The owner has accepted RaptorQ without seeking one.

Qualcomm's IETF disclosure for RFC 6330 ([IPR 2554](https://datatracker.ietf.org/ipr/2554/)) says Qualcomm will not assert its necessary patent claims against a device that fully implements RFC 6330 and does not implement a wireless wide-area standard.

## Decision

- Meshkeep uses a full RFC 6330 implementation everywhere: app, host software, depots and radios. Never a cut-down, partial or modified variant, even where the wire format needs only a subset. "Full" is as ADR 0019 lists it: any Z, N and Al, K' up to 56403, the K' padding and ISI = ESI + K' - K.
- All encoding and decoding goes through the implementation's full RFC 6330 interface, in one wrapper module of meshkeep-core.
- This is locked in by a CI-gated conformance suite ([#97](https://github.com/meshkeep/meshkeep-spec/issues/97)): interoperability with an independent implementation, the parameters Meshkeep uses, and a check that nothing bypasses the full interface.
- The suite may not be weakened, skipped or deleted without a new record.
- No legal opinion is sought. The owner accepts the residual risk, including how the condition reads on a device too small to hold a large K' in memory.

## Consequences

- Firmware decoding waits only on the build spike ([#34](https://github.com/meshkeep/meshkeep-spec/issues/34)).
- A smaller or faster RaptorQ variant is ruled out, even if a board runs short of memory; such a board does not decode.
- Changing or replacing the `raptorq` crate means passing the same suite.
