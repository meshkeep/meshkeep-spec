# Open questions and bench tests

To settle before the wire format is fixed. Bench: one Heltec V3 companion on stock 1.18, two stock repeaters, one depot prototype.

## Bench tests

1. **Region tagging on channel data.** Set a scope on the companion, send `GRP_DATA`; confirm a repeater with the region forwards it and one without drops it.
2. **Targeted local broadcast.** Send along a path ending at repeater B; confirm radios near B receive it and radios only near A do not.
3. **Duplicate suppression.** Push the same packet through A then B; confirm B drops it if it heard A. Then confirm RaptorQ symbols (all distinct) pass both.
4. **Stock companion delivery.** Confirm `GRP_DATA` with a Meshkeep `data_type` reaches the app, both live and from the offline queue, and that raw packets reach a connected app.
5. **Airtime.** Measure a full Meshkeep packet and an announcement on the UK preset.

## Questions

- Which `data_type` value to use, and whether upstream will register it.
- Announcement rate limits per depot, and how depots in the same area share the load.
- Retention defaults and storage limits per board.
- Sender authentication: a per-session signed key, or accept channel-member impersonation as MeshCore does today.
- Set reconciliation between depots: range-based fingerprints, sized for 165-byte packets.
- Which UK operators use regions, and which hop limits apply.
