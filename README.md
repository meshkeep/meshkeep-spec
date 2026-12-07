# Meshkeep

Website: https://meshkeep.github.io

Messages that arrive. Meshkeep adds guaranteed delivery to MeshCore private channels, running over the existing UK MeshCore network. Message content is as confidential as on a MeshCore private channel; the few things Meshkeep exposes beyond that are listed in [the architecture](docs/architecture.md#privacy).

It is for event organisers: a RAYNET group or similar marshalling a walk or run, with net control, checkpoint marshals and sweep vehicles, typically 5 to 20 stations on kit and channels the organiser provisions. Walkers and runners are not members.

This repository holds the architecture and the decisions behind it. There is no code here yet.

## What it promises

No mesh can deliver to a radio that never comes back into range. Meshkeep promises that a message is never lost silently:

- It is either still in the sender's outbox, or a depot has confirmed it holds it, and the sender keeps a copy in case that depot is lost.
- Every member checks with the depots when it reconnects, can tell when it has missed a message, and can fetch it.
- Nothing is dropped as a duplicate unless it is one, and each sender's messages appear in order.
- Each message is flooded once. Everything else goes along known paths, as a courtesy to the shared network. About 50 full messages an hour keeps an event's busiest repeater under 10% of its hour ([airtime](docs/airtime.md)).

## How it fits together

- **Stock repeaters, unchanged.** Meshkeep traffic looks like ordinary MeshCore channel traffic, so the existing network carries it. Public repeaters can help an event without seeing anything, and owners can opt in for the day with one command.
- **Depots.** Small LoRa boards (ESP32 or nRF52) that keep an encrypted copy of channel traffic they cannot read, and hand it back to members who missed it. They store only traffic carrying the channel's admission tag.
- **Invites.** The organiser hands out a QR code before the event. Whoever holds it is inside.
- **Companions.** Stock companion firmware works. A Meshkeep firmware build adds an outbox and sync that run on the radio without a phone, and stays compatible with the main network.
- **App.** Also an ordinary MeshCore client for public channels and direct messages, best effort. On Meshkeep channels it shows each message's state honestly: queued, sent, waiting for a depot, stored.

Start with [the architecture](docs/architecture.md), then the [decision records](docs/adr/), [state machines](docs/state-machines.md), [airtime](docs/airtime.md) and [roadmap](docs/roadmap.md).

## Parts

| Repository | Role | State |
|---|---|---|
| meshkeep-spec | Architecture, decisions, wire format | This repo |
| [meshkeep-proxy](https://github.com/meshkeep/meshkeep-proxy) | Always-on storing proxy and web client for a companion | Released |
| meshkeep-depot | Depot firmware | Planned |
| meshkeep-firmware | Companion and repeater firmware, tracking upstream | Planned |
| meshkeep-app | Phone, desktop and web app: a fork of [MeshCore Open](https://github.com/zjs81/meshcore-open) | Planned |

## Status

Outline, revised after the [2026-12-07 architecture review](docs/reviews/2026-12-07-architecture-review.md). Version 1 covers private channels only ([ADR 0018](docs/adr/0018-version-1-scope.md)). Decisions marked Proposed are open to change after bench tests.

## Relationship to MeshCore

Meshkeep is an independent project built on the [meshcore-dev](https://github.com/meshcore-dev/MeshCore) firmware and protocol. It is not affiliated with, or endorsed by, the MeshCore team.

## Licence

[CC BY 4.0](LICENSE). Code in the other repositories carries its own licence.
