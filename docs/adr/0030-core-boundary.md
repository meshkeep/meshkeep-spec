# 0030. The core boundary: one facade, a C ABI and two bridges

- Status: Proposed
- Date: 2026-12-07

## Context

[ADR 0015](0015-rust-core.md) puts the protocol in one Rust library used by C++ firmware, a Flutter app (Android, iOS, desktop, web) and a browser page. Each host needs a way in that keeps logic out of the host, fits a microcontroller's memory and survives the two sides being released separately. The `raptorq` spike ([#34](https://github.com/meshkeep/meshkeep-spec/issues/34)) shows decoding needs up to about 100 KB of heap.

## Decision

As specified in [core interface](../core-interface.md):

- One sans-IO facade, `Node`, in meshkeep-core. Thin crates map it: `meshkeep-ffi` (C ABI, cbindgen header) for firmware, `meshkeep-api` (owned types) for the app through flutter_rust_bridge and for the browser through wasm-bindgen.
- Small state crosses as keyed, versioned records the host stores and returns at start; transmits wait until the host has made every pending record durable. Only the depot log uses a synchronous storage interface.
- Commands and events cross as versioned byte encodings, so firmware passes them to the app without knowing their contents.
- Firmware state is static; only invite parsing and RaptorQ allocate, from a dedicated arena sized to the board's RaptorQ limit; panics abort and reboot.
- Errors are negative codes in C and exceptions in Dart and JavaScript; logs go through the `log` crate to a host callback and never carry keys or plaintext.
- The C ABI has its own major and minor version, additive within a major, and stays at major 0 until the first firmware release.

## Consequences

- Firmware, app and browser run the same code paths; only the mapping crates differ.
- The C ABI stays small and stable because commands and events are bytes, at the cost of decoding them only in Rust.
- Arena sizes are provisional until free heap is measured on real MeshCore builds.
- If flutter_rust_bridge's web target cannot be hosted, the app's web build uses `meshkeep-wasm` instead, with the same API.
