# 0022. The first demo runs on firmware

- Status: Accepted; build order superseded by [0029](0029-early-field-test.md)
- Date: 2026-12-07
- Supersedes: the build-order part of [0014](0014-prototype-on-stock-companions.md)

## Context

[ADR 0014](0014-prototype-on-stock-companions.md) has the first depot and client as host software on stock companions. The owner has decided the first demonstration to the marshalling group should use firmware: a laptop on a table is not what marshals will carry.

## Decision

Build in this order:

1. The protocol core in Rust and host tooling on stock companions, enough to run the bench tests and the host simulation.
2. Companion and depot firmware with the core linked in, and the app ([ADR 0025](0025-app-forks-meshcore-open.md)).
3. The demo to the marshalling group on that firmware, then a first event trial.

## Consequences

- Host software from ADR 0014 is bench and test tooling and the reference implementation; it is not what organisers see.
- Firmware work starts once the bench tests and the build spike pass, not after a host prototype has been trialled.
- The demo needs boards flashed with both builds and an app able to drive them.
