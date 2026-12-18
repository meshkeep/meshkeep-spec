<img src="docs/brand/wordmark.svg" alt="Meshkeep" height="40">

# Meshkeep

Meshkeep adds guaranteed delivery to MeshCore private channels for event organisers. Guides for organisers and members: https://meshkeep.github.io/guides/. Design: https://github.com/meshkeep/meshkeep-spec.

This repo holds the design; code is in the repos below. Website: https://meshkeep.github.io.

Meshkeep runs over the existing UK MeshCore network. Message content is as confidential as on a MeshCore private channel; the few things Meshkeep exposes beyond that are listed in [the architecture](docs/architecture.md#privacy).

It is for event organisers: a RAYNET group or similar marshalling a walk or run, with net control, checkpoint marshals and sweep vehicles, typically 5 to 20 stations on kit and channels the organiser provisions. Walkers and runners are not members.

## What it promises

No mesh can deliver to a radio that never comes back into range. Meshkeep promises that a message is never lost silently:

- It is either still in the sender's outbox, or a depot has confirmed it holds it, and the sender keeps a copy in case that depot is lost.
- Every member checks with the depots when it reconnects, can tell when it has missed a message, and can fetch it.
- Nothing is dropped as a duplicate unless it is one, and each sender's messages appear in order.
- Each message is flooded once. Everything else goes along known paths, as a courtesy to the shared network.

## How it fits together

- **Stock repeaters, unchanged.** Meshkeep traffic looks like ordinary MeshCore channel traffic, so the existing network carries it. Public repeaters relay an event's path-routed traffic without seeing anything and without any change by their owners; event floods stay on the organiser's own repeaters.
- **Depots.** Small LoRa boards (ESP32 or nRF52) that keep an encrypted copy of channel traffic they cannot read, and hand it back to members who missed it. They store only traffic carrying the channel's admission trailer. Depot firmware 0.1.0 is released for ESP32 boards.
- **Invites.** The organiser hands out a QR code before the event. Whoever holds it is inside.
- **Companions.** Stock companion firmware works. Meshkeep companion firmware, in progress and not yet released, will add an outbox and sync that run on the radio without a phone, and will stay compatible with the main network.
- **App.** Also an ordinary MeshCore client for public channels and direct messages, best effort. On Meshkeep channels it shows each message's state honestly: queued, sent, waiting for a depot, stored.

Start at [docs/README.md](docs/README.md).

## Parts

| Repository | Role | State |
|---|---|---|
| meshkeep-spec | Architecture, decisions, wire format | This repo |
| [meshkeep-core](https://github.com/meshkeep/meshkeep-core) | Protocol library and host depot (`mkhost`) | In progress |
| [meshkeep-app](https://github.com/meshkeep/meshkeep-app) | Phone and desktop app: a fork of [MeshCore Open](https://github.com/zjs81/meshcore-open) | Test builds |
| [meshkeep-firmware](https://github.com/meshkeep/meshkeep-firmware) | Companion and depot firmware: a fork of MeshCore | Depot firmware 0.1.0 released; companion firmware in progress |
| [meshkeep-proxy](https://github.com/meshkeep/meshkeep-proxy) | Always-on storing proxy and web client for a companion | Released |
| [meshkeep.github.io](https://github.com/meshkeep/meshkeep.github.io) | Website and guides | Live |

## Status

Design complete for version 1, which covers private channels only ([ADR 0018](docs/adr/0018-version-1-scope.md)). ESP-NOW close-range sync is deferred past version 1 ([roadmap](docs/roadmap.md)). Bench tests and a host simulation still set some values; [open questions](docs/open-questions.md) lists them.

## Relationship to MeshCore

Meshkeep is an independent project built on the [meshcore-dev](https://github.com/meshcore-dev/MeshCore) firmware and protocol. It is not affiliated with, or endorsed by, the MeshCore team.

## Licence

[CC BY 4.0](LICENSE). Code in the other repositories carries its own licence.
