# 0009. Keeping traffic local

- Status: Proposed
- Date: 2026-12-07

## Context

A message for a charity walk has no business crossing the country. MeshCore floods go as far as hop limits allow (default 64 hops). Regions can stop them, but only on repeaters configured for the region, and they are optional on the UK network. The event's own repeaters are under the organiser's control ([ADR 0020](0020-event-organisers.md)).

## Decision

Use these tools, in this order:

1. **One flood per message, scoped to the event region where there is one.** Optional: an organiser who controls the event repeaters can configure a hashtag region on them and name it in the invite; the app then sends every flood scoped to it, and repeaters without the region drop it, so the flood stays on the event's repeaters. Public repeaters are never asked to carry the region; they relay only path-routed traffic ([ADR 0021](0021-public-repeaters.md)). Meshkeep works without a region, on stock repeaters with no configuration ([ADR 0002](0002-ride-the-existing-network.md)); its floods then reach public repeaters across a wide area ([airtime](../airtime.md#without-a-region)).
2. **Known paths** for everything else: announcements, checks, resends, fetches and pushes. A message is never flooded twice ([ADR 0017](0017-delivery-guarantee-v2.md)).
3. **Targeted local broadcast.** A packet sent along a path that ends at a chosen repeater is transmitted once by that repeater, and every radio in earshot receives it. Stock repeaters already behave this way. Depots announce and push this way.
4. **2-byte path hashes.** The app writes `path_len` with 2-byte hashes on every packet it builds (0x40 on a flood), so repeaters append 2-byte hashes and a path names one repeater, not every namesake within earshot. The companion's own path hash setting does not reach raw sends. 1-byte hashes are ambiguous on a network of hundreds of repeaters.

Repeaters drop any packet they saw among their last 160. Meshkeep never relies on that table either way: resends carry a new attempt byte and every push symbol is distinct.

## Consequences

- An event needs a short plan: which repeaters cover the route, their path hashes, the region name if any, and where the depots sit. The plan's repeater paths are provisioned on the depot as area paths.
- Repeaters older than 1.10 forward scoped floods anyway (reported by operators), so a region reduces spread but may not end it.
- Needs bench tests before acceptance (see [open questions](../open-questions.md)).
