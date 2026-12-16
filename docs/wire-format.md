# Wire format

Byte-level layout of everything Meshkeep version 1 puts on air, plus the invite. It follows the [architecture](architecture.md), the [decision records](adr/) and the [state machines](state-machines.md). Facts about MeshCore are checked against meshcore-dev/MeshCore commit [`a292187`](https://github.com/meshcore-dev/MeshCore/tree/a2921870ce519bc05db29e1a8aa6d717ba19624c) and collected in [firmware facts](firmware-facts.md).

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

Everything between members and depots is `RAW_CUSTOM` (payload type 0x0F) along a path or zero-hop. Repeaters forward these hop by hop and never flood them; the final hop transmits with an empty path. Every radio that hears any hop logs it (`PUSH_CODE_LOG_RX_DATA`, before filtering), so a connected app also hears link packets passing through its area.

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

**Store epoch** is 2 random bytes chosen whenever the depot's store for a channel is created or recreated (first boot, wipe, replacement, unrecoverable corruption). Arrival indices and send counters restart with it. The first packet stored in an epoch has arrival index 1. A member that confirms a new epoch treats everything it believed held there as not held ([ADR 0017](adr/0017-delivery-guarantee-v2.md)). A wiped depot that happens to draw its old epoch again (1 in 65536) is not detected; the same odds apply to sender epochs.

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

**Time ceiling.** Running time is kept like the send counters: the depot holds a durable time ceiling ahead of use and never reports (in an announcement or status), compares against or runs its clock past that ceiling. A raise moves it up by `TIME_RESERVE` (**Proposed** 30 minutes) and is written twice, and on microSD also to the keyed records, before any time above the old ceiling is used ([depot store](depot-store.md#writing)). A depot that cannot raise (`STUCK`) holds its clock at the ceiling. At each start the depot resumes at the highest ceiling it finds plus `START_SKIP` (2 minutes); that value is its **restart point** R. So within an epoch running time never goes backwards, and every time any earlier start reported is below R.

**How members learn depot time.** Announcements and statuses carry the depot's running time. A member keeps, per depot, the largest depot time it has taken from any announcement in D's current confirmed epoch whose MAC verifies, replayed or not, and from any status answering a request it sent, and stamps requests with exactly that value: it does not extrapolate. Its local clock decides only when the value is too old to use: once it was learned more than 2 hours ago, the member stamps 0. The value is RAM only; after a member restart it stamps 0 until it learns one. Since no depot reports a time beyond its saved ceiling, and a restart resumes above it, an honest member's stamp is never ahead of the depot's clock in the same epoch. On an announcement from an epoch it has not confirmed, the member stamps the confirming list with that announcement's depot time, and on confirming a new epoch from any reply (a list, or a code 1 status) replaces its value with that reply's, since a new log may restart lower. A member with no value stamps 0.

**What the depot keeps.** A replay cache: the tag and time stamp of each answered request, until the time stamp is 2 hours old; at most 512 entries (4 KB). Only a request that is answered enters it (an over-limit code 2 status counts as an answer; a code 3 status does not, so a `STUCK` depot, whose clock and so cache expiry are held, keeps telling senders it is not storing), so stale, old-epoch, dropped and unauthenticated requests never touch it. A request that would be answered when the cache is full is dropped and not cached; no entry is evicted. And its restart point R.

**Rules**, in order, for a request whose MAC verifies, with `now` the depot's running time when it arrives:

| Request | Depot action |
|---|---|
| tag in the replay cache | dropped |
| another epoch, whatever its time stamp | not answered; one status with code 1 (below) |
| time stamp after `now + 60 s` | dropped |
| time stamp other than 0 and before `now - 24 h` | dropped |
| time stamp at or after R, and from `now - 2 h` to `now + 60 s` inclusive | answered and the tag cached; dropped if the cache is full |
| anything else: 0, 2 to 24 hours old, or before R | not answered; one status with code 1 (below) |

A code 1 status comes from a separate allowance: 1 per reply path per 10 minutes, 6 per hour in total, not counted against the reply limits. It carries the depot's current epoch and time, so a member or sender holding an old epoch, or a time from before a new log, learns the new epoch from it even when it never hears the depot's announcements. The epoch is checked first for that reason: after a new log, members' stamps may be far ahead of the depot's clock.

The answered range is fixed at the moment of receipt. A dropped or stale request is never cached, so a recorded copy is judged afresh each time it is replayed, against a later `now`. It can only have become answerable if it was once ahead of the depot's clock, and no request with a valid MAC is: honest stamps are times the depot reported, which never exceed its clock in that epoch. The 60 s allowance is margin only.

A cached tag stays until its time stamp is 2 hours old, so a replay of an answered request is dropped while it is fresh and is stale after. An outsider replaying recorded requests therefore costs the depot nothing while they are cached, at most 6 short statuses an hour after that, and nothing once they are 24 hours old (a request stamped 0 keeps drawing from the allowance). Only members can fill the cache, and a full cache refuses new requests rather than forget a live tag.

**Restart.** The replay cache is RAM only. Every time an earlier start reported, and so every stamp an earlier start answered, is at most its ceiling, so more than 2 minutes below R, and nothing stamped before R is answered. A member's first request after a restart is therefore not answered: it gets a code 1 status carrying the new time, or the member takes the time from the next announcement, and resends.

**Epoch change.** The replay cache carries on across a channel's epoch change. A request names the epoch it was made for, so one recorded before the change is never answered after it. Only on the unrecoverable path ([depot store](depot-store.md#recovery)), where every epoch changes, can running time go backwards.

**Cost.** The tag and time stamp add 8 bytes to every request, about 0.06 s; the epoch, send counter and depot time add 10 bytes to every announcement, about 0.1 s.

### Status (link kind 3)

| Bytes | Field | Notes |
|---|---|---|
| 4 | depot time | the depot's running time in seconds, so the member can refresh its value |
| 1 | code | 0 done, 1 stale or wrong epoch (take the depot time and resend), 2 over limit (try later), 3 not storing (see below) |
| 1 | n | entries the bitmap covers |
| 2 | bitmap | bit i set: entry i of the request is held |

Size 28. A check is always answered with a status; a get with replays for what is held and a status if anything is not. A depot whose store is full and cannot evict, or that is otherwise unable to store, answers checks with code 3, so senders stop resending to it.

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

A request is cheap and its replies are not, so a depot bounds what any requester, genuine or replaying, can make it send: at most 17 packets per request, at most 32 per reply path in 10 minutes, and at most 120 in any hour across all requests. Over a limit it sends one status with code 2 per path per 10 minutes, then nothing. These are abuse bounds, not airtime limits.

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

### Order and feedback

1. The depot sends the batch packet, then the symbols the requester asked for: with one requester and a missing bitmap, exactly those source symbols, as push symbols (link kind 7) with ESI below K; otherwise `count + 2` repair symbols (ESI K upwards).
2. Other listeners in the area that still lack packets wait a random 2 to 10 seconds, cancel if they hear a need for the same batch with a count at least theirs, and otherwise send their own need.
3. The depot sends `max(count) + 1` more repair symbols per round, at most 3 rounds per batch.
4. A failed decode falls back to gets.

Source symbols go as push symbols, not replays, because only a push symbol carries the batch ID and ESI that let every listener feed it to the decoder.

## 7. Versioning

- One `data_type` for all versions.
- Bytes 0-15 of the inner record keep their layout in every version, and the sequence counts records of every version, so a member running an older version sees a placeholder, never a silent gap.
- Inner key labels carry the version; a new inner version derives new inner keys. Depot and link key labels carry none, so depots need no re-provisioning for a new inner version.
- A receiver ignores link kinds, ops and versions it does not know; a depot stores every inner version, because it checks only the trailer and never looks inside.
- Sizes (D 125, T 90, at most 4 source symbols, at most 32 per batch) belong to version 1.

## 8. Depot provisioning

Done off air, by the organiser's app over USB or the depot's local web page. Per channel the depot receives:

| Bytes | Field |
|---|---|
| 1 | channel hash |
| 4 | depot ID |
| 32 | K_depot |
| 16 | K_lenc(D) |
| 32 | K_lmac(D) |
| 1 | area path count a, at most 8 |
| a x (1 + P) | area paths: path_len and path to each repeater along the event route |

Area paths come from the event plan. The depot announces along them at its idle rate even when no traffic has arrived from that area, so a station that has never had a flood stored still learns a path to the depot ([state machines](state-machines.md)).

A depot serves only channels it has been provisioned for. It needs no clock and does not enforce the invite's validity window; the organiser removes a channel from it after the event.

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

Two depots, a 12-character region and a 24-character name make 74 bytes.

**Region names.** `#` followed by 1 to 29 characters from `a-z`, `0-9` and `-`, so at most 30 in all. Repeaters refuse most punctuation, cut longer names silently (which changes the key), and the key is case-sensitive ([firmware facts](firmware-facts.md#regions-flood-scopes)). The app generates the name when it creates an invite, from the event name in lower case with other characters dropped and a short random suffix, for example `#reading-half-k3f9`, and refuses any name outside these rules.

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
| Replay cache | answered requests only, until 2 hours past their time stamp, 512 tags; full refuses |
| Stale-request allowance | 1 status per path per 10 minutes, 6 per hour, 24-hour horizon |
| Reply limits | 17 per request; 32 per reply path per 10 minutes; 120 per hour |
| Push batch | at most 32 packets; at most 3 need rounds |
| Invite format, max depots | 1, 8 |

## Open points

1. **data_type registration.** Request a value in 0100-FEFF once the bench works.
2. **Path hash size.** The app writes 2-byte path hashes on every packet it builds (section 2). Which UK repeaters forward them needs checking on air (bench test 7).
3. **Data budget.** 125 bytes is set by host depots on stock companions. Firmware depots would allow 141 (117 of text); that would be version 2.
4. **Request paths are not verified.** A request arrives with its path consumed, so a depot cannot check the reply path it names. The MAC limits this to members; the reply limits bound it.
5. **Fingerprint drift.** Two depots evicting at slightly different times never match exactly. Good enough to trigger an ESP-NOW sync; not a basis for LoRa reconciliation.

## Test vectors

Generated from the reference code in [meshkeep-core](https://github.com/meshkeep/meshkeep-core) (`crates/meshkeep-vectors`), which opens every vector with its matching `open` function and checks the primitives against a second implementation written from this document. The same values are in [`vectors/v1.json`](https://github.com/meshkeep/meshkeep-core/blob/vectors-v1/vectors/v1.json) at the tagged core commit `vectors-v1`, with inputs and outputs per vector, and the core's tests fail if regenerating changes them. Like the rest of this document they are **Proposed** until the format is frozen.

All values are hexadecimal bytes unless marked as numbers. Fixed inputs: channel secret `000102030405060708090a0b0c0d0e0f`, depot ID `01020304`, sender prefix `a1a2a3a4`, sender epoch 4660 (`0x1234`), store epoch 42330 (`0xa55a`), base time 1800000000 (Unix seconds). No clock and no RNG are involved.

The checks that need stock firmware are not part of the vectors: a stock companion receiving the text packet as channel data (the expected `data_type` and `data` are given), and a stock repeater's region key and transport code for the generated region name. They are bench tests 4 and 1 ([open questions](open-questions.md#bench-tests)).

### Keys

HKDF-SHA256 outputs for a 16-byte channel secret and a depot ID. `prk` is `HKDF-Extract(salt = "meshkeep", IKM = secret)`. `outer_mac_key` is the secret followed by 16 zero bytes, the key of MeshCore's 2-byte outer MAC.

Inputs

| Field | Value |
|---|---|
| `channel_secret` | `000102030405060708090a0b0c0d0e0f` |
| `depot_id` | `01020304` |

Outputs

| Field | Value |
|---|---|
| `channel_hash` | `be` |
| `prk` | `2027b6fe79ed4ea89763baf07895d0d2acc7360ba9670b1753b2be5ce814e51c` |
| `k_enc` | `824e1b66619f8ba9f87f94d16952f5fe` |
| `k_mac` | `dc4d60973eaa192e74fb2a71f56d825b539822fee456ca015de32675d012fe48` |
| `k_depot` | `8ff38b6c5dc91944724513b94eb7d2004262b774df5da0e14922a6e028e634d7` |
| `k_lenc` | `ab612719285ea301d4f76f7d7fa68143` |
| `k_lmac` | `486eb79d31c0b99fc053a2165935354c37ffc97548fd73512530a52cae3f4276` |
| `outer_mac_key` | `000102030405060708090a0b0c0d0e0f00000000000000000000000000000000` |

### Text record and its packet

A kind 1 record with its counter block and tag, wrapped as a `GRP_DATA` payload with the admission trailer. `p0` is `data_type || data_len || record` zero-padded to blocks; `c` is its AES-128-ECB encryption under the secret; `trailer` is the admission trailer; `outer_mac` covers `c || trailer`. The canonical form zeroes the MAC field, and the content hash and prefix are taken from it. A stock companion receiving this packet passes `data` to its app as channel data of `data_type` and exactly `data_len` bytes. `raw_flood_packet` is the unscoped flood as sent (header 0x19, path_len 0x40).

Inputs

| Field | Value |
|---|---|
| `record_header.version` | 1 |
| `record_header.kind` | 1 |
| `record_header.attempt` | 0 |
| `record_header.sender_prefix` | `a1a2a3a4` |
| `record_header.sender_epoch` | 4660 |
| `record_header.sequence` | 5 |
| `record_header.timestamp` | 1800000000 |
| `text` | `Checkpoint 4 clear` |

Outputs

| Field | Value |
|---|---|
| `counter_block` | `a1a2a3a4341205000000110000000000` |
| `body_ciphertext` | `0884d4c041a5015d8e75d4561c9d31cac025` |
| `tag` | `4a3e2b518883d042` |
| `record` | `1100a1a2a3a434120500000000d2496b0884d4c041a5015d8e75d4561c9d31cac0254a3e2b518883d042` |
| `p0` | `6bff2a1100a1a2a3a434120500000000d2496b0884d4c041a5015d8e75d4561c9d31cac0254a3e2b518883d042000000` |
| `c` | `a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5` |
| `trailer` | `b31da637f78c03f25fcaddf897c9086f` |
| `outer_mac` | `9a29` |
| `payload` | `be9a29a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `canonical_form` | `be0000a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `content_hash` | `1b4c4bb0cbdea9b3` |
| `prefix` | `1b4c4bb0` |
| `meshcore_packet_hash` | `d61c49d2edc5fd45` |
| `raw_flood_packet` | `1940be9a29a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `stock_companion_channel_data.data_type` | `0xff6b` |
| `stock_companion_channel_data.data_len` | 42 |
| `stock_companion_channel_data.data` | `1100a1a2a3a434120500000000d2496b0884d4c041a5015d8e75d4561c9d31cac0254a3e2b518883d042` |

### Same payload, other MAC bytes

The packet of the previous vector with bytes 1 and 2 replaced. MeshCore's packet hash changes, so repeaters treat it as a new packet. The canonical form, content hash and record do not change, and `restored_payload` is the original packet rebuilt from `K || 0^16`.

Inputs

| Field | Value |
|---|---|
| `payload` | `be9a29a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `replacement_mac` | `dead` |

Outputs

| Field | Value |
|---|---|
| `payload` | `bedeada1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `meshcore_packet_hash` | `9e6c8bae21e78799` |
| `original_meshcore_packet_hash` | `d61c49d2edc5fd45` |
| `canonical_form` | `be0000a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `content_hash` | `1b4c4bb0cbdea9b3` |
| `record` | `1100a1a2a3a434120500000000d2496b0884d4c041a5015d8e75d4561c9d31cac0254a3e2b518883d042` |
| `restored_payload` | `be9a29a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |

### Attempt 1 of the same message

Only byte 1 of the record changes: the tag and body are the same, the outer packet differs from the first cipher block on, and the content hash is new. `attempt_prefixes_0_to_15` are the prefixes a member holding the record ignores in announcements.

Inputs

| Field | Value |
|---|---|
| `record` | `1100a1a2a3a434120500000000d2496b0884d4c041a5015d8e75d4561c9d31cac0254a3e2b518883d042` |
| `attempt` | 1 |

Outputs

| Field | Value |
|---|---|
| `record` | `1101a1a2a3a434120500000000d2496b0884d4c041a5015d8e75d4561c9d31cac0254a3e2b518883d042` |
| `tag` | `4a3e2b518883d042` |
| `payload` | `bef76669da3a65ee796e3b10d4c58a3f5383aac49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5d11b1c23b078bc3ad442eea2c64e7ca5` |
| `canonical_form` | `be000069da3a65ee796e3b10d4c58a3f5383aac49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5d11b1c23b078bc3ad442eea2c64e7ca5` |
| `content_hash` | `996ee78ac8a6e84e` |
| `prefix` | `996ee78a` |
| `meshcore_packet_hash` | `6607212ad725a936` |
| `attempt_prefixes_0_to_15[0]` | `1b4c4bb0` |
| `attempt_prefixes_0_to_15[1]` | `996ee78a` |
| `attempt_prefixes_0_to_15[2]` | `09f494bc` |
| `attempt_prefixes_0_to_15[3]` | `e4b86fe6` |
| `attempt_prefixes_0_to_15[4]` | `54433241` |
| `attempt_prefixes_0_to_15[5]` | `22a01443` |
| `attempt_prefixes_0_to_15[6]` | `aebb3242` |
| `attempt_prefixes_0_to_15[7]` | `b50fd906` |
| `attempt_prefixes_0_to_15[8]` | `b1b893ba` |
| `attempt_prefixes_0_to_15[9]` | `96b75da8` |
| `attempt_prefixes_0_to_15[10]` | `8c5b71de` |
| `attempt_prefixes_0_to_15[11]` | `79a876e3` |
| `attempt_prefixes_0_to_15[12]` | `caab3bc1` |
| `attempt_prefixes_0_to_15[13]` | `296f7deb` |
| `attempt_prefixes_0_to_15[14]` | `d787ad81` |
| `attempt_prefixes_0_to_15[15]` | `6badc7b5` |

### Two-symbol long message

A 176-byte text is one RaptorQ object (`content type 1 || text`, F = 177, T = 90) of K = 2 source symbols plus one repair symbol: three pieces, ESI 0 to 2, all with the same digest. Each piece is a kind 2 record whose counter block carries its ESI in byte 11 and whose body is the 90-byte symbol. `decodes_from_pieces` says, for each set of pieces, whether the reference assembler decoded the text from it.

Inputs

| Field | Value |
|---|---|
| `record_header.version` | 1 |
| `record_header.kind` | 2 |
| `record_header.attempt` | 0 |
| `record_header.sender_prefix` | `a1a2a3a4` |
| `record_header.sender_epoch` | 4660 |
| `record_header.sequence` | 8 |
| `record_header.timestamp` | 1800000060 |
| `text` | `Net control to all stations: the bridge at mile 12 is closed, so divert via the old road. Marshals at 14 and 15 hold position until relieved. Medical moves to the village hall.` |

Outputs

| Field | Value |
|---|---|
| `text_length` | 176 |
| `object` | `014e657420636f6e74726f6c20746f20616c6c2073746174696f6e733a2074686520627269646765206174206d696c6520313220697320636c6f7365642c20736f206469766572742076696120746865206f6c6420726f61642e204d61727368616c7320617420313420616e6420313520686f6c6420706f736974696f6e20756e74696c2072656c69657665642e204d65646963616c206d6f76657320746f207468652076696c6c6167652068616c6c2e` |
| `f` | 177 |
| `k` | 2 |
| `digest` | `e0ed6f29770d20d4` |
| `pieces[0].esi` | 0 |
| `pieces[0].counter_block` | `a1a2a3a4341208000000120000000000` |
| `pieces[0].symbol` | `014e657420636f6e74726f6c20746f20616c6c2073746174696f6e733a2074686520627269646765206174206d696c6520313220697320636c6f7365642c20736f206469766572742076696120746865206f6c6420726f61642e` |
| `pieces[0].tag` | `022e54aeb59d19d2` |
| `pieces[0].record` | `1200a1a2a3a43412080000003cd2496bb10000e0ed6f29770d20d45d398f382d8a102cba5e66bebb77a4cdefaf959311a806066bd18fe66391d74a01350c56eeac561e294b505abf858550043cee1e5dc0db92f457506adcab2f3ee65f657debb62009a18b8cb2fe4872fcf5b47ca02cd22ccffe39022e54aeb59d19d2` |
| `pieces[0].payload` | `be5f29dbeafdc854d1d3efce2cd70927163a64bca6160014dab551cd461df0f1c2176ff21342c591ece303a7e67ca3493ba4d7ae3f9076827df67d85a91c1d107c9a5a7eb2e8b3024b657287f869c65d5a9f8d564d14a88db0db1c589a5d45809a87d110c7c5c2befc66ff835510b9d7833fff6fae9d82fc96d360ec55538e0a5a743a750498c71bc343278039ea42e5cf1fe9` |
| `pieces[0].canonical_form` | `be0000dbeafdc854d1d3efce2cd70927163a64bca6160014dab551cd461df0f1c2176ff21342c591ece303a7e67ca3493ba4d7ae3f9076827df67d85a91c1d107c9a5a7eb2e8b3024b657287f869c65d5a9f8d564d14a88db0db1c589a5d45809a87d110c7c5c2befc66ff835510b9d7833fff6fae9d82fc96d360ec55538e0a5a743a750498c71bc343278039ea42e5cf1fe9` |
| `pieces[0].content_hash` | `48a8642b901c00a5` |
| `pieces[1].esi` | 1 |
| `pieces[1].counter_block` | `a1a2a3a4341208000000120100000000` |
| `pieces[1].symbol` | `204d61727368616c7320617420313420616e6420313520686f6c6420706f736974696f6e20756e74696c2072656c69657665642e204d65646963616c206d6f76657320746f207468652076696c6c6167652068616c6c2e000000` |
| `pieces[1].tag` | `249fc6e88e844843` |
| `pieces[1].record` | `1200a1a2a3a43412080000003cd2496bb10001e0ed6f29770d20d4b1adcb4b3fc392127dac5f0515cb1c2a016801e3edb9e604dd89958b61722460eff86bbbaf4dec382970a43e0f779b82222500d4ada59d6970777ce96c937e986c106dbcb6b33562898da41e1d18c6b34a64e8c17178d329749b249fc6e88e844843` |
| `pieces[1].payload` | `bec2abdbeafdc854d1d3efce2cd70927163a640e433069575ff8ae6095d5ea865e6659e8ff45277f970514b33a7d6df5fb972edee82a93c33d659d5a9921a5bbc8e2e825d4fd35b65672ae9ea6ce7f75c7d87e37dafae02a42873665ab1c89cdd86a61bba9c6b137f23f4b4e66d6409ee7476c9e919dced3f51f7e476982e2e8870e3361f789bff62bf765e2f884e675e0ed9b` |
| `pieces[1].canonical_form` | `be0000dbeafdc854d1d3efce2cd70927163a640e433069575ff8ae6095d5ea865e6659e8ff45277f970514b33a7d6df5fb972edee82a93c33d659d5a9921a5bbc8e2e825d4fd35b65672ae9ea6ce7f75c7d87e37dafae02a42873665ab1c89cdd86a61bba9c6b137f23f4b4e66d6409ee7476c9e919dced3f51f7e476982e2e8870e3361f789bff62bf765e2f884e675e0ed9b` |
| `pieces[1].content_hash` | `0a2b134604f19d23` |
| `pieces[2].esi` | 2 |
| `pieces[2].counter_block` | `a1a2a3a4341208000000120200000000` |
| `pieces[2].symbol` | `b0064cbf0cc6467058c346cf91f4b39148a11991f34fd0d143711bc2220a582ac66248bfd820aac6627fc5ebff772ef750a34792d83bb2162e955a7bd5d50a03fd0cd5ca5cd4d1d1b2c719233e6a4124b2dec94d3e6cdd61642e` |
| `pieces[2].tag` | `1d628ef8d5f346d4` |
| `pieces[2].record` | `1200a1a2a3a43412080000003cd2496bb10002e0ed6f29770d20d4dfe063406fe5f3cd4404a186764112e26c85841e815b27a54d6f8d52a1aeeb749095fa84a2fff26aa7b49e525112894d4f5626b8bbfac57a82a0d2c49df8639a35f94ec58ebdfda5c25e228d5cfeeb3c393bbf49a26f5cf50b631d628ef8d5f346d4` |
| `pieces[2].payload` | `be7dc7dbeafdc854d1d3efce2cd70927163a643fab437b241f55388a18dd3b95ef1827d4dc7f1f7c673dbff491e577d31ef920c2bed79a6e1b5506b7f3bf34ab423932e9e1f9fe14b48fbd2394aea7076a25356915c97e97ac2570f5b27d8b33346c9a78c98881fc95df333c876464c73b6b8cef685fcd7a72c1cc61897c02501c5a4d2a6521909406fbb7720191e9ce30e7b4` |
| `pieces[2].canonical_form` | `be0000dbeafdc854d1d3efce2cd70927163a643fab437b241f55388a18dd3b95ef1827d4dc7f1f7c673dbff491e577d31ef920c2bed79a6e1b5506b7f3bf34ab423932e9e1f9fe14b48fbd2394aea7076a25356915c97e97ac2570f5b27d8b33346c9a78c98881fc95df333c876464c73b6b8cef685fcd7a72c1cc61897c02501c5a4d2a6521909406fbb7720191e9ce30e7b4` |
| `pieces[2].content_hash` | `d1a2a3f0edbc465c` |
| `decodes_from_pieces.pieces_0_1` | true |
| `decodes_from_pieces.pieces_0_2` | true |
| `decodes_from_pieces.pieces_1_2` | true |
| `decodes_from_pieces.pieces_0_1_2` | true |

### Raw packet routes

The packet of the text vector as the app sends it. Flood: `19 40 || payload`. Along a path of two 2-byte hashes: `1a 42 || path || payload`. Zero-hop: `1a 00 || payload`. The scoped flood (header 0x18) is in the region vector.

Inputs

| Field | Value |
|---|---|
| `payload` | `be9a29a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `path` | `0a0b0c0d` |

Outputs

| Field | Value |
|---|---|
| `flood` | `1940be9a29a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `along_path_2_hops` | `1a420a0b0c0dbe9a29a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `zero_hop` | `1a00be9a29a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |

### Announce (link kind 1)

An announcement of three held packets, the prefixes of the text vectors, sent along a path of two 2-byte hashes. `fingerprint` is the XOR of the prefixes read as little-endian 32-bit words. Send counter 263 (N). The raw packet is `3e 42 || path || packet`.

Inputs

| Field | Value |
|---|---|
| `send_counter` | 263 |
| `depot_time` | 7322 |
| `oldest_held_age` | 2 |
| `held` | 3 |
| `newest_index` | 3 |
| `via_path_len` | `42` |
| `via_path` | `0a0b0c0d` |
| `prefixes[0]` | `1b4c4bb0` |
| `prefixes[1]` | `3ce0b027` |
| `prefixes[2]` | `1f105664` |

Outputs

| Field | Value |
|---|---|
| `fingerprint` | `38bcadf3` |
| `body` | `9a1c0000020003000300000038bcadf3420a0b0c0d031b4c4bb03ce0b0271f105664` |
| `counter_block` | `010203045aa507010000110000000000` |
| `packet` | `6b11010203045aa5070100001024f30870feb15a0ec7276e762888cf337463d83d6e84882ad30504213879806e7b258f0cfc29c9d9fc` |
| `raw_packet` | `3e420a0b0c0d6b11010203045aa5070100001024f30870feb15a0ec7276e762888cf337463d83d6e84882ad30504213879806e7b258f0cfc29c9d9fc` |

### Announce, zero-hop

The same announcement sent zero-hop: the via path is empty (`path_len` 0x00) and the raw packet is `3e 00 || packet`. Send counter 264.

Inputs

| Field | Value |
|---|---|
| `send_counter` | 264 |
| `depot_time` | 7322 |
| `oldest_held_age` | 2 |
| `held` | 3 |
| `newest_index` | 3 |
| `via_path_len` | `00` |
| `via_path` | `` |
| `prefixes[0]` | `1b4c4bb0` |
| `prefixes[1]` | `3ce0b027` |
| `prefixes[2]` | `1f105664` |

Outputs

| Field | Value |
|---|---|
| `fingerprint` | `38bcadf3` |
| `body` | `9a1c0000020003000300000038bcadf300031b4c4bb03ce0b0271f105664` |
| `counter_block` | `010203045aa508010000110000000000` |
| `packet` | `6b11010203045aa5080100008c9e5f7fb9e12c7d7a935b9a19a5a1a12405d21f82147eed0657e3984d043aacfe3fe063fa57` |
| `raw_packet` | `3e006b11010203045aa5080100008c9e5f7fb9e12c7d7a935b9a19a5a1a12405d21f82147eed0657e3984d043aacfe3fe063fa57` |

### Request, list (link kind 2)

Op 1, list: arrival indices after 32 (a multiple of 16), at most 32 entries. N is the request tag. The raw packet travels along the reply path: `3e 42 || path || packet`.

Inputs

| Field | Value |
|---|---|
| `request_tag` | `7a000003` |
| `depot_time` | 7200 |
| `reply_path_len` | `42` |
| `reply_path` | `0a0b0c0d` |
| `op` | 1 |
| `since` | 32 |
| `max` | 32 |

Outputs

| Field | Value |
|---|---|
| `body` | `201c0000420a0b0c0d012000000020` |
| `counter_block` | `010203045aa57a000003120000000000` |
| `packet` | `6b12010203045aa57a000003e24599fb1d35a7c59b647ad11d8dd23da83ac0cfc1f5a7` |
| `raw_packet` | `3e420a0b0c0d6b12010203045aa57a000003e24599fb1d35a7c59b647ad11d8dd23da83ac0cfc1f5a7` |

### Request, get (link kind 2)

Op 2, get: the packets behind two prefixes. N is the request tag. The raw packet travels along the reply path: `3e 42 || path || packet`.

Inputs

| Field | Value |
|---|---|
| `request_tag` | `7a000002` |
| `depot_time` | 7200 |
| `reply_path_len` | `42` |
| `reply_path` | `0a0b0c0d` |
| `op` | 2 |
| `prefixes[0]` | `1b4c4bb0` |
| `prefixes[1]` | `3ce0b027` |

Outputs

| Field | Value |
|---|---|
| `body` | `201c0000420a0b0c0d02021b4c4bb03ce0b027` |
| `counter_block` | `010203045aa57a000002120000000000` |
| `packet` | `6b12010203045aa57a000002c4c6d7cc43946c9e8cee918b74923df7b0665b64429066833e02dd` |
| `raw_packet` | `3e420a0b0c0d6b12010203045aa57a000002c4c6d7cc43946c9e8cee918b74923df7b0665b64429066833e02dd` |

### Request, check (link kind 2)

Op 3, check: whether three content hashes are held: the text message, its attempt 1 and the third message. N is the request tag. The raw packet travels along the reply path: `3e 42 || path || packet`.

Inputs

| Field | Value |
|---|---|
| `request_tag` | `7a000004` |
| `depot_time` | 7200 |
| `reply_path_len` | `42` |
| `reply_path` | `0a0b0c0d` |
| `op` | 3 |
| `content_hashes[0]` | `1b4c4bb0cbdea9b3` |
| `content_hashes[1]` | `996ee78ac8a6e84e` |
| `content_hashes[2]` | `1f105664fe353609` |

Outputs

| Field | Value |
|---|---|
| `body` | `201c0000420a0b0c0d03031b4c4bb0cbdea9b3996ee78ac8a6e84e1f105664fe353609` |
| `counter_block` | `010203045aa57a000004120000000000` |
| `packet` | `6b12010203045aa57a000004a1e44dd7bf109e17ef49b1a207290cebaa7133019bdbc64211241a147372d953e35a7176a7dd5684965372` |
| `raw_packet` | `3e420a0b0c0d6b12010203045aa57a000004a1e44dd7bf109e17ef49b1a207290cebaa7133019bdbc64211241a147372d953e35a7176a7dd5684965372` |

### Request, need (link kind 2)

Op 4, need: two more symbols of batch 9, whose source symbol 1 is missing (bit 1 of the bitmap). N is the request tag. The raw packet travels along the reply path: `3e 42 || path || packet`.

Inputs

| Field | Value |
|---|---|
| `request_tag` | `7a000005` |
| `depot_time` | 7200 |
| `reply_path_len` | `42` |
| `reply_path` | `0a0b0c0d` |
| `op` | 4 |
| `batch_id` | 9 |
| `count` | 2 |
| `missing_source_bitmap` | `02000000` |

Outputs

| Field | Value |
|---|---|
| `body` | `201c0000420a0b0c0d0409000202000000` |
| `counter_block` | `010203045aa57a000005120000000000` |
| `packet` | `6b12010203045aa57a00000512540830b106457589a4cc8b552e802820521494ff009e8952` |
| `raw_packet` | `3e420a0b0c0d6b12010203045aa57a00000512540830b106457589a4cc8b552e802820521494ff009e8952` |

### Request, push (link kind 2)

Op 5, push: ask for a batch of what the member lacks after index 0. N is the request tag. The raw packet travels along the reply path: `3e 42 || path || packet`.

Inputs

| Field | Value |
|---|---|
| `request_tag` | `7a000006` |
| `depot_time` | 7200 |
| `reply_path_len` | `42` |
| `reply_path` | `0a0b0c0d` |
| `op` | 5 |
| `since` | 0 |
| `count_lacking` | 3 |

Outputs

| Field | Value |
|---|---|
| `body` | `201c0000420a0b0c0d050000000003` |
| `counter_block` | `010203045aa57a000006120000000000` |
| `packet` | `6b12010203045aa57a000006b687b801e3cd3a82b2f387c503707c5d4a65443678eb69` |
| `raw_packet` | `3e420a0b0c0d6b12010203045aa57a000006b687b801e3cd3a82b2f387c503707c5d4a65443678eb69` |

### Status, done (link kind 3)

The answer to a check of three hashes: the first and third are held (bitmap `05`). N is the request tag. Sent back along the reverse of the reply path: `3e 42 || reversed path || packet`.

Inputs

| Field | Value |
|---|---|
| `request_tag` | `7a000004` |
| `depot_time` | 7300 |
| `code` | 0 |
| `n` | 3 |
| `bitmap` | `0500` |

Outputs

| Field | Value |
|---|---|
| `body` | `841c000000030500` |
| `counter_block` | `010203045aa57a000004130000000000` |
| `packet` | `6b13010203045aa57a0000044ed566dd4ce8d87d07846264379528f3` |
| `raw_packet` | `3e420c0d0a0b6b13010203045aa57a0000044ed566dd4ce8d87d07846264379528f3` |

### Status, stale (link kind 3)

Code 1: the request was stale or named another epoch. `depot_time` is the depot's current running time for the member to take and resend with.

Inputs

| Field | Value |
|---|---|
| `request_tag` | `7a000007` |
| `depot_time` | 7300 |
| `code` | 1 |
| `n` | 0 |
| `bitmap` | `0000` |

Outputs

| Field | Value |
|---|---|
| `body` | `841c000001000000` |
| `counter_block` | `010203045aa57a000007130000000000` |
| `packet` | `6b13010203045aa57a00000738560ee8303494f7c780513246733b5f` |
| `raw_packet` | `3e420c0d0a0b6b13010203045aa57a00000738560ee8303494f7c780513246733b5f` |

### List (link kind 4)

The answer to the list request: three prefixes in arrival order, indices 33 to 35, with more to follow (flags bit 0). N is the request tag.

Inputs

| Field | Value |
|---|---|
| `request_tag` | `7a000001` |
| `more` | true |
| `through` | 35 |
| `prefixes[0]` | `1b4c4bb0` |
| `prefixes[1]` | `3ce0b027` |
| `prefixes[2]` | `1f105664` |

Outputs

| Field | Value |
|---|---|
| `body` | `0123000000031b4c4bb03ce0b0271f105664` |
| `counter_block` | `010203045aa57a000001140000000000` |
| `packet` | `6b14010203045aa57a0000013022d88bba59f706c1a2d4b918c2fe2ba75aeaeaf6d072453293` |
| `raw_packet` | `3e420c0d0a0b6b14010203045aa57a0000013022d88bba59f706c1a2d4b918c2fe2ba75aeaeaf6d072453293` |

### Replay (link kind 5)

The answer to a get for two prefixes: each stored packet in canonical form, with no link MAC, as reply 0 and reply 1. N is the request tag and the reply number goes into the counter block (byte 11) and is not on air. `open_replay` tries each number and keeps the body whose content hash starts with a wanted prefix.

Inputs

| Field | Value |
|---|---|
| `request_tag` | `7a000002` |
| `stored_payloads[0]` | `be0000a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `stored_payloads[1]` | `be0000b231f9dfac863a7fcbb1c81b36f98220f317cb1ffa76cf65afbf42a413859b1d221a455838a9ce1b89e905afd30213fa42a74b2fa28c01b766b8ff09f3371d85` |

Outputs

| Field | Value |
|---|---|
| `replays[0].reply_number` | 0 |
| `replays[0].counter_block` | `010203045aa57a000002150000000000` |
| `replays[0].packet` | `6b15010203045aa57a000002de0e79e17ed54371397fcb30da24f6a70793bb62cf6cbfd3a8a7fe11eec4208e018c20b4a8cb677a6bf09d9b2edaa38aea80d0524b5cfd5790196b71862fec32313134` |
| `replays[0].raw_packet` | `3e420c0d0a0b6b15010203045aa57a000002de0e79e17ed54371397fcb30da24f6a70793bb62cf6cbfd3a8a7fe11eec4208e018c20b4a8cb677a6bf09d9b2edaa38aea80d0524b5cfd5790196b71862fec32313134` |
| `replays[1].reply_number` | 1 |
| `replays[1].counter_block` | `010203045aa57a000002150100000000` |
| `replays[1].packet` | `6b15010203045aa57a000002cecb6226e276c2a961a387d440bf74590237531c417120cecea51e839d7552606b41ee03f97fbc70135680ff3e349b0f91d495ff3bf2d77c2a3882e5e3cfd8a02695d2` |
| `replays[1].raw_packet` | `3e420c0d0a0b6b15010203045aa57a000002cecb6226e276c2a961a387d440bf74590237531c417120cecea51e839d7552606b41ee03f97fbc70135680ff3e349b0f91d495ff3bf2d77c2a3882e5e3cfd8a02695d2` |

### Area push batch, K = 3

Three stored packets in canonical form make one RFC 6330 object (Z = N = Al = 1) of source symbols `length || payload || zero padding to T`, with T = 1 + the longest payload. The batch packet (link kind 6) has send counter 0x00010009, so batch ID 9. `push_symbols` are ESI 0 to 2 (source) and 3 to 5 (repair) as link kind 7 packets; N is `batch ID || ESI`. With one stored packet missing, the listener builds the other source symbols from its own copies, whatever MAC bytes those carry, and adds symbols in the order given until the batch decodes. With the batch packet missing, K and T come from the first symbol and the listener needs about K symbols in all.

Inputs

| Field | Value |
|---|---|
| `send_counter` | 65545 |
| `k` | 3 |
| `stored_payloads[0]` | `be0000a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `stored_payloads[1]` | `be0000b231f9dfac863a7fcbb1c81b36f98220f317cb1ffa76cf65afbf42a413859b1d221a455838a9ce1b89e905afd30213fa42a74b2fa28c01b766b8ff09f3371d85` |
| `stored_payloads[2]` | `be0000211a01c2e8db531f78ce0e49847848912afa2b91fd4328b6ad2017a80ea5d79f2094bc2d23df0b39c92c09d2f7997bef595618c562544fc609f3fef2eaf9a1ad61896f287fec8ead62f87a7630bdc1d51175ea14b6d41900ff6182f3e0797f88bc70500196a5402eb8aaf1d804b33a87645094766b2adcc904f18f44df46b47b` |

Outputs

| Field | Value |
|---|---|
| `batch_id` | 9 |
| `t` | 132 |
| `prefixes[0]` | `1b4c4bb0` |
| `prefixes[1]` | `3ce0b027` |
| `prefixes[2]` | `1f105664` |
| `batch_body` | `090003841b4c4bb03ce0b0271f105664` |
| `batch_counter_block` | `010203045aa509000100160000000000` |
| `batch_packet` | `6b16010203045aa509000100136af1fa28e828e55d5e4ca1a89adc499a06fc81eaeea4ff` |
| `batch_raw_packet` | `3e420c0d0a0b6b16010203045aa509000100136af1fa28e828e55d5e4ca1a89adc499a06fc81eaeea4ff` |
| `push_symbols[0].esi` | 0 |
| `push_symbols[0].n` | `09000000` |
| `push_symbols[0].symbol` | `43be0000a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| `push_symbols[0].packet` | `6b17010203045aa50900000063840989a078e0a2a8087bea7031a652af6419f926afe18af0f4829ff9570d93a3818b84a22346f71a3a38afc1d350239562670f1269cd0585ba1f8ec00b03dbd3ff17298c19a793ca7f88c1dac522e67412cb8cea635fbaa132d38bdf227c69b82505f6fb5e3ab1ed771df4ea86e5ce50f3d20d071174b6e9a4bdf033c6b8656aea5f853841` |
| `push_symbols[0].raw_packet` | `3e420c0d0a0b6b17010203045aa50900000063840989a078e0a2a8087bea7031a652af6419f926afe18af0f4829ff9570d93a3818b84a22346f71a3a38afc1d350239562670f1269cd0585ba1f8ec00b03dbd3ff17298c19a793ca7f88c1dac522e67412cb8cea635fbaa132d38bdf227c69b82505f6fb5e3ab1ed771df4ea86e5ce50f3d20d071174b6e9a4bdf033c6b8656aea5f853841` |
| `push_symbols[1].esi` | 1 |
| `push_symbols[1].n` | `09000100` |
| `push_symbols[1].symbol` | `43be0000b231f9dfac863a7fcbb1c81b36f98220f317cb1ffa76cf65afbf42a413859b1d221a455838a9ce1b89e905afd30213fa42a74b2fa28c01b766b8ff09f3371d8500000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000` |
| `push_symbols[1].packet` | `6b17010203045aa509000100023985ed9061cc726a79e4ddf409c046334e520d819664d02b21c70c44e8e4af8c4e774435cbc03c2ac74176badfb2ee63b439678ee4cce0dd8107ab61f066ce0a22f20659e364f2dc36f319debea17bfb7afa489796f8f88acc04377e80d95a58dc03f5366a34163ab011a2ff80d0343bbbe680861ac0679d4a6bee96ceb75b7bdd98bf2c11` |
| `push_symbols[1].raw_packet` | `3e420c0d0a0b6b17010203045aa509000100023985ed9061cc726a79e4ddf409c046334e520d819664d02b21c70c44e8e4af8c4e774435cbc03c2ac74176badfb2ee63b439678ee4cce0dd8107ab61f066ce0a22f20659e364f2dc36f319debea17bfb7afa489796f8f88acc04377e80d95a58dc03f5366a34163ab011a2ff80d0343bbbe680861ac0679d4a6bee96ceb75b7bdd98bf2c11` |
| `push_symbols[2].esi` | 2 |
| `push_symbols[2].n` | `09000200` |
| `push_symbols[2].symbol` | `83be0000211a01c2e8db531f78ce0e49847848912afa2b91fd4328b6ad2017a80ea5d79f2094bc2d23df0b39c92c09d2f7997bef595618c562544fc609f3fef2eaf9a1ad61896f287fec8ead62f87a7630bdc1d51175ea14b6d41900ff6182f3e0797f88bc70500196a5402eb8aaf1d804b33a87645094766b2adcc904f18f44df46b47b` |
| `push_symbols[2].packet` | `6b17010203045aa509000200d4566e0b0f0816941787432696679fa668799c40ac675d9f28e9a0d715e4005feaefd814d2a646ceb50b95f8fc22ff9bbeb644df2a038341a54a382b1b7878a323ac6c334a72e23ab61b4b4b9cc3561ceaa4b2530bae137b5bc3abb1ab4383ee21f661e3fe768a1abc806280047bc0eff82daf81cc352afb044d49bbb0b43f6e265aacd8add1` |
| `push_symbols[2].raw_packet` | `3e420c0d0a0b6b17010203045aa509000200d4566e0b0f0816941787432696679fa668799c40ac675d9f28e9a0d715e4005feaefd814d2a646ceb50b95f8fc22ff9bbeb644df2a038341a54a382b1b7878a323ac6c334a72e23ab61b4b4b9cc3561ceaa4b2530bae137b5bc3abb1ab4383ee21f661e3fe768a1abc806280047bc0eff82daf81cc352afb044d49bbb0b43f6e265aacd8add1` |
| `push_symbols[3].esi` | 3 |
| `push_symbols[3].n` | `09000300` |
| `push_symbols[3].symbol` | `abe20000605db73ebaf0ab64a53606025c6ebe054e3986fbe65a0f09af5ca6aafcbe65e894f615ca2ae44203195733cdec5895594f7c4ae86d120ff93b0403ce3348561491f6e6496e4543d906efcaac8551a8020e3b76aa82844a005a91253c235d6e70d79f92868f9d1a7af56c2de22226d08135929eacc458c0ec222dc5385729934c` |
| `push_symbols[3].packet` | `6b17010203045aa509000300ec6c5c0df041dc9cc6228ddf1da19aad859dffee02027f8e87b43ae9e94d8f34cd27cff8ba572244ee6c0fdde8f2c317c0153e1b1b59435c2d565d2b5792c227223e599ee1a7afc7cbe4902d5c6329f5c4cead4ff17f8796db3662566147b9fc53359f5fd6e78b859393bc9c5987d31d84c80e19a71a1f207fd668978ef1490d927cdbceb422` |
| `push_symbols[3].raw_packet` | `3e420c0d0a0b6b17010203045aa509000300ec6c5c0df041dc9cc6228ddf1da19aad859dffee02027f8e87b43ae9e94d8f34cd27cff8ba572244ee6c0fdde8f2c317c0153e1b1b59435c2d565d2b5792c227223e599ee1a7afc7cbe4902d5c6329f5c4cead4ff17f8796db3662566147b9fc53359f5fd6e78b859393bc9c5987d31d84c80e19a71a1f207fd668978ef1490d927cdbceb422` |
| `push_symbols[4].esi` | 4 |
| `push_symbols[4].n` | `09000400` |
| `push_symbols[4].symbol` | `974b0000e08698e5d11538ebaecf50b271f5e9656be2f487d109b140dffb0374a88e99c12ce2bc29b03ca8f94d1c48fb6972005669acd532c8599a039a33d63eae68159ff07f896111a9cd746417b0dab5ec69d71f4e9cbe34505300a5f0a7cfc32411f86befc28719385a544dc6dc3a2695ea0651c20adaaf721c2526dc4a7c886f2737` |
| `push_symbols[4].packet` | `6b17010203045aa509000400cd229905d79c32001e0630a0a50d9eae4630590307f76db62f4a9de6d8fc8755e8df76d08330072d4121cb64cbc3d3be1e07d0496b6cb9d4ab3fabbb9db328c86a275c1086601592596d3dbb3803df8d6ed6ffaf9f60fa3faf32cd4e0d435ff7420a4d19240b07fbfb583d2f4a7496d1d31aab01cc4d5347d5b0509a660c5f4f53055bd0fa07` |
| `push_symbols[4].raw_packet` | `3e420c0d0a0b6b17010203045aa509000400cd229905d79c32001e0630a0a50d9eae4630590307f76db62f4a9de6d8fc8755e8df76d08330072d4121cb64cbc3d3be1e07d0496b6cb9d4ab3fabbb9db328c86a275c1086601592596d3dbb3803df8d6ed6ffaf9f60fa3faf32cd4e0d435ff7420a4d19240b07fbfb583d2f4a7496d1d31aab01cc4d5347d5b0509a660c5f4f53055bd0fa07` |
| `push_symbols[5].esi` | 5 |
| `push_symbols[5].n` | `09000500` |
| `push_symbols[5].symbol` | `f2070000b0c059c6340301066e8bd333a9ebefd7349496dd1867a17902be3df8e5a9932c84ed21163323772ab2fb9c27ed48ae68205bfa6ce7011c8828ddfbe6777e541af3583dac8e4e3fc671181527c875792fcda5575620511a007ff30d4d7c978e260b3e457e5b11f6b5eea1b163e5bbe3966845a727d85086aee5b1411304efdc6b` |
| `push_symbols[5].packet` | `6b17010203045aa509000500b4374206214adad4467fd7ab825738dc8f679d093e2572c0885ddc5594c173c3b697e275283049ecd3a250d8939d8efdce8b18aeb198a36a5347de63ac38ace04c1a98bba125a114a222beb03b705bdf4b585bbe7b334cb1b18d23b83301382d42deffb987cec0717a8623dbc18e0d7ca09d545e78be317175b638e6250b55e966f416e44772` |
| `push_symbols[5].raw_packet` | `3e420c0d0a0b6b17010203045aa509000500b4374206214adad4467fd7ab825738dc8f679d093e2572c0885ddc5594c173c3b697e275283049ecd3a250d8939d8efdce8b18aeb198a36a5347de63ac38ace04c1a98bba125a114a222beb03b705bdf4b585bbe7b334cb1b18d23b83301382d42deffb987cec0717a8623dbc18e0d7ca09d545e78be317175b638e6250b55e966f416e44772` |
| `decode_with_one_packet_missing[0].scenario` | `source_symbol_1` |
| `decode_with_one_packet_missing[0].listener_holds_packets` | 0, 2 |
| `decode_with_one_packet_missing[0].esis_added_in_order` | 1 |
| `decode_with_one_packet_missing[0].recovered_packet_1` | `be0000b231f9dfac863a7fcbb1c81b36f98220f317cb1ffa76cf65afbf42a413859b1d221a455838a9ce1b89e905afd30213fa42a74b2fa28c01b766b8ff09f3371d85` |
| `decode_with_one_packet_missing[1].scenario` | `repair_symbols` |
| `decode_with_one_packet_missing[1].listener_holds_packets` | 0, 2 |
| `decode_with_one_packet_missing[1].esis_added_in_order` | 3 |
| `decode_with_one_packet_missing[1].recovered_packet_1` | `be0000b231f9dfac863a7fcbb1c81b36f98220f317cb1ffa76cf65afbf42a413859b1d221a455838a9ce1b89e905afd30213fa42a74b2fa28c01b766b8ff09f3371d85` |
| `decode_without_the_batch_packet[0].scenario` | `source_symbols` |
| `decode_without_the_batch_packet[0].esis_added_in_order` | 0, 1, 2 |
| `decode_without_the_batch_packet[0].recovered_packets[0]` | `be0000a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `decode_without_the_batch_packet[0].recovered_packets[1]` | `be0000b231f9dfac863a7fcbb1c81b36f98220f317cb1ffa76cf65afbf42a413859b1d221a455838a9ce1b89e905afd30213fa42a74b2fa28c01b766b8ff09f3371d85` |
| `decode_without_the_batch_packet[0].recovered_packets[2]` | `be0000211a01c2e8db531f78ce0e49847848912afa2b91fd4328b6ad2017a80ea5d79f2094bc2d23df0b39c92c09d2f7997bef595618c562544fc609f3fef2eaf9a1ad61896f287fec8ead62f87a7630bdc1d51175ea14b6d41900ff6182f3e0797f88bc70500196a5402eb8aaf1d804b33a87645094766b2adcc904f18f44df46b47b` |
| `decode_without_the_batch_packet[1].scenario` | `repair_in_the_mix` |
| `decode_without_the_batch_packet[1].esis_added_in_order` | 0, 3, 4 |
| `decode_without_the_batch_packet[1].recovered_packets[0]` | `be0000a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |
| `decode_without_the_batch_packet[1].recovered_packets[1]` | `be0000b231f9dfac863a7fcbb1c81b36f98220f317cb1ffa76cf65afbf42a413859b1d221a455838a9ce1b89e905afd30213fa42a74b2fa28c01b766b8ff09f3371d85` |
| `decode_without_the_batch_packet[1].recovered_packets[2]` | `be0000211a01c2e8db531f78ce0e49847848912afa2b91fd4328b6ad2017a80ea5d79f2094bc2d23df0b39c92c09d2f7997bef595618c562544fc609f3fef2eaf9a1ad61896f287fec8ead62f87a7630bdc1d51175ea14b6d41900ff6182f3e0797f88bc70500196a5402eb8aaf1d804b33a87645094766b2adcc904f18f44df46b47b` |

### Invite

An invite for two depots, with the region name of the region vector. `text` is `MESHKEEP:` and the bytes in RFC 4648 base32, upper case, no padding.

Inputs

| Field | Value |
|---|---|
| `format` | 1 |
| `invite_version` | 3 |
| `channel_secret` | `000102030405060708090a0b0c0d0e0f` |
| `valid_from` | 1800000000 |
| `valid_until` | 1800172800 |
| `depot_ids[0]` | `01020304` |
| `depot_ids[1]` | `05060708` |
| `region` | `#reading-half-k3f9` |
| `event_name` | `Reading Half` |

Outputs

| Field | Value |
|---|---|
| `length` | 68 |
| `bytes` | `010300000102030405060708090a0b0c0d0e0f00d2496b00754c6b020102030405060708122372656164696e672d68616c662d6b3366390c52656164696e672048616c66` |
| `text` | `MESHKEEP:AEBQAAABAIBQIBIGA4EASCQLBQGQ4DYA2JEWWADVJRVQEAICAMCAKBQHBAJCG4TFMFSGS3THFVUGC3DGFVVTGZRZBRJGKYLENFXGOICIMFWGM` |

### Invite update (kind 3)

An invite update raising the invite of the previous vector to version 4 with one depot, as a kind 3 record. `body` is `invite version (2) || valid until (4) || depot count (1) || depot IDs`. The reference check applies it to that invite.

Inputs

| Field | Value |
|---|---|
| `record_header.version` | 1 |
| `record_header.kind` | 3 |
| `record_header.attempt` | 0 |
| `record_header.sender_prefix` | `a1a2a3a4` |
| `record_header.sender_epoch` | 4660 |
| `record_header.sequence` | 9 |
| `record_header.timestamp` | 1800000120 |
| `invite_version` | 4 |
| `valid_until` | 1800259200 |
| `depot_ids[0]` | `01020304` |

Outputs

| Field | Value |
|---|---|
| `body` | `040080c64d6b0101020304` |
| `counter_block` | `a1a2a3a4341209000000130000000000` |
| `tag` | `4378b475e63d02ab` |
| `record` | `1300a1a2a3a434120900000078d2496bd5e4c5b4750cb5f60dd6484378b475e63d02ab` |
| `payload` | `be833d8a178c123ca63cd5326ecbe77ba3218a082070985933c4237268131bd7fb41ca806ed1b6b4a88368f465c688a4c831d18e268864896f3c5726507823558bc4c4` |
| `canonical_form` | `be00008a178c123ca63cd5326ecbe77ba3218a082070985933c4237268131bd7fb41ca806ed1b6b4a88368f465c688a4c831d18e268864896f3c5726507823558bc4c4` |
| `content_hash` | `27c1541c6d46b0d3` |

### Region key and transport code

The region name generated from the event name with a fixed suffix. The key is the first 16 bytes of SHA-256 of the name including `#`. Transport code 0 is the first 2 bytes of `HMAC-SHA256(key, 0x06 || payload)` as a little-endian integer, code 1 is 0, and the scoped flood is `18 || codes || 40 || payload`. A stock repeater's key and code for this name are a bench check and are not part of these vectors.

Inputs

| Field | Value |
|---|---|
| `event_name` | `Reading Half` |
| `generated_region_name` | `#reading-half-k3f9` |
| `payload` | `be9a29a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |

Outputs

| Field | Value |
|---|---|
| `region_key` | `5311192e3d36675a8c6e7adb66ab4e7a` |
| `transport_code_0` | 60261 |
| `transport_codes` | `65eb0000` |
| `raw_scoped_flood_packet` | `1865eb000040be9a29a1005bb2421371e1a0119b5345dfcd8ec49e86f3f3a72319dd2c372369810144fb06e1e5bc7013cd8780add191f53bd5b31da637f78c03f25fcaddf897c9086f` |

