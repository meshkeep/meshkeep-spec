# 0014. Prototype on stock companions with host software

- Status: Superseded by [0022](0022-firmware-first-demo.md) (build order; host software stays as bench tooling) and [0016](0016-keyed-admission.md) (request method)
- Date: 2026-12-07

## Context

Stock companion firmware 1.18 lets the connected app transmit any packet it builds, and reports every packet it receives. So host software attached to a stock companion can do everything a depot or an advanced client needs, without firmware changes. See [firmware facts](../firmware-facts.md).

## Decision

Build the first depot and client as host software in Rust, talking to stock companions over the companion protocol, reusing code from [meshkeep-proxy](https://github.com/meshkeep/meshkeep-proxy). Firmware work waits until the protocol has been proven on the bench.

The same route lets a stock companion's app make unlinkable depot requests: the app builds an anonymous request with a fresh key itself and sends it as a raw packet.

## Consequences

- The protocol can be tested end to end within weeks, on hardware people already own.
- The prototype depot needs a host (container or PC) while connected. That is fine for testing; production depots remain small boards ([ADR 0008](0008-depot-hardware.md)).
- Code written for the prototype is the reference implementation the firmware is checked against.
