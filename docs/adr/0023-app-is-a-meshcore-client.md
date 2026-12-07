# 0023. The app is also an ordinary MeshCore client

- Status: Accepted
- Date: 2026-12-07

## Context

Marshals will not carry two apps. Their radios also see ordinary MeshCore channels and direct messages, which they still want.

## Decision

The Meshkeep app is a normal MeshCore client as well: ordinary channels and direct messages work as in any MeshCore app, best effort as today. Meshkeep channels sit alongside them and get the delivery guarantee. Nothing the app does on an ordinary channel uses Meshkeep packets.

The two are kept visually distinct:

- Meshkeep channels are listed in their own group, headed by the event name from the invite.
- Each Meshkeep message shows its state (Queued, Sent, Waiting for a depot, No depot in reach, Stored, Expired) and the channel shows when it last checked with a depot.
- Ordinary channels and direct messages show only what MeshCore knows: sent, heard repeated, and for direct messages delivered. They never show Stored, and their compose field reads "Best effort".

## Consequences

- Version 1 scope ([ADR 0018](0018-version-1-scope.md)) is unchanged: the guarantee covers Meshkeep channels only. Meshkeep direct messages remain deferred.
- The app carries a full MeshCore client as well as the Meshkeep core.
