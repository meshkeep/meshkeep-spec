# 0007. Firmware: stock works, the fork stays compatible

- Status: Accepted
- Date: 2026-12-07

## Context

Most users will run stock companion firmware. Some features (an outbox that runs without the phone, unlinkable requests, a web interface, depot storage) need firmware changes. A fork that drifts from upstream would split the network.

## Decision

- Every Meshkeep feature works with stock companion firmware, at reduced convenience. The app holds the outbox and runs sync while connected.
- The Meshkeep firmware is a fork of [meshcore-dev/MeshCore](https://github.com/meshcore-dev/MeshCore). It tracks upstream releases: each release is merged in, and the result is tested against stock repeaters and companions before ours ships.
- On-air formats never diverge from upstream. Meshkeep additions live inside standard packet types.
- Fixes that upstream would want are offered upstream.
- meshcore.co.uk and its derived software are not used.

## Consequences

- Ongoing merge work with each upstream release.
- A compatibility test (stock repeaters, stock companion, our build) gates every release.
