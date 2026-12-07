# Meshkeep design review (independent, critical)

Reviewed: meshkeep-spec main as cloned on 2026-12-07 (README, architecture, ADRs 0001 to 0015, wire-format, firmware-facts, open-questions, bench). Firmware claims were spot-checked against meshcore-dev/MeshCore at a292187: src/Mesh.cpp, src/Dispatcher.cpp, src/Utils.cpp, src/helpers/SimpleMeshTables.h, src/helpers/BaseChatMesh.cpp, examples/companion_radio/MyMesh.cpp, examples/simple_repeater/MyMesh.cpp. The owner's fixed requirements (stock repeaters, private-channel privacy, stock companions work, no IP links, small-board depots, RaptorQ) are taken as given.

## Verdict

The skeleton is sound: ciphertext depots, custody shown honestly, one broadcast announcement serving as receipt and gap list, prototype on stock companions. The firmware facts I checked are accurate. But as written the design does not deliver ADR 0003. There are concrete ways to lose a message silently, an outsider with no key can break or drain a depot, and the event case does not fit in a 10% duty cycle by a wide margin. Most of the serious problems share two roots: the depot cannot tell channel traffic from junk, and the spec defines packets but not the state machines and timers where the guarantee actually lives. Both are fixable without touching the fixed requirements.

## What was verified in the firmware

- Direct packets are forwarded by the next hop whatever the payload type, and the last hop transmits with an empty path that every hearer processes (Mesh.cpp L78 to L110, RAW_CUSTOM at L292). Targeted local broadcast works as the ADR says, by code reading; bench test 2 should pass.
- GRP_DATA floods without the channel key (L225 to L248). Seen table is 160 hashes (SimpleMeshTables.h L9).
- Stock receivers reject GRP_DATA only if data_len exceeds what was decrypted (BaseChatMesh.cpp onGroupDataRecv). Extra ciphertext blocks after the data are ignored. Ciphertext must be block aligned (Utils.cpp L151). This matters for fix C1.
- CMD_SEND_RAW_PACKET sends any parsed packet, flood included (companion MyMesh.cpp L2036).
- Stock repeater default airtime_factor is 1.0, which Dispatcher.cpp turns into a 50% duty budget. Stock repeaters therefore do not enforce 10% unless the operator has set it. Meshkeep cannot lean on the repeater to keep anyone legal.
- Airtime on the UK preset (SF8, 62.5 kHz, CR 4/8, 16-symbol preamble assumed): the "1.8 s" figure is for a near-maximum packet. Actual: 30-character Meshkeep text 0.71 s (plain GRP_TXT equivalent 0.61 s); full 147-byte message 1.39 s; announcement with 1 prefix 0.87 s, with 22 prefixes 1.56 s; fetch request for one prefix 0.61 s; replay of a short message 0.80 s, of a full one 1.46 s; push symbol or batch header 1.49 s. 10% duty is 360 s per hour per transmitter.

## Critical findings

### C1. A blind depot stores and advertises anything, so an outsider can break it

Reasoning. The depot cannot check the 2-byte outer MAC (it has no key) and cannot see data_type. It stores every GRP_DATA of 147 bytes or less on a channel hash. Anyone with a radio and the 1-byte channel hash (visible on air) can inject packets the depot will store, list in signed announcements, and serve.

Scenarios.
- Amplification. One junk packet costs the attacker 0.7 s. The depot announces its prefix twice, in every area. Every member in every area sees a prefix it lacks and must fetch it to find out it is junk (request plus replay, about 1.4 s per hop per member). An attacker at a 5% duty cycle can occupy the depot's entire 120 replies per hour and its announcement capacity indefinitely. Members cannot filter because a prefix says nothing about what is behind it.
- Eviction. A Heltec depot holds about 15,000 packets. Junk, or simply other applications' GRP_DATA on a colliding channel hash, fills it. Either real traffic is evicted before the advertised retention (silent loss after Stored) or the depot stops storing.
- Forged Stored. Stored is granted on a 4-byte prefix match. An attacker who hears a member's packet where the depot did not can grind a junk payload whose packet hash has the same prefix (2^32 hashes, seconds on a GPU) and send it to the depot. The pinned depot honestly announces the prefix, the sender stops retrying, and no depot holds the message. That is a silent loss caused by a keyless outsider. The signature and pinning do not help, because the depot is telling the truth.
- By chance. With no attacker, a false Stored needs a 32-bit collision among recently announced packets: about N / 4 billion per message. Negligible for one channel, but not zero, and the spec promises never.

