# 0031. The app talks to Meshkeep firmware through one companion sub-protocol

- Status: Proposed
- Date: 2026-12-08

## Context

A radio running Meshkeep firmware runs the outbox and member sync itself ([ADR 0007](0007-firmware-fork-policy.md)). The app must join it to channels, submit messages, set its clock and follow what it does, including while the app was away. Stock apps must keep working with Meshkeep radios, the app must keep working with stock radios, and the fork must merge upstream releases easily. The stock companion protocol has no binary extension mechanism and limits frames to 176 bytes; core commands and events run to 1024 bytes ([firmware facts](../firmware-facts.md#companion-protocol-codes)).

## Decision

As specified in [companion protocol](../companion-protocol.md):

- One command code, one response code and one push code that upstream does not use (0xD0, 0x50, 0xD0, Proposed), with Meshkeep operations behind them. Upstream is asked to reserve the three values.
- The app detects Meshkeep firmware with a `HELLO` op; a stock radio's "unsupported command" error means stock. Pushes start only once the app asks on the current connection, and stop at disconnect or at the next stock handshake.
- Core commands and events cross unchanged as opaque bytes, chunked across frames. The firmware journals every core event in flash with a sequence number; the app reads from its cursor on reconnect, and asks the core to report current state when the journal has moved past it.
- A Meshkeep wall clock, set by the app in either direction, feeds the core's validity checks without moving MeshCore's RTC backwards.
- A message stays with the side that queued it, so switching between a stock and a Meshkeep radio never sends one twice.

## Consequences

- The fork's change to upstream files is one dispatch branch for one command code and two session resets.
- Firmware needs no knowledge of command or event contents, so new core features need no protocol change.
- The journal costs flash (32 to 64 KB) and one write per event.
- An app older than the radio's event encoding cannot use the radio's capabilities and falls back to the stock path until updated.
- If upstream assigns the values first, the fork moves and the protocol version goes up.
