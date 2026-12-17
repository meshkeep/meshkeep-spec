# 0006. Depot announcements double as receipts and gap detection

- Status: Proposed
- Date: 2026-12-07

## Context

A blind depot cannot send a channel message, so it cannot reply inside the channel. A per-message receipt to the sender would also reveal who sent what.

## Decision

Depots announce what they hold. An announcement carries the depot's store epoch, send counter and running time, the 4-byte prefixes of recently stored packet hashes, how many packets it holds, the age of the oldest, its newest arrival index, a fingerprint of its set, and the path it was sent along so hearers can reach the depot. It is encrypted and carries an 8-byte MAC under the depot's link key ([ADR 0016](0016-keyed-admission.md)).

Members trust only depots pinned in the invite. An announcement from a pinned depot, in an epoch the member has confirmed and with a counter above the last it accepted, marks a message Stored, recorded against that depot and epoch. An announcement from an unfamiliar epoch is never acted on directly: it could be a recorded old one. The member confirms the epoch with a request under a fresh tag.

Depots announce only after the packet is safely written. They send one shortly after new traffic (batched, each prefix twice), and otherwise at a low rate. They announce zero-hop, and along the reverse of the path each stored flood arrived by, so the sender hears it wherever it is. Each depot announces on its own timers, whatever other depots of the channel announce: a depot holds only its own link keys, so it cannot authenticate another depot's announcement.

## Consequences

- One packet serves every sender and receiver nearby, and links no sender to a message.
- An announcement costs about 0.5 to 0.65 s, against about 0.9 s with a signature.
- Ordering uses the depot's epoch and counter, not its clock; depots need no time.
- Stock companions pass raw packets to the app only while connected. A member who was away catches up by listing each depot on reconnect.
- Any member could forge an announcement. Members are provisioned ([ADR 0020](0020-event-organisers.md)).
- Adding or retiring a depot means a new invite version.
