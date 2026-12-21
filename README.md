<img src="docs/brand/wordmark.svg" alt="Meshkeep" height="40">

# Meshkeep

Meshkeep adds guaranteed delivery to MeshCore private channels for event organisers. Guides for organisers and members: https://meshkeep.github.io/guides/. Design: https://github.com/meshkeep/meshkeep-spec.

This repo holds the design; code is in the repos below. Website: https://meshkeep.github.io.

Meshkeep runs over the existing UK MeshCore network. Message content is as confidential as on a MeshCore private channel; the few things Meshkeep exposes beyond that are listed in [the architecture](docs/architecture.md#privacy).

It is for event organisers: a RAYNET group or similar marshalling a walk or run, with net control, checkpoint marshals and sweep vehicles, typically 5 to 20 stations on kit and channels the organiser provisions. Walkers and runners are not members.

## What it promises

No mesh can deliver to a radio that never comes back into range. The [delivery guarantee](docs/adr/0017-delivery-guarantee-v2.md) covers Meshkeep private channels within depot retention. Stored means a depot holds the message. It does not confirm that a member read it.

- A message stays in the sender's outbox until a depot confirms it holds a copy or the sender discards it. The outbox can [retire its oldest Stored copy](docs/adr/0037-outbox-room-and-the-not-storing-mark.md) to make room.
- Every member checks with the depots when it reconnects, can tell when it has missed a message, and can fetch it.
- Nothing is dropped as a duplicate unless it is one, and each sender's messages appear in order.
- A sender normally floods a message once. After a restart it may repeat an unconfirmed flood once. Checks and repairs use known paths or zero-hop transmissions.

## How it fits together

- **Stock repeaters, unchanged.** Meshkeep traffic looks like ordinary MeshCore channel traffic, so the existing network carries it. Public repeaters can relay path-routed traffic without reading the message. An event region limits floods to repeaters configured for it, except on older firmware that ignores regions. Without a region, public repeaters may carry the flood too.
- **Depots.** Small LoRa boards (ESP32 or nRF52) that keep an encrypted copy of channel traffic they cannot read, and hand it back to members who missed it. They store only traffic carrying the channel's admission trailer. Pre-release depot images are available for ESP32 boards.
- **Invites.** The organiser hands out a QR code before the event. Whoever holds it is inside.
- **Companions.** With stock firmware the app runs the outbox and sync. Optional Meshkeep companion firmware runs both on the radio even while the phone is disconnected.
- **App.** Also an ordinary MeshCore client for public channels and direct messages, best effort. On Meshkeep channels it shows each message's state honestly: queued, sent, waiting for a depot, stored.

Start at [docs/README.md](docs/README.md).

## Parts

| Repository | Role | State |
|---|---|---|
| meshkeep-spec | Architecture, decisions, wire format | This repo |
| [meshkeep-core](https://github.com/meshkeep/meshkeep-core) | Protocol library and host depot (`mkhost`) | In progress |
| [meshkeep-app](https://github.com/meshkeep/meshkeep-app) | Phone and desktop app: a fork of [MeshCore Open](https://github.com/zjs81/meshcore-open) | Test builds |
| [meshkeep-firmware](https://github.com/meshkeep/meshkeep-firmware) | Companion and depot firmware: a fork of MeshCore | [Depot and companion pre-release](https://github.com/meshkeep/meshkeep-firmware/releases/tag/meshkeep-v0.2.2-upstream-1.19.0) |
| [meshkeep-proxy](https://github.com/meshkeep/meshkeep-proxy) | Always-on storing proxy and web client for a companion | Released |
| [meshkeep.github.io](https://github.com/meshkeep/meshkeep.github.io) | Website and guides | Live |

## Status

Design complete for version 1, which covers private channels only ([ADR 0018](docs/adr/0018-version-1-scope.md)). ESP-NOW close-range sync is deferred past version 1 ([roadmap](docs/roadmap.md)). Bench tests and a host simulation still set some values; [open questions](docs/open-questions.md) lists them.

## Relationship to MeshCore

Meshkeep is an independent project built on the [meshcore-dev](https://github.com/meshcore-dev/MeshCore) firmware and protocol. It is not affiliated with, or endorsed by, the MeshCore team.

## Licence

[CC BY 4.0](LICENSE). Code in the other repositories carries its own licence.
