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

For stock nodes nothing changes on air: the flooded packet and the trailer are as before, and stock receivers and repeaters never see a canonical form. Link packet layouts and sizes are unchanged too, but their contents are not: prefixes, check hashes, fingerprints, replay bodies and push source symbols differ from those under ADR 0016. The link labels carry no version, so every Meshkeep member and depot must take this change together. That is acceptable now: the wire format is not frozen and no depot or member build is deployed. Layouts and rules are in the [wire format](../wire-format.md#4-packet-identity) and the [state machines](../state-machines.md#store).

## Consequences

- A copy with altered MAC bytes that reaches a depot first leaves the depot holding exactly what the genuine packet would have left, under the same hash. The message is not lost and the sender's Stored mark is true. The genuine copy is then a duplicate.
- An outsider can add nothing to a store and cause no announcement beyond those a member's own packet causes. The claims of ADR 0016 hold again.
- One residual, not new with this record: an outsider who is first with a member's packet chooses its arrival path, so the depot's routed announcement goes there and not towards the sender. The path is covered by nothing, so re-sending the genuine bytes first with another path always did this. The sender still learns of custody from the zero-hop announcement, its first check if it knows a path, or the next idle announcement along an area path. Once per genuine packet.
- Replaying a genuine packet a depot no longer holds (evicted, or after a new epoch) stores it again, as before. Members drop it as a duplicate message. This record does not change that.
- The depot store keeps format version 1 with the record's hash and payload redefined, since no log written under the old rule exists outside test benches. Such a log must be wiped, not reused: its hashes would read as "not held" for packets still on disk.
- The stored payload is no longer byte for byte what was heard, and a hash seen in a MeshCore tool's log is not the hash Meshkeep uses. Implementations need both: the MeshCore hash only for what repeaters do.
- Two depots that first heard different copies of a packet hold identical records and equal fingerprints.
- Push batches work whichever copy a listener heard, since source symbols are built from the canonical form.
- A member accepts a copy from a depot or from the air on its trailer and inner tag, and must not refuse it for its outer MAC.
- meshkeep-core changes on both sides: a content hash beside the MeshCore hash, depot admission, the member's packet opening and deduplication, attempt hashes and outbox custody, batch source symbols, and the test vectors.