Fix. Give each depot a per-channel depot key that cannot read anything: K_depot = HKDF(K, "meshkeep v1 depot"). The sender appends one extra 16-byte block after the outer ciphertext: an HMAC under K_depot over the rest of the payload. Stock receivers ignore it (verified above), repeaters carry it, an observer cannot tell it from ciphertext, and the sender can still compute the packet hash in advance. The depot stores only packets whose trailer verifies. Cost: 16 bytes per message (about 0.13 s) and the app must build the outer packet itself and send it with CMD_SEND_RAW_PACKET. A stolen depot yields K_depot, which lets a thief inject junk but still read nothing, so ADR 0004 holds. This one change removes junk, makes the depot's set exactly the channel's set, and unlocks the cheaper announcements and fetches in S4 and S5. Depots then serve only channels they were provisioned for, which operators will also prefer to an open box that stores whatever it hears.

### C2. Showing each (sender, sequence) once loses messages silently

Reasoning. Receivers dedupe on (4-byte sender prefix, sequence) and show the first verified copy. Anything else with the same pair is discarded without trace. The depot stores it, announces it, and the sender sees Stored.

Scenarios.
- Counter reset. On stock firmware the sequence counter lives in the app. Reinstalling the app, moving to a new phone, clearing browser storage, or using two clients on one companion (the phone app and the radio's web page, or meshkeep-proxy) restarts or forks the counter. New messages reuse old sequence numbers and every receiver drops them as duplicates.
- Squatting. Any channel member can send (victim prefix, victim's next sequence) with junk. The victim's real message is then a "duplicate" for everyone who saw the forgery first. The ADR accepts impersonation, but this is stronger: one member can suppress another's messages, which a plain MeshCore channel does not allow.
- Inflation. A member sends the victim's prefix with sequence 4,000,000,000. Every receiver now sees an unfillable gap and the victim's real messages look old. "Seen up to" receipts for that sender become meaningless.

Fix. Identify a message by (sender, sequence, content digest) where the digest is the inner tag of attempt 0 carried unchanged in retries, or a hash of the plaintext. Same triple: duplicate. Same pair with a different digest: show both and flag a conflict; never discard. Add a random 2-byte sender epoch chosen whenever the counter is created, so a reset is a new stream and not a collision. Persist the counter on the radio where firmware allows. Longer term see S9 for sender authentication.

### C3. "Stored" outlives the depot, and nothing notices

Reasoning. Guarantee 1 says a Stored message is held by a depot that announced it. The sender drops it from the outbox on one announcement from one depot. After that, nothing checks the claim.

Scenarios.
- Depot loss. Flash fails, the SD card corrupts, the box is stolen, or it loses power between announcing and flushing. Members who were away never get the message. They notice only if the same sender later sends a higher sequence number. If it was the sender's last message, nobody ever knows.
- Stolen depot key. ADR 0004 says a stolen depot exposes nothing readable. True, but the thief holds a pinned signing key and can announce any prefix it overhears without storing anything. Every sender in range is told Stored. There is no revocation: fixing it means re-issuing the invite to every member by hand.
- Early eviction. Retention is announced in days but storage is finite. A full depot must evict or refuse; either way the announced retention is false.
- Depot reset. The arrival index is per depot and "never reused", but a replaced or wiped depot starts again at zero. Members holding a larger cursor ask for "since 5000", get nothing, and conclude they are up to date.

Fix. (a) Write, sync, then announce; state it in the spec. (b) Show how many depots hold a message and let a channel require two before the outbox lets go. (c) Announce capacity honestly: carry the arrival time of the oldest packet held, not a configured retention. (d) Give the depot a random store epoch, changed whenever the store is recreated, carried in announcements and list replies; a changed epoch resets member cursors. (e) Keep sent ciphertext on the sender's device for the retention period so any member's app can re-supply a depot that lost it. (f) Add a channel control record (an ordinary stored message, authenticated by the channel key) that carries the current depot key set with a version number, so a depot can be retired without redistributing invites.

### C4. Retries are national floods that deliberately defeat duplicate suppression

Reasoning. The only way a sender learns Stored is by hearing an announcement, and announcements are zero-hop or sent to repeaters the depot chose. A sender anywhere else never hears one. Its outbox then re-floods with a new attempt byte, up to 255 times, each a fresh packet to every repeater within the hop limit. A stock companion with the app closed hears no announcements at all. Depots send no adverts, so a member who has not yet heard an announcement has no path to any depot and no way to get one.

Worse, the retry trigger is "no announcement yet", and announcements are delayed exactly when the network or the depot's duty budget is saturated. Load causes retries, which cause load. That is the textbook route to congestion collapse.

Operators will read "attempt changes on each retry so repeaters do not drop it as a duplicate" as bypassing their protection, and they will be right.

Fix. Flood once. After that, never re-flood blindly: (1) ask a pinned depot along a path whether it holds the packet (a get for one prefix: 0.6 s per hop, no flood); (2) if not, send the packet to the depot along that path, which stock firmware supports for GRP_DATA, and take an authenticated direct reply as the custody receipt; (3) allow at most two or three re-floods, with exponential backoff and jitter measured in minutes, only when no depot path is known. Add a bootstrap: let a member make one scoped flood request to discover a path to a pinned depot, and let the depot remember recent request paths as "areas with members" to announce towards, expiring after a few hours. Write the outbox state machine with every timer in it, and make the retry timer strictly longer than hold-off plus two announcement intervals.

### C5. The 50-walker event does not fit in the duty cycle

Reasoning, with rough numbers. Assume 50 walkers, one short message each every 10 minutes: 300 messages per hour.
- Original floods: 300 x 0.72 s = 216 s per hour, 6% duty, on every repeater the flood reaches. With default hop limits that is not the event's repeaters, it is a large part of the country. A repeater 200 miles away spends 6% of its legal airtime on a charity walk.
- If walkers send along a path to the depot instead (ADR 0009), live delivery depends on the depot's push. Listeners near another repeater missed everything, so a RaptorQ batch of 20 needs the header plus about 22 full-size symbols: 34 s. Fifteen batches per hour is 513 s per area, 14% duty for the area's repeater. With four areas the depot transmits 2,050 s per hour, 57%.
- Even plain replays of short packets cost 300 x 0.8 = 240 s per area per hour; four areas is 27% at the depot.
- Fetch cannot cover it either: at a 20% miss rate there are 3,000 missed packet-instances per hour against a limit of 120 replies.

The ceiling for one depot serving four areas is about 110 short messages per hour with nothing left for announcements; a realistic budget is 50 to 60 per hour for the whole event, about one message per walker per hour. By contrast a quiet private channel (tens of messages a day) is comfortably sustainable: roughly 16 extra bytes per flood and a second or two of announcements per message.

Fix. Be explicit that the event mode has a message budget and enforce it in the app (per-member rate limit, shown to the user). Make "path to depot, never flood" the default inside an event. Put a depot at each area so a push is zero-hop and each transmitter spends its own budget; ESP-NOW at checkpoints then does the heavy lifting. Drop the 148-byte padding (S7). Publish an airtime model alongside the wire format and keep it current; this is the document operators will ask for first.

## Significant findings

### S1. The last message from a sender is undetectable by members who were away

Sequence gaps only show once a later message arrives. Announcements are dropped by a stock companion with no app connected, and the 16-frame offline queue silently discards the oldest channel data. So "every member can detect a missing message" is true only for members who poll. Fix: specify the reconnect procedure (a list from each pinned depot since the stored cursor, always, before showing the channel as up to date), show "last checked with depot at ..." in the app, and have the depot's idle announcement carry a short summary of its store (count and a fingerprint over recent arrivals) so a member can tell "nothing new" from one packet. NORM solves the same problem with a flush message at the end of a burst.

### S2. Depot clocks will break announcements

Members drop an announcement whose depot time is not later than the last accepted one, or is more than 15 minutes from their own clock. A LoRa board on a hill has no RTC battery, GPS or phone. After a power cut its clock is wrong, and every member with a correct clock ignores it; if the clock went backwards it stays ignored. The depot looks alive and no message ever becomes Stored. The window buys little: a replayed old announcement can only list old prefixes, so it cannot produce a false Stored for a new message. Fix: replace wall time with the store epoch plus a persisted counter for ordering, and drop the 15-minute rule. Depots should not need to know the time at all; arrival order and uptime are enough for retention if the oldest-held age is reported relative to now.

### S3. Members cannot recognise a retry without fetching it

A retry changes the attempt byte and may carry newer receipts, so its hash is unpredictable. A member who already has attempt 0 sees the prefixes of attempts 1 to n in announcements as unknown packets and fetches each. Every retry therefore costs a fetch per member per area, the opposite of what is wanted on a congested network. Fix: make a retry byte-identical except for the attempt field (freeze the receipts). The outer layer is deterministic, so any member holding one attempt can compute the prefixes of the next few and ignore them. Depots still store them; with C1 in place the depot could be told which packets supersede which.

### S4. Privacy is weaker than a private channel in four specific ways

- Receivers now transmit. In a plain channel a listening member is silent. Here every member sends fetches whose path shows where they are, and the replay that comes back carries the channel hash in clear. An observer near a member learns "someone at this repeater follows channel hash X". Mitigation: prefer overheard pushes and replays, delay fetches with random backoff, and say so in the non-goals.
- Fresh keys do not make requests unlinkable. The list cursor (since N) and the request path together identify a member to the depot across requests. A get reveals exactly which packets one requester lacked. Mitigation: round cursors down to a coarse boundary and accept duplicate entries.
- The depot becomes an archive for future key thieves. With a plain channel, someone who obtains the key later can read only what they recorded at the time. With a depot, they can fetch up to the retention period on demand. This is a real change to the threat model and should be stated. Mitigation: optional periodic re-keying (S10).
- Announcements publish, per channel hash, how much traffic a depot holds and which areas it announces to. A passive observer gets a map of where each channel's members are. Probably acceptable; state it.

What stays equal or better: content confidentiality, no ECB pattern leak, 64-bit authentication against outsiders, and senders learn Stored passively, which is a good property worth keeping.

### S5. Announcements are expensive and scale badly with areas and depots

A 64-byte signature is most of a small announcement: one prefix costs 0.87 s, of which about 0.5 s is signature. To give a sender a timely Stored the hold-off must be short, so most announcements on a quiet channel carry one or two prefixes, twice each, repeated per area and per hop, and again by every depot that serves the channel. Three depots in one town triple it. With the depot key from C1, an announcement can carry an 8-byte MAC per channel section in place of the signature. Trade-off: a malicious channel member could then forge Stored, where today only the depot can; a stolen depot is equally bad either way. If that trade is not acceptable, keep the signature for periodic summaries and use MACs for the frequent small ones. Either way specify: one depot answers per area (lowest depot ID heard recently wins, others stay quiet unless they hold something the announcer did not list), and a packet obtained by depot sync is never re-announced as new.

### S6. Fetch has replay, forgery and coordination gaps

- A captured request can be replayed once it has aged out of the repeaters' 160-entry tables. The depot answers again with up to 17 packets. Replaying a handful of captured requests exhausts the global 120 per hour limit for everyone, with no key. Fix: the depot remembers request tags or ephemeral keys for an hour, and the request carries the depot's latest announcement counter.
- List and missing replies are unauthenticated (open point 7). Both ends already share the ECDH secret Z: add an 8-byte MAC under Z to every list and missing reply. It costs 8 bytes and closes the point.
- No suppression. Replays are heard by everyone near the last repeater, but nothing tells members to wait and listen first. Ten members who missed the same packet send ten requests. Fix: random backoff before fetching, cancel on overhearing the packet, exactly as NORM does with NACKs.
- With the depot key (C1) the ephemeral-key ECDH can go entirely: a request authenticated by a MAC under a depot-key-derived key has no identity to hide, is 32 bytes shorter, and cannot be built by outsiders. This is a simplification, not a requirement.

### S7. Area push pays for padding and gets no feedback

Every source symbol is padded to 148 bytes, but typical messages are 51 to 83 bytes of payload. A listener missing m packets needs about m + 2 symbols of 1.49 s each, against m plain replays of about 0.8 s. RaptorQ wins only when many listeners each miss a few different packets; it loses by a factor of two or more when a listener missed most of the batch, which is the normal case for someone arriving in an area. The depot also has no idea how many repair symbols to send. Fixes, keeping RaptorQ: set T per batch to the largest packet in it and group packets of similar size; put K and T in every symbol so a missed header is not fatal; let listeners send a tiny "need n more" request with backoff and suppression so the depot sends what is needed and no more. Decide per push between plain replays and coded symbols using those reports.

Related: a long message is one flood per symbol. The format allows 65 KB, which is 575 floods, about 13 minutes of airtime on every repeater reached. Cap flooded long messages at a few symbols and keep anything larger for ESP-NOW or a path to a depot. Also check early whether a full RFC 6330 codec fits the depot boards at all: the raptorq crate needs a heap, which ADR 0015 rules out on the hot path, and "handles K' up to 56403" cannot be meaningfully true on an nRF52. The patent reading in ADR 0010 rests on that phrase and deserves a proper opinion; I cannot settle it.

### S8. Multiple depots and depot sync are not designed

Open questions mention reconciliation but the consequences are missing: depots hold different sets, use different arrival indices, and a member near depot B is told "missing" for a packet only depot A holds, with no path to A. Fix: define the sync before the wire format is frozen, because it shapes the announcement. Suggested shape: sets keyed by the 8-byte packet hash in coarse arrival-time buckets; each idle announcement carries a count and XOR fingerprint for recent buckets; peers that differ exchange a small sketch (PinSketch or IBLT style, about 8 bytes per differing packet, one packet each way) and not a multi-round range protocol, because every round trip costs seconds on a half-duplex link. With C1 in place members can use the same fingerprints, which replaces most hash lists.

### S9. A channel member can do more than impersonate

Besides C2: forge "seen up to" receipts for anyone (false Seen), and spoof gaps. Sender authentication is listed as open; it should be decided before the header is frozen because it needs header bytes. A workable shape from Secure Scuttlebutt: each record carries a short hash of the sender's previous record (4 to 8 bytes), and the sender occasionally publishes a signed checkpoint over the chain head as a separate record. The chain detects forks and resets, the checkpoint authenticates everything before it retroactively, and no per-packet signature is needed.

### S10. Lifecycle is missing

No key rotation, no member removal, no depot replacement, no invite versioning. Removal in a symmetric-key channel means a new key; say so, and give the app a "move channel to new key" flow that carries the depot list across. An optional time-based key ratchet (next key is a hash of the current one, weekly) would limit what a later key theft can pull from depots, at the price that new members cannot read older history. The invite needs a version for the depot set and room for the fields above (depot key derivation label, epoch policy).

### S11. Receipts do not scale and "Seen" is under-defined

Each receipt costs 8 bytes of text and half a cipher block of flood airtime. With 50 members a complete picture is 49 entries, which cannot fit. Members who only read never report. Define what the app shows ("seen by at least n of the members who have spoken since"), cap entries per message at two or three chosen round-robin, and consider leaving Seen out of version 1; Stored is the promise, Seen is decoration.

### S12. Direct messages are not ready

The carrier is undecided, the home depot hand-off depends on it, and the pair-channel option needs private key export on stock firmware. Recommend cutting direct messages from version 1 and reserving a kind for them.

### S13. Plan order

Mostly right, with three changes. First, the bench tests come before more wire-format work, not after: tests 2 to 4 take a day with two trackers and everything rests on them (my reading of the source says they will pass). Second, before freezing bytes, write the three state machines (sender outbox, member sync, depot) with timers, and an airtime model; a small formal model or a host simulation with lossy links would have found C2, C3 and C4. Third, talk to upstream and to UK operators before building: data_type and request-type registration, and above all whether pushing RAW_CUSTOM through other people's repeaters and retrying floods is acceptable. A no from operators changes the design more than any bench result. Also do a one-week build spike for ADR 0015 (Rust static library plus the raptorq crate linked into the fork for nRF52 and ESP32-S3, with flash and RAM measured) before relying on "one core everywhere".

## Minor findings

- "Sent" is reported when the companion accepts the frame, not when the radio transmits; the dispatcher can delay or expire a packet on its airtime budget. Either rename the state or confirm transmission from the receive log.
- Path hashes are 1 byte by default. On a network of a few hundred repeaters a "chosen repeater" is ambiguous and a push may be transmitted by a namesake elsewhere. Use 2 or 3 byte path hashes wherever the firmware allows and say so in ADR 0009.
- The 160-entry seen table is small on a busy network, so identical retries would often pass after a few minutes anyway. Do not rely on it either way.
- A host depot on a stock companion cannot capture floods whose path exceeds 24 bytes. Fine for a prototype; note it in the bench results so it is not mistaken for loss.
- "In order per sender" needs a display rule: show with a visible gap marker and insert the late message in place, never hold back later messages waiting for an earlier one.
- Cross-sender order uses sender clocks, which are often wrong on radios without a phone. The receipts already form a vector clock; use it to order replies after the messages they have seen.
- Counting sequence numbers per inner version hides version-2 messages from version-1 clients with no gap shown. That is a deliberate silent loss; show "newer messages you cannot read" instead.
- The invite carries no channel name, no depot-set version and no expiry.
- "Gives up visibly after attempt 255" should be far lower once C4 is fixed.
- The 2^-32 nonce-sharing note is fine, but nonce reuse after a counter reset (C2) is the realistic case; the outer layer limits the damage to ECB-level leakage.
- Nothing says which channel hashes a depot serves. As written a depot on the national network stores every GRP_DATA it hears. C1 settles this.
- Members hold the ciphertext too. Letting Meshkeep-firmware members answer zero-hop repair requests would give events epidemic repair for free. Worth a later ADR.

## Prior art worth copying

- NORM (RFC 5740): negative acknowledgements with random backoff and suppression, a flush message so the tail of a burst is detectable, and FEC repair sized by receiver reports. This is the closest proven match to area push and fetch, and the design currently has none of its feedback discipline.
- DTN custody transfer: the lesson is cautionary. Bundle Protocol 7 removed custody transfer from the core because signalling and failure handling were harder than they looked. What Meshkeep has is closer to a store with pull (LXMF, NNTP) than to custody, and the ADR should say what happens when the custodian fails, which is C3.
- LXMF propagation nodes: clients sync by offering and requesting message IDs, nodes peer with explicit limits, and nodes require a stamp (proof of work) before storing a stranger's message. The admission problem in C1 is the same one; a keyed tag is a better fit for LoRa than proof of work.
- Usenet and NNTP: the arrival index is the article number, and it has the same weakness (numbers are per server and reset on rebuild); NNTP clients handle it by detecting a renumbered group, which is the store epoch in C3. IHAVE and SENDME are the model for depot sync, including never re-offering what a peer just gave you.
- Negentropy and set sketches: range-based reconciliation is elegant but round-heavy; on a link where a round trip costs three seconds, a one-shot sketch sized for the expected difference is cheaper. Use fingerprints to detect difference and sketches to resolve it.
- Secure Scuttlebutt: per-author hash-chained logs with "I have author X up to N" gossip. The receipts are already this; the hash chain is the missing half and gives fork detection and cheap sender authentication (S9).
- Briar: period-based key rotation for forward secrecy, the model for the optional ratchet in S10.
- LoRaWAN fragmented data block transport (TS004): precedent for erasure-coded multicast over LoRa without per-fragment acknowledgement, with fragment size chosen per session, which supports the per-batch T in S7.

## Is there a simpler design?

Yes, within the same requirements, by adding one thing and removing several. Add the per-channel depot key (C1). Then: announcements can carry an 8-byte MAC and not a 64-byte signature; fetch requests need no ephemeral public key or ECDH; junk never enters the store; members and depots can compare short fingerprints and not exchange hash lists; pinned Ed25519 depot identities become optional. Remove from version 1: direct messages, Seen receipts, long messages beyond a few symbols, and LoRa depot-to-depot sync beyond fingerprint and sketch. Keep RaptorQ for pushes with feedback. What remains is: one flood, a keyed admission tag, a cheap authenticated announcement, a suppressed pull, and an outbox that asks a depot directly before it ever floods twice.

A further step, which I do not recommend unless the owner relaxes ADR 0004: let the depot see the sender and sequence fields (not the text). Announcements become per-sender high-water marks and gap detection becomes exact, but a stolen depot then reveals who spoke when. The trailer in C1 gets most of the benefit with none of that exposure.

## What is good and should stay

- ADR 0003's honest definition of "guaranteed", and the Queued, Sent, Stored, Seen states. This is the right promise.
- Blind depots that store ciphertext exactly as heard, and the rule that depots only ever look at packet hashes.
- Riding stock repeaters using only packet types they already forward; the firmware facts file with pinned source links is exemplary and was accurate everywhere I checked.
- The broadcast announcement as a receipt that names no sender. Senders learning Stored passively is a real privacy win.
- The inner layer: derived keys, counter mode, 8-byte tag, tag checked before anything else, explicit counts, version nibble covered by the tag.
- Deterministic outer layer so a sender can compute its packet hash before sending.
- The 141-byte budget argued from companion frame limits, and replays as raw packets with a request tag to stay unique.
- Reply limits on fetches, and the frank list of open points.
- Prototyping on stock companions with host software before any firmware, and one reference implementation with test vectors.
- ESP-NOW for checkpoint and same-site sync. For events it is the only part of the design with airtime to spare; lean on it harder.
