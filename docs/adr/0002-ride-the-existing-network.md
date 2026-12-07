# 0002. Ride the existing UK MeshCore network

- Status: Accepted
- Date: 2026-12-07

## Context

The UK MeshCore network already has wide repeater coverage on the UK/EU Narrow preset. A design that needs new repeaters, or changes to existing ones, would start with no coverage.

## Decision

Meshkeep works over stock repeaters with no configuration changes. Every packet Meshkeep sends is one that stock repeaters already handle:

- original messages as group datagrams (`GRP_DATA`), which repeaters flood;
- everything else along known paths, which repeaters forward whatever the payload type.

Meshkeep never relies on flooding raw or new payload types, which repeaters drop. See [firmware facts](../firmware-facts.md).

## Consequences

- Coverage from day one.
- Floods behave as the local network allows: if operators limit hop counts or require regions, Meshkeep floods are limited the same way.
- Our own repeater firmware, if any, may add features, but nothing may depend on them.
