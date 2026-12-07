# 0021. How public repeaters help an event

- Status: Proposed
- Date: 2026-12-07

## Context

An event's own repeaters rarely cover every checkpoint. A checkpoint in a dip may reach net control only through a public repeater on a hill. Public repeaters belong to other people, run stock firmware, and owe the event nothing. They should be able to help without being trusted and without any change, and their owners should be able to help more for a day if they choose.

## Decision

**Securely.** A public repeater carries only ciphertext it cannot read. It cannot get anything stored, because depots admit only packets with a valid admission trailer ([ADR 0016](0016-keyed-admission.md)). It cannot forge depot traffic, which is MACed under per-depot link keys. At worst it drops, delays or replays packets: drops and delays show up as messages not yet Stored and are retried along another path ([ADR 0017](0017-delivery-guarantee-v2.md)); replays are caught by announcement counters and the depot's replay cache.

**Usefully, with no change on the owner's part.** Stock repeaters forward any packet sent along a path through them, whatever its type and whatever region it belongs to (`Mesh.cpp` L78-110; region checks apply to floods only). So checks, fetches, announcements and resends to a depot can all go through a public repeater once a station has a path through it. A station learns such a path in three ways, none of which needs a flood:

1. **Provisioned area paths.** The event plan names the public repeaters that cover awkward spots. The organiser provisions paths through them on the depot, which announces along them at its idle rate. The public repeater transmits the last hop; a station in the dip hears it, and the via path reversed is its path to the depot.
2. **Flood arrival paths.** When a station's flood reaches the depot through a public repeater (unscoped, or scoped with the owner opted in), the depot announces back along the reverse of the arrival path, through the same repeater. This is Meshkeep's own form of MeshCore's path return, where a flood's destination sends the flood's path back (`Mesh.cpp` L173-177).
3. **Overheard link packets.** Any announcement or reply passing through the public repeater teaches a path to anyone who hears it.

Upstream's own path discovery (`CMD_SEND_PATH_DISCOVERY_REQ`, `companion_radio/MyMesh.cpp` L1642) is not used: it floods a request to a known contact and needs the answer encrypted to that contact, and depots have no MeshCore identity.

**Usefully, for the day, if the owner opts in.** The owner adds the event's region with one command on the repeater's command line:

```
region put #event-name
```

From then on the repeater forwards the event's scoped floods, which other public repeaters still drop, so the event's traffic uses that site without spreading further. Without `region save` the change is not written to flash, so it lasts until the repeater restarts. To end it at once:

```
region remove #event-name
```

(`CommonCLI.cpp` L994-1017; a new region allows floods, L1003; regions load from flash at boot, `simple_repeater/MyMesh.cpp` L1088.) Region names are at most 30 characters. The invite carries the region name, so organisers give owners the exact string.

**Region names are routing scope, not security.** The region key is SHA-256 of the name, so anyone who knows the name can send floods in that region. Keeping event traffic in the region keeps it local; it does not keep anyone out. Confidentiality and admission come from the channel secret and the depot key.

## Consequences

- An event plan lists the public repeaters that help, their 2-byte path hashes, and which owners have agreed to opt in.
- Organisers ask owners first, and tell them how to remove the region afterwards.
- Needs bench tests 8 and 9 in [open questions](../open-questions.md) before acceptance.
