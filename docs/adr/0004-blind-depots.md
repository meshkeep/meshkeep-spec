# 0004. Depots store what they cannot read

- Status: Accepted; to be superseded by [0016](0016-keyed-admission.md) (Proposed)
- Date: 2026-12-07

## Context

Store-and-forward nodes could either hold the channel key (simple, can index by sender) or hold only ciphertext. A depot is a box on a hill. It can be stolen.

## Decision

Depots never hold channel keys. They store the encrypted group datagram exactly as heard, keyed by its MeshCore packet hash (SHA-256 of payload type and payload), indexed by the 1-byte channel hash and time of arrival.

Members find gaps by comparing the depot's list of hashes with what they hold, and by sequence numbers inside the decrypted messages.

## Consequences

- A depot learns what any repeater learns: traffic volume and timing per channel hash. Privacy matches a MeshCore private channel.
- A stolen depot exposes nothing readable.
- Channels sharing a 1-byte hash are stored together. Members fetch a little traffic they cannot decrypt and drop it. Acceptable on a small mesh.
- Stock anonymous requests carry the node's own key. The app avoids this by building the request with a fresh key and sending it as a raw packet ([ADR 0014](0014-prototype-on-stock-companions.md)).
