# 0009. Keeping traffic local

- Status: Proposed
- Date: 2026-12-07

## Context

A message for a charity walk has no business crossing the country. MeshCore floods go as far as hop limits allow. Regions can stop them, but only on repeaters configured for the region, and they are optional on the UK network.

## Decision

Use three tools, in this order of preference:

1. **Known paths** for everything except an original send: fetches, repairs, announcements.
2. **Targeted local broadcast.** A packet sent along a path that ends at a chosen repeater is transmitted once by that repeater, and every radio in earshot receives it. Stock repeaters already behave this way. For an event, the depot pushes through the repeaters along the route, and walkers send to the depot through the event repeater they heard most recently.
3. **Regions**, where the local network uses them. The app follows the companion's default region. Meshkeep works without regions.

Repeaters drop any packet they saw among their last 160. Pushing the same packet through two neighbouring repeaters is therefore blocked; RaptorQ-coded pushes avoid this because every coded packet is new ([ADR 0010](0010-raptorq.md)).

## Consequences

- An event needs a short plan: which repeaters cover the route, and their path hashes.
- Original sends at an event can still flood. Where that matters, members send to the depot along a path instead, and rely on its push for live delivery.
- Needs a bench test before acceptance (see [open questions](../open-questions.md)).
