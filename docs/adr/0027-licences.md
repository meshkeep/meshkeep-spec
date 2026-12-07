# 0027. Licences

- Status: Accepted
- Date: 2026-12-07

## Context

New repos need a licence before code is written ([#18](https://github.com/meshkeep/meshkeep-spec/issues/18)). meshcore-dev/MeshCore and zjs81/meshcore-open are MIT. The core is linked into the firmware, bridged into the app and served to browsers as WebAssembly. meshkeep-proxy is AGPL-3.0-or-later and its only author is the owner. The `raptorq` crate is Apache-2.0.

## Decision

- meshkeep-core is MIT. The forks, meshkeep-firmware and meshkeep-app, keep upstream's MIT. Any other new Meshkeep code repo is MIT too.
- meshkeep-proxy keeps AGPL-3.0-or-later.
- The spec stays CC BY 4.0.
- The owner, as sole author of meshkeep-proxy, may copy its code into the MIT repos under MIT. Code from anyone else is copied only under a licence that allows it.

## Consequences

- One permissive licence across core, firmware and app: no copyleft question when the core is linked or bridged, and upstream changes can flow back.
- Binaries that include `raptorq` carry its Apache-2.0 notice.
- A PR that copies proxy code says so.
