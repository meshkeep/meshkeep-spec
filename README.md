# Meshkeep

Messages that arrive. Meshkeep adds guaranteed delivery to MeshCore private channels, running over the existing UK MeshCore network, with the same privacy as a private channel.

This repository holds the architecture and the decisions behind it. There is no code here yet.

## What it promises

No mesh can deliver to a radio that never comes back into range. Meshkeep promises that a message is never lost silently:

- It is either still in the sender's outbox being retried, or a depot has confirmed it holds it.
- Every member can tell when they have missed a message and fetch it.
- Duplicates are shown once, and each sender's messages appear in order.

## How it fits together

- **Stock repeaters, unchanged.** Meshkeep traffic looks like ordinary MeshCore channel traffic, so the existing network carries it.
- **Depots.** Small LoRa boards (ESP32 or nRF52) that keep an encrypted copy of channel traffic they cannot read, and hand it back to members who missed it.
- **Companions.** Stock companion firmware works. A Meshkeep firmware build adds an outbox and sync that run on the radio without a phone, and stays compatible with the main network.
- **App.** Shows each message's state honestly: queued, sent, stored, seen.

Start with [the architecture](docs/architecture.md), then the [decision records](docs/adr/).

## Parts

| Repository | Role | State |
|---|---|---|
| meshkeep-spec | Architecture, decisions, wire format | This repo |
| [meshkeep-proxy](https://github.com/meshkeep/meshkeep-proxy) | Always-on storing proxy and web client for a companion | Released |
| meshkeep-depot | Depot firmware | Planned |
| meshkeep-firmware | Companion and repeater firmware, tracking upstream | Planned |
| meshkeep-app | Phone and web app | Planned |

## Status

Outline. Decisions marked Proposed are open to change after bench tests.

## Relationship to MeshCore

Meshkeep is an independent project built on the [meshcore-dev](https://github.com/meshcore-dev/MeshCore) firmware and protocol. It is not affiliated with, or endorsed by, the MeshCore team.

## Licence

[CC BY 4.0](LICENSE). Code in the other repositories carries its own licence.
