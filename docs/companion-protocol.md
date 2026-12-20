# Companion protocol

How the app drives a radio running Meshkeep firmware, which runs the outbox and member sync itself ([ADR 0007](adr/0007-firmware-fork-policy.md), [ADR 0031](adr/0031-companion-sub-protocol.md)). It adds one sub-protocol to the stock MeshCore companion protocol and changes nothing else: a stock app sees a Meshkeep radio as a stock companion, and the app sees a stock radio as one too and takes the stock-companion path ([core interface](core-interface.md#mixed-versions-of-app-and-radio)).

Every value here is **Proposed** until the first companion firmware release. Facts about the stock protocol are in [firmware facts](firmware-facts.md#companion-protocol-codes).

## Principles

- **Three codes.** One command code, one response code and one push code, none used upstream. Everything Meshkeep sits behind them as sub-operations.
- **Opt in per session.** The radio sends Meshkeep frames only in reply to Meshkeep commands, and pushes only to a client that has asked for them in its current session. A stock app never receives one.
- **Bytes, not meanings.** Core commands and events cross as opaque bytes in the core's encoding ([core interface, commands and events](core-interface.md#commands-and-events), [format 2 tables](#commands-and-events-format-2)). The firmware stores and forwards them without decoding them; the app encodes and decodes them with `Session::encode_command` and `Session::decode_event`.
- **One reply per command.** Every Meshkeep command frame gets exactly one response frame. Pushes come between responses at any time.
- **Durable before seen.** The radio pushes an event only once it is synced to flash, and acknowledges a command only once the core has taken it, so a power cut never loses something the app was told about.
- **Same transports.** BLE, USB serial, WiFi TCP and Ethernet TCP (the RAK4631 Ethernet companion, [firmware facts](firmware-facts.md#storage)), with upstream's framing unchanged.

## Codes

| Name | Value | Direction | Upstream at `a292187` |
|---|---|---|---|
| `CMD_MESHKEEP` | 0xD0 | app to radio | commands use 1 to 66, 44 to 49 parked for WiFi |
| `RESP_CODE_MESHKEEP` | 0x50 | radio to app, in reply | responses use 0 to 29 |
| `PUSH_CODE_MESHKEEP` | 0xD0 | radio to app, unsolicited | pushes use 0x80 to 0x90 |

The values sit well clear of upstream's sequential growth and work without upstream's agreement. Asking upstream to reserve them is deferred by the owner's decision. The risk is listed under [open parameters](#open-parameters).

## Frames

Integers are little-endian, as in the stock protocol.

**Frame budget F.** A Meshkeep frame is at most F bytes in either direction. Over USB serial, WiFi and Ethernet, F is 173. Over BLE, F is the negotiated ATT MTU minus 3, capped at 173: ESP32 builds set their MTU to 176 and nRF52 builds allow more, but the radio never asks for a larger MTU itself, so the phone's negotiation decides ([firmware facts](firmware-facts.md#companion-protocol-codes)). The app requests an MTU of 176 when it connects (Android `requestMtu`; iOS negotiates on its own), reads the MTU it got, and computes F before `HELLO`. If F is below 64 the app uses no Meshkeep op on that connection and takes the stock-companion path. The app sends F in `HELLO`, and the radio keeps every Meshkeep frame it sends to that client within it.

Fragments follow from F: command data at most F - 5 bytes, event push data at most F - 8. At F = 173 that is 168 and 165, so 1024 bytes take 7 parts; at the smallest F, 64, it is 59 and 56, so 1024 bytes take 19 parts. Every response frame is at most 44 bytes (`HELLO`'s), so fits any F of 64 or more. A `HELLO` with F outside 64 to 173 is answered `BAD_FRAME`.

**Command.** `CMD_MESHKEEP (1) || op (1) || tag (1) || body`. `tag` is chosen by the app and echoed in the response; the app uses a new tag for each request.

**Chunked command.** Ops marked chunked (a core encoding of up to 1024 bytes, `MK_RECORD_MAX`, or a password) split their data: `CMD_MESHKEEP (1) || op (1) || tag (1) || part (1) || parts (1) || data`. Data is at most F - 5 bytes per frame. All parts of one transfer share the tag, op and `parts`, and go in order from part 0. The radio answers each part but the last with `CONTINUE`, whose body is the part number (1), and the last with the result.

- `parts` of 0 or above 32, a frame longer than F, or a part with no data: `BAD_FRAME`.
- A part out of order, or a change of tag, op or `parts` before the last part: the partial transfer is discarded and the frame answered `BAD_SEQUENCE`. The app starts the transfer again.
- Any other frame from the same client before the last part, Meshkeep or stock, discards the partial transfer and is handled as usual. The app sends nothing between parts.
- One transfer per client at a time. The end of the session discards it.

**Response.** `RESP_CODE_MESHKEEP (1) || op (1) || tag (1) || status (1) || body`. Body at most F - 4 bytes.

**Push.** `PUSH_CODE_MESHKEEP (1) || kind (1) || body`. Body at most F - 2 bytes.

### Status

| Value | Name | Meaning |
|---|---|---|
| 0 | `OK` | done |
| 1 | `CONTINUE` | part accepted; send the next |
| 2 | `GAP` | the app's cursor is not in the journal ([events](#events)) |
| 3 | `BAD_SEQUENCE` | chunked transfer out of order; start again |
| 4 | `BAD_FRAME` | too short, or a field out of range |
| 5 | `UNKNOWN_OP` | op not known to this radio |
| 6 | `NO_SESSION` | no `HELLO` in this session |
| 7 | `LOCKED` | depot op needs an unlocked session ([depot provisioning](wire-format.md#who-may-provision)) |
| 8 | `DENIED` | wrong password, or guessing held off |
| 9 | `NOT_ALLOWED` | op not allowed on this transport ([trusted transports](wire-format.md#who-may-provision)) |
| 0x80 + n | core error | the core returned `-n`, as in the [C ABI](core-interface.md#header-sketch): 0x85 `MK_ERR_INPUT`, 0x86 `MK_ERR_VERSION`, 0x88 `MK_ERR_FULL`, and so on |

## Session

A session belongs to one client connection. Where an interface serves several clients at once, the session, any partial transfer and every Meshkeep push belong to the client that sent `HELLO`, and no other client receives them.

A session starts with `HELLO`. It ends when that client disconnects, or when the radio receives `CMD_DEVICE_QUERY` or `CMD_APP_START` from it. The second rule covers USB serial, which cannot tell when an app goes ([firmware facts](firmware-facts.md#companion-protocol-codes)): apps send these when they connect, so a stock app that follows a Meshkeep app on the same port gets no pushes. Ending a session stops pushes and discards any partial transfer. Every op except `HELLO` answers `NO_SESSION` outside a session.

The app runs the stock handshake (`CMD_DEVICE_QUERY`, `CMD_APP_START`) at connect, then `HELLO`. MeshCore Open, and so the app, also sends the handshake commands mid-connection, to refresh device information after a settings change and when retrying self information. **After every handshake command it sends, the app sends `HELLO` and then `READ_EVENTS` from its cursor again**, and it never sends one during a chunked transfer. Nothing is lost in between: events wait in the journal.

## Ops

| Op | Name | Chunked | Purpose |
|---|---|---|---|
| 0x01 | `HELLO` | no | detect Meshkeep firmware, versions, capabilities; start a session |
| 0x02 | `STATUS` | no | counters and faults |
| 0x03 | `SET_CLOCK` | no | wall time for the validity window |
| 0x04 | `CONFIGURE` | yes | join from an invite, apply an invite update, remove a channel |
| 0x05 | `COMMAND` | yes | a core command: send a message, "Try again", fetch history, report state |
| 0x06 | `READ_EVENTS` | no | stream journaled events from the app's cursor, then live |
| 0x07 to 0x0D | depot ops | 0x08, 0x09 | provision a depot: [wire format, depot ops](wire-format.md#depot-ops) |

Ops are only ever appended. A radio answers an op it does not know with `UNKNOWN_OP`.

### HELLO (0x01)

Request body:

| Bytes | Field | Value |
|---|---|---|
| 2 | magic | `MK` (0x4D 0x4B) |
| 1 | protocol version | highest this app speaks; 1 |
| 1 | event version | highest core event encoding the app reads |
| 1 | frame budget F | 64 to 173 |

Response body, status `OK`:

| Bytes | Field | Notes |
|---|---|---|
| 2 | magic | `MK` |
| 1 | protocol version | highest this radio speaks |
| 4 | ABI version | `mk_status.abi_version` |
| 6 | core version | major, minor, patch, uint16 each: the meshkeep-core tag the firmware pins |
| 8 | capabilities | `mk_status.capabilities` ([below](#capabilities)) |
| 1 | command version | highest core command encoding the radio reads |
| 1 | event version | core event encoding the radio writes |
| 2 | max transfer | largest command or event, 1024 |
| 1 | roles | bit 0 member, bit 1 depot |
| 1 | faults | bit 0 storage fault, bit 1 journal fault |
| 1 | clock | 0 unset, 1 the last `unix_s` was not 0, 2 set by `SET_CLOCK` |
| 4 | journal ID | random, chosen when the journal is created |
| 4 | first sequence | oldest event the journal holds |
| 4 | next sequence | sequence the next event will get |

40 bytes. Both sides use the lower of the two protocol versions.

**Detection.** The app sends `HELLO` only with no stock command awaiting a reply and no contact iteration running, and sends nothing else until it is answered, because stock responses carry no tag. A stock radio answers `RESP_CODE_ERR` with `ERR_CODE_UNSUPPORTED_CMD` ([firmware facts](firmware-facts.md#companion-protocol-codes)). The app treats that, any other response code, a wrong magic, or no answer within 2 s as stock firmware, and takes the stock-companion path for everything for the rest of the connection.

**Event version.** The journal holds events at the radio's event version. If that is above the app's, the app cannot read them. It then tells the user the app needs an update for this radio and runs no Meshkeep channel itself on it, since the radio is already running its own outbox and member sync and doing both would double the airtime. Ordinary MeshCore use carries on. Capability bits the app does not know are ignored, as [core interface](core-interface.md#mixed-versions-of-app-and-radio) requires.

### Capabilities

The 64-bit set is the core's own (`mk_status.capabilities`); each bit is work the radio does instead of the app. Bits are assigned once and never reused.

| Bit | Capability | The app, if the bit is clear |
|---|---|---|
| 0 | outbox | runs the outbox on raw packets |
| 1 | member sync | runs member sync on raw packets |
| 2 | RaptorQ decoding | decodes area pushes and long messages from raw packets |
| 3 | depot | (not an app role) |

For a bit that is set, the app does not do that work for a Meshkeep channel, even though the radio still sends it `PUSH_CODE_LOG_RX_DATA` for every packet. An nRF52840 radio sets bits 0 and 1 but not 2 ([core interface, memory model](core-interface.md#memory-model)).

### STATUS (0x02)

Empty request. Response body, the matching `mk_status` fields in this order: store state (1), store epoch (2), held packets (4), oldest held seconds (4), outbox messages (4), rx taken (4), rx ignored (4), heap budget (4), heap used (4), heap peak (4), last error (4, signed), faults (1, as in `HELLO`). 40 bytes. Fields are only appended.

### SET_CLOCK (0x03)

Request body: Unix seconds (4), non-zero. Response `OK`; Unix time 0 is `BAD_FRAME`.

The core keeps a Meshkeep wall clock as an offset over its 64-bit monotonic clock, and members get that time from it. `SET_CLOCK` stores the offset in the core in either direction; from then until reboot the members use that time whatever `unix_s` says. Before the first `SET_CLOCK` since boot, the firmware passes the radio's RTC as `unix_s` if it counts as set, else 0, and when `unix_s` is 0 the core treats the [validity window](wire-format.md#validity-and-revocation) as advisory. The RTC counts as set only if it was set during this boot by the phone (`SET_CLOCK` or stock `CMD_SET_DEVICE_TIME`) or by a GPS fix. Any RTC value MeshCore restores or derives at boot, from contacts or any other source, is unknown whatever its date, until one of those sources sets the clock. A clock change from any of those sources re-checks waiting messages against the new clock straight away.

After each `SET_CLOCK` the core returns the new time through `mk_clock_take`, which keeps only the latest `SET_CLOCK` value (returning 1 with it once, then 0), and the firmware then moves MeshCore's RTC forwards only, the same rule as the stock `CMD_SET_DEVICE_TIME`, so MeshCore's own timestamps never go backwards. `HELLO` reports clock 2 after `SET_CLOCK`, else 1 if the last `unix_s` was not 0, else 0. The app sends `SET_CLOCK` from the phone's clock in every session, straight after `HELLO`.

### CONFIGURE (0x04)

Chunked. Data: `kind (1) || bytes`, passed to `mk_configure`:

| Kind | Bytes | Need |
|---|---|---|
| 2 `MK_CFG_INVITE` | the `MESHKEEP:` string, ASCII ([wire format, invite](wire-format.md#9-invite)) | join a channel; apply an invite update scanned again |
| 3 `MK_CFG_REMOVE_CHANNEL` | channel hash (1) | leave a channel |

Kinds 1 (`MK_CFG_DEPOT_CHANNEL`) and 4 (`MK_CFG_DEPOT_REMOVE`) provision a depot, need an unlocked session and are specified in [depot provisioning](wire-format.md#depot-ops); a radio without the depot role answers them `BAD_FRAME`. Response: `OK`, or a core error (`MK_ERR_INPUT` for an invalid invite, `MK_ERR_FULL` when the radio holds no more channels). An invite with a lower version than the one held is accepted and ignored, as the core rules. An invite update received on air is applied by the radio's core itself.

The invite carries the channel secret: the app sends it only to a radio that answered `HELLO`, and the firmware never logs it.

### COMMAND (0x05)

Chunked. Data: one core `Command` encoding at a version no higher than the radio's command version, passed to `mk_command`. Response: `OK` once the core has taken it, or a core error. What the command does shows up later as events. The format 2 commands are under [commands and events, format 2](#commands-and-events-format-2).

### READ_EVENTS (0x06)

Request body: journal ID (4), cursor (4): the journal ID and next sequence the app holds for this radio, or 0 and 0 if none. Response body: first sequence (4), next sequence (4).

- **`OK`** when the journal ID matches and first sequence <= cursor <= next sequence. The radio pushes every event from the cursor.
- **`GAP`** otherwise: another journal ID (a new journal), a cursor below first (events dropped from the ring) or a cursor above next (should not happen; treated the same). The radio pushes every event from first.

Either way the radio then goes on pushing new events as they are journaled, until the session ends. A second `READ_EVENTS` restarts the stream from its own cursor; the app discards any event it had only part of.

## Commands and events, format 2

The core's encoding lives in `meshkeep_core::api` as `Command` and `Event` with `encode` and `decode`. It is hand-written, as format 1 is, to keep flash small and checkable against vectors. Format 1, the existing encoding in the header, has first byte `0x81` (`MK_FORMAT`); format 2 has first byte `0x82`.

A format 2 encoding is `format (1) || kind (1) || fields`, integers little-endian. `ch` is the channel hash (1). `id` is a message identity (18). `ref` is a client reference (12), zeros when there is none.

The radio writes events at format 2 and reads commands at 1 and 2. A format 1 command acts on the only channel held, else `MK_ERR_INPUT`. `HELLO` reports command version and event version `0x82`. That is for a node with the member role ([channels on the radio](#channels-on-the-radio)). A node without it, which is every depot today, keeps writing format 1 events, so the released depot firmware needs no change.

| Command | Kind | Fields |
|---|---|---|
| Send | 1 | `ch, ref, text` (UTF-8 to the end) |
| Discard | 2 | `ch, id` |
| TryAgain | 3 | `ch, id` |
| FetchHistory | 4 | `ch, depot (4)`; depot zeros means every pinned depot showing "earlier messages" |
| Transmitted | 5 | `handle (4)`; host only, refused with `MK_ERR_INPUT` when it arrives through `COMMAND` |
| ReportState | 6 | `all (1), ch`; `all` 1 ignores `ch` |

| Event | Kind | Fields |
|---|---|---|
| Queued | 1 | `ch, id, ref, sender_ts (4), text` |
| State | 2 | `ch, id, state (1), arg (1)`, values as in format 1 |
| Refused | 3 | `ch, ref, reason (1)` |
| DepotNotStoring, DepotStoring | 4, 13 | `ch, depot (4)` |
| Heard | 5 | `ch, received (4), payload` |
| Message | 6 | `ch, id, sender_ts (4), source (1), has_rx (1), snr_x4 (1), rssi (1), text` |
| Gap | 7 | `ch, sender prefix (4), epoch (2), sequence (4)` |
| InviteUpdate | 8 | `ch, version (2), valid_until (4), n (1), n depots (4 each)` |
| CheckedAt | 9 | `ch, depot (4), unix (4)` |
| StorageFault, StorageRecovered | 10, 11 | none |
| DepotState | 12 | `channel hash (1), state (1)`, the format 1 layout |
| EarlierOnDepot | 14 | `ch, depot (4), earlier (1)` |
| Channel | 15 | `ch, invite version (2), valid_from (4), valid_until (4), n (1), n depots (4 each), name` (UTF-8 to the end). Emitted on join, on an invite update and by `ReportState`. Never carries the secret. |
| ChannelRemoved | 16 | `ch` |
| References | 17 | `ch, n (1), n x (ref, id)`; at most 32 entries |
| ReportDone | 18 | `all (1), ch`; closes one `ReportState` |

Readers skip kinds they do not know, as now.

## Client references

`Send` carries a client reference, so the app can recognise its own message among the radio's events and resend safely after a lost reply. It is 12 bytes: the **install ID** (8), random from the operating system's CSPRNG when the app is first started on a device and kept in its database, then a counter (4) that the install increases for every `Send`, to any radio. A reinstall, cleared storage or another phone has a new install ID, so references never repeat, like sender epochs ([wire format, message identity](wire-format.md#message-identity)).

The core keeps the client reference with each outbox message and in a list of the last 32 references it queued per channel, persisted with the outbox in record class 9 ([channels on the radio](#channels-on-the-radio)). A `Send` whose reference is on that list queues nothing: the core emits `Queued` again if the message is still in the outbox, else `State` with its last state. `ReportState` includes the list.

Resend rule: if a `Send` gets no `OK`, the app resends it with the same reference only to the radio it first sent it to (by public key), and only after `READ_EVENTS` has caught up to the next sequence that radio's `HELLO` reported and shown no `Queued` event for the reference.

| Case | Not dropped, because | Not sent twice, because |
|---|---|---|
| Link drops after `Send`, before `OK` | the app resends to the same radio | the core finds the reference and does not queue it again |
| Radio reboots mid-`Send` | `OK` comes only once the core has taken it, and the app resends without one | as above, once the outbox record is durable; before that nothing was sent |
| App reinstalled | messages the radio queued are its own and it delivers them; the new install shows them as this radio's, not as its own sends | the new install never knew the old references, so never resends them |
| Second phone on the same radio | each phone's messages are on the radio | each install matches only its own install ID |
| User moves to another radio before `OK` | the message shows as "not confirmed by radio X" and the user may send it again on the new radio | the app never resends automatically to a different radio; a manual resend warns that X may also send it if it comes back |

## Channels on the radio

A radio holds up to 2 channels on a companion image: `mk_platform.max_member_channels` sets the limit from 0 to 4, and companion images pass 2. 0, which every image built before ABI 0.9 passes, means no member role: the node behaves exactly as at ABI 0.8, so a depot never takes a member op ([ADR 0033](adr/0033-depot-provisioning.md)). Each channel is a whole `Member` with its outbox and one sync per pinned depot, so the limit is RAM and record files. A join past the limit is `MK_ERR_FULL`, and so is a join whose channel hash equals a held channel's with a different secret, because one byte of hash names the channel everywhere in the protocol.

Member records gain the channel hash in id byte 15 (classes 1 to 3), which no key uses today, so no stored data moves. Two more classes hold per-channel state:

| Class | Name | Id | Value |
|---|---|---|---|
| 8 | `MK_CLASS_INVITE` | zeros with the channel hash in byte 15 | version 1, then the invite text |
| 9 | `MK_CLASS_REFS` | zeros with the channel hash in byte 15 | version 1, count, then `ref, id` per entry, oldest first; at most 32 entries |

Class 8 holds the invite as a keyed record: written through `mk_poll_output` before `CONFIGURE` is answered, restored by `mk_restore`, applied by `mk_start`. Leaving a channel deletes it and every class 1 to 3 and 9 record of that channel. The record holds the channel secret in flash, as a stock companion's channel slot does; the firmware never logs it.

Class 9 holds the client reference list, written with the message record on each `Send` ([client references](#client-references)).

## Events

The core writes every core event (`MK_OUT_EVENT`) to an **event journal** through the journal store the firmware provides, and the radio pushes it only once it is durable. Sequence numbers are uint32, increase by one per event and carry across reboots. The journal ID changes whenever the journal is created afresh.

### Journal format

The core runs the journal over a four-call store that the firmware provides ([core interface](core-interface.md#firmware-the-c-abi), `mk_journal_ops`): `len` and `read` over two files on the same filesystem as the core's records, each up to half the journal size, and `append` and `reset` durable on return. With a store set, the core journals every event before `mk_poll_output` returns it and before any later record is offered, serves `READ_EVENTS` from it and reports it in `HELLO`. Without one (repeater-based depots) nothing changes: `READ_EVENTS` stays `UNKNOWN_OP`. The format on flash is unchanged. Each file starts with a header: magic `MKJ` (3), format version 1 (1), journal ID (4), first sequence in the file (4), CRC-32 of the 12 bytes before it. Records follow: length L of the whole record (2), sequence (4), event bytes, CRC-32 of journal ID (4) and bytes 0 to L - 5. CRC-32 is as in the [depot store](depot-store.md).

- **Append.** One write of the whole record through the store, durable on return (on LittleFS and SPIFFS, a flush that the firmware issue checks is durable). Only then is the event returned or pushed. The sequence is the previous record's plus one.
- **Rotation.** When the current file cannot take the next record, the core resets the older file, writes its header, then appends. First sequence is the first record of the older file still held.
- **Recovery at boot.** At open, both headers must validate with one journal ID, and every record must pass its CRC with sequences consecutive across the files. If anything fails, including a torn record at the end, the core starts a new journal: new random journal ID from the injected RNG, sequences from 0. A torn last record was never pushed, but damage to synced records looks the same, so recovery never reuses a sequence number under the same ID. The app then gets `GAP`. This is the file journal; on NOR flash a torn last record does not end the journal (below).
- **Journal on NOR flash.** A radio whose journal sits on raw NOR flash (its own partition, not a filesystem) uses a ring of erase blocks, one segment per block, at least 2 ([ADR 0039](adr/0039-journal-on-nor-flash.md)). A segment starts with the file header above (padded to the program unit), then records in the format above, each padded to the program unit with 0xFF; the first sequence in a segment header is its first record. Nothing is programmed over non-blank flash: a block is erased before its header is written, and records go one after another into blank flash, each append one program then a sync. A block is erased before its first use after a boot even if it reads blank. A new segment is an erase, the header, a sync, then the append; when no block is free the oldest segment is erased, so the journal drops one segment of events at a time.
- **NOR recovery.** Segments with a valid header must share one journal ID, and are ordered by first sequence. A segment chains to its successor when the successor's first sequence lies within it or just past its last record: an older segment may run past its successor's first, because a record whose append failed can read back valid later and the retry was written to the next segment; the successor's copy wins and the older segment is cut back to the successor's first. Two segments with the same first sequence are one block left behind by a failed first append and its retry: the one with more records stays, and on a tie the lower-numbered block, because a new segment always takes the lowest-numbered block that needs an erase, so the retry's block is never numbered above the one left behind (after a reboot the two may hold different events; only one is served). A segment that does not chain, and everything older, is dropped and the journal keeps its ID. In the newest segment, what follows the last valid record must be at most one torn record: its own length where its header reads, else the largest record. The newest segment is sealed at every open, torn tail or not: it keeps its valid records and takes no more. Its last record may be a torn one that read valid by luck and could read invalid at a later boot, so it is copied, with its own sequence, into the first slot of a new segment at open, evicting the oldest segment if no block is free, and the older segment is cut back by that one record. No copy is made when the newest segment holds exactly one record and an older segment holds the same record, byte for byte, after the point where it was cut back (or, for two segments with the same first sequence, when each holds exactly that one record): that is the copy of an earlier boot, nothing was appended since, and a boot loop costs nothing after the first boot. Losing the sequence then needs both copies to decay, a double fault the design accepts. The copy is what later boots find; the same ID and the sequence after the last valid record carry on. A newest segment with no records is dropped. More damage than that, headers with different journal IDs, or no valid header, start a new journal as above. A read error at recovery fails `open`; the firmware answers it with the core's reset, which starts a new journal in the order below (the oldest readable segment's block first, header first), and opens again, which gives `GAP`. A raw erase of the region is not used: a cut partway through it could leave older segments under the old ID with a lower next sequence.
- **New journal on NOR flash.** The oldest block is erased and given the new header, which is synced; only then are the other blocks erased, oldest first. A cut after the header leaves two journal IDs, which recovery answers with another new journal, so a cut never brings the old ID back with a lower next sequence. The same order holds when the firmware starts a new journal because recovery could not read the flash (the core's reset call, which reads only headers): blocks that read but hold no valid header go first, then the block of the oldest segment whose header reads, which takes the new header and is synced, then the other segments strictly older than the newest, oldest first, then blocks whose header cannot be read, and last the segments that share the newest first sequence (a retried first append: either may hold the acknowledged events), all after the new header exists. The header always goes into the first block erased. That is safe whenever some block has no valid header or two readable headers have different first sequences. Otherwise (every header read fails) no order of erases is safe, because any block may hold the newest segment, so the reset runs under a reset-pending flag kept outside the journal partition ([ADR 0039](adr/0039-journal-on-nor-flash.md)): it is set durably before the first erase and cleared only after the new header is synced, and while it is set the core reruns the reset at boot before it opens or reads the journal. A cut at any step of the reset or of setting or clearing the flag therefore ends in a new journal from sequence 0, or, if the flag was never set, in the old journal untouched; the old ID never returns with a lower next sequence. A flag that cannot be set is logged and the reset runs without it (the order above only); one that cannot be cleared leaves the reset standing, is logged at every boot it happens, and the next boot repeats it (another new ID, `GAP` for the phone); one that cannot be read counts as set. The residual that remains: a reset cut short, then a merged reflash (which clears NVS but not `mkjournal`) before any boot, with reads recovering afterwards. The flag is optional in the platform ABI; a platform without it keeps the order above only.
- **A read that keeps failing.** If the radio cannot read an event it is pushing (a storage error, or a record that fails its CRC) it retries after 1 s, 10 s and 60 s, counted on the radio's clock, as for failed appends. The fourth failure starts a new journal as at recovery (new random ID, sequences from 0) and stops every stream, whether or not the new journal could be created. The journal fault bit in `HELLO` and `STATUS` is set from then until each app whose stream stopped has sent `READ_EVENTS` again, which is answered `GAP` and clears it; no event of the new journal is pushed to a stopped stream. If the new journal cannot be created, the bit stays set, the radio appends nothing (so nothing transmits, as for failed appends) and tries again at the next append and the next `READ_EVENTS`. The radio never skips an unreadable event, and never leaves a stream waiting without a fault.
- **Write failures.** A failed append is retried after 1 s, 10 s and 60 s, then every 10 minutes with the journal fault bit set, as for [failed record writes](core-interface.md#failed-writes). Until it succeeds the core offers no further output, so nothing transmits ("outputs before transmits").

### Order with the core's records

The core handles its outputs strictly in order: an `Event` is appended and synced through the store before `mk_poll_output` returns it and before any later output, so before any later `Persist` is offered. The core in turn emits the event reporting a change before any `Persist` that records the change. Together these mean a power cut can lose the record and the event together, or neither, but never the event alone: the core restarts without the change and redoes the work (member sync fetches the message again, for example).

### EVENT push (kind 0x01)

`PUSH_CODE_MESHKEEP (1) || 0x01 || sequence (4) || part (1) || parts (1) || data`. Data is at most F - 8 bytes ([frame budget](#frames)). The parts of one event are pushed consecutively, in order, with nothing else of kind 0x01 between them. The firmware pushes only when the transport is not busy, one frame per loop pass.

### In the app

The app keeps, per radio (by public key), the journal ID and the sequence after the last event it applied. It stores that cursor in the same database transaction as the effects of the events it applied, so a crash leaves both or neither. It also skips any event at or below a cursor it holds for the same journal ID.

After `GAP` the app sends `ReportState` for all channels. That gives current states, the client reference list and "checked at", but not messages received while the app was away whose events were dropped or lost with an old journal. The app shows "earlier messages on the depot" for each Meshkeep channel and sends `FetchHistory` when the user asks.

### What the events carry

Events are the core's, defined by the same issues. The app needs these from them:

| Need | Event content |
|---|---|
| message states and changes | message identity, client reference for sends, state, n for Stored; Sent when the radio actually transmitted |
| received messages | channel hash, message identity, text, timestamps |
| history and gaps | gap markers, late arrivals and "earlier messages on the depot", as the [display rules](state-machines.md#display-rules) need |
| per-depot "checked at" | channel hash, depot ID, last checked Unix time |
| channels | joined or updated with invite version, removed, validity window |
| faults | storage fault set or cleared |

On a radio without RaptorQ decoding, a coded piece received while the app was away arrives as an event carrying its raw packet, which the app decodes itself.

Journal size per build is an open parameter: 64 KB on ESP32-S3 and 32 KB on nRF52840 to start, a few hundred received messages. Appends are as frequent as user-visible changes, which at 5 to 20 stations is light flash wear.

## Sequences

### Join

```
app                                    radio (Meshkeep)
 |-- DEVICE_QUERY, APP_START --------->|   stock handshake
 |<- DEVICE_INFO, SELF_INFO -----------|
 |-- HELLO (MK, v1, event v) --------->|
 |<- OK: versions, caps, journal ------|   session starts
 |-- SET_CLOCK (phone time) ---------->|
 |<- OK -------------------------------|
 |-- CONFIGURE 0/1: 2, MESHKEEP:... -->|   mk_configure(INVITE)
 |<- OK -------------------------------|
 |-- READ_EVENTS (J, cursor) --------->|
 |<- OK: first, next ------------------|
 |<- EVENT n: channel joined ----------|   push
 |<- EVENT n+1: depot D checked at ----|   push, later
```

A typical invite (74 bytes, 137 characters) fits one part; the largest (8 depots, longest region and name) takes two.

### Send

```
app                                    radio                             air
 |-- COMMAND Send(ch, ref R, text) --->|   mk_command
 |<- OK -------------------------------|   persisted before any send
 |<- EVENT: R = id X, Queued ----------|
 |                                     |-- flood ---------------------->|
 |<- EVENT: X Sent --------------------|   transmitted
 |                                     |<- announcement, depot D -------|
 |<- EVENT: X Stored (1) --------------|
   ... app disconnected; radio carries on ...
 |                                     |<- announcement, depot E -------|
 |                                     |   EVENT X Stored (2) journaled
```

The app shows its message from the `Queued` event carrying its client reference R. Without an `OK` it follows the [resend rule](#client-references).

### Reconnect

```
app                                    radio
 |-- stock handshake ----------------->|   ends any old session
 |-- HELLO --------------------------->|
 |<- OK: journal J, first F, next N ---|
 |-- SET_CLOCK ----------------------->|
 |<- OK -------------------------------|
 |-- READ_EVENTS (app J', cursor C) -->|
 |   J' = J and F <= C <= N:
 |<- OK: F, N -------------------------|
 |<- EVENT C ... EVENT N-1 ------------|   catch up, then live
 |   otherwise:
 |<- GAP: F, N ------------------------|
 |<- EVENT F ... EVENT N-1 ------------|
 |-- COMMAND ReportState(all) -------->|
 |<- OK -------------------------------|
 |<- EVENT: states, refs, checked at --|   journaled and pushed
```

## Switching radios

A message belongs to whichever side queued it, for its whole life.

- **Stock to Meshkeep.** Messages the app queued on a stock radio stay in the app's outbox under the app's own epoch and counter; the app finishes them on raw packets, through the stock commands, even when the radio it is connected to now runs Meshkeep firmware. New messages go to the radio when it advertises the outbox. The app and the radio keep separate streams ([wire format, message identity](wire-format.md#message-identity)), so nothing collides and nothing is sent twice.
- **Meshkeep to another radio.** A Meshkeep radio's messages stay on it. The app keeps the last state it read for each and shows them as "held on radio X" (or Stored, if that was the last state) until it reads X's journal again. If X is lost, broken or flat, the user may send any such message again on the current radio, as a new message; the app warns that X will send it too if it comes back with the message not yet Stored.
- **App reinstalled.** The app's own outbox of stock-path messages goes with the old install: those not yet Stored are lost from that phone. This is inherent in an outbox held in the app. Messages held on a Meshkeep radio are not affected.

A channel joined on one side is joined on the other only by sending the invite again: the app keeps the invite and offers to send it with `CONFIGURE` when a Meshkeep radio lacks a channel the app holds.

## Open parameters

Per [ADR 0026](adr/0026-accept-with-open-parameters.md):

- The three codes. Asking upstream to reserve them is deferred by the owner's decision. Until reserved, a later upstream release could assign 0xD0 as a command, which `HELLO` would then run on a newer stock radio; each upstream merge into the fork checks the code tables, and if upstream assigns a value the fork moves and the protocol version goes up.
- Event journal size per build: 64 KB on ESP32-S3, 32 KB with QSPI flash, 16 KB on ExtraFS boards (provisional until such a board can be tested); each checked against measured free filesystem space in the firmware issue ([#75](https://github.com/meshkeep/meshkeep-spec/issues/75)).
- Maximum member channels per radio: 2 on companion images, settled by the heap figures from the bench.
- Client reference list length, 32 per channel.
- `HELLO` timeout, 2 s.

## Bench checks

- The MTU each phone negotiates with an ESP32-S3 and an nRF52840 companion, Android and iOS, and full frames of that F in both directions.
- Journal recovery after power cuts during appends and rotation, on both platforms.
