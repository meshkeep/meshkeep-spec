# 0006. Depot announcements double as receipts and gap detection

- Status: Proposed
- Date: 2026-12-07

## Context

A blind depot cannot send a channel message, so it cannot reply inside the channel. A per-message receipt to the sender would also reveal who sent what.

## Decision

Depots announce what they hold. An announcement lists, per channel hash, a count and the 4-byte prefixes of recently stored packet hashes. Depots send one shortly after new traffic arrives (batched), and otherwise at a low rate.

Announcements go as raw packets along known paths: zero-hop to neighbours, or through a chosen repeater to an area ([ADR 0009](0009-keeping-traffic-local.md)).

- A sender that sees its packet's prefix marks the message Stored.
- A member that sees a prefix it lacks fetches it.

## Consequences

- One packet serves every sender and receiver nearby, and links no sender to a message.
- Stock companions pass raw packets to the app only while connected. A member who was away catches up through a normal fetch when they reconnect.
- Members out of range of any announcement rely on sequence gaps and periodic fetches.
