# Companion protocol

How the app drives a radio running Meshkeep firmware, which runs the outbox and member sync itself ([ADR 0007](adr/0007-firmware-fork-policy.md), [ADR 0031](adr/0031-companion-sub-protocol.md)). It adds one sub-protocol to the stock MeshCore companion protocol and changes nothing else: a stock app sees a Meshkeep radio as a stock companion, and the app sees a stock radio as one too and takes the stock-companion path ([core interface](core-interface.md#mixed-versions-of-app-and-radio)).

Every value here is **Proposed** until the first firmware release. Facts about the stock protocol are in [firmware facts](firmware-facts.md#companion-protocol-codes).

## Principles

- **Three codes.** One command code, one response code and one push code, none used upstream. Everything Meshkeep sits behind them as sub-operations.
- **Opt in per connection.** The radio sends Meshkeep frames only in reply to Meshkeep commands, and pushes only after the app asks for them on the current connection. A stock app never receives one.
- **Bytes, not meanings.** Core commands and events cross as the opaque `postcard` encodings of [core interface, commands and events](core-interface.md#commands-and-events). The firmware stores and forwards them without decoding them; the app encodes and decodes them with `Session::encode_command` and `Session::decode_event`.
- **One reply per command.** Every Meshkeep command frame gets exactly one response frame. Pushes come between responses at any time.
- **Same transports.** BLE, USB serial and WiFi TCP, with upstream's framing unchanged. A frame is at most 176 bytes in either direction ([firmware facts](firmware-facts.md#stock-companion)).

## Codes

| Name | Value | Direction | Upstream at `a292187` |
|---|---|---|---|
| `CMD_MESHKEEP` | 0xD0 | app to radio | commands use 1 to 66, 44 to 49 parked for WiFi |
| `RESP_CODE_MESHKEEP` | 0x50 | radio to app, in reply | responses use 0 to 29 |
| `PUSH_CODE_MESHKEEP` | 0xD0 | radio to app, unsolicited | pushes use 0x80 to 0x90 |

The values sit well clear of upstream's sequential growth. They work without upstream's agreement, but a later upstream assignment of 0xD0 as a command would make the app's probe run that command on a newer stock radio. So meshcore-dev is asked to reserve the three values for Meshkeep ([open questions](open-questions.md), plan step 3). If upstream assigns them first, the fork moves to values upstream reserves and the protocol version goes up.

## Frames

Integers are little-endian, as in the stock protocol.

**Command.** `CMD_MESHKEEP (1) || op (1) || tag (1) || body`. `tag` is chosen by the app and echoed in the response; the app uses a new tag for each request.

**Chunked command.** Ops that carry a core encoding (up to 1024 bytes, `MK_RECORD_MAX`) split it: `CMD_MESHKEEP (1) || op (1) || tag (1) || part (1) || parts (1) || data`. Data is at most 171 bytes per frame, so 1024 bytes take 6 parts. All parts of one transfer share the tag and go in order from part 0. The radio answers each part but the last with `CONTINUE`, and the last with the result. A part out of order, a tag change before the last part, or `parts` above 6 discards the partial transfer and answers `BAD_SEQUENCE`; the app starts the transfer again. A disconnect discards it too. One transfer at a time.

**Response.** `RESP_CODE_MESHKEEP (1) || op (1) || tag (1) || status (1) || body`. Body at most 172 bytes.

**Push.** `PUSH_CODE_MESHKEEP (1) || kind (1) || body`.

### Status

| Value | Name | Meaning |
|---|---|---|
| 0 | `OK` | done |
| 1 | `CONTINUE` | part accepted; send the next |
| 2 | `GAP` | journal no longer holds the requested sequence ([events](#events)) |
| 3 | `BAD_SEQUENCE` | chunked transfer out of order; start again |
| 4 | `BAD_FRAME` | too short, or a field out of range |
| 5 | `UNKNOWN_OP` | op not known to this radio |
| 6 | `NO_SESSION` | `HELLO` not yet sent on this connection |
| 0x80 + n | core error | the core returned `-n`, as in the [C ABI](core-interface.md#header-sketch): 0x85 `MK_ERR_INPUT`, 0x86 `MK_ERR_VERSION`, 0x88 `MK_ERR_FULL`, and so on |

## Session

A session starts with `HELLO` and ends when the transport disconnects, or when the radio receives `CMD_DEVICE_QUERY` or `CMD_APP_START`. The last rule covers USB serial, which cannot tell when an app goes ([firmware facts](firmware-facts.md#companion-protocol-codes)): apps send these when they connect, so a stock app that follows a Meshkeep app on the same port gets no pushes. Ending a session stops pushes and discards any partial transfer. Every op except `HELLO` answers `NO_SESSION` outside a session.

The app runs the stock handshake first (`CMD_DEVICE_QUERY`, `CMD_APP_START`), then `HELLO`.

## Ops

| Op | Name | Chunked | Purpose |
|---|---|---|---|
| 0x01 | `HELLO` | no | detect Meshkeep firmware, versions, capabilities; start a session |
| 0x02 | `STATUS` | no | counters and faults |
| 0x03 | `SET_CLOCK` | no | wall time for the validity window |
| 0x04 | `CONFIGURE` | yes | join from an invite, apply an invite update, remove a channel |
| 0x05 | `COMMAND` | yes | a core command: send a message, "Try again", fetch history, report state |
| 0x06 | `READ_EVENTS` | no | stream journaled events from a sequence number, then live |

Ops are only ever appended. A radio answers an op it does not know with `UNKNOWN_OP`.

### HELLO (0x01)

Request body:

| Bytes | Field | Value |
|---|---|---|
| 2 | magic | `MK` (0x4D 0x4B) |
| 1 | protocol version | highest this app speaks; 1 |
| 1 | event version | highest core event encoding the app reads |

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
| 1 | faults | bit 0 storage fault |
| 1 | clock | 0 unset, 1 set by the stock time command or GPS, 2 set by `SET_CLOCK` |
| 4 | journal ID | random, chosen when the journal is created |
| 4 | first sequence | oldest event the journal holds |
| 4 | next sequence | sequence the next event will get |

40 bytes. Both sides use the lower of the two protocol versions.

**Detection.** A stock radio answers `RESP_CODE_ERR` with `ERR_CODE_UNSUPPORTED_CMD` ([firmware facts](firmware-facts.md#companion-protocol-codes)). The app treats that, any other response code, a wrong magic, or no answer within 2 s as stock firmware, and takes the stock-companion path for everything. It probes once per connection.

**Event version.** The journal holds events at the radio's event version. If that is above the app's, the app cannot read them: it takes the stock-companion path for everything and tells the user the app needs an update. Capability bits it does not know are ignored, as [core interface](core-interface.md#mixed-versions-of-app-and-radio) requires.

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

Empty request. Response body, the matching `mk_status` fields in this order: store state (1), store epoch (2), held packets (4), oldest held seconds (4), outbox messages (4), rx taken (4), rx ignored (4), heap budget (4), heap used (4), heap peak (4), last error (4, signed), faults (1). 40 bytes. Fields are only appended.

### SET_CLOCK (0x03)

Request body: Unix seconds (4). Response `OK`.

The firmware keeps a Meshkeep wall clock as an offset over its 64-bit monotonic clock and passes it to the core as `unix_s`. `SET_CLOCK` sets it in either direction; it lasts until reboot. Before the first `SET_CLOCK` since boot, `unix_s` is the radio's RTC if the stock time command or GPS has set it since boot, else 0, and the core treats the [validity window](wire-format.md#validity-and-revocation) as advisory.

`SET_CLOCK` also sets MeshCore's RTC, but only forwards, the same rule as the stock `CMD_SET_DEVICE_TIME`, so MeshCore's own timestamps never go backwards. The app sends `SET_CLOCK` from the phone's clock in every session, straight after `HELLO`.

### CONFIGURE (0x04)

Chunked. Data: `kind (1) || bytes`, passed to `mk_configure`:

| Kind | Bytes | Need |
|---|---|---|
| 2 `MK_CFG_INVITE` | the `MESHKEEP:` string, ASCII ([wire format, invite](wire-format.md#9-invite)) | join a channel; apply an invite update scanned again |
| 3 `MK_CFG_REMOVE_CHANNEL` | channel hash (1) | leave a channel |

Kind 1 (`MK_CFG_DEPOT_CHANNEL`) is for depot provisioning and is answered `BAD_FRAME` here. Response: `OK`, or a core error (`MK_ERR_INPUT` for an invalid invite, `MK_ERR_FULL` when the radio holds no more channels). An invite with a lower version than the one held is accepted and ignored, as the core rules. An invite update received on air is applied by the radio's core itself.

The invite carries the channel secret: the app sends it only to a radio that answered `HELLO`, and the firmware never logs it.

### COMMAND (0x05)

Chunked. Data: one core `Command` encoding at a version no higher than the radio's command version, passed to `mk_command`. Response: `OK` once the core has taken it, or a core error. What the command does shows up later as events.

The core commands this protocol needs, named here for the outbox, member sync and channel view issues ([#52](https://github.com/meshkeep/meshkeep-spec/issues/52), [#53](https://github.com/meshkeep/meshkeep-spec/issues/53), [#54](https://github.com/meshkeep/meshkeep-spec/issues/54)) to define:

| Command | Carries | Need |
|---|---|---|
| `Send` | channel hash, text, client reference (uint32 from the app) | submit a message |
| `TryAgain` | message identity | "Try again" on a held message |
| `FetchHistory` | channel hash | older history from the depots, on request |
| `ReportState` | channel hash, or all | re-emit current state as events |

### READ_EVENTS (0x06)

Request body: from sequence (4). Response body: first sequence (4), next sequence (4), with status `OK`, or `GAP` if the journal no longer holds the requested sequence (or the journal ID changed, which the app sees in `HELLO`).

The radio then pushes every journaled event from the requested sequence, or from the first held if that is later, and goes on pushing new events as they are journaled until the session ends. A second `READ_EVENTS` restarts the stream from its sequence.

## Events

The firmware writes every core event (`MK_OUT_EVENT`) to an **event journal** before the app sees it, and assigns it the next sequence number. The journal is an append-only ring on the same filesystem as the core's records; when full it drops the oldest events. Sequence numbers are uint32, increase by one per event and carry across reboots. The journal ID changes only when the journal is created afresh (first boot, storage cleared, journal unreadable).

Journal size per build is an open parameter: 64 KB on ESP32-S3 and 32 KB on nRF52840 are the starting values, a few hundred received messages. Appends are as frequent as user-visible changes, which at 5 to 20 stations is light flash wear.

### EVENT push (kind 0x01)

`PUSH_CODE_MESHKEEP (1) || 0x01 || sequence (4) || part (1) || parts (1) || data`. Data is at most 168 bytes, so an event of 1024 bytes takes 7 parts. The parts of one event are pushed consecutively, in order, with nothing else of kind 0x01 between them. The firmware pushes only when the transport is not busy, one frame per loop pass.

The app keeps the journal ID and the sequence after the last event it has applied, in its own database, per radio (by public key). An event it already applied (same journal ID, lower sequence) is skipped.

### What the events carry

Events are the core's, defined by the same issues. The app needs these from them:

| Need | Event content |
|---|---|
| message states and changes | message identity, client reference for the app's own sends, state, n for Stored; Sent when the radio actually transmitted |
| received messages | channel hash, message identity, text, timestamps |
| history and gaps | gap markers, late arrivals and "earlier messages on the depot", as the [display rules](state-machines.md#display-rules) need |
| per-depot "checked at" | channel hash, depot ID, last checked Unix time |
| channels | joined or updated with invite version, removed, validity window |
| faults | storage fault set or cleared |

On a radio without RaptorQ decoding, a coded piece received while the app was away arrives as an event carrying its raw packet, which the app decodes itself.

## Sequences

### Join

```
app                                   radio (Meshkeep)
 |-- DEVICE_QUERY, APP_START --------->|   stock handshake
 |<- DEVICE_INFO, SELF_INFO -----------|
 |-- HELLO (MK, v1, event v) --------->|
 |<- OK: versions, caps, journal ------|   session starts
 |-- SET_CLOCK (phone time) ---------->|
 |<- OK -------------------------------|
 |-- CONFIGURE 0/1: 2, MESHKEEP:... -->|   mk_configure(INVITE)
 |<- OK -------------------------------|
 |-- READ_EVENTS (cursor) ------------>|
 |<- OK: first, next ------------------|
 |<- EVENT n: channel joined ----------|   push
 |<- EVENT n+1: depot D checked at ----|   push, later
```

A typical invite (74 bytes, 137 characters) fits one part; the largest (8 depots, longest region and name) takes two.

### Send

```
app                                   radio                            air
 |-- COMMAND Send(ch, text, ref 7) --->|   mk_command
 |<- OK -------------------------------|   persisted before any send
 |<- EVENT: ref 7 = id X, Queued ------|
 |                                     |-- flood ---------------------->|
 |<- EVENT: X Sent --------------------|   transmitted
 |                                     |<- announcement, depot D -------|
 |<- EVENT: X Stored (1) --------------|
   ... app disconnected; radio carries on ...
 |                                     |<- announcement, depot E -------|
 |                                     |   EVENT X Stored (2) journaled
```

The app shows a message as Queued only after the `Queued` event with its client reference, so a send lost to a disconnect before `OK` is never shown twice: the app resends the `Send` with the same client reference only if no `Queued` event for it arrives, and the core drops a `Send` whose client reference it has already queued on this channel.

### Reconnect

```
app                                   radio
 |-- stock handshake ----------------->|   ends any old session
 |-- HELLO --------------------------->|
 |<- OK: journal J, first F, next N ---|
 |-- SET_CLOCK ----------------------->|
 |<- OK -------------------------------|
 |-- READ_EVENTS (app cursor C) ------>|
 |   C >= F, same J:
 |<- OK: F, N -------------------------|
 |<- EVENT C ... EVENT N-1 ------------|   catch up, then live
 |   C < F, or J changed:
 |<- GAP: F, N ------------------------|
 |<- EVENT F ... EVENT N-1 ------------|
 |-- COMMAND ReportState(all) -------->|
 |<- OK -------------------------------|
 |<- EVENT: states, checked at --------|   journaled and pushed
```

After `GAP` the app has current states but may lack messages received while it was away whose events were dropped. It shows "earlier messages on the depot" for each Meshkeep channel and sends `FetchHistory` when the user asks.

## Switching radios

A message belongs to whichever side queued it, for its whole life. Messages the app queued on a stock radio stay in the app's outbox under the app's own epoch and counter; the app finishes them on raw packets, through the stock commands, even when the radio it is connected to now runs Meshkeep firmware. New messages go to the radio when it advertises the outbox. Since the app and the radio keep separate streams ([wire format, message identity](wire-format.md#message-identity)), nothing collides and nothing is sent twice. A Meshkeep radio's own messages stay on it if the app later connects to a stock radio; they show again when the app reconnects to that radio.

A channel joined on one side is joined on the other only by sending the invite again: the app keeps the invite and offers to send it with `CONFIGURE` when a Meshkeep radio lacks a channel the app holds.

## Open parameters

Per [ADR 0026](adr/0026-accept-with-open-parameters.md):

- The three codes, until upstream reserves them or assigns others.
- Event journal size per build: 64 KB ESP32-S3, 32 KB nRF52840; checked against free filesystem space in the firmware issue ([#75](https://github.com/meshkeep/meshkeep-spec/issues/75)).
- `HELLO` timeout, 2 s, checked over BLE on the bench.
