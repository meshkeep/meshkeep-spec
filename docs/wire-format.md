# Wire format

Draft. Byte-level layout of everything Meshkeep puts on air. It follows the [architecture](architecture.md) and the [decision records](adr/); facts about MeshCore are checked against meshcore-dev/MeshCore commit [`a292187`](https://github.com/meshcore-dev/MeshCore/tree/a2921870ce519bc05db29e1a8aa6d717ba19624c).

Every value chosen in this document is **Proposed**. The [constants table](#constants) collects them. Values taken from MeshCore are marked as such and are not ours to change.

## Conventions

- Multi-byte integers in Meshkeep fields are little-endian, as MeshCore's are, including RaptorQ fields (F, ESI) that RFC 6330 writes in network order. The one exception is the AES-CTR block counter (section 1).
- Every list carries an explicit count. No count is ever inferred from a length: MeshCore pads encrypted plaintext with zeros, so lengths after decryption are not exact.
- `a || b` is concatenation. `X[i..j]` is bytes i to j-1.
- Times are Unix seconds, uint32.
- Labels are ASCII with no terminator.
- "Stock companion" means meshcore-dev `examples/companion_radio` at the commit above.

## 0. Size limits that shape everything

MeshCore allows a packet payload of 184 bytes (`MAX_PACKET_PAYLOAD`). The binding limits are tighter and come from the companion protocol, whose frames are at most 176 bytes (`MAX_FRAME_SIZE`, `src/helpers/BaseSerialInterface.h` L5):

| Limit | Value | Source |
|---|---|---|
| Received packet reported to the app (`PUSH_CODE_LOG_RX_DATA`): whole raw packet | 173 bytes | `companion_radio/MyMesh.cpp` L293, `len + 3 <= MAX_FRAME_SIZE` |
| Received `RAW_CUSTOM` passed to the app (`PUSH_CODE_RAW_DATA`): payload | 173 bytes | `MyMesh.cpp` L820, `payload_len + 4 > sizeof(out_frame)` |
| Packet the app can transmit (`CMD_SEND_RAW_PACKET`): whole raw packet | 174 bytes | frame minus command and priority bytes, `MyMesh.cpp` L2036 |
| Channel datagram data the app can send (`CMD_SEND_CHANNEL_DATA`) | 165 bytes flooded; 171 - P along a P-byte path, whichever is smaller | `MAX_GROUP_DATA_LENGTH`, `src/MeshCore.h` L21; frame layout `MyMesh.cpp` L1189-1214 |

A raw packet is `header (1) || [transport codes (4), scoped floods only] || path_len (1) || path || payload` (`src/Packet.cpp` `writeTo`). A flood's path grows by one hash (1 to 3 bytes) per hop. A direct packet's path shrinks as each hop removes itself, so it arrives with an empty path.

[ADR 0014](adr/0014-prototype-on-stock-companions.md) builds the first depot as host software on a stock companion. That depot only sees what `PUSH_CODE_LOG_RX_DATA` reports, so a channel datagram it should store must fit in 173 bytes including header, path and any transport codes. The same depot transmits through `CMD_SEND_RAW_PACKET`, so anything it sends along a path of P bytes has a payload of at most 172 - P.

## 1. Keys and inner encryption

### Channel secret as MeshCore holds it

The firmware accepts 16- or 32-byte channel secrets (`addChannel`, `src/helpers/BaseChatMesh.cpp` L936) and stores them in a 32-byte buffer, zero-filled after a 16-byte secret. The stock companion protocol only sets and reads 16-byte secrets (`CMD_SET_CHANNEL` with 32 bytes returns unsupported, `MyMesh.cpp` L1758-1759; `CMD_GET_CHANNEL` returns 16 bytes, L1752-1753). **Meshkeep v1 channels use 16-byte secrets only.** An app on a stock companion could not derive the right keys for anything longer.

MeshCore's outer channel layer (`src/Utils.cpp`), for a 16-byte secret K:

- AES-128-ECB with key K, plaintext zero-padded to a multiple of 16.
- MAC: HMAC-SHA256 keyed with K followed by 16 zero bytes (the 32-byte buffer), over the ciphertext only, truncated to 2 bytes and placed before the ciphertext.
- Channel hash: first byte of SHA-256(K) (`BaseChatMesh.cpp` L937 `addChannel`, L957-961 `setChannel`; `setChannel` hashes 16 bytes whenever bytes 16-31 are zero).

### Meshkeep keys (Proposed)

```
K     = the 16-byte channel secret
PRK   = HKDF-Extract(salt = "meshkeep", IKM = K)                  ; RFC 5869, SHA-256
K_enc = HKDF-Expand(PRK, info = "meshkeep v1 enc", L = 16)
K_mac = HKDF-Expand(PRK, info = "meshkeep v1 mac", L = 32)
```

### Body encryption (Proposed)

The body of each inner record (section 3) is encrypted with AES-128-CTR under `K_enc`. The 16-byte initial counter block is:

| Bytes | Field | Notes |
|---|---|---|
| 0-3 | sender key prefix | as in the header |
| 4-7 | sequence | as in the header (little-endian, as on the wire) |
| 8 | attempt | as in the header |
| 9-11 | sub | ESI for coded symbols, as on the wire; zero otherwise |
| 12-15 | block counter | big-endian, starting at 0, incremented per 16-byte block |

Bytes 0-11 are copied from the record exactly as transmitted. A body is at most 119 bytes (8 blocks).

The nonce is unique as long as a sender never reuses (sequence, attempt, sub) under one key. Senders persist their sequence counter. Two members of one channel with the same 4-byte key prefix share a nonce space; the chance is about 2^-32 per pair and is accepted.

### Tag (Proposed)

```
tag = HMAC-SHA256(K_mac, record[0 .. len-8])[0..8]
```

The tag covers every byte of the inner record before it: the fixed header, the kind-specific header and the encrypted body. Encrypt then MAC. Receivers check the tag, in constant time, before decrypting or acting on any field. It does not cover the outer `data_type` or `data_len`; `data_len` fixes the record length, and the version nibble in the covered header binds the format.

## 2. The GRP_DATA envelope

### What MeshCore builds

`BaseChatMesh::sendGroupData` (L556-582) and `Mesh::createGroupDatagram` (`src/Mesh.cpp` L540-558) produce this payload for payload type `GRP_DATA` (0x06):

| Bytes | Field | Visible to | Notes |
|---|---|---|---|
| 1 | channel hash | everyone | |
| 2 | MAC | everyone | HMAC-SHA256 over the ciphertext, truncated |
| 16m | ciphertext | everyone | AES-128-ECB of the padded plaintext below |

The plaintext before encryption is:

| Bytes | Field | Notes |
|---|---|---|
| 2 | data_type | uint16 little-endian |
| 1 | data_len | uint8 |
| data_len | data | the Meshkeep inner record |
| 0-15 | zero padding | to a multiple of 16 |

So `data_type` and `data_len` are inside the channel encryption; only the channel hash, the 2-byte MAC and the ciphertext length are visible on air. The receiver decrypts the padded length and trims by `data_len` (`BaseChatMesh::onGroupDataRecv` L443-459). The outer layer is deterministic: the same channel, `data_type` and data always give the same bytes. A sender can therefore compute its own packet hash before sending, even through `CMD_SEND_CHANNEL_DATA`.

Payload length is `3 + 16 * ceil((3 + D) / 16)` for D data bytes.

### Meshkeep data_type (Proposed)

Placeholder **0xFF6B** (on the wire `6B FF`), inside the testing range FF00-FFFF that upstream's [number allocations](https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/docs/number_allocations.md) leaves free for development. Upstream asks for a working demonstration before allocating a value in 0100-FEFF. **Needs upstream registration** before release.

### Data budget (Proposed)

MeshCore allows 165 data bytes. Meshkeep uses at most **141** (D <= 141, 9 cipher blocks, payload 147 bytes):

| Max D | Blocks | Payload | Raw packet at a depot | Path a stock-companion depot can capture | Path, scoped flood |
|---|---|---|---|---|---|
| 165 | 11 | 179 | 181 + path | none | none |
| 157 | 10 | 163 | 165 + path | 8 bytes | 4 bytes |
| **141** | 9 | 147 | 149 + path | **24 bytes** | **20 bytes** |

The 147-byte payload also leaves room to wrap a stored packet in a fetch reply (section 6) that a stock companion passes to its app (173 bytes) and that a stock-companion depot can send along a path of up to 18 bytes.

**What depots store.** A depot cannot see `data_type`, so it cannot tell Meshkeep records from other applications' datagrams on the same channel hash ([ADR 0004](adr/0004-blind-depots.md)). It stores `GRP_DATA` (payload type 0x06) only, never `GRP_TXT`, and only payloads of at most 147 bytes. Anything larger could not be served by a replay or a push.

## 3. Inner record

### Fixed header (Proposed)

Every inner record, of every kind, starts with the same 14 bytes, so a receiver can always read the sender and sequence for gap detection.

| Offset | Bytes | Field | Encrypted | Notes |
|---|---|---|---|---|
| 0 | 1 | version and kind | no | bits 7-4 version (1 in this draft), bits 3-0 kind |
| 1 | 1 | attempt | no | 0 on first send, +1 per retry |
| 2 | 4 | sender key prefix | no | first 4 bytes of the sender's MeshCore public key |
| 6 | 4 | sequence | no | per sender, per channel, per inner version; counts messages |
| 10 | 4 | timestamp | no | sender's clock, display only |
| 14 | k | kind-specific header | no | |
| 14+k | b | body | yes | AES-128-CTR, section 1 |
| 14+k+b | 8 | tag | no | section 1 |

"Not encrypted" means not under the inner layer; the whole record is still inside the outer channel encryption. Because the first outer block holds the sequence number and the body is CTR output, the outer ECB layer no longer shows repeated blocks.

**Attempt.** A retry with identical bytes has the same packet hash as the first send, and every repeater that carried the first send drops it while the hash is among its last 160. Each retry therefore increments `attempt`, which changes the ciphertext, the hash and the nonce. Depots store each attempt as a separate packet; members show a message once per (sender, sequence). A sender gives up visibly after attempt 255.

A retry carries the same timestamp and text as attempt 0. Its receipts may be newer. Receivers show the text from the first copy whose tag verifies and take receipts from every verified copy.

### Kinds (Proposed)

| Kind | Name | Kind-specific header | Body |
|---|---|---|---|
| 0 | reserved | | |
| 1 | text | none | receipts, then UTF-8 text |
| 2 | coded symbol | 5 bytes | one RaptorQ symbol of a long message |
| 3-15 | reserved | | |

There is no receipt-only kind. The architecture carries receipts only on messages a member was sending anyway.

### Text (kind 1)

| Offset in body | Bytes | Field |
|---|---|---|
| 0 | 1 | receipt count n |
| 1 | 8n | receipt entries |
| 1+8n | t | text, UTF-8, no terminator |

Receipt entry ("seen up to"):

| Bytes | Field | Notes |
|---|---|---|
| 4 | sender key prefix | |
| 4 | sequence | the reporting member holds every message from this sender up to and including this one |

Overhead is 14 + 1 + 8 = 23 bytes, so with D <= 141:

| Text bytes t (no receipts) | Data D | Cipher blocks | GRP_DATA payload |
|---|---|---|---|
| 0-6 | 23-29 | 2 | 35 |
| 7-22 | 30-45 | 3 | 51 |
| 23-38 | 46-61 | 4 | 67 |
| 39-54 | 62-77 | 5 | 83 |
| 55-70 | 78-93 | 6 | 99 |
| 71-86 | 94-109 | 7 | 115 |
| 87-102 | 110-125 | 8 | 131 |
| **103-118** | 126-141 | 9 | 147 |

**118 bytes of text fit in one packet.** Each receipt carried costs 8 bytes of text. Longer text goes as a long message.

### Coded symbol (kind 2): long messages

A long message is one object coded with RaptorQ ([RFC 6330](https://www.rfc-editor.org/rfc/rfc6330)). It takes one sequence number; its packets differ by ESI.

Object: `content type (1) || content`. Content type 1 is UTF-8 text; others are reserved. Content is therefore at most 65534 bytes.

**Implementations must implement RFC 6330 in full**: any Z, N and Al, K' up to 56403, the K' padding of section 5.3.1 and the mapping ISI = ESI + K' - K. Version 1 only uses a subset of the parameters; a codec that handles only that subset does not meet [ADR 0010](adr/0010-raptorq.md). Leaving fixed fields out of the packet and carrying F in 16 bits is a transport encoding of the OTI, which RFC 6330 section 3.3 leaves to the application; the code is unchanged.

Kind-specific header:

| Bytes | Field | RFC 6330 | Notes |
|---|---|---|---|
| 2 | F | transfer length | object length in bytes, at most 65535; little-endian |
| 3 | ESI | encoding symbol ID | 24 bits, the ESI of the FEC Payload ID; little-endian |

Body: one encoding symbol of T bytes, encrypted with sub = ESI.

| OTI field | Value | Carried |
|---|---|---|
| F, transfer length | object length | yes, 16 bits (RFC field is 40) |
| T, symbol size | 114 bytes (141 - 14 - 5 - 8) | no, fixed |
| Z, source blocks | 1 | no, fixed |
| N, sub-blocks | 1 | no, fixed |
| Al, symbol alignment | 1 | no, fixed |
| SBN | 0 | no, fixed |

The last source symbol is zero-padded to T, as RFC 6330 specifies. Every packet is D = 141 bytes. A sender never sends the same ESI twice: retries send new repair symbols, so `attempt` stays 0 and every packet is new to repeaters. How many extra symbols to send is an open point.

## 4. Packet identity

MeshCore's packet hash is `SHA-256(payload type byte || payload)` truncated to 8 bytes (`Packet::calculatePacketHash`, `src/Packet.cpp` L41-48, `MAX_HASH_SIZE` 8 in `src/MeshCore.h`). It excludes the header's route and version bits, transport codes and the path, so a flood has one hash however it arrived. (TRACE packets also hash `path_len`; Meshkeep does not use TRACE.)

- **Packet hash**: for a Meshkeep message, `SHA-256(0x06 || GRP_DATA payload)[0..8]`. This is the value repeaters keep in their 160-entry seen table, and the depot's storage key.
- **Prefix**: `packet hash[0..4]`, used in announcements, fetches and pushes.

A sender computes the hash of what it sends (the outer layer is deterministic, section 2). A member checks any packet a depot hands back by recomputing its hash. Prefix collisions inside one depot are possible. A depot returns every stored packet matching a requested prefix; the member keeps every match whose outer MAC and inner tag verify, and drops the rest.

## 5. Depot packets on RAW_CUSTOM

Depots send `RAW_CUSTOM` (payload type 0x0F) along a known path, or zero-hop (direct route, empty path). Repeaters forward these hop by hop and never flood them; the final hop transmits with an empty path, and every radio that hears it passes it to `onRawDataRecv`. Stock companions pass the payload to a connected app only.

### Depot identity and trust (Proposed)

A depot has a MeshCore-format identity (Ed25519 key pair). **Depot ID** is the first 4 bytes of its public key. A host depot on a stock companion (ADR 0014) holds its own key pair, separate from the companion's.

Members learn depot keys from the channel invite, not from the air. The invite carries the channel secret and the public keys of the depots that serve the channel; those keys are **pinned** for that channel. Depots therefore need no adverts, which would be floods outside [ADR 0002](adr/0002-ride-the-existing-network.md).

- Only an announcement signed by a pinned depot can mark a message Stored or stop a sender's retries.
- An announcement from an unpinned key, or one that fails verification, is at most a hint: the member may fetch the listed prefixes from a pinned depot.
- Members send fetch requests only to pinned depots and accept replies only to those requests.

Invite layout:

| Bytes | Field | Notes |
|---|---|---|
| 1 | invite version | 1 |
| 16 | channel secret | |
| 1 | depot count d | |
| 32d | depot public keys | |

How the invite is shared (QR code, link, file) is outside the wire format. The channel name stays whatever MeshCore's own channel sharing uses.

### Common header (Proposed)

| Offset | Bytes | Field | Notes |
|---|---|---|---|
| 0 | 1 | magic | 0x6B |
| 1 | 1 | version and kind | bits 7-4 version (1), bits 3-0 raw kind |

| Raw kind | Name | Section |
|---|---|---|
| 1 | announce | 5 |
| 2 | replay | 6 |
| 3 | list | 6 |
| 4 | missing | 6 |
| 5 | batch | 7 |
| 6 | push symbol | 7 |

`RAW_CUSTOM` has no upstream allocation scheme, so other applications may use the same first byte. Signatures, request tags and hash checks reject anything that is not ours.

### Announcement (raw kind 1)

| Offset | Bytes | Field | Notes |
|---|---|---|---|
| 0 | 2 | common header | `6B 11` |
| 2 | 4 | depot ID | |
| 6 | 4 | depot time | |
| 10 | 1 | retention | days; 255 means 255 or more |
| 11 | 1 | via path_len | MeshCore path_len encoding (bits 7-6 hash size - 1, bits 5-0 count) |
| 12 | P | via path | the path this announcement was sent along; empty when zero-hop |
| 12+P | 1 | section count c | |
| | 4 + 4n each | sections | see below |
| end-64 | 64 | signature | Ed25519 by the depot key |

Section:

| Bytes | Field | Notes |
|---|---|---|
| 1 | channel hash | |
| 2 | held | packets held for this channel hash, saturating at 65535 |
| 1 | n | prefixes in this section |
| 4n | prefixes | newest first |

Signature: Ed25519 over `"meshkeep v1 ann" || payload[0 .. len-64]`.

The via path lets members at the far end reach the depot: reversed, it is their path to the depot. Retention is carried because members must be able to see it ([ADR 0003](adr/0003-delivery-guarantee.md)).

The signature, checked against a pinned key, is what lets a sender trust "Stored". A signature alone proves nothing: anyone can make a key and sign a list of prefixes they overheard. Without pinning, a forged announcement could stop a sender's retries, which is the silent loss [ADR 0003](adr/0003-delivery-guarantee.md) rules out.

**Freshness.** A member accepts an announcement only if its depot time is later than the last one it accepted from that depot, and, when the member's clock is set, no more than 15 minutes from it. A replayed old announcement is dropped.

**Capacity.** With one section the payload is 81 + P + 4n bytes. A stock-companion depot can send `81 + P + 4n <= 172 - P`; a firmware depot is held only by what stock apps accept, `<= 173`.

| Via path P | Prefixes, stock-companion depot | Prefixes, firmware depot |
|---|---|---|
| 0 (zero-hop) | 22 | 23 |
| 3 | 21 | 22 |
| 8 | 18 | 21 |

**Batching.** A depot queues the prefix of every packet it stores. After the first new arrival it waits a hold-off, then sends an announcement carrying queued prefixes, oldest first, as many as fit; the rest follow in later announcements. Each prefix appears in two announcements, so one lost announcement does not cost a sender its Stored mark. With nothing queued the depot announces at a low rate, listing its newest prefixes. Hold-off and rates are open points.

## 6. Fetch

### Request: ANON_REQ with an ephemeral key

The app builds the whole packet and sends it with `CMD_SEND_RAW_PACKET`. The layout is exactly what `Mesh::createAnonDatagram` (`src/Mesh.cpp` L512-538) produces and `Mesh::onRecvPacket` (L197-222) parses, so a stock firmware parser decrypts it.

Raw packet: `header 0x1E (ANON_REQ, direct route, payload version bits 00) || path_len || path to the depot || payload`.

Payload:

| Bytes | Field | Notes |
|---|---|---|
| 1 | destination hash | depot public key[0] (`Identity::copyHashTo`) |
| 32 | ephemeral public key | fresh Ed25519 key per request |
| 2 | MAC | HMAC-SHA256 keyed with Z, over the ciphertext, truncated |
| 16m | ciphertext | AES-128-ECB with key Z[0..16], plaintext zero-padded |

Z is MeshCore's shared secret: `ed25519_key_exchange` (`lib/ed25519/key_exchange.c`), which is X25519 with the clamped first 32 bytes of the 64-byte private key and the Edwards public key converted to Montgomery form. The requester computes it with the ephemeral private key and the depot's public key; the depot with its own private key and the ephemeral public key. Nothing in the request identifies the member.

Plaintext, following the convention of stock anonymous requests (`simple_repeater/MyMesh.cpp` L699-720, L166-216: 4-byte tag, request type, then a path):

| Offset | Bytes | Field | Notes |
|---|---|---|---|
| 0 | 4 | request tag | random; echoed in every reply |
| 4 | 1 | request type | 0x10, Meshkeep (Proposed) |
| 5 | 1 | request path_len | MeshCore encoding; the path this request is sent along |
| 6 | R | request path | member to depot, at most 16 bytes |
| 6+R | 1 | version and op | bits 7-4 version (1), bits 3-0 op |
| 7+R | 1 | channel hash | |
| 8+R | | op arguments | |

The depot replies only along the reverse of the request path, so replies go back the way the request came. A request whose path is longer than 16 bytes gets no reply.

The request type must stay clear of stock values: 0x00 and 0x20 upwards are login passwords, 0x01 to 0x03 are repeater requests. A depot that is also a repeater shares one identity, so 0x10 needs agreeing with upstream.

| Op | Name | Arguments |
|---|---|---|
| 1 | list | since (4, arrival index, exclusive), max entries (1, at most 39) |
| 2 | get | count n (1, at most 16), prefixes (4n) |

The depot gives every packet it stores an **arrival index**: per channel hash, uint32, increasing in arrival order, persisted, never reused. `since` 0 lists from the oldest packet held.

**Size.** The stock companion sends at most 174 raw bytes, so with a P-byte path the ciphertext is at most `137 - P`, rounded down to 16. The plaintext of a get is 9 + R + 4n bytes; here R = P:

| Path P = R | Ciphertext | Prefixes that would fit | Allowed per get |
|---|---|---|---|
| 0 | 128 | 29 | 16 |
| 8 | 128 | 27 | 16 |
| 16 | 112 | 21 | 16 |

The request arrives with an empty path, at most 2 + 35 + 128 = 165 bytes, inside what a stock-companion depot can capture.

### Response: RAW_CUSTOM along the reverse path (Proposed)

The depot answers with raw packets sent along the reverse of the request path. All carry the request tag, so each reply is a new packet to every repeater, however often the same stored packet is served.

Replay (raw kind 2), one per stored packet:

| Bytes | Field |
|---|---|
| 2 | common header `6B 12` |
| 4 | request tag |
| 1 | stored payload length |
| up to 147 | stored GRP_DATA payload, exactly as heard |

List (raw kind 3):

| Bytes | Field | Notes |
|---|---|---|
| 2 | common header `6B 13` | |
| 4 | request tag | |
| 1 | channel hash | |
| 1 | flags | bit 0: more entries after these |
| 4 | through | arrival index of the last entry listed; the next list asks since this |
| 1 | count n | at most 39 |
| 4n | prefixes | arrival order |

Missing (raw kind 4):

| Bytes | Field |
|---|---|
| 2 | common header `6B 14` |
| 4 | request tag |
| 1 | count n |
| 4n | requested prefixes the depot does not hold |

A member accepts a replay if the tag is one it is waiting for and `SHA-256(0x06 || stored payload)` starts with a prefix it asked for. Then it decrypts as usual. Any other member near the end of the path that also missed the packet can check and use it the same way.

### Reply limits (Proposed)

A request is anonymous and costs about 165 bytes; its replies can cost far more airtime, along a path the requester names. Stock repeaters rate-limit anonymous requests for the same reason (`anon_limiter`, `simple_repeater/MyMesh.cpp` L168, L186, L205). A depot:

- sends at most 17 packets per request (16 replays and one missing, or one list);
- sends at most 32 reply packets per reply path in any 10 minutes;
- sends at most 120 reply packets in any hour in total;
- drops requests over these limits without replying. The member retries later.

**Why raw replays and not RESPONSE packets.**

- Size. A replay is 7 + 147 = 154 bytes. A `RESPONSE` (`createDatagram`) would be 1 + 1 + 2 + 16 * ceil((4 + 147) / 16) = 164 bytes. A stock-companion depot can send a replay along a reply path of up to 18 bytes, a `RESPONSE` only up to 8.
- Delivery. The member's stock companion cannot decrypt a `RESPONSE` addressed to an ephemeral key (it is no contact), so it reaches the app only through the receive log, exactly like a raw packet. Encrypting it again adds nothing: the stored packet is already channel ciphertext.
- Reuse. A replay helps every member at the end of the path; a `RESPONSE` helps only the requester.
- Duplicate suppression. Both are unique thanks to the tag. Sending the stored `GRP_DATA` itself along the path would not be: its hash is the original's, and the repeaters that carried the original drop it while it is among their last 160 hashes, which is exactly when a member is most likely to want it.

## 7. Area push

A depot pushes a batch of stored packets to an area by sending along a path that ends at the target repeater ([ADR 0009](adr/0009-keeping-traffic-local.md)). That repeater transmits each packet once with an empty path, and every radio near it receives it.

### Batch object

The batch is K stored packets of one channel hash. Source symbol i is `length (1) || stored payload i || zero padding`, to T = 148 bytes (1 + the 147-byte maximum payload). One stored packet is exactly one source symbol, so a listener that already holds packet i knows source symbol i without receiving it, and needs only as many symbols as it is missing, plus a small decoding overhead.

| OTI field | Value | Carried |
|---|---|---|
| F | 148 K | no, from K in the batch header |
| T | 148 | no, fixed |
| Z, N, Al | 1, 1, 1 | no, fixed |
| SBN | 0 | no, fixed |
| ESI | 24 bits | yes |

The full RFC 6330 requirement in section 3 applies here too.

### Batch header (raw kind 5)

| Bytes | Field | Notes |
|---|---|---|
| 2 | common header `6B 15` | |
| 4 | depot ID | |
| 4 | depot time | |
| 2 | batch ID | per depot, incrementing, persisted across restarts |
| 1 | channel hash | |
| 1 | K | |
| 4K | prefixes | in source symbol order |
| 64 | signature | Ed25519 over the label `"meshkeep v1 batch"` followed by the bytes before it |

Size 78 + 4K, so K <= 23 zero-hop and K <= 20 along a 13-byte path from a stock-companion depot.

### Push symbol (raw kind 6)

| Bytes | Field |
|---|---|
| 2 | common header `6B 16` |
| 4 | depot ID |
| 2 | batch ID |
| 3 | ESI |
| 148 | encoding symbol |

159 bytes: within what a stock app accepts, and sendable by a stock-companion depot along a path of up to 13 bytes. Every ESI is distinct, so no repeater suppresses a symbol.

### Order

1. The depot sends the batch header along the path.
2. It sends repair symbols, ESI K upwards. The count is an open point; listeners cannot acknowledge.
3. A listener fills in source symbols for packets it holds, decodes once it has enough, and checks each recovered packet against the signed prefix list. A failed decode or a mismatch (a forged symbol, say) is dropped, and the listener falls back to a fetch.

A listener that missed the batch header cannot use the symbols and fetches instead.

## 8. Direct messages

The inner record is the same: same header, kinds, encryption and tag. Only the keys differ:

```
S     = the 32-byte MeshCore shared secret of the two members (ed25519_key_exchange)
K_enc = HKDF-Expand(HKDF-Extract("meshkeep", S), "meshkeep v1 dm enc", 16)
K_mac = HKDF-Expand(HKDF-Extract("meshkeep", S), "meshkeep v1 dm mac", 32)
```

The sequence counts per sender per recipient. The carrier is open: a stock companion passes to its app only `TXT_MSG` that is valid UTF-8 (`BaseChatMesh::onPeerDataRecv` L238-249) and requests it understands, so a binary record cannot reach a stock recipient as a normal direct message. See the open points.

## 9. Versioning and forward compatibility

- One `data_type` for all versions. A new value only if the outer use of `GRP_DATA` changes.
- Inner version 1. A receiver ignores a record whose version it does not know. Depots never look inside, so they store and serve every version.
- Within a version the 14-byte header and the trailing 8-byte tag are fixed for every kind. A receiver that meets an unknown kind still checks the tag and records the sequence number for gap detection, then does not display it.
- Sequence numbers are counted per inner version. A member that cannot read a newer version therefore sees no gaps from a sender who uses both.
- New behaviour comes as new kinds, raw kinds or ops, not as changes to existing ones.
- Key labels carry the version. A new version derives new keys, so old and new records cannot be confused.
- Sizes (D <= 141, T = 114, T = 148) belong to version 1. Raising them, for example once firmware depots replace host depots, needs a new version.
- Raw packets and fetch ops carry the same version nibble. A depot ignores ops and versions it does not know; a member ignores raw kinds it does not know.

## Constants

All Proposed.

| Constant | Value |
|---|---|
| `data_type` | 0xFF6B (placeholder, testing range) |
| Channel secret length | 16 bytes |
| HKDF salt | `"meshkeep"` |
| Channel labels | `"meshkeep v1 enc"`, `"meshkeep v1 mac"` |
| Direct message labels | `"meshkeep v1 dm enc"`, `"meshkeep v1 dm mac"` |
| Tag length | 8 bytes |
| Max inner record D | 141 bytes |
| Inner version | 1 |
| Inner kinds | 1 text, 2 coded symbol |
| Long message symbol size | 114 bytes |
| Long message max length | 65535 bytes of object, 65534 of content |
| Raw magic | 0x6B |
| Raw kinds | 1 announce, 2 replay, 3 list, 4 missing, 5 batch, 6 push symbol |
| Announcement signature label | `"meshkeep v1 ann"` |
| Batch signature label | `"meshkeep v1 batch"` |
| Announcements per prefix | 2 |
| Anonymous request type | 0x10 |
| Fetch ops | 1 list, 2 get |
| Max request path | 16 bytes |
| Max prefixes per get | 16 |
| Max entries per list | 39 |
| Reply limits | 17 per request; 32 per reply path per 10 minutes; 120 per hour |
| Announcement freshness window | 15 minutes |
| Invite version | 1 |
| Push symbol size | 148 bytes |

## Open points

1. **data_type registration.** Request a value in 0100-FEFF from upstream once the bench works.
2. **Request type 0x10.** Agree with upstream so a depot that is also a repeater never clashes with future stock anonymous requests.
3. **Data budget.** 141 bytes is set by host depots on stock companions. Once depots run Meshkeep firmware, 157 bytes (134 of text) is possible; that would be version 2.
4. **Announcement signature cost.** 64 of about 172 bytes. Kept, because with pinned keys it is what makes Stored trustworthy.
5. **Announcement hold-off and rates**, and how depots in one area share the load (already in [open questions](open-questions.md)).
6. **Repair symbol counts** for long messages and pushes, without acknowledgements.
7. **Unauthenticated list and missing replies.** They are bound only by the 4-byte tag, which on-path observers see in the first reply. A forged list can hide entries for one request; members also rely on sequence gaps and announcements.
8. **Request paths are not verified.** The request path arrives consumed, so a depot cannot check that a request really came along the path it names. The reply limits are what bound misuse; the numbers need bench data.
9. **Direct message carrier.** Options: a pair channel whose 16-byte secret both members derive from their shared secret and load into a channel slot (depots then store it like any channel, at the cost of a slot per partner, and the app needs the shared secret, which on stock firmware needs the private key exported); or Meshkeep firmware only. The home-depot hand-off in the architecture depends on this.
10. **Sender authentication** within a channel (already in open questions). Nothing here prevents a member using another's key prefix.
11. **Invites.** How invites are shared, and how a channel adds, replaces or retires a depot key once members hold the old list.
12. **Multiple channel hashes per announcement.** The layout allows it; whether depots should mix channels in one announcement depends on load.
13. **Files.** Long message content types other than text.

## Test vectors

TODO. Generate from the reference implementation ([ADR 0014](adr/0014-prototype-on-stock-companions.md)) and check against stock firmware where it applies:

- HKDF outputs for a 16-byte channel secret.
- An invite with two depot keys.
- A text record: header, counter block, ciphertext, tag; then the full `GRP_DATA` payload, packet hash and prefix, checked against a stock companion receiving it.
- A retry of the same message (attempt 1), showing the new hash.
- A three-symbol long message.
- A fetch request with a fixed ephemeral key, decrypted by stock `Mesh::onRecvPacket`.
- A replay, a list and a missing reply.
- A signed announcement and a batch header.
- A push batch with K = 3, decoded with one stored packet missing.
