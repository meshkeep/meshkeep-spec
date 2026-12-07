# 0015. One protocol core, in Rust

- Status: Accepted
- Date: 2026-12-07

## Context

The protocol must behave identically in the host prototype, depot and companion firmware, the browser interface and a phone app. Separate implementations drift. The firmware itself is a fork of MeshCore, which is C++ ([ADR 0007](0007-firmware-fork-policy.md)).

## Decision

Write the Meshkeep protocol once, as a Rust library (`no_std` capable, no heap required on the hot path), and use it everywhere:

- host prototype: directly, reusing [meshkeep-proxy](https://github.com/meshkeep/meshkeep-proxy) code;
- firmware: linked into the C++ fork as a static library through a small C interface (nRF52 builds on stable Rust; ESP32-S3 with Espressif's Rust toolchain);
- browser: compiled to WebAssembly;
- phone app: through a Rust bridge.

RaptorQ uses the [`raptorq`](https://crates.io/crates/raptorq) crate (Apache-2.0), a full RFC 6330 implementation, subject to checking it builds for the firmware targets.

## Consequences

- One reference implementation; test vectors come from it.
- The ESP32 toolchain is an extra install for firmware builds.
- If `raptorq` cannot fit the firmware targets, decoding stays in the app and the host until a fit is found.
