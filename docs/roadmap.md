# Roadmap

What version 1 leaves out ([ADR 0018](adr/0018-version-1-scope.md)), with the design worked out so far. Nothing here is committed. Each item needs its own decision record before it is built, and adding any of it to the wire format is a new inner version.

## In version 1

- Meshkeep private channels with the delivery guarantee, depots, area pushes and short RaptorQ-coded messages of up to 359 bytes.
- The app, a fork of MeshCore Open ([ADR 0025](adr/0025-app-forks-meshcore-open.md)), as an ordinary MeshCore client alongside them: public and private MeshCore channels and direct messages exactly as upstream has them, best effort, kept visually distinct from Meshkeep channels ([ADR 0023](adr/0023-app-is-a-meshcore-client.md)).

Everything below is deferred.

## Close-range sync (ESP-NOW)

Checkpoint sync, depot-to-depot sync and older history at a depot over ESP-NOW, with the design in [ADR 0011](adr/0011-esp-now.md) and [wire format section 10](wire-format.md#10-esp-now-sync). Deferred past version 1.

## Direct messages

Meshkeep direct messages, with the guarantee. Ordinary MeshCore direct messages already work in the app, best effort.

Same inner record as channel messages, keyed from the pair's MeshCore shared secret:

```
S     = the 32-byte MeshCore shared secret of the two members (ed25519_key_exchange)
K_enc = HKDF-Expand(HKDF-Extract("meshkeep", S), "meshkeep v1 dm enc", 16)
K_mac = HKDF-Expand(HKDF-Extract("meshkeep", S), "meshkeep v1 dm mac", 32)
```

The sequence counts per sender per recipient. The recipient's MeshCore acknowledgement would mean Delivered; after a few failures the message would go to the recipient's home depot.

Blocked on the carrier. A stock companion passes to its app only `TXT_MSG` that is valid UTF-8 (`BaseChatMesh::onPeerDataRecv`), so a binary record cannot reach a stock recipient as a direct message. Options: a pair channel whose 16-byte secret both derive from S, loaded into a channel slot (depots then store it like any channel; costs a slot per partner, and on stock firmware the app needs the private key exported); or Meshkeep firmware only.

## Seen receipts

"Seen up to" entries (4-byte sender prefix, 2-byte epoch and 4-byte sequence) carried on messages a member was sending anyway, giving Seen by n. Problems: 50 members cannot fit, readers who never send never report, and each entry costs 10 bytes of text. If revived: at most 2 or 3 entries per message chosen round-robin, shown as "seen by at least n of the members who have spoken since", and freeze them across resends so resends stay recognisable.

## Longer messages and files

Version 1 caps a long message at 4 source symbols. Longer objects, and content types other than text, should travel by close-range sync or along a path to a depot, never as floods. A 65 KB object would be 575 floods.

## LoRa depot-to-depot reconciliation

Version 1 depots only compare fingerprints. Resolution would use sets keyed by content hash in coarse arrival buckets, with per-bucket counts and XOR fingerprints, and a one-shot sketch (PinSketch or IBLT style, about 8 bytes per differing packet) exchanged in one packet each way, not a multi-round range protocol: on a half-duplex link a round trip costs seconds. Same-site depots would use the deferred close-range sync above.

## Sender authentication

Each record would carry a short hash (4 to 8 bytes) of the same sender's previous record, and the sender would occasionally publish a signed checkpoint over the chain head as a separate record (the Secure Scuttlebutt pattern). The chain detects forks and resets; the checkpoint authenticates everything before it. Needs header bytes and a signing key bound to the member, which on stock firmware means an app-held key introduced through the invite.

## Member repair

Members hold the ciphertext too. Meshkeep-firmware members could answer zero-hop gets from their own store, giving epidemic repair at checkpoints.

## Key ratchet

An optional weekly ratchet (next key is a hash of the current one) would limit what a later key theft can pull from depots. New members would not read older history. For events a fresh secret per event does the same job.

## Depot custody quorum

Let a channel require two depots before the outbox lets go. Version 1 shows how many depots hold each message and keeps the sender's copy for retention instead.

## Firmware decoding of RaptorQ

Depot and radio decoding wait for the build spike ([ADR 0015](adr/0015-rust-core.md)); any decoder is the full RFC 6330 implementation ([ADR 0028](adr/0028-raptorq-licensing.md)). Until then pushes are decoded in apps and host software.
