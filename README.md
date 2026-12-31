<img src="docs/brand/wordmark.svg" alt="Meshkeep" height="40">

# Meshkeep

Leave a short report at a named radio depot. Check that the depot has agreed to keep the complete report through the required time. Switch off. Another member visits the same depot later and retrieves it.

This is the next experiment. The earlier event trial's **Stored** indication cannot establish that promise. There is no release of the new service yet.

- [Service contract and acceptance cases](handover/README.md)
- [Decision and scope](docs/adr/0040-local-handover.md)
- [Implementation and validation queue](https://github.com/meshkeep/meshkeep-spec/issues/380)
- [Project website](https://meshkeep.github.io/) and [published simulations](https://meshkeep.github.io/status.html)

## Earlier event trial

[Design record](docs/README.md) · [Trial guides](https://meshkeep.github.io/guides/) · [Earlier queue](https://github.com/meshkeep/meshkeep-spec/issues/362)

Keep these sources for comparison and existing trial users. The first reference build will use Linux hosts and stock MeshCore companions with ordinary repeaters. Existing Meshkeep formats and applications can change.

## Parts

| Repository | Role | State |
|---|---|---|
| meshkeep-spec | Architecture, decisions, wire format | This repo |
| [meshkeep-core](https://github.com/meshkeep/meshkeep-core) | Protocol library and host depot (`mkhost`) | In progress |
| [meshkeep-app](https://github.com/meshkeep/meshkeep-app) | Phone and desktop app: a fork of [MeshCore Open](https://github.com/zjs81/meshcore-open) | Test builds |
| [meshkeep-firmware](https://github.com/meshkeep/meshkeep-firmware) | Companion and depot firmware: a fork of MeshCore | [Depot and companion pre-release](https://github.com/meshkeep/meshkeep-firmware/releases/tag/meshkeep-v0.2.2-upstream-1.19.0) |
| [meshkeep-proxy](https://github.com/meshkeep/meshkeep-proxy) | Always-on storing proxy and web client for a companion | Released |
| [meshkeep.github.io](https://github.com/meshkeep/meshkeep.github.io) | Website and guides | Live |

## Relationship to MeshCore

Meshkeep is an independent project built on the [meshcore-dev](https://github.com/meshcore-dev/MeshCore) firmware and protocol. It is not affiliated with, or endorsed by, the MeshCore team.

## Licence

[CC BY 4.0](LICENSE). Code in the other repositories carries its own licence.
