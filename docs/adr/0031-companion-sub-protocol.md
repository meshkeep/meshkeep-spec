# 0031. The app talks to Meshkeep firmware through one companion sub-protocol

- Status: Proposed
- Date: 2026-12-08

## Context

A radio running Meshkeep firmware runs the outbox and member sync itself ([ADR 0007](0007-firmware-fork-policy.md)). The app must join it to channels, submit messages, set its clock and follow what it does, including while the app was away. Stock apps must keep working with Meshkeep radios, the app must keep working with stock radios, and the fork must merge upstream releases easily. The stock companion protocol has no binary extension mechanism and limits frames to 176 bytes; core commands and events run to 1024 bytes ([firmware facts](../firmware-facts.md#companion-protocol-codes)).

## Decision

As specified in [companion protocol](../companion-protocol.md):

- One command code, one response code and one push code that upstream does not use (0xD0, 0x50, 0xD0, Proposed), with Meshkeep operations behind them. They work without upstream's agreement; asking upstream to reserve them is deferred by the owner's decision.
- The app detects Meshkeep firmware with a `HELLO` op; a stock radio's "unsupported command" error means stock. Pushes go only to the client that asked in its current session; a session ends at disconnect or at a stock handshake command, and the app starts a new one after every handshake command it sends. Frames fit the negotiated BLE MTU, which the app checks: at most 173 bytes, smaller fragments down to a 64-byte frame, else the stock path.
- Core commands and events cross unchanged as opaque bytes, chunked across frames. The core journals every core event through two files the firmware provides, CRC-checked and synced before it is pushed or the next core record is written, with a sequence number; the app reads from its cursor on reconnect, and asks the core to report current state when the journal cannot serve the cursor. Recovery that drops anything starts a new journal, so a sequence number is never reused.
- A Meshkeep wall clock, set by the app in either direction, feeds the core's validity checks without moving MeshCore's RTC backwards.
- `Send` carries a client reference made from a random per-install ID and a counter; the core queues a reference once, and the app resends only to the radio it first used. A message stays with the side that queued it, so switching radios never sends one twice automatically.

## Consequences

- The fork needs no upstream file change for the companion: `meshkeep/companion/main.cpp` is a marked copy of upstream's, each interface is registered through a tap and the mesh object is `MkCompanionMesh`.
- Firmware needs no knowledge of command or event contents, so new core features need no protocol change.
- The journal costs flash (32 to 64 KB) and one synced write per event; a journal write fault stops the radio's Meshkeep transmissions until it clears.
- An app older than the radio's event encoding cannot use the radio's capabilities and falls back to the stock path until updated.
- Until upstream reserves the values, a later upstream command on 0xD0 would be run by the probe on a newer stock radio; each upstream merge checks the code tables, and if upstream assigns a value the fork moves and the protocol version goes up.
