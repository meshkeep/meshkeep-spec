# 0025. The app is a fork of MeshCore Open

- Status: Accepted
- Date: 2026-12-07

## Context

The app must be a full MeshCore client as well as the Meshkeep client ([ADR 0023](0023-app-is-a-meshcore-client.md)), on phones, desktops and the web. The official meshcore.io app is closed source and cannot be forked. [MeshCore Open](https://github.com/zjs81/meshcore-open) is an MIT-licensed Flutter client for Android, iOS, Linux, Windows and macOS, with a web client that reaches the radio over Web Bluetooth or Web Serial. It is actively maintained.

## Decision

meshkeep-app is a fork of MeshCore Open, run like the firmware fork ([ADR 0007](0007-firmware-fork-policy.md)):

- Track upstream releases and merge each one in, tested before ours ships.
- Ordinary MeshCore channels and direct messages stay exactly as upstream has them.
- Meshkeep channels are added on top, using the Rust protocol core ([ADR 0015](0015-rust-core.md)) through a Flutter-Rust bridge: native libraries on Android, iOS and desktop, WebAssembly in the web client.
- Fixes that upstream would want are offered upstream.

## Consequences

- Every platform MeshCore Open supports comes with the fork, including the browser client.
- Ongoing merge work with each upstream release; Meshkeep code should touch upstream files as little as possible.
- The Rust core needs builds for each Flutter target, including WebAssembly.
- iOS builds need a macOS CI runner, and distribution needs an Apple developer account.
- MIT terms: the fork keeps upstream's copyright and licence notices.
