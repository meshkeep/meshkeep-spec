# Wire format

Byte-level layout of everything Meshkeep version 1 puts on air, plus the deferred ESP-NOW sync design and the invite. It follows the [architecture](architecture.md), the [decision records](adr/) and the [state machines](state-machines.md). Facts about MeshCore are checked against meshcore-dev/MeshCore commit [`a292187`](https://github.com/meshcore-dev/MeshCore/tree/a2921870ce519bc05db29e1a8aa6d717ba19624c) and collected in [firmware facts](firmware-facts.md).

Every value chosen here is **Proposed** until the wire format is frozen with test vectors. The [constants table](#constants) collects them. Values taken from MeshCore are marked as such and are not ours to change.

## Conventions

- Multi-byte integers in Meshkeep fields are little-endian, as MeshCore's are, including RaptorQ fields that RFC 6330 writes in network order. The one exception is the AES-CTR block counter.
- Every list carries an explicit count. No count is inferred from a decrypted length: MeshCore pads encrypted plaintext with zeros. Where a field runs to the end of a raw packet, the raw packet length is exact and is used.
- `a || b` is concatenation. `X[i..j]` is bytes i to j-1.
- Times are Unix seconds, uint32. Only members' apps use wall time; depots never need it.
- Labels are ASCII with no terminator.
- "Stock companion" means meshcore-dev `examples/companion_radio` at the commit above. "Host depot" means depot software on a computer attached to a stock companion, the bench tooling of [ADR 0022](adr/0022-firmware-first-demo.md).

## 0. Size limits that shape everything

MeshCore allows a packet payload of 184 bytes. The binding limits come from the companion protocol, whose frames are at most 176 bytes:

| Limit | Value | Source |
|---|---|---|
| Received packet reported to the app (`PUSH_CODE_LOG_RX_DATA`): whole raw packet | 173 bytes | `companion_radio/MyMesh.cpp` L293, `len + 3 <= MAX_FRAME_SIZE` |
| Received `RAW_CUSTOM` passed to the app (`PUSH_CODE_RAW_DATA`): payload | 172 bytes | `MyMesh.cpp` L819 builds a frame of `payload_len + 4`; every `writeFrame` drops frames over 176 (`ArduinoSerialInterface.cpp` L25 and the BLE and WiFi equivalents) |
| Received channel data passed to the app (`RESP_CODE_CHANNEL_DATA_RECV`): data | 167 bytes | `MyMesh.cpp` L106 and L590, `MAX_FRAME_SIZE - 9` |
| Packet the app can transmit (`CMD_SEND_RAW_PACKET`): whole raw packet | 174 bytes | frame minus command and priority bytes, `MyMesh.cpp` L2036 |

A raw packet is `header (1) || [transport codes (4), scoped only] || path_len (1) || path || payload` (`src/Packet.cpp` `writeTo`). A flood's path grows by one hash (1 to 3 bytes) per hop. A direct packet's path shrinks as each hop removes itself, so it arrives with an empty path.

A host depot sees only what `PUSH_CODE_LOG_RX_DATA` reports, so a channel packet it stores must fit in 173 bytes including header, transport codes and path. It transmits through `CMD_SEND_RAW_PACKET`, so anything it sends along a path of P bytes has a payload of at most 172 - P.

## 1. Keys

### Channel secret as MeshCore holds it

The firmware accepts 16- or 32-byte channel secrets and stores them in a 32-byte buffer, zero-filled after a 16-byte secret. The stock companion protocol only sets and reads 16-byte secrets (`MyMesh.cpp` L1743-1769). **Meshkeep v1 channels use 16-byte secrets.**

MeshCore's outer channel layer (`src/Utils.cpp`), for a 16-byte secret K:

- AES-128-ECB with key K, plaintext zero-padded to a multiple of 16.
- MAC: HMAC-SHA256 keyed with K followed by 16 zero bytes, over all ciphertext bytes, truncated to 2 bytes and placed before the ciphertext.
- Receivers reject ciphertext that is not a multiple of 16 bytes, check the MAC over all of it, then decrypt all of it (`Utils::MACThenDecrypt` L147-175).
- Channel hash: first byte of SHA-256(K).

### Meshkeep keys

```
K          = the 16-byte channel secret
PRK        = HKDF-Extract(salt = "meshkeep", IKM = K)              ; RFC 5869, SHA-256
K_enc      = HKDF-Expand(PRK, "meshkeep v1 enc", 16)               ; inner body
K_mac      = HKDF-Expand(PRK, "meshkeep v1 mac", 32)               ; inner tag
K_depot    = HKDF-Expand(PRK, "meshkeep depot", 32)                ; admission trailer
K_lenc(D)  = HKDF-Expand(PRK, "meshkeep link enc" || D, 16)        ; per depot, D = 4-byte depot ID
K_lmac(D)  = HKDF-Expand(PRK, "meshkeep link mac" || D, 32)        ; per depot
```

Members hold K and derive everything. A depot holds, per channel it serves, only K_depot, its own K_lenc(D) and K_lmac(D), and the channel hash (section 8). None of these decrypts anything: K_depot and the link keys are one-way derivations of K ([ADR 0016](adr/0016-keyed-admission.md)). The depot and link labels carry no version, so a depot provisioned once stores and serves every inner version; a change to them would mean re-provisioning every depot.

| Key | Who can produce traffic under it |
|---|---|
| K (outer), K_enc, K_mac | members |
| K_depot | members and every depot of the channel |
| K_lenc(D), K_lmac(D) | members and depot D |

## 2. The channel packet

### Envelope

Each Meshkeep message is one `GRP_DATA` (payload type 0x06) packet. The app builds the whole packet and sends it with `CMD_SEND_RAW_PACKET`, because `CMD_SEND_CHANNEL_DATA` builds its own payload and cannot carry the trailer.

```
P0  = data_type (2) || data_len (1) || record (D bytes) || zero padding to 16m
C   = AES-128-ECB(K, P0)                                   ; m blocks
T   = HMAC-SHA256(K_depot, channel_hash || C)[0..16]       ; admission trailer
MAC = HMAC-SHA256(K || 0^16, C || T)[0..2]
payload = channel_hash (1) || MAC (2) || C (16m) || T (16)
```

| Bytes | Field | Notes |
|---|---|---|
| 1 | channel hash | MeshCore |
| 2 | MAC | MeshCore, over C and T |
| 16m | C | outer ciphertext |
| 16 | T | admission trailer |

Payload length is `3 + 16m + 16`.

**Stock receivers accept it** (checked in source): the ciphertext they see is `C || T`, 16(m+1) bytes, block aligned (`Utils.cpp` L151); the MAC covers exactly those bytes (L164-171); they decrypt m+1 blocks; `onGroupDataRecv` checks only `data_len <= len - 3` (`BaseChatMesh.cpp` L444-457), which holds because the decrypted length is 16(m+1); the companion passes exactly `data_len` bytes to the app (`MyMesh.cpp` L588-614). T decrypts to one block of noise after the padding and is never read. Repeaters forward `GRP_DATA` without the key (`Mesh.cpp` L225-248).

**What T gives.** A depot checks T and stores only packets that pass, so only someone holding K or K_depot can get anything stored. T cannot cover the MAC, because the MAC covers T, and a depot has no K to check the MAC with. So the MAC bytes play no part in what a depot stores or in how Meshkeep names a packet ([packet identity](#4-packet-identity)): a copy with other MAC bytes is the same packet. To an observer T is indistinguishable from ciphertext. The outer layer is still deterministic, so a sender, and any member holding the record, can rebuild the exact packet and its hash.

### Raw packet as sent

| Route | Header | Raw packet |
|---|---|---|
| Flood, unscoped | 0x19 | `19 || 40 || payload` |
| Flood, scoped to a region | 0x18 | `18 || codes (4) || 40 || payload` |
| Along a path | 0x1A | `1A || path_len || path || payload` |
| Zero-hop | 0x1A | `1A || 00 || payload` |

- **Header.** Route type in bits 1-0, payload type in bits 5-2, version 0 in bits 7-6 ([firmware facts](firmware-facts.md#packet-header-and-paths), `Packet.h` L8-34): 0x19 flood, 0x18 transport flood, 0x1A direct.
- **Zero-hop** is a direct packet with an empty path: every node in earshot processes it and none forwards it (`Mesh.cpp` L78, L225-250, L344-357). A stock companion passes it to its app with path byte 0xFF (`MyMesh.cpp` L604). `path_len` is 0x00, as stock firmware writes it (`Mesh.cpp` L721). Receivers at the pinned commit test only the hash count, so 0x40 would also work, but 0x00 is what firmware before path hash sizes writes (`Dispatcher.cpp` L166), and hash size means nothing with no hashes.
- **Path hash size.** `path_len` 0x40 is zero hops with 2-byte hashes (bits 7-6 are hash size - 1, `Packet.h` L79), and repeaters append hashes of the size the packet carries. The companion's own path hash setting applies only to floods the firmware builds, never to `CMD_SEND_RAW_PACKET`, so the app sets the size here. Paths the app sends along use 2-byte hashes too ([ADR 0009](adr/0009-keeping-traffic-local.md)).
- **Transport codes.** codes[0] = HMAC-SHA256(region key, 0x06 || payload), first 2 bytes as uint16 little-endian, with 0x0000 replaced by 0x0001 and 0xFFFF by 0xFFFE; codes[1] = 0 (`TransportKeyStore.cpp` L4-18, `companion_radio/MyMesh.cpp` L478-487). The region key for a hashtag region is the **first 16 bytes** of SHA-256 of its name including the leading `#`, and those 16 bytes are the HMAC key (`TransportKeyStore.h` L8, `TransportKeyStore.cpp` L37-50); a repeater given the name without `#` adds it (`RegionMap.cpp` L177-185). Anyone who knows the name has the key: regions scope routing and give no security.
- **Own echo.** A raw send skips the sender's seen table (`sendFlood` marks it, `CMD_SEND_RAW_PACKET` does not), so the sender's companion decodes its own flood when a repeater passes it on and queues it as received channel data. Identity dedupe hides it; the app uses it to confirm Sent.

### Data budget

D is at most **125** bytes: 8 cipher blocks, payload 147 bytes, as before the trailer.

| Max D | Blocks incl. T | Payload | Path a host depot can capture, unscoped | Scoped |
|---|---|---|---|---|
| 141 | 10 | 163 | 8 bytes | 4 bytes |
| **125** | 9 | 147 | **24 bytes** | **20 bytes** |

A raw send is at most `2 + 4 + 147 = 153` bytes, inside the 174-byte limit. Received channel data is at most `D <= 125`, inside the 167-byte limit.

### data_type

Placeholder **0xFF6B** (on the wire `6B FF`), inside the FF00-FFFF range upstream leaves free for development (`docs/number_allocations.md`). **Needs upstream registration** before release.

## 3. Inner record

### Fixed header

Bytes 0-15 have this layout in every version and kind, so any receiver can read the stream and sequence of a record, even one it cannot verify.

| Offset | Bytes | Field | Notes |
|---|---|---|---|
| 0 | 1 | version and kind | bits 7-4 version (1), bits 3-0 kind |
| 1 | 1 | attempt | 0 on the flood; a new value per resend along a path; not covered by tag or nonce |
| 2 | 4 | sender key prefix | first 4 bytes of the sender's MeshCore public key |
| 6 | 2 | sender epoch | random, chosen when the sending client creates its counter |
| 8 | 4 | sequence | per (sender client, channel); starts at 0 in each epoch; counts messages of every version and kind |
| 12 | 4 | timestamp | sender's clock, display only |
| 16 | k | kind header | |
| 16+k | b | body | AES-128-CTR under K_enc |
| 16+k+b | 8 | tag | |

Overhead is 24 bytes plus the kind header.

### Body encryption

AES-128-CTR under K_enc. Initial counter block:

| Bytes | Field |
|---|---|
| 0-3 | sender key prefix |
| 4-5 | sender epoch |
| 6-9 | sequence |
| 10 | version and kind |
| 11 | sub: ESI for coded symbols, otherwise 0 |
| 12-15 | block counter, big-endian, from 0 |

The attempt byte is not in the nonce, so every attempt carries the same body ciphertext.

### Tag

```
tag = HMAC-SHA256(K_mac, record[0 .. len-8] with byte 1 set to 0)[0..8]
```

Receivers check the tag in constant time before using any field. Because the attempt byte is excluded, every attempt of a message has the same tag.

### Message identity

A message is identified by **(sender prefix, sender epoch, sequence, digest)**. A message has exactly one digest, whatever number of packets (pieces) carry it:

| Kind | Pieces | Digest |
|---|---|---|
| 1 text, 3 invite update | one | the tag |
| 2 coded symbol | up to 5, indexed by ESI | the object digest in the kind header, the same in every piece |

- Same four values: the same message: another attempt, a copy, or another piece. Shown once.
- Same prefix, epoch and sequence, different digest: two different messages claim one slot. Both are shown, flagged as a conflict. Neither is discarded.
- Each (prefix, epoch) pair is one stream, starting at sequence 0. Gaps are tracked per stream, including a missing start.

Rules for senders:

- A client picks a fresh random epoch whenever it creates a counter: first use, reinstall, cleared storage, new device. It never reuses an epoch value it remembers.
- Two clients on one radio (phone app and meshkeep-proxy, say) each keep their own epoch and counter. They are two streams from one sender.
- The Meshkeep firmware keeps the counter on the radio.

How identity handles the awkward cases:

| Case | Result |
|---|---|
| Reinstall, new phone | New epoch: a new stream, nothing collides |
| Second client | Separate streams |
| Epoch collision (2^-16 per reset) | Old and new messages with equal sequence differ in digest: shown as conflicts, not lost |
| Member squats another's slot | Conflict shown; both messages kept |
| Member jumps a stream's sequence far ahead | Receivers chase gaps only within 32 of the highest sequence seen; a larger jump shows one "unknown number missing" marker, resolved by a list from a depot |

### Retries

A resend is byte-identical to the flood except the attempt byte. The outer packet differs only in its first cipher block and the trailer, so its MeshCore packet hash is new and repeaters that carried the flood do not drop it, and its content hash is new, so a depot stores it as another packet. Any member holding a message can build attempts 1 to 15 and their hashes, and ignores those prefixes in announcements.

A sender uses at most 16 attempt values (0 to 15) per piece. New values are spent only on resends to a depot that does not hold the piece. Re-supplying a depot after it changes epoch, or sending zero-hop again, reuses attempt values already sent: they are new to the new store, and repeaters' 160-entry tables have long forgotten them. A sender persists each new attempt value before transmitting it, so after a restart it carries on from the last value sent and never sends one twice as new. A check names at most 8 hashes: the newest 8 attempt values sent and persisted for the piece, never a value that was not sent, except a release check, which names the attempt each depot was recorded holding ([state machines](state-machines.md#transitions)).

### Kinds

| Kind | Name | Kind header | Body |
|---|---|---|---|
| 0 | reserved | | |
| 1 | text | none | UTF-8 text, no terminator |
| 2 | coded symbol | 11 bytes | one RaptorQ symbol of a short long message |
| 3 | invite update | none | section 9 |
| 4-15 | reserved | | |

A receiver that meets an unknown kind, or an unknown version whose fixed header parses, records the stream and sequence for gap detection and shows "a message this version cannot read". It cannot verify such a record's tag. When it has the raw packet (the receive log, a replay) it checks the 16-byte trailer under K_depot, which members hold; with only the channel data from the offline queue it has the 2-byte outer MAC alone, and the placeholder says so.

### Text (kind 1)

| Text bytes t | Data D | Blocks incl. T | Payload | Raw, flood |
|---|---|---|---|---|
| 0-5 | 24-29 | 3 | 51 | 53 |
| 6-21 | 30-45 | 4 | 67 | 69 |
| 22-37 | 46-61 | 5 | 83 | 85 |
| 38-53 | 62-77 | 6 | 99 | 101 |
| 54-69 | 78-93 | 7 | 115 | 117 |
| 70-85 | 94-109 | 8 | 131 | 133 |
| **86-101** | 110-125 | 9 | 147 | 149 |

**101 bytes of text fit in one packet.** Version 1 carries no receipts.

### Coded symbol (kind 2): short long messages

A message longer than 101 bytes is one RaptorQ object ([RFC 6330](https://www.rfc-editor.org/rfc/rfc6330)) of **at most 4 source symbols**. It is one message: one sequence number, one digest. Its pieces differ only by ESI.

Object: `content type (1) || content`. Content type 1 is UTF-8 text. T = 125 - 16 - 11 - 8 = 90 bytes, so content is at most 359 bytes.

Kind header:

| Bytes | Field | Notes |
|---|---|---|
| 2 | F | object length in bytes, at most 360 |
| 1 | ESI | encoding symbol ID, the piece index |
| 8 | digest | `HMAC-SHA256(K_mac, "meshkeep v1 obj" || prefix || epoch || sequence || F || object)[0..8]` |

Body: one encoding symbol, encrypted with sub = ESI. Fixed OTI: T 90, Z 1, N 1, Al 1, SBN 0. The sender floods ESI 0 to K: K source symbols and one repair symbol, K + 1 pieces. Every piece is D = 125 and has its own tag. Receivers group pieces by (prefix, epoch, sequence, digest), decode once they have enough, and check the digest over the decoded object before showing it. Missing pieces are fetched from a depot like any packet. The message is Stored when every one of its K + 1 pieces is held ([state machines](state-machines.md)).

**Implementations must implement RFC 6330 in full** ([ADR 0028](adr/0028-raptorq-licensing.md)): any Z, N and Al, K' up to 56403, the K' padding, and ISI = ESI + K' - K for repair symbols (ISI = ESI for source symbols). Leaving fixed fields off the air is a transport encoding of the OTI, which RFC 6330 section 3.3 leaves to the application.

## 4. Packet identity

MeshCore's packet hash is `SHA-256(payload type || payload)[0..8]` (`src/Packet.cpp` L41-48). Path, route bits and transport codes are excluded. It covers the 2-byte outer MAC, which no depot can check and the trailer cannot cover ([envelope](#envelope)), so anyone can turn one overheard packet into 65,535 others that differ only there. Meshkeep therefore never names a packet by it. Repeaters still do: it is the key in their 160-entry seen table.

- **Canonical form**: the `GRP_DATA` payload with its MAC field (bytes 1-2) set to zero: `channel_hash (1) || 00 00 || C || T`.
- **Content hash**: `SHA-256(0x06 || canonical form)[0..8]`, MeshCore's packet hash of the canonical form. The depot's storage key, and the hash in checks.
- **Prefix**: `content hash[0..4]`, used in announcements, lists, gets and batches. Custody checks use the full 8 bytes.

"Hash" and "prefix" of a packet mean these everywhere in Meshkeep: outbox records, announcements, requests, replies, fingerprints and the depot store.

Stock nodes see no difference: the flooded packet is unchanged. Between Meshkeep builds it is a change of protocol with no version to tell the two apart: prefixes, check hashes, fingerprints, replay bodies and push source symbols all differ from those of a build that names packets by the MeshCore hash, so members and depots must all use content hashes. This is fixed before the wire format is frozen; no build using the MeshCore hash is deployed.

Every copy of a packet that differs only in its MAC bytes is one packet with one content hash, whichever copy is heard first. A depot stores and serves the canonical form only. A member never needs the MAC bytes of a copy it takes from a depot or from the air; where it needs the MeshCore packet, which version 1 does only for its own sends, it computes them: `HMAC-SHA256(K || 0^16, C || T)[0..2]`. Nothing is lost by this: the MAC is a function of K, C and T, and the 16-byte trailer under K_depot, which every member holds, authenticates C far better than 2 bytes can.

- **A forged copy cannot displace a message.** If a copy with wrong MAC bytes reaches a depot first, the depot stores the same canonical form the genuine packet would have given and announces the same prefix. The sender's Stored mark is true: any member can fetch the content and rebuild the genuine packet. The genuine copy arriving later is a duplicate.
- **A forged copy cannot add anything.** A depot holds one record per content, and new content needs a trailer, so an outsider can add nothing to a store and cause no announcement that a member's own packet would not have caused.
- **What an outsider still can do** is be first with a member's packet and so choose its arrival path, once per packet. The depot then announces along that path instead of towards the sender, and the sender learns of custody from the zero-hop announcement, its check after `CHECK0` if it knows a path, or the next idle announcement along an area path ([state machines](state-machines.md#transitions)). This is not new with content hashes: the path is covered by nothing, so re-sending the genuine bytes first with another path always did the same.

A prefix match from a depot's announcement is wrong only if another admitted packet shares the 4-byte prefix; junk cannot be admitted ([ADR 0016](adr/0016-keyed-admission.md), [ADR 0032](adr/0032-content-hash.md)), so for a depot listing n recent prefixes the chance is about n / 2^32 per message. [ADR 0017](adr/0017-delivery-guarantee-v2.md) states this residual.

## 5. Link packets: depot traffic on RAW_CUSTOM

Everything between members and depots on LoRa is `RAW_CUSTOM` (payload type 0x0F) along a path or zero-hop. Repeaters forward these hop by hop and never flood them; the final hop transmits with an empty path. Every radio that hears any hop logs it (`PUSH_CODE_LOG_RX_DATA`, before filtering), so a connected app also hears link packets passing through its area.

| Route | Header | `path_len` | Raw packet |
|---|---|---|---|
| Along a path of n hops | 0x3E | 0x40 \| n | `3E || path_len || path (2n) || payload` |
| Zero-hop | 0x3E | 0x00 | `3E || 00 || payload` |

0x3E is direct route (2) with payload type 0x0F, version 0 (`Packet.h` L8-34). Paths use 2-byte hashes, as for channel packets; zero-hop uses 0x00 as above. Stock firmware forwards a link packet only at the node its path names next, and only if that node forwards (repeaters do; companions only with repeat enabled), and passes it to a connected app (`PUSH_CODE_RAW_DATA`) only once the path is empty (`Mesh.cpp` L78-110, L292-299; `companion_radio/MyMesh.cpp` L819-838). Details in [firmware facts](firmware-facts.md#packet-header-and-paths).

### Common layout

| Offset | Bytes | Field | Notes |
|---|---|---|---|
| 0 | 1 | magic | 0x6B |
| 1 | 1 | version and link kind | bits 7-4 version (1), bits 3-0 link kind |
| 2 | 4 | depot ID | |
| 6 | 2 | store epoch | the depot's; in a request, the requester's view of it |
| 8 | 4 | N | send counter, request tag, or batch ID and ESI, by kind |
| 12 | b | body | AES-128-CTR under K_lenc(D) |
| 12+b | 8 | MAC | HMAC-SHA256(K_lmac(D), bytes before it)[0..8]; absent on replays and push symbols |

Counter block for the body: `depot ID (4) || store epoch (2) || N (4) || link kind byte (1) || index (1) || block counter (4, big-endian)`. Index is the reply number for replays, otherwise 0.

A depot serving several channels tries each channel's link keys; the MAC tells which. Replays and push symbols carry no MAC: their content is checked by the content hash it must match, and then by the trailer and inner tag.

| Link kind | Name | Direction | N |
|---|---|---|---|
| 1 | announce | depot | send counter |
| 2 | request | member | request tag, random |
| 3 | status | depot | request tag |
| 4 | list | depot | request tag |
| 5 | replay | depot | request tag |
| 6 | batch | depot | send counter |
| 7 | push symbol | depot | batch ID (2) \|\| ESI (2) |

The send counter is per depot per epoch, persisted, incremented for every announce and batch. `RAW_CUSTOM` has no allocation scheme, so other applications may use 0x6B; MACs and hash checks reject anything that is not ours.

### Depot identity and the store epoch

**Depot ID** is 4 random bytes chosen when the depot is provisioned, pinned in the invite (section 9). The per-depot link keys derive from the channel secret and the ID, so pinning an ID pins the keys. Depots have no Ed25519 identity in v1 and send no adverts.

**Store epoch** is 2 random bytes chosen whenever the depot's store for a channel is created or recreated (first boot, wipe, replacement, unrecoverable corruption). Arrival indices and send counters restart with it. The first packet stored in an epoch has arrival index 1. A member that confirms a new epoch treats everything it believed held there as not held ([ADR 0017](adr/0017-delivery-guarantee-v2.md)). A depot restored from an older snapshot, or wiped and given its old epoch again (1 in 65536), takes a new epoch when a member that held its time next asks it something ([a depot that went back](#a-depot-that-went-back)).

A client that reuses a sender epoch (1 in 65536 per reset) is not detected.

**Confirming an epoch.** An old announcement stays valid under D's link keys after D moves to a new epoch, so anyone who recorded one could replay it. A member therefore never acts on an epoch it learns from an announcement. On an announcement from an epoch it has not confirmed, it sends a list request with a fresh tag (at most once per depot per 10 minutes), and acts only on the epoch in the MACed reply to that tag. It remembers every epoch it has confirmed for D and never goes back to an earlier one.

### Announce (link kind 1)

Body:

| Bytes | Field | Notes |
|---|---|---|
| 4 | depot time | the depot's running time in seconds when it built the announcement ([freshness](#request-freshness)) |
| 2 | oldest held age | age of the oldest packet held, in 10-minute units of the depot's running time, saturating |
| 2 | held | packets held for this channel, saturating |
| 4 | newest index | last arrival index assigned in this epoch; 0 before the first packet is stored |
| 4 | fingerprint | XOR of the prefixes of every packet held |
| 1 | via path_len | MeshCore encoding |
| P | via path | the path this announcement was sent along; empty when zero-hop |
| 1 | n | prefixes |
| 4n | prefixes | in arrival order |

Size `38 + P + 4n`. A host depot can send `38 + P + 4n <= 172 - P`: 33 prefixes zero-hop, 29 along 8 bytes. Version 1 caps n at 16.

- **Ordering.** Members accept an announcement only if its epoch is the one confirmed for D and its send counter is above the last accepted. Anything else is ignored, except that an unconfirmed epoch triggers a confirming list. There is no wall time, so a depot with a wrong clock still works.
- **Depot time** is what members stamp their requests with ([freshness](#request-freshness)). It is never beyond the depot's saved time ceiling.
- **Oldest held age** is running time, which the depot carries across reboots as a ceiling ([freshness](#request-freshness)); time powered off is not counted and each start adds up to `TIME_RESERVE` plus `START_SKIP` (32 minutes), so the age is approximate. It is a hint: a sender uses it to decide when to check whether a message is still held, never to drop a copy or to mark a gap expired.
- **Newest index** lets a member whose cursor equals it know there is nothing new without a list.
- **Fingerprint** lets two depots, or a member that listed everything, tell "same set" from "different" ([roadmap](roadmap.md) has the resolution step).
- **Via path** reversed is the path to the depot for anyone who hears the final hop. A member that hears the announcement at an intermediate hop takes the part of the via path already travelled (the via path minus the path still in the raw packet) and reverses that.

### Request (link kind 2)

N is a fresh random 4-byte tag. Body:

| Bytes | Field | Notes |
|---|---|---|
| 4 | depot time | the largest depot time the member has learned from D, in seconds; 0 if none ([freshness](#request-freshness)) |
| 1 | reply path_len | MeshCore encoding |
| R | reply path | the path this request is sent along, member to depot |
| 1 | op | |
| | arguments | |

| Op | Name | Arguments | Size |
|---|---|---|---|
| 1 | list | since (4, arrival index, exclusive, rounded down to a multiple of 16), max (1, at most 32) | 31 + R |
| 2 | get | n (1, at most 16), prefixes (4n) | 27 + R + 4n |
| 3 | check | n (1, at most 8), content hashes (8n) | 27 + R + 8n |
| 4 | need | batch ID (2), count (1), missing source bitmap (4) | 33 + R |
| 5 | push | since (4, rounded as for list), count lacking (1) | 31 + R |

The depot answers along the reverse of the reply path. R is at most 32 bytes; a host depot can answer a replay only along at most 13 bytes.

### Request freshness

Each request carries a nonce (the random tag N) and a time stamp in the depot's own time base: its running time in seconds, which advances whether or not the depot transmits. Running time is per depot, shared by its channels. The send counter plays no part.

**Time ceiling.** Running time is kept like the send counters: the depot holds a durable time ceiling ahead of use and never reports (in an announcement or status), compares against or runs its clock past that ceiling. A raise moves it up by `TIME_RESERVE` (**Proposed** 30 minutes) and is written twice, and on microSD also to the platform's ceiling record, before any time above the old ceiling is used ([depot store](depot-store.md#writing)). A depot that cannot raise (`STUCK`) holds its clock at the ceiling. At each start the depot resumes at the highest ceiling it finds plus `START_SKIP` (2 minutes); that value is its **restart point** R. So within an epoch running time never goes backwards, and every time any earlier start reported is below R.

**How members learn depot time.** Announcements and statuses carry the depot's running time. A member keeps, per depot, the largest depot time it has taken from any announcement in D's current confirmed epoch whose MAC verifies, replayed or not, and from any status answering a request it sent, and stamps requests with exactly that value: it does not extrapolate. Its local clock decides only when the value is too old to use: once it was learned more than 23 hours ago, the member stamps 0. Up to then the stamp is the held value, with one rule: a held value over 2 hours old is used for one request, and if nothing has been learned from the depot since, later requests are stamped 0 until a fresh time is learned or a status answering the member's own tag in the current epoch reports a lower depot time, which re-arms the one try. A depot answers a stamp over 2 hours old, like 0, with a code 1 status (nothing is cached, so a recorded copy gains nothing), and the depot sees a held value that is ahead of its clock, which is how a restore after a long outage is found ([below](#a-depot-that-went-back)). The limit is under 24 hours because a depot drops a stamp over 24 hours old with no status, and a depot's view of a stamp's age can exceed the member's: each start can add up to 32 minutes of running time, and a member's clock may stop while its device sleeps. A stamp of 0 is always answered, subject to the status rate limit (1 per path per 10 min, 6 an hour), so a request dropped for age costs one try, never a stall. The value is RAM only; after a member restart it stamps 0 until it learns one. Since no depot reports a time beyond its saved ceiling, and a restart resumes above it, an honest member's stamp is never ahead of the depot's clock in the same epoch. On an announcement from an epoch it has not confirmed, the member stamps the confirming list with that announcement's depot time, and on confirming a new epoch from any reply (a list, or a code 1 status) replaces its value with that reply's, since a new log may restart lower. A member with no value stamps 0.

**What the depot keeps.** A replay cache per channel: the tag and time stamp of each answered request, until the time stamp is 2 hours old; at most 512 entries (4 KB). Only a request that is answered enters it (an over-limit code 2 status counts as an answer; a code 3 status does not, so a `STUCK` depot, whose clock and so cache expiry are held, keeps telling senders it is not storing), so stale, old-epoch, dropped and unauthenticated requests never touch it. A request that would be answered when the cache is full is dropped and not cached; no entry is evicted. And its restart point R.

**Rules**, in order, for a request whose MAC verifies, with `now` the depot's running time when it arrives:

| Request | Depot action |
|---|---|
| tag in the replay cache | dropped |
| another epoch, whatever its time stamp | not answered; one status with code 1 (below) |
| time stamp after `now + 60 s` | not answered; the depot went back ([below](#a-depot-that-went-back)) |
| time stamp other than 0 and before `now - 24 h` | dropped |
| time stamp at or after R, and from `now - 2 h` to `now + 60 s` inclusive | answered and the tag cached; dropped if the cache is full |
| anything else: 0, 2 to 24 hours old, or before R | not answered; one status with code 1 (below) |

A code 1 status comes from a separate allowance: 1 per reply path per 10 minutes, 6 per hour in total, not counted against the reply limits. It carries the depot's current epoch and time, so a member or sender holding an old epoch, or a time from before a new log, learns the new epoch from it even when it never hears the depot's announcements. The epoch is checked first for that reason: after a new log, members' stamps may be far ahead of the depot's clock.

**A depot that went back.** A depot restored from an older backup or snapshot resumes an old epoch with an old send counter, and a wiped depot can draw its old epoch again. Members that accepted newer announcements in that epoch ignore the depot as a replay: their last accepted counter is higher. The depot cannot tell by itself, but the members can: a request whose MAC verifies and whose time stamp is after `now + 60 s` in the depot's own epoch carries a depot time the depot never reported, which only a depot that went back can have received. The depot then draws a new epoch exactly as for a lost store (never one it used before; saved before use; the replay cache emptied; counters restart) and answers nothing until it is durable. The request is not answered. Members learn the new epoch as for any new epoch: a code 1 status to their next request, or a list reply to the confirming list an announcement triggers. No message format changes. It is a depot-side rule only: members keep never going back to an earlier epoch and never acting on an epoch learned from an announcement. A recorded request cannot trigger it on a depot that kept running, since its stamp was a time that depot reported, at or below its clock. After a change the depot ignores further requests of this kind while its running time is at or after the saved time of the change and less than `ROLLBACK_GAP` (**Proposed** 1 hour) past it; a saved time ahead of the clock (the store and its time ceiling were lost, the keyed record kept, so the clock restarted lower) does not block. The time of the change is saved in the same write as the new epoch and counts only once that epoch is in use, so a restart does not clear it and a failed write does not start it; a key holder forging stamps can therefore force at most one new epoch an hour, which costs members a re-supply and nothing else. Limits: a rollback within 60 s of running time of the members' last view is not seen (the counter then catches up within a few announcements); a depot that no member has asked anything since it went back stays in its old epoch until one does; and members that last learned its time over 23 hours earlier stamp 0 and do not reveal it.

The answered range is fixed at the moment of receipt. A request that is not answered is never cached, so a recorded copy is judged afresh each time it is replayed, against a later `now`. It can only have become answerable if it was once ahead of the depot's clock, and no request with a valid MAC is, unless the depot went back: honest stamps are times the depot reported, which never exceed its clock in that epoch. The 60 s allowance is margin only.

A cached tag stays until its time stamp is 2 hours old, so a replay of an answered request is dropped while it is fresh and is stale after. An outsider replaying recorded requests therefore costs the depot nothing while they are cached, at most 6 short statuses an hour after that, and nothing once they are 24 hours old (a request stamped 0 keeps drawing from the allowance). Only members can fill the cache, and a full cache refuses new requests rather than forget a live tag.

**Restart.** The replay cache is RAM only. Every time an earlier start reported, and so every stamp an earlier start answered, is at most its ceiling, so more than 2 minutes below R, and nothing stamped before R is answered. A member's first request after a restart is therefore not answered: it gets a code 1 status carrying the new time, or the member takes the time from the next announcement, and resends.

**Epoch change.** A channel's replay cache is emptied when the channel changes epoch; the restart point R is kept. A request names its epoch under the link MAC, the depot answers nothing until the new epoch is durable, and a new epoch differs from the current one and every remembered earlier one, so a request recorded before the change is never answered after it: a replay gets at most a code 1 status. Emptying the cache stops old-epoch entries filling it, and on the unrecoverable path ([depot store](depot-store.md#recovery)), where every epoch changes and running time can go backwards, stops entries stamped ahead of the new clock outliving their 2 hours.

**Cost.** The tag and time stamp add 8 bytes to every request, about 0.06 s; the epoch, send counter and depot time add 10 bytes to every announcement, about 0.1 s.

### Status (link kind 3)

| Bytes | Field | Notes |
|---|---|---|
| 4 | depot time | the depot's running time in seconds, so the member can refresh its value |
| 1 | code | 0 done, 1 stale or wrong epoch (take the depot time and resend), 2 over limit (try later), 3 not storing (see below) |
| 1 | n | entries the bitmap covers |
| 2 | bitmap | bit i set: entry i of the request is held |

Size 28. A check is always answered with a status; a get with replays for what is held and a status if anything is not. The status goes first ([transmit order](state-machines.md#transmit-order)), so the member treats its held bits as replays still to come. A depot whose store is full and cannot evict, or that is otherwise unable to store, answers checks with code 3, so senders stop resending to it.

**Known property: statuses to one tag share a keystream.** A status's counter block holds the request's tag N, kind and index 0, so every status a depot sends for one tag uses the same keystream: a replayed request can draw several (code 1 from the stale allowance, code 3 while stuck, code 2 over a limit). Someone who records two of them learns the XOR of their bodies, and with a guess at one, the depot running time, code, n and bitmap of the other. Nothing else leaks: the body holds no packet content, and the link MAC covers the ciphertext, so no status can be altered or forged. A fix (the depot time sent in the clear and placed in the counter block) is a wire change, proposed for decision before version 1 is frozen ([issue 185](https://github.com/meshkeep/meshkeep-spec/issues/185)).

### List (link kind 4)

| Bytes | Field | Notes |
|---|---|---|
| 1 | flags | bit 0: more after these |
| 4 | through | arrival index of the last entry; the next list asks since this |
| 1 | n | at most 32 |
| 4n | prefixes | arrival order |

Size `26 + 4n`, at most 154.

`since` is exclusive and arrival indices start at 1, so `since` 0 lists from the first packet, and rounding `since` down to a multiple of 16 can only repeat entries, never skip one.

### Replay (link kind 5)

Body is a stored payload, in [canonical form](#4-packet-identity), running to the end of the packet; no link MAC. Size `12 + payload`, at most 159. The member decrypts, checks that `SHA-256(0x06 || payload)` starts with a prefix it asked for, then checks the trailer under K_depot and the inner tag, and puts the outer MAC back from K. A body whose MAC field is not zero fails the hash check like any other wrong body. Any member at the end of the reply path that misses the same packet may use it the same way.

Why raw replays and not the original `GRP_DATA` sent along the path: a depot holds only the canonical form, which stock receivers would drop on its MAC, and even the original bytes would carry the original's MeshCore packet hash, so repeaters that carried it drop it while it is in their seen table, which is exactly when it is wanted. The tag in N makes every replay a new packet.

### Reply limits

A depot spaces the packets of a reply and never sends them back to back ([sharing the channel](state-machines.md#sharing-the-channel)). A request is cheap and its replies are not, so a depot bounds what any requester, genuine or replaying, can make it send: at most 17 packets per request, at most 32 per reply path in 10 minutes, and at most 120 in any hour across all requests. Over a limit it sends one status with code 2 per path per 10 minutes and at most 20 an hour in total, then nothing. These are abuse bounds, not airtime limits. They apply per depot ID, so a radio serving several channels applies them to each channel separately: only members of a channel can make requests to its depot ID. A radio's worst-case reply airtime therefore grows with its channel count; the firmware airtime factor, not these limits, bounds its total.

## 6. Area push

A depot pushes a batch of stored packets along a path ending at the repeater serving an area. That repeater transmits each packet once, with an empty path, to everyone near it ([ADR 0009](adr/0009-keeping-traffic-local.md)).

**Trigger.** A push op from a member, or need reports. A depot never pushes unasked.

### Batch object

K stored packets of one channel, K at most 32, grouped by size. T = 1 + the largest stored payload in the batch. Source symbol i is `length (1) || stored payload i || zero padding to T`. Stored payloads are in [canonical form](#4-packet-identity), so a listener that holds packet i builds source symbol i from its own copy with the MAC field zeroed, without receiving it.

| OTI field | Value | Carried |
|---|---|---|
| F | T K | no, from K and T |
| T | per batch, at most 148 | yes, in every symbol |
| Z, N, Al | 1, 1, 1 | no |
| SBN | 0 | no |
| ESI | 16 bits | yes, in N |

### Batch (link kind 6)

| Bytes | Field |
|---|---|
| 2 | batch ID |
| 1 | K |
| 1 | T |
| 4K | prefixes in source symbol order |

Size `24 + 4K`.

**Batch ID** is the low 16 bits of the batch packet's send counter (N); the batch ID field carries the same value, and listeners ignore a batch where the two differ. It names one batch per (depot ID, epoch) and does not repeat until 65536 more announcements and batches have been sent. A depot keeps batches in RAM only; it ignores a need for a batch it does not have, for example after a reboot, and the listener falls back to gets.

### Push symbol (link kind 7)

N is `batch ID (2) || ESI (2)`. Body: K (1), T (1), one encoding symbol of T bytes. No MAC. Size `14 + T`, at most 162; a host depot can send it along at most 10 bytes.

Carrying K and T in every symbol lets a listener that missed the batch packet at least collect symbols, but it does not know which source symbols it already holds, so it needs about K symbols in total and will rarely get them from repairs sized for others. It sends a need with count K + 2 and an empty bitmap, or falls back to gets.

**Forged symbols.** With no MAC, anyone in range can inject a push symbol, and one bad symbol in a decode spoils every packet that decode recovers. A depot sends repair ESIs below K + 256 (the reply limits keep them below K + 68). A listener:

- ignores a repair ESI of K + 256 or more;
- with the batch packet, refuses a source symbol whose payload does not match its prefix, and drops symbols of another batch ID, K or T;
- without it, keeps a separate decoder for each batch ID, K and T heard, at most 4, so a forged first symbol cannot pin them; a batch packet heard later replaces them and takes the symbols of the one it matches;
- keeps every distinct symbol it hears for an ESI, not just the first, at most 96 unchecked symbols per batch;
- accepts a decode only when every packet it recovers is well formed and, with the batch packet, matches its prefix or, without it, passes its trailer and inner tag;
- after a decode that fails those checks, decodes again leaving out symbols that decode used: at most K + 3 decodes per search, a new search when a new symbol arrives, a few decodes at a time so no step blocks for long, and at most 256 decodes per push round, shared by all its decoders, after which it falls back to gets.

### Order and feedback

1. On a push, the depot sends the batch packet, then `lacking + 2` repair symbols (ESI K upwards), with lacking capped at K.
2. Listeners in the area that still lack packets, the requester included, wait until nothing of the batch has been heard for `PUSH_QUIET` (20 s, longer than the widest gap between two packets of a reply as they arrive through two repeaters, 14.6 s: [shared timers](state-machines.md#shared-timers)), then a random 2 to 10 seconds more, then send their own need. Each symbol heard and kept starts the wait again. A listener cancels its need only on hearing a need for the same batch that will also serve it: one with an empty bitmap and a count at least its own, or one whose bitmap names every source symbol it is missing. A need naming other source symbols does not cancel it, since the depot sends only those.
3. The depot answers each need on its own, at most 3 rounds per batch. A need with a non-empty missing bitmap gets exactly the source symbols it names, as push symbols (link kind 7) with ESI below K. A need with an empty bitmap gets `count + 1` more repair symbols, with count capped at K + 2.
4. A failed decode falls back to gets.

**Depots without RaptorQ.** Area push is optional for a depot. A depot built without a RaptorQ encoder answers a push with a code 0 status with n 0, as a RaptorQ depot does for a push with nothing after `since`, within the reply limits, and ignores needs. The member treats that status as an answered push and fetches by gets, with no wait for a batch and no strike against the path.

Source symbols go as push symbols, not replays, because only a push symbol carries the batch ID and ESI that let every listener feed it to the decoder.

## 7. Versioning

- One `data_type` for all versions.
- Bytes 0-15 of the inner record keep their layout in every version, and the sequence counts records of every version, so a member running an older version sees a placeholder, never a silent gap.
- Inner key labels carry the version; a new inner version derives new inner keys. Depot and link key labels carry none, so depots need no re-provisioning for a new inner version.
- A receiver ignores link kinds, ESP-NOW frame kinds, ops and versions it does not know; a depot stores every inner version, because it checks only the trailer and never looks inside.
- Sizes (D 125, T 90, at most 4 source symbols, at most 32 per batch) belong to version 1.

## 8. Depot provisioning

Done off air, by the organiser's app over USB or BLE, by `mkhost` over USB, or from the depot's local web page. Per channel the depot receives one **depot channel record**, these fields in this order:

| Bytes | Field |
|---|---|
| 1 | channel hash |
| 4 | depot ID |
| 32 | K_depot |
| 16 | K_lenc(D) |
| 32 | K_lmac(D) |
| 1 | area path count a, at most 8 |
| a x (1 + P) | area paths: path_len and path to each repeater along the event route; P from path_len, at most 32 bytes |

At most 350 bytes. Area paths come from the event plan. The depot announces along them at its idle rate even when no traffic has arrived from that area, so a station that has never had a flood stored still learns a path to the depot ([state machines](state-machines.md)).

The depot keeps each depot channel record as it received it, in a keyed record of its own beside the channel's epoch record ([depot store](depot-store.md#what-persists-and-where)). Flash therefore holds only one-way keys ([ADR 0016](adr/0016-keyed-admission.md)).

A depot serves only channels it has been provisioned for. It needs no clock and does not enforce the invite's validity window; the organiser removes a channel from it after the event.

`mkhost` is the host tool in meshkeep-core (`crates/meshkeep-host`). A host depot takes its depot channel records from a file that `mkhost provision` writes, and does not use the rest of this section. Against a firmware depot, `mkhost` speaks the protocol below over USB serial.

### Transport

Provisioning is part of the Meshkeep sub-protocol of the [companion protocol](companion-protocol.md): the same frames, `HELLO`, sessions and statuses, plus the [depot ops](#depot-ops) below. One protocol over every link, so the app, `mkhost` and the depot's web page share one implementation.

- **Depots built on the companion** (a depot that is also a companion) speak companion framing over USB serial and BLE. Depot builds enable the USB interface alongside BLE, which upstream does only in its USB companion builds ([firmware facts](firmware-facts.md#companion-protocol-codes)). Depots do not run upstream's TCP companion server, over WiFi or Ethernet.
- **Depots built on the repeater** keep the repeater's serial CLI, and the fork's serial loop also reads companion frames: a `<` received as the first byte of a line starts a frame, read as the companion reads one (2-byte little-endian length, then the frame), without echo. No upstream CLI command starts with `<`, so no command line is taken for a frame. A frame not complete within 1 s of its `<` is discarded and the loop goes back to the CLI, so a stray `<` typed at the console does not wedge it. Frames other than `CMD_MESHKEEP` are answered `RESP_CODE_ERR` with `ERR_CODE_UNSUPPORTED_CMD`. Replies are `>` frames as from a companion. A CLI line ends the Meshkeep session on that port. These builds serve no BLE companion interface.
- **Web endpoint** (ESP32): the WebSocket `/mk` of the [web interface](web-interface.md). Each binary message carries exactly one frame, without the serial `<` or `>` header or length; text messages are ignored. F is 173. Each connection is one client, and its session ends when it closes. The page's login is `UNLOCK` over this WebSocket; there is no other web password scheme.

**Telling the builds apart.** On a serial port the app first runs the stock handshake. A companion build answers it as a stock companion does, and the app parses every `>` frame as usual. A repeater build answers `RESP_CODE_ERR`. The app then skips bytes outside frames (CLI echo, `  -> ` replies and log lines) and accepts a `>` frame only if its length is 2 to 176 and its first byte is `RESP_CODE_MESHKEEP`, `PUSH_CODE_MESHKEEP` or `RESP_CODE_ERR`. A garbled frame costs one reply, which the app's 2 s timeout and resend cover.

**Sessions on USB.** USB serial cannot tell when an app goes ([firmware facts](firmware-facts.md#companion-protocol-codes)). Where the board's USB stack reports the host's DTR line (native USB on ESP32-S3 and nRF52840), a drop of DTR ends the session on that port. The app ends every provisioning visit with `HELLO`, which drops the unlock, before it reports the work done.

### Who may provision

A depot holds one **provisioning password**, set by the first organiser to claim it. Key material goes in and never comes out: no op returns a key, and a depot channel is named by its depot ID.

**Trusted transports.** `UNLOCK`, `SET_PASSWORD` and every op that carries a depot channel record are accepted only over:

- USB or hardware serial;
- BLE with upstream's passkey pairing, which encrypts the link and protects it against a man in the middle ([firmware facts](firmware-facts.md#companion-protocol-codes));
- the `/mk` WebSocket reached through the radio's own WPA2 access point, whose password is random per radio ([web interface](web-interface.md)).

Over anything else they are answered `NOT_ALLOWED`. Depots join no WiFi network ([web interface](web-interface.md#wifi)), so no station network reaches a depot's WebSocket. The password and the keys therefore never cross an open or shared network in clear.

| Op | Allowed |
|---|---|
| `HELLO`, `DEPOT_INFO` | any session |
| `UNLOCK` | any session on a trusted transport |
| `SET_PASSWORD` | a trusted transport: any session while no password is set, afterwards an unlocked session |
| `DEPOT_CHANNEL`, `DEPOT_ANNOUNCEMENTS`, `DEPOT_SETTINGS`, `CONFIGURE` kinds 1 and 4 | an unlocked session (so a trusted transport); otherwise `LOCKED` |
| `DEPOT_RESET` | USB or hardware serial only, no password |

**Status order.** A depot op is checked in this order, and the first that applies is the answer: `NO_SESSION`, `UNKNOWN_OP` (no depot role), `NOT_ALLOWED`, `LOCKED`, `BAD_FRAME`. A chunked op is checked at part 0, so a locked client sends no further parts.

- **Password.** 8 to 63 bytes, UTF-8. The depot keeps a random 16-byte salt from its hardware generator and PBKDF2-HMAC-SHA256 of the password (**Proposed** 4096 iterations, 32 bytes), persisted before it answers, and compares in constant time. A depot always has a password before its first channel. A password record the depot cannot read (damaged, or from a newer version) locks the depot: `UNLOCK` is `DENIED` and `SET_PASSWORD` `LOCKED` until `DEPOT_RESET`, so it never reads as unclaimed.
- **Unlock.** A correct `UNLOCK` or a `SET_PASSWORD` unlocks the session. The unlock ends with the session, at any `HELLO`, and after 10 minutes in which the session sent no depot op. A new password ends every other session's unlock.
- **Guessing.** One failure count per depot, for every transport. After 5 wrong passwords in a row, `UNLOCK` is answered `DENIED` without checking until 60 s of monotonic time have passed since the last failure. Every checked `UNLOCK` raises the count, persisted with the password before any reply, right or wrong; a right one then clears it with a second write. So cutting the power before the answer buys no guess. An `UNLOCK` held off, or sent while no password is set, is not checked and not counted, so a held-off depot takes one guess a minute; a depot that boots with a count of 5 or more starts held off for 60 s, so rebooting it buys no guesses. A password outside 8 to 63 bytes is a wrong password. Anyone in reach can keep the count up and hold the organiser off; USB is the recovery, by `DEPOT_RESET` if need be.
- **Forgotten password.** Cleared only by `DEPOT_RESET` over USB, which also removes every channel. No command replaces the password while keeping channels, so a cable alone never takes over a provisioned depot.

What this stops: someone at a repeater site with the app and a cable cannot add a channel (whose traffic would evict the event's packets from the shared log), change area paths, remove a channel or read channel details. They can wipe the depot over USB, which members see as they see a depot switched off or replaced: silence, then a new epoch if it is provisioned again. Anyone who can open the box can read its flash. That yields only one-way keys ([ADR 0016](adr/0016-keyed-admission.md)), and the remedy is unchanged: retire the depot or change the channel secret ([invite](#validity-and-revocation)).

### Depot ID

The app chooses the depot ID: 4 bytes from the operating system's CSPRNG, drawn again if equal to a depot ID already pinned for the channel. It derives K_lenc(D) and K_lmac(D) from the channel secret, sends the record, and pins D in the invite. The depot returns nothing the app does not already hold; `DEPOT_CHANNEL` confirms what it stored.

Within one depot, D names a depot channel:

- A record whose D is new adds a channel in a new slot with a new random epoch ([depot store](depot-store.md#what-persists-and-where)), unless a held channel has the same channel hash and K_depot under another D: then it is refused `MK_ERR_INPUT`. One channel is never held twice.
- A record whose D is held, with the same channel hash and keys, replaces the area paths and keeps epoch and store. So setting area paths is sending the record again, and a resend after a lost reply changes nothing.
- A record whose D is held with another channel hash or other keys is refused `MK_ERR_INPUT`. The organiser removes the old one first.

**Before adding,** the app reads every `DEPOT_CHANNEL`. For each held entry with the channel's hash whose D the invite does not pin (left by an earlier attempt that never reached the invite), it sends the record built for that D. `OK` means it is this channel: the app keeps that D and pins it. `MK_ERR_INPUT` means another channel that shares the hash, and the app draws a new D.

**From the depot web page.** The organiser pastes the invite. The page draws D with `crypto.getRandomValues` by the rule above, derives the record in the browser with `meshkeep-wasm` and sends it, so the channel secret never crosses the link. It then shows the updated invite, one version higher with D added, as a `MESHKEEP:` string and QR code for the organiser to take into the app and give to members. A depot whose firmware is not trusted is provisioned from the app.

### Depot ops

Ops appended to the [companion protocol](companion-protocol.md#ops), on a radio with the depot role. A radio without it answers them `UNKNOWN_OP`.

| Op | Name | Chunked | Purpose |
|---|---|---|---|
| 0x07 | `DEPOT_INFO` | no | depot-wide status, open to any session |
| 0x08 | `UNLOCK` | yes | unlock the session with the password |
| 0x09 | `SET_PASSWORD` | yes | claim the depot, or change the password |
| 0x0A | `DEPOT_CHANNEL` | no | one depot channel's status, by index |
| 0x0B | `DEPOT_RESET` | no | wipe every depot channel, the password and the store |
| 0x0C | `DEPOT_ANNOUNCEMENTS` | no | one depot channel's last announcements, by index |
| 0x0D | `DEPOT_SETTINGS` | no | set depot-wide settings |

Adding and removing use `CONFIGURE` ([companion protocol](companion-protocol.md#configure-0x04)):

| Kind | Bytes | Result |
|---|---|---|
| 1 `MK_CFG_DEPOT_CHANNEL` | the depot channel record | `OK` once the record is persisted; `MK_ERR_INPUT` if malformed or refused as above; `MK_ERR_FULL` beyond 9 channels |
| 4 `MK_CFG_DEPOT_REMOVE` | depot ID (4) | `OK` once the record is deleted, also if D is not held. The channel's keys go with it; its packets are no longer served and go with their segments |

**DEPOT_INFO (0x07).** Empty request. Response body:

| Bytes | Field | Notes |
|---|---|---|
| 1 | password set | 0 or 1 |
| 1 | unlocked | 0 or 1, this session |
| 1 | transport | 0 USB or hardware serial, 1 BLE, 2 web endpoint through the radio's access point |
| 1 | channels | depot channels held |
| 1 | max channels | 9 |
| 1 | store state | as `mk_status.store_state` |
| 4 | store bytes | log space |
| 4 | store used | bytes in live segments |
| 4 | running time | seconds ([request freshness](#request-freshness)) |
| 1 | faults | as in `HELLO` |
| 1 | ESP-NOW | 0 off, 1 on ([depot settings](#depot-settings)) |
| 1 | ESP-NOW channel | 1 to 13 |

21 bytes. Fields are only appended.

Both password ops are chunked so a 63-byte password fits at any F: a password of up to F - 5 bytes takes one part, a longer one two.

**UNLOCK (0x08).** Data: the password. Response `OK` or `DENIED`, the same whether no password is set, the password is wrong or out of range, or guessing is held off.

**SET_PASSWORD (0x09).** Data: the new password. Response `OK` once persisted, `BAD_FRAME` for a length outside 8 to 63, `LOCKED` if a password is set and the session is not unlocked.

**DEPOT_CHANNEL (0x0A).** Request body: index (1), from 0. Response body: channels (1), then for the channel at that index in slot order: channel hash (1), depot ID (4), store epoch (2), held packets (4), oldest held seconds (4), area path count (1), area paths digest (4). 21 bytes. The digest is SHA-256 over the record's area path count and paths, bytes 0-3, so the app can check them against what it sent. An index at or beyond the count gets `OK` with channels only.

**DEPOT_RESET (0x0B).** Request body: `WIPE` (4 ASCII bytes); anything else is `BAD_FRAME`. The core answers it and flags the reply for a wipe (`MK_PROTO_WIPE`); the firmware then durably records that a wipe is pending and deletes every depot-channel keyed record, the password record and the platform's ceiling record, answers `OK`, erases the whole store device in bulk (the flash partition or chip, or every segment header of the store file on microSD), clears the pending mark and reboots. A start that finds the mark finishes the wipe before the core starts, so a power cut during the erase still completes the reset. If the mark cannot be recorded, the firmware erases first and answers after; if the erase fails too, it answers `0x87` (`MK_ERR_STORAGE`) instead of `OK`, and the client reports the reset failed. At the next start the core finds no depot channel and a blank log, so a channel provisioned afterwards starts in a new epoch. The depot settings record goes too. Member-role records and MeshCore settings are untouched. Any reply still waiting for a write the wipe drops is answered `LOCKED`. Between the `OK` and the reboot the depot is erasing and answers nothing.

**After sending `DEPOT_RESET`** a client treats any of these as a reset in progress, not a failure: no reply after its resends (the `OK` was lost, or the depot erased first), `NO_SESSION` (a resend reached the rebooted depot), or the link dropping (native USB goes away at the reboot). It closes the port, reconnects (link up, the stock handshake, `HELLO`), trying for about 90 s, and reports the reset done only when `DEPOT_INFO` shows no password and no channels. `OK` itself is reported as done: the depot is erasing and will reboot.

**A depot that failed to start** (its store or core did not come up) still takes `DEPOT_RESET` over USB, so the reset recovers it. Such a depot is a repeater build that answers `HELLO` with `UNKNOWN_OP`, which no other build does: a stock repeater answers `RESP_CODE_ERR`, and a Meshkeep radio whose core runs answers `HELLO` with `OK`. When the user has asked for a reset and `HELLO` gets that answer, the client sends `DEPOT_RESET` without a session. The stopped depot answers it without the `NO_SESSION` check of the status order (it has no sessions), and answers every other Meshkeep op `UNKNOWN_OP`.

**DEPOT_ANNOUNCEMENTS (0x0C).** Request body: index (1), from 0. Response body: channels (1), then for the channel at that index in slot order a count k (1) and k entries, newest first:

| Bytes | Field | Notes |
|---|---|---|
| 4 | depot time | running time in seconds when sent |
| 1 | kind | 0 idle, 1 new prefixes |
| 1 | where | 0 zero-hop, 1 to 8 area path n, 0xFF a reversed arrival path |
| 1 | prefixes | number listed |

At most 8 entries, so at most 58 bytes, within F - 4 at the smallest F. An index at or beyond the count gets `OK` with channels only. The depot keeps the last 8 announcements per channel in RAM; a reboot clears them. The [web interface](web-interface.md#depot-page) shows them.

### Depot settings

Depot-wide settings, persisted by the firmware beside the password and kept across reboots. `DEPOT_RESET` returns them to their defaults.

| Setting | Values | Default |
|---|---|---|
| ESP-NOW | 0 off, 1 on | 1 on |
| ESP-NOW channel | 1 to 13 | 1 |

What they do is in [ESP-NOW sync](#10-esp-now-sync). A depot without ESP-NOW (nRF52) reports both as 0.

**DEPOT_SETTINGS (0x0D).** Request body: ESP-NOW (1), ESP-NOW channel (1). Settings are only appended; a shorter body leaves later settings unchanged, and a body with none is `BAD_FRAME`. Response `OK` once persisted, and the settings take effect at once; `BAD_FRAME` for a value out of range, for a body longer than the settings this depot knows, or for any body on a depot without ESP-NOW. An app sends no more settings than the depot reports in `DEPOT_INFO`. They are read back in `DEPOT_INFO`.

### Sequences

Claim and add:

```
app                                   depot
 |-- stock handshake --------------->|   serial: tells the build
 |<- DEVICE_INFO, or RESP_CODE_ERR --|
 |-- HELLO ------------------------->|
 |<- OK: roles depot ----------------|
 |-- DEPOT_INFO -------------------->|
 |<- OK: no password, 0 channels ----|
 |-- SET_PASSWORD (p) -------------->|
 |<- OK -----------------------------|   unlocked
 |   draw D, derive keys, build record
 |-- CONFIGURE 0/2: 1, record ------>|   mk_configure(DEPOT_CHANNEL)
 |<- CONTINUE 1 ---------------------|
 |-- CONFIGURE 1/2: record --------->|
 |<- OK -----------------------------|   slot, new epoch E
 |-- DEPOT_CHANNEL 0 --------------->|
 |<- OK: 1, hash, D, E, 0, 0, a, dg -|
 |   pin D in the invite
 |-- HELLO ------------------------->|   drops the unlock
 |<- OK -----------------------------|
```

A record of up to 167 bytes fits one part at F = 173; the largest takes three. Each password op fits one part at F = 173. On a depot already claimed the app sends `UNLOCK` instead of `SET_PASSWORD`, then reads `DEPOT_CHANNEL` before adding ([depot ID](#depot-id)). After the event it unlocks and sends `CONFIGURE` kind 4 for each D. Every write here is idempotent, so the app resends after a lost reply.

### Platforms

| App | USB serial | BLE | Depot web page |
|---|---|---|---|
| Android | yes, USB OTG | depots built on the companion | ESP32: in the browser, or the app over the depot's access point ([web console](web-console.md#transports)) |
| Windows, macOS, Linux | yes | depots built on the companion | ESP32: in the browser, or the app over the depot's access point ([web console](web-console.md#transports)) |
| iOS | no | depots built on the companion | ESP32: in the browser, or the app over the depot's access point ([web console](web-console.md#transports)) |
| Web build | Web Serial: Chromium-based browsers only, not Safari or Firefox | Web Bluetooth: Chromium-based browsers only | no: a page served over HTTPS cannot open the depot's plain `ws://` endpoint; use the depot's own page |

An nRF52 depot built on the repeater (a solar RAK4631, say) has neither WiFi nor a BLE companion interface, so it is provisioned from Android, a computer or a Chromium browser. `DEPOT_RESET` needs USB, so not from iOS.

## 9. Invite

The invite is how an organiser puts a station inside an event channel. **Anyone holding it is a member**: it carries the channel secret, so it is shared like a password, in person as a QR code or in a closed organisers' group.

### Bytes

| Bytes | Field | Notes |
|---|---|---|
| 1 | format | 1 |
| 2 | invite version | increases with every reissue for this channel |
| 16 | channel secret | |
| 4 | valid from | Unix seconds |
| 4 | valid until | Unix seconds |
| 1 | depot count d | at most 8 |
| 4d | depot IDs | pinned |
| 1 | region length r | 0: floods unscoped |
| r | region name | hashtag region for scoped floods; rules below |
| 1 | name length | at most 32 |
| n | event name | UTF-8 |
| 0 or 1 | ESP-NOW channel | optional, 1 to 13; absent means 1 |

Two depots, a 12-character region and a 24-character name make 74 bytes. The ESP-NOW channel is the last byte, present only when the event's depots use a channel other than 1; readers take its presence from the length. A reissued invite, including the one the depot web page shows after provisioning, keeps it. An invite update never carries it, so changing the channel means a new invite version scanned again.

**Region names.** `#` followed by 1 to 29 characters from `a-z`, `0-9` and `-`, so at most 30 in all. Repeaters refuse most punctuation, cut longer names silently (which changes the key), and the key is case-sensitive ([firmware facts](firmware-facts.md#regions-flood-scopes)). A new invite has no region unless the organiser asks for one ([web console](web-console.md)); the app then generates the name from the event name in lower case with other characters dropped and a short random suffix, for example `#reading-half-k3f9`, and refuses any name outside these rules.

### Encoding

`MESHKEEP:` followed by the bytes in base32 (RFC 4648 alphabet, no padding). Upper case and digits fit QR alphanumeric mode: the 74-byte example is a 128-character string, a version 6 QR code at error correction M (or 5 at L). The string can also be pasted into a closed organisers' group. Never send it over MeshCore: it carries the channel secret.

### Validity and revocation

- Apps send on the channel only inside the validity window, judged by the phone's clock. Outside it they still show history and let members read depots. A Meshkeep firmware radio running without an app and without a set clock treats the window as advisory and ignores it.
- A higher invite version replaces a lower one for the same channel secret.
- **Revoke a depot** (lost, retired): issue a new version without it. Members stop counting it for Stored, and messages held only there go back to retrying ([ADR 0017](adr/0017-delivery-guarantee-v2.md)). The new version can be scanned again or sent on air as an invite update.
- **Close the event or lock someone out** (a stolen depot or radio): issue an invite with a new channel secret, out of band. Anything holding the old secret, or an old K_depot, can still inject on the old channel, which nobody uses any more.

### Invite update (inner kind 3)

Carries a new invite version on air, without the secret.

| Bytes | Field |
|---|---|
| 2 | invite version |
| 4 | valid until |
| 1 | depot count d |
| 4d | depot IDs |

Members apply it if the version is higher than theirs and show who sent it. Any member can send one; version 1 trusts members, as the organiser chose them.

## 10. ESP-NOW sync

**Deferred past version 1.** Bulk sync between radios a few tens of metres apart, over ESP-NOW instead of LoRa ([ADR 0011](adr/0011-esp-now.md)). It serves three cases: depot to depot at one site or event HQ, a member's ESP32 companion passing a depot (checkpoint sync), and older history for a member at a depot. Only ESP32 radios with Meshkeep firmware take part: depots and Meshkeep companions. nRF52 boards, stock companions and phones do not; they sync over LoRa.

Upstream's stock ESP-NOW bridge is out of scope for version 1. Meshkeep never uses the bridge secret and does not parse bridge frames, which start `C0 3E` ([firmware facts](firmware-facts.md#esp-now)); Meshkeep frames start 0x6B, and a radio drops any frame it cannot parse and authenticate. A depot beside a bridging repeater uses a different channel from the bridge.

### Radio

| Fact | Value |
|---|---|
| ESP-IDF in the meshcore-dev ESP32 build | v4.4.7 |
| Data per ESP-NOW frame | at most 250 bytes |
| Peer table | 20 peers |
| Default rate | 1 Mbps |
| Unicast | MAC-layer acknowledgement and retry; the application still acknowledges, since delivery to the application is not guaranteed |
| Channel | ESP-NOW uses the channel the radio's WiFi is on; peers on another channel are not heard |

Sources in [firmware facts](firmware-facts.md#esp-now).

- **Frames.** Every Meshkeep frame fits 250 bytes. ESP-NOW's own encryption is not used: frames are authenticated and encrypted here, as link packets are, and no peer is added with a key.
- **Channel.** ESP-NOW runs on the radio's current WiFi channel. A depot's channel is a depot-wide setting, `ESPNOW_CHANNEL` (**Proposed** default 1), set with `DEPOT_SETTINGS` ([depot settings](#depot-settings)). Companions learn it from the invite ([section 9](#bytes)), else use 1. Depots join no WiFi network ([web interface](web-interface.md#wifi)), so a depot stays on its setting, and its own access point, when on, uses the same channel. A companion that joins a WiFi network is on that network's channel.
- **Peers.** Broadcast for beacons; unicast for sessions, with a peer entry added at the hello and removed when the session ends. A depot holds at most `ESPNOW_SESSIONS` (**Proposed** 4) sessions at once, which keeps it well inside the peer table.
- **When it listens.** ESP-NOW needs the WiFi radio in station mode, not an access point or an association. On ESP32 depots it runs whenever the depot is on, under the ESP-NOW [depot setting](#depot-settings) (`espnow`, on or off, default on), whatever the access point is doing. On companions it is off unless the member turns it on.
- **Power.** Listening keeps the WiFi receiver on all the time, an estimated 100 mA more than a LoRa-only depot, about 8 Wh a day at 3.3 V. A solar depot that must sync needs panel and battery sized for that; otherwise the organiser turns `espnow` off for it and it syncs over LoRa only. Bench test 9 measures the current. A companion with ESP-NOW on pays the same while it is on.

### Keys

```
B_link(D) = HMAC-SHA256(K_lmac(D), "meshkeep espnow link")   ; member and depot D
B_depot   = HMAC-SHA256(K_depot,   "meshkeep espnow depot")  ; members and every depot of the channel
S         = HKDF-Expand(B, "meshkeep espnow session" || Ni || Nr, 48)
K_se      = S[0..16]                                         ; session body, AES-128-CTR
K_sm      = S[16..48]                                        ; session MAC
```

A depot derives both from what provisioning gives it ([section 8](#8-depot-provisioning)); nothing new is provisioned. A member derives them from K. A session between a member and depot D uses B_link(D), so only D (or a member) can answer as D, exactly as on LoRa. A session between two depots uses B_depot, the only key two depots of a channel share. The labels keep these keys apart from other uses of K_lmac(D) and K_depot: link MAC inputs start with 0x6B, and trailer inputs are `1 + 16m` bytes long, which neither label is.

### Frames

| Offset | Bytes | Field |
|---|---|---|
| 0 | 1 | magic 0x6B |
| 1 | 1 | version (bits 7-4, 1) and frame kind (bits 3-0) |
| 2 | | by kind |

| Kind | Name | Sent by |
|---|---|---|
| 1 | beacon | depot, broadcast |
| 2 | hello | member or depot opening a session |
| 3 | hello reply | depot |
| 4 | session frame | both; the body names an op |

ESP-NOW frame kinds are their own namespace: link packets never go on ESP-NOW and these frames never go on LoRa.

**Beacon (kind 1).** Sent every `BEACON_INTERVAL` (**Proposed** 1 s) while ESP-NOW is on. Not authenticated: it only invites a hello.

| Bytes | Field | Notes |
|---|---|---|
| 1 | c | channels served |
| 9c | entries | per channel: channel hash (1), depot ID (4), set tag (4) |

Size `3 + 9c`. The set tag is `HMAC-SHA256(B_depot, fingerprint)[0..4]`, with the fingerprint as in announcements, so two depots holding the same set show the same tag and an outsider learns only when a set changes. Channel hashes and depot IDs are already in clear on LoRa.

**Hello (kind 2).**

| Bytes | Field | Notes |
|---|---|---|
| 4 | depot ID | the responder |
| 1 | role | 0 member, 1 depot |
| 4 | initiator ID | the initiating depot's ID; zero from a member |
| 8 | Ni | random |
| 8 | MAC | HMAC-SHA256(B, bytes[0..19])[0..8] |

Size 27. B is B_link(responder) for a member, B_depot for a depot. A depot serving several channels tries each channel's key; the MAC tells which.

**Hello reply (kind 3).**

| Bytes | Field | Notes |
|---|---|---|
| 4 | session ID | random, unique among the responder's open sessions |
| 8 | Nr | random |
| 8 | MAC | HMAC-SHA256(B, Ni \|\| bytes[0..14])[0..8] |

Size 22. The initiator accepts it only if the MAC verifies with its own Ni. Both sides then derive K_se and K_sm. With no reply after `ESPNOW_WAIT` the initiator sends a new hello with a new Ni, at most 3 hellos per attempt. A depot with `ESPNOW_SESSIONS` in use ignores hellos.

**Session frame (kind 4).**

| Offset | Bytes | Field | Notes |
|---|---|---|---|
| 2 | 4 | session ID | |
| 6 | 1 | direction | 0 initiator to responder, 1 back |
| 7 | 4 | seq | per direction, from 1 |
| 11 | b | body | AES-128-CTR under K_se |
| 11+b | 8 | MAC | HMAC-SHA256(K_sm, bytes before it)[0..8] |

Overhead 19 bytes, so a body is at most 231. Counter block: `session ID (4) || direction (1) || seq (4) || 0 (3) || block counter (4, big-endian, from 0)`. Every frame sent, a retry included, takes the next seq: a seq is never reused under one session key, since that would repeat keystream. Sessions are looked up by sender MAC address and session ID, since only the responder picks the ID. A receiver drops a frame whose MAC fails, whose direction is its own, or whose seq is not above the last it accepted in that direction; gaps are allowed, since requests are retried. Body: op (1), then arguments.

### Replay protection

Both sides contribute a fresh random nonce, so session keys are new every session and a recorded session cannot be replayed into a new one. Within a session, direction and seq stop reflection and replays. No depot time stamp or replay cache is needed. A recorded hello still draws a reply, so a depot keeps the Ni of the last 64 hellos it answered and ignores repeats, and drops a session that sends no valid session frame within 1 s of its reply. Anyone in ESP-NOW range could jam 2.4 GHz anyway; these rules only bound what a replayer of recorded hellos can hold open.

### Ops

| Op | Name | From | Arguments | Answer |
|---|---|---|---|---|
| 1 | summary | depot | below | none |
| 2 | list | puller | since (4, arrival index, exclusive), max (1, at most 22) | list reply |
| 3 | list reply | depot | flags (1, bit 0 more), through (4), n (1), entries (10n) | |
| 4 | get | puller | n (1, at most 28), content hashes (8n) | a packet per held hash; a status if any is not held |
| 5 | packet | depot | stored payload in [canonical form](#4-packet-identity), to the end of the body | |
| 6 | check | member | n (1, at most 28), content hashes (8n) | status |
| 7 | status | depot | code (1, as for [link kind 3](#status-link-kind-3), 1 and 2 unused), n (1), bitmap (4, bit i: entry i held) | |
| 8 | put | member | a payload in canonical form, to the end of the body | status, n = 1 |
| 9 | bye | either | none | |

A list entry is the packet's full content hash (8) and its age at the depot (2, in 10-minute units of running time, saturating). Full hashes, not prefixes, because a prefix match would hide a missing packet and ESP-NOW has room. `since` is not rounded. List, get and check are answered from the store as on LoRa; there are no reply limits over ESP-NOW. A puller has at most one request outstanding. The depot sends each answer frame after the previous one's send callback; the puller waits `ESPNOW_WAIT` (**Proposed** 300 ms) after the last frame of an answer, asks again for what is missing, and ends the session after 3 unanswered requests in a row. Either side ends a session after 5 s with no valid frame, or with bye.

**Summary.** The depot's first session frame, before anything else.

| Bytes | Field |
|---|---|
| 2 | store epoch |
| 4 | depot time |
| 1 | flags: bit 0 `FULL`, bit 1 `STUCK` |
| 4 | first held index |
| 4 | newest index |
| 4 | held |
| 2 | oldest held age |
| 4 | fingerprint |

Fields as in [announcements](#announce-link-kind-1), with first held index 0 when nothing is held. In a session between depots both send one; in a member session only the depot does. The summary is MACed under keys bound to the initiator's fresh nonce, so for a member it confirms D's epoch and its depot time exactly as a MACed reply to its own request does ([epoch](#depot-identity-and-the-store-epoch), [freshness](#request-freshness)); its statuses are check answers, with the differences in custody below, and its list replies are list replies to the [outbox](state-machines.md#1-outbox-sender-per-message) and [member sync](state-machines.md#2-member-sync-per-member-per-pinned-depot). If the depot's epoch changes during a session, it ends the session.

**Receiving packets.** A packet answering a get is verified as a replay is: its content hash is one asked for and the trailer verifies under K_depot; a member also checks the inner tag. A depot appends it with an empty arrival path and running time at arrival set to now minus the peer's age for it (at least 0), so its age carries over from depot to depot, and never queues it for announcement ([announcer](state-machines.md#announcer)). A depot appends a put by the normal admission rule (trailer, content hash not held), with an empty arrival path, and queues it as a new arrival, so its prefix goes out zero-hop like a flood heard there. It answers once the record is durable, or at once if the packet was already held; the bit is clear if the trailer fails, and the code is 3 when `STUCK`.

### Depot to depot

- A depot that hears a beacon entry for a channel it serves, from another depot ID, with a set tag unlike its own, opens a session if its depot ID is the lower, both read as unsigned little-endian uint32 (bytes `01 00 00 00` is 1, lower than `00 01 00 00`, 256), and the retry gate allows: `DEPOT_SYNC_GAP` (**Proposed** 1 minute) since its last attempt with that depot if that session completed, else `ESPNOW_RETRY` (**Proposed** 10 s) doubling per failed attempt in a row, at most `DEPOT_SYNC_GAP`. An attempt is a hello sent; it completes when both sides have pulled and said bye.
- Each side then pulls from the other: list from its cursor for that peer, get what it lacks. The cursor is the `through` of the last list reply, per peer depot ID and peer epoch, RAM only; a new peer epoch or a restart starts from the peer's first held index.
- A `FULL` depot does not pull an entry whose age at the peer is greater than its own oldest held age, so it does not take back what it has just evicted. Since a synced packet keeps its age, this holds after a restart too. Ages are running time at each depot and leave out time powered off, so this is approximate; a packet re-taken at the margin is held once and evicted again in turn.
- A `STUCK` depot pulls nothing; it still serves.
- Depots do not check each other against an invite they never see. A retired depot that still holds K_depot can sync until the channel secret changes, as it can still store on LoRa; everything it gives must pass the trailer.

Fingerprints drift between depots that evict at different times ([open points](#open-points) 5), so two `FULL` depots at one site sync every `DEPOT_SYNC_GAP`. With cursors that is a summary each way and one short list.

### Member to depot

- A Meshkeep companion that hears a beacon entry naming a depot pinned for one of its channels opens a session when its outbox holds a message not yet Stored by that depot in its confirmed epoch and the depot is not marked not storing, when it has not completed a session with it in the last `MEMBER_SYNC_GAP` (**Proposed** 2 minutes), or when the user asks for older history. The same retry gate as between depots applies, with `MEMBER_SYNC_GAP` in place of `DEPOT_SYNC_GAP`: after a completed session the outbox alone does not open another for `MEMBER_SYNC_GAP`.
- Order within a session, most important first, so a short pass at a checkpoint does the work that matters:
  1. **Custody.** Check the content hashes of the attempts of every outbox piece the depot has not stored in its confirmed epoch, then put the newest attempt already sent of each piece it lacks. A held bit, from a check or a put, is a custody record for that depot, epoch and attempt, as a check answer on LoRa is. The put is the resend: it draws no new attempt value, does not count towards the two-resend rule, and a not-held answer sends nothing on LoRa. Code 3 marks the depot not storing, as on LoRa ([outbox](state-machines.md#transitions)).
  2. **New since the cursor.** List from the member's cursor and get what it lacks, as LoRa catch-up does but without the `CATCHUP_LORA` window.
  3. **Older history**, last: list from the depot's first held index up to the member's history floor for the depot (the lowest arrival index it has listed in the confirmed epoch, [member sync](state-machines.md#2-member-sync-per-member-per-pinned-depot)), and get what it lacks; the floor drops as it goes. A member may pull anything the depot holds for the channel; it is a member and could fetch the same over LoRa.
- A session cut short resumes where it stopped at the next one.
- Older history pulled this way is a whole-store list in the confirmed epoch, which is what the [display rules](state-machines.md#display-rules) need to show a gap as expired.

### Cost

Nothing here uses LoRa, except the zero-hop announcement of what members put. At ESP-NOW's default 1 Mbps a session is estimated to move a hundred or more packets a second; bench test 9 measures it.

## Constants

All Proposed.

| Constant | Value |
|---|---|
| `data_type` | 0xFF6B (placeholder, testing range) |
| Channel secret length | 16 bytes |
| HKDF salt | `"meshkeep"` |
| Key labels | `"meshkeep v1 enc"`, `"meshkeep v1 mac"`, `"meshkeep v1 obj"` (digest); version-free: `"meshkeep depot"`, `"meshkeep link enc"`, `"meshkeep link mac"` |
| Admission trailer | 16 bytes |
| Inner tag, link MAC | 8 bytes |
| Max inner record D | 125 bytes |
| Text per packet | 101 bytes |
| Inner version | 1 |
| Inner kinds | 1 text, 2 coded symbol, 3 invite update |
| Attempts per message | 0 to 15 |
| Gap chase window | 32 sequence numbers |
| Long message | at most 4 source symbols of 90 bytes, 359 bytes of text; K + 1 pieces |
| Raw magic | 0x6B |
| Link kinds | 1 announce, 2 request, 3 status, 4 list, 5 replay, 6 batch, 7 push symbol |
| Request ops | 1 list, 2 get, 3 check, 4 need, 5 push |
| Prefixes per announcement | at most 16 |
| Prefixes per get, entries per list | 16, 32 |
| Hashes per check | 8 |
| Max request path | 32 bytes |
| Request time stamp | depot running time in seconds; epoch checked first; answered from now - 2 h to now + 60 s and at or after the restart point; in its own epoch, later than now + 60 s or older than 24 h dropped |
| Time ceiling | raised by 30 minutes, written twice; a start resumes 2 minutes past it |
| Replay cache | answered requests only, until 2 hours past their time stamp, 512 tags; full refuses; per channel; emptied at an epoch change |
| Stale-request allowance | 1 status per path per 10 minutes, 6 per hour, 24-hour horizon |
| Reply limits | 17 per request; 32 per reply path per 10 minutes; 120 per hour |
| Push batch | at most 32 packets; at most 3 need rounds; repair ESIs below K + 256 |
| `TURNAROUND`, `BURST_GAP`, `PUSH_QUIET` | 200 ms, 400 ms, 20 s ([sharing the channel](state-machines.md#sharing-the-channel)) |
| Push listener | at most 96 unchecked symbols per batch; at most 4 decoders without the batch packet; at most K + 3 decodes per search and 256 per push round across its decoders, then gets |
| Invite format, max depots | 1, 8 |
| Depot channels per depot | 9 |
| Area paths per depot channel | at most 8, each at most 32 bytes of path |
| Depot ops | 0x07 `DEPOT_INFO`, 0x08 `UNLOCK`, 0x09 `SET_PASSWORD`, 0x0A `DEPOT_CHANNEL`, 0x0B `DEPOT_RESET`, 0x0C `DEPOT_ANNOUNCEMENTS`, 0x0D `DEPOT_SETTINGS` |
| Depot settings | ESP-NOW on (default), channel 1 to 13 (default 1) |
| Provisioning password | 8 to 63 bytes; PBKDF2-HMAC-SHA256, 16-byte salt, 4096 iterations; one persisted failure count, 5 failures then 60 s between tries; unlock idles out after 10 minutes |
| Web endpoint | WebSocket `/mk`, one frame per binary message; trusted only through the radio's own access point |
| Repeater serial frame timeout | 1 s from the `<` |
| ESP-NOW frame kinds | 1 beacon, 2 hello, 3 hello reply, 4 session frame |
| ESP-NOW ops | 1 summary, 2 list, 3 list reply, 4 get, 5 packet, 6 check, 7 status, 8 put, 9 bye |
| ESP-NOW key labels | `"meshkeep espnow link"`, `"meshkeep espnow depot"`, `"meshkeep espnow session"` |
| ESP-NOW frame | at most 250 bytes; session body at most 231 |
| ESP-NOW list entries, hashes per get or check | 22, 28 |
| `ESPNOW_CHANNEL` | WiFi channel 1 by default; set by the depot settings |
| `BEACON_INTERVAL` | 1 s |
| `ESPNOW_SESSIONS` | 4 per depot |
| `ESPNOW_WAIT` | 300 ms; 3 unanswered requests end a session; 5 s idle ends a session |
| Hello replay guard | last 64 Ni answered; 1 s for the first session frame |
| `DEPOT_SYNC_GAP`, `MEMBER_SYNC_GAP` | 1 minute, 2 minutes |
| `ESPNOW_RETRY` | 10 s, doubling per failed attempt, at most the sync gap |

## Open points

1. **data_type registration.** Request a value in 0100-FEFF once the bench works.
2. **Path hash size.** The app writes 2-byte path hashes on every packet it builds (section 2). Which UK repeaters forward them needs checking on air (bench test 7).
3. **Data budget.** 125 bytes is set by host depots on stock companions. Firmware depots would allow 141 (117 of text); that would be version 2.
4. **Request paths are not verified.** A request arrives with its path consumed, so a depot cannot check the reply path it names. The MAC limits this to members; the reply limits bound it.
5. **Fingerprint drift.** Two depots evicting at slightly different times never match exactly. Good enough to trigger an [ESP-NOW sync](#10-esp-now-sync); not a basis for LoRa reconciliation.

## Test vectors

The version 1 vectors are generated from the reference code in [meshkeep-core](https://github.com/meshkeep/meshkeep-core) and published at the tag `vectors-v1` as [`vectors/v1.md`](https://github.com/meshkeep/meshkeep-core/blob/vectors-v1/vectors/v1.md) (readable) and [`vectors/v1.json`](https://github.com/meshkeep/meshkeep-core/blob/vectors-v1/vectors/v1.json) (inputs and outputs per vector, hex). They cover: HKDF keys; a text record with its counter block, tag, `GRP_DATA` payload, canonical form, content hash, prefix and companion channel data; the same payload with other MAC bytes; attempt 1; a two-symbol long message; raw packet routes; each link kind with fixed request tags; a K = 3 push batch decoded with one stored packet missing and with the batch packet missing; an invite, its base32 string and an invite update; and a region key and transport code for a generated region name. Every vector opens with the matching `open` function, and the core's tests fail if regenerating changes them. Like the rest of this document they are **Proposed** until the format is frozen.

Not covered, because they need stock firmware: a stock companion receiving the text packet as channel data, and a stock repeater's key and code for the region name. They are bench tests 4 and 1 ([open questions](open-questions.md#bench-tests)).

Not yet covered: [ESP-NOW sync](#10-esp-now-sync), which needs B_link(D) and B_depot, a hello and hello reply with fixed nonces, the session keys, and one session frame of each op.
