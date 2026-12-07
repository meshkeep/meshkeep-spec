# 0021. How public repeaters help an event

- Status: Accepted; bench test 8 (a path through a public repeater) still to run
- Date: 2026-12-07

## Context

An event's own repeaters rarely cover every checkpoint. A checkpoint in a dip may reach net control only through a public repeater on a hill. Public repeaters belong to other people, run stock firmware, and owe the event nothing. Their owners will not realistically change their configuration for an event, so Meshkeep must get what help it can from them exactly as they are.

## Decision

**No change on the owner's part.** Meshkeep never asks a public repeater owner to do anything. There is no opt-in.

**Event floods stay on the organiser's repeaters.** Where the organiser sets an event region on its own repeaters, every Meshkeep flood is scoped to it, and public repeaters, which do not hold the region, drop it ([ADR 0009](0009-keeping-traffic-local.md)).

**Path-routed traffic uses public repeaters freely.** A stock repeater forwards any packet sent along a path through it, whatever its type and whatever regions it holds: region checks apply to floods only ([firmware facts](../firmware-facts.md#repeaters)). So checks, catch-up, announcements and resends to a depot go through a public repeater whenever that is a station's best route to the depot.

A station learns such a path only from depot announcements, the one link packet that carries the path it was sent along. It hears them in three ways, none of which needs a flood:

1. **Provisioned area paths.** The event plan names the public repeaters that cover awkward spots. The organiser provisions paths through them on the depot, which announces along them at its idle rate. The public repeater transmits the last hop; a station in the dip hears it, and the via path reversed is its path to the depot.
2. **Flood arrival paths.** When an unscoped flood reaches the depot through a public repeater, the depot announces back along the reverse of the arrival path, through the same repeater. This is Meshkeep's form of MeshCore's path return (`Mesh.cpp` L173-177).
3. **Announcements overheard at any hop.** A station near any repeater on an announcement's path hears that hop and takes the part of the via path already travelled, reversed, as its path to the depot.

Replies, statuses and pushes carry no path and teach nothing. A learned path is a candidate until a reply comes back along it: hearing a hilltop repeater does not mean the hilltop hears a low-power station in a dip, so a path that gets no reply is dropped after three tries ([state machines](../state-machines.md)).

Upstream path discovery (`CMD_SEND_PATH_DISCOVERY_REQ`) is not used: it floods a request to a known contact, and depots have no MeshCore identity.

**Securely.** A public repeater carries only ciphertext it cannot read. It cannot get anything stored, because depots admit only packets with a valid admission trailer ([ADR 0016](0016-keyed-admission.md)), and cannot forge depot traffic, which is MACed under per-depot link keys. At worst it drops, delays or replays packets: drops and delays show as messages not yet Stored and are retried along another path ([ADR 0017](0017-delivery-guarantee-v2.md)); replays are caught by announcement counters and the depot's replay cache.

## Consequences

- An event plan lists the public repeaters that help and their 2-byte path hashes. Organisers need nobody's permission to route through them, though telling local operators is courteous.
- A public repeater never carries an event flood while the event uses a region, so its share of event airtime is only the path-routed packets that cross it.
- Bench test 8 in [open questions](../open-questions.md) checks a path through a stock repeater, including the one-way case.
