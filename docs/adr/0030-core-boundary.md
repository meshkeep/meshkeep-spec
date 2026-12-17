# 0030. The core boundary: one facade, a C ABI and two bridges

- Status: Accepted
- Date: 2026-12-07

## Context

[ADR 0015](0015-rust-core.md) puts the protocol in one Rust library used by C++ firmware, a Flutter app (Android, iOS, desktop, web) and a browser page. Each host needs a way in that keeps logic out of the host, fits a microcontroller's memory and survives the two sides being released separately. The `raptorq` spike ([#34](https://github.com/meshkeep/meshkeep-spec/issues/34)) shows decoding needs up to about 100 KB of heap.

## Decision

As specified in [core interface](../core-interface.md):

- One sans-IO facade, `Node`, in meshkeep-core. Thin mappings: `meshkeep-ffi` (C ABI, cbindgen header) for firmware; the app's bridge crate, which depends on meshkeep-core directly and maps it to owned types for flutter_rust_bridge; and `meshkeep-wasm`, wrapping meshkeep-core with wasm-bindgen for the browser.
- Small state crosses as keyed, versioned records the host stores and returns at start. The host acknowledges each write; nothing that depends on an unsaved record is transmitted, and repeated failures become a visible storage fault. Only the depot log uses a synchronous storage interface.
- Commands and events cross as versioned byte encodings, so firmware passes them to the app without knowing their contents. A radio advertises capabilities; the app does itself, as with stock firmware, whatever the radio does not advertise.
- Randomness comes only from a host hook backed by a hardware TRNG or the operating system's CSPRNG, never MeshCore's mesh PRNG.
- Firmware state is static. Only invite parsing and RaptorQ allocate, on demand from the firmware heap within a budget set from measured free heap; a block that does not fit is left to the app. nRF52840 radios decode no RaptorQ in version 1. Panics abort and reboot.
- Errors are negative codes in C and exceptions in Dart and JavaScript; logs go through the `log` crate to a host callback and never carry keys or plaintext.
- The C ABI has its own major and minor version, additive within a major, and stays at major 0 until the first firmware release.

## Consequences

- Firmware, app and browser run the same code paths; only the mapping crates differ.
- The C ABI stays small and stable because commands and events are bytes, at the cost of decoding them only in Rust.
- The ESP32-S3 RaptorQ limit (K <= 32) is provisional until measured on the bench with BLE and WiFi active.
- If flutter_rust_bridge's web target cannot be hosted, the app's web build uses `meshkeep-wasm` instead.
