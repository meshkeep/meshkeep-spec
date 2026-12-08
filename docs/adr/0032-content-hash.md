# 0032. Packets are named by content, without the outer MAC

- Status: Proposed
- Date: 2026-12-08
- Amends: [0016](0016-keyed-admission.md)

## Context

ADR 0016 has depots store each channel packet exactly as heard, keyed by its MeshCore packet hash, and admit it if its trailer verifies. The trailer covers the channel hash and the outer ciphertext. It cannot cover the 2-byte outer MAC: stock receivers compute that MAC over the whole ciphertext, trailer included, so the two would each cover the other. A depot holds no channel key, so it cannot check the MAC either.

The MeshCore packet hash covers the MAC bytes. So an outsider who overhears one genuine packet can change them and get up to 65,535 copies admitted, each with its own hash: each stored, each announced, along an arrival path the outsider chooses. That fills stores, evicts real traffic and turns a depot into an amplifier, with no key ([issue 132](https://github.com/meshkeep/meshkeep-spec/issues/132)). "Junk cannot enter a depot" did not hold.

The MAC is a function of K, C and T. For members it carries nothing the 16-byte trailer under K_depot does not already prove.

## Decision

Meshkeep names a packet by its **content hash**: MeshCore's packet hash computed over the payload with the MAC field set to zero (the canonical form). Prefixes in announcements, lists, gets and batches, the 8-byte hashes in checks, fingerprints, outbox custody records and the depot's storage key are all content hashes.

A depot zeroes the MAC field before it hashes, stores, replays or encodes a packet. It keeps one record per content, and ignores any later copy of content it holds, whatever its MAC bytes or path.

A member verifies a packet from a depot or from the air by content hash, trailer and inner tag, and computes the outer MAC from K when it needs the MeshCore packet.

Nothing changes on air: the flooded packet, the trailer and every link packet layout are as before. Layouts and rules are in the [wire format](../wire-format.md#4-packet-identity) and the [state machines](../state-machines.md#store).

## Consequences

- A copy with altered MAC bytes that reaches a depot first leaves the depot holding exactly what the genuine packet would have left, under the same hash. The message is not lost and the sender's Stored mark is true. The genuine copy is then a duplicate.
- An outsider can add nothing to a store and cause no announcement beyond those a member's own packet causes. The claims of ADR 0016 hold again.
- One residual: an outsider who is first with a member's packet chooses its arrival path, so the depot's routed announcement goes there and not towards the sender. The sender still learns of custody from the zero-hop announcement or its first check. Once per genuine packet, no amplification.
- Replaying a genuine packet a depot no longer holds (evicted, or after a new epoch) stores it again, as before. Members drop it as a duplicate message. This record does not change that.
- The stored payload is no longer byte for byte what was heard, and a hash seen in a MeshCore tool's log is not the hash Meshkeep uses. Implementations need both: the MeshCore hash only for what repeaters do.
- Two depots that first heard different copies of a packet hold identical records and equal fingerprints.
- Push batches work whichever copy a listener heard, since source symbols are built from the canonical form.
- meshkeep-core changes: the packet hash helper, admission, replay verification, batch source symbols and the test vectors.
