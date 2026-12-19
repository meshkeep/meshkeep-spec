# Plan: companion firmware

How the Meshkeep companion build ([#74](https://github.com/meshkeep/meshkeep-spec/issues/74)) gets built: what exists, what is missing, the decisions still open, and the work cut into slices of one PR each. A plan, not a design: once a slice lands, the spec documents and the code are the record, and this file is only history.

Checked against meshkeep-spec `bc5e323`, meshkeep-core `1aedc1a` (`fieldtest-core-v10`, ABI 0.8), meshkeep-firmware `d94a3816` and meshkeep-app `d1827c3f`, on 2026-12-18.

## Fixed by the owner

- ESP-NOW is deferred. Nothing here builds it.
- Stock companions keep working. The app falls back to the stock path for any radio that does not answer `HELLO`.
- The fork never changes on-air formats and keeps upstream files minimal ([ADR 0007](../adr/0007-firmware-fork-policy.md)).
- Bench hardware: two Wio Tracker L1 (nRF52840) and one Heltec V3 (ESP32-S3). No other nRF52 board can be tested.
- The compatibility test ([#68](https://github.com/meshkeep/meshkeep-spec/issues/68)) passes for the companion build before it ships.
- Every clock injected, tests on fake clocks, no seed changes.

## 1. Gap analysis

### What exists

| Area | In place |
|---|---|
| Core machines | Outbox, member sync with ADR 0038 seeking, path book, view, and the `Member` facade that composes them for one channel (`crates/meshkeep-core/src/member.rs`). Sans-IO, time and RNG passed in. |
| C ABI 0.8 | `meshkeep-ffi` composes one `Member` and the depots behind `mk_init`, `mk_restore`, `mk_start`, `mk_configure`, `mk_command`, `mk_rx`, `mk_tick`, `mk_poll_output`, `mk_persist_done`, `mk_poll_tx`. `mk_last_tx_handle` and the transmitted command give "Sent means transmitted". Capability bits for outbox, member sync and depot. |
| Sub-protocol server | `proto::Server` in the core: frames, chunking, sessions, frame budget F, `HELLO`, and the depot ops 0x07 to 0x0D behind the password. Reached through `mk_proto_rx`, `mk_proto_poll`, `mk_proto_session_end`. |
| Sub-protocol client | `proto::client`: request builders, `Exchange` with the 2 s resend, serial deframer, for `HELLO` and the depot ops. Used by `mkhost depot`, the app's bridge and `meshkeep-wasm`. |
| Firmware | The depot role on the repeater (`meshkeep/depot/`): receive hook, transmit feed, record files in two slots, platform callbacks, heap and stack checks, the `/mk` WebSocket, bench images. `mk_probe_` images link the member side on companion bases, join a test channel at boot and print figures; they keep nothing and never run in the loop. |
| Bench | `mkhost bench` scenarios and the compat scenario for the depot build; stock companion and stock repeater bench recipes; three boards on radio1 and radio2. |
| App | The channel engine runs `Member` itself over a stock companion (`lib/meshkeep/engine/`). The only `CMD_MESHKEEP` path is depot provisioning (`lib/meshkeep/provision/`, bridge `rust/src/api/provision.rs`). |

### What #74 and the companion protocol need that is missing

| # | Gap | Where |
|---|---|---|
| G1 | **One channel only.** The ffi node holds one `Member`. The companion protocol names a channel hash in every command and expects `MK_ERR_FULL` at a channel limit. Member record keys carry no channel, so two channels would overwrite each other's sender stream. | meshkeep-ffi |
| G2 | **The invite is not persisted.** `mk_configure(MK_CFG_INVITE)` builds the member in RAM. After a reboot the radio has no channel until someone sends the invite again, which defeats "delivery continues without a phone". | meshkeep-ffi |
| G3 | **No leave.** `MK_CFG_REMOVE_CHANNEL` answers `MK_ERR_INPUT`. | meshkeep-ffi |
| G4 | **Commands and events carry no channel and no client reference.** The hand-written encoding (`MK_FORMAT` 0x81) has `send text` only. `TryAgain` and `FetchHistory` exist as retry and fetch older; `ReportState` does not exist. No event says a channel was joined, updated or removed. The codec lives in meshkeep-ffi, so the app and the web page cannot share it. | meshkeep-ffi, meshkeep-core |
| G5 | **No client reference list.** Nothing stops a resent `Send` being queued twice. | meshkeep-ffi |
| G6 | **Ops 0x02 to 0x06 answer `UNKNOWN_OP`.** `STATUS`, `SET_CLOCK`, `CONFIGURE` kinds 2 and 3, `COMMAND`, `READ_EVENTS` and the `EVENT` push are not in the server. `HELLO` reports the journal and clock as 0. | meshkeep-core `proto` |
| G7 | **No event journal.** Format, rotation, recovery and the "durable before seen" order are specified but not built anywhere. | meshkeep-core, firmware |
| G8 | **No Meshkeep clock.** Nothing keeps the `SET_CLOCK` offset or decides between it, the RTC and "unset". | meshkeep-core, firmware |
| G9 | **Reboot is not reported to the member.** `Member::companion_connected` drives the zero-hop resend and `RECONNECTING`; the ffi never calls it. On a radio, boot is the connect. | meshkeep-ffi |
| G10 | **Member memory is sized for a phone.** The view keeps up to 1024 messages and each sync 1024 known prefixes, in `Vec`s inside `heap_budget`; past the budget the core panics and the radio reboots. A radio needs no view at all: the journal and the app are the record. | meshkeep-core |
| G11 | **No client for ops 0x02 to 0x06.** `proto::client` has no builders, no event reassembly, no cursor logic. `mkhost` cannot drive a Meshkeep companion, so neither can a bench script. | meshkeep-core |
| G12 | **No companion image.** No `meshkeep/companion/`, no env, no interface hook for `CMD_MESHKEEP`, no member transmit feed, no member records or journal on a companion's filesystem, no Wio Tracker L1 env at all. The depot's platform code (allocator, TRNG, record files, 64-bit time) is private to `depot.cpp`. | meshkeep-firmware |
| G13 | **Bench and compat cover the depot only.** No scenario drives our companion, and the compat scenario has no "companion under test" layout. | meshkeep-core `mkhost bench`, meshkeep-firmware `COMPAT.md` |
| G14 | **The app cannot hand a channel to the radio.** No `HELLO` at connect, no capability handling, no radio-backed engine, no install ID or client references, no cursor. With a Meshkeep radio today the app would run its own outbox and sync beside the radio's: twice the airtime on one channel. | meshkeep-app |

Two points in #74 are already settled elsewhere and are not gaps. "Path book state persisted": paths are not persisted, by [state machines](../state-machines.md#restart-and-persistence) and [ADR 0038](../adr/0038-seeking-a-depot.md); a restarted sender seeks. "Validity window advisory with no clock": the outbox already treats `unix_s` 0 that way; this plan only tests it end to end.

Open core issues that touch this work but do not block it: [#181](https://github.com/meshkeep/meshkeep-spec/issues/181) (facade into core), [#182](https://github.com/meshkeep/meshkeep-spec/issues/182), [#183](https://github.com/meshkeep/meshkeep-spec/issues/183), [#184](https://github.com/meshkeep/meshkeep-spec/issues/184). The slices extend the node where it is, in meshkeep-ffi; #181 moves it later. [#228](https://github.com/meshkeep/meshkeep-spec/issues/228) (ESP32 entropy before `mk_init`) must land before an ESP32 companion is released, because the sender epoch and journal ID come from that source.

## 2. Decisions

Each has a recommendation, and the slices below assume it. Only the last section needs the owner.

### D1. Commands and events stay hand-written, as format 2, in the core

The spec says `postcard`; no crate in meshkeep-core uses it. The RAK4631 companion had 29.6 KB of flash left at ABI 0.3, and a serde codec costs flash the hand-written one does not. Byte tables are also what a cheap implementer and a reviewer can check against vectors. **Recommendation:** keep the hand-written encoding, move it into `meshkeep_core::api` as `Command` and `Event` with `encode` and `decode`, and add format 2 (first byte 0x82). The radio writes events at format 2 and reads commands at 1 and 2 (a format 1 command acts on the only channel held, else `MK_ERR_INPUT`). `HELLO` reports command version and event version 0x82. That is for a node with the member role (D2). A node without it, which is every depot today, keeps writing format 1 events, so the released depot firmware needs no change. The spec's two mentions of `postcard` change to "the core's encoding"; this is a document edit, no ADR.

Format 2, integers little-endian, `format (1) || kind (1) || fields`. `ch` is the channel hash (1). `id` is a message identity (18). `ref` is a client reference (12), zeros when there is none.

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

### D2. A radio holds up to 2 channels

A marshal is in one event, sometimes two (their channel and a control channel). Each channel is a whole `Member` with its outbox and one sync per pinned depot, so the limit is RAM and record files. **Recommendation:** `mk_platform.max_member_channels`, 0 to 4. 0, which every image built so far passes, means no member role: the node behaves exactly as at ABI 0.8, so a depot never takes a member op ([ADR 0033](../adr/0033-depot-provisioning.md)). Companion images pass 2. A join past it is `MK_ERR_FULL`. A join whose channel hash equals a held channel's with a different secret is also `MK_ERR_FULL` (one byte of hash names the channel everywhere in the protocol). Member records gain the channel hash in id byte 15 (classes 1 to 3), which no key uses today, so no stored data moves. Open parameter, settled by the heap figures from the bench.

### D3. The invite is a keyed record

**Recommendation:** class 8, `MK_CLASS_INVITE`: id is zeros with the channel hash in byte 15; value is version 1 then the invite text. Written through `mk_poll_output` before `CONFIGURE` is answered, restored by `mk_restore`, applied by `mk_start`. Leaving deletes it and every class 1 to 3 and 9 record of that channel. The record holds the channel secret in flash, as a stock companion's channel slot does; the firmware never logs it.

### D4. Client references: 32 per channel, one record

The spec proposes 64. A list of 64 references with their message identities is 1920 bytes, over the 1024-byte record limit; 32 entries are 962. A resend follows a lost reply within seconds, and the outbox itself holds 32 messages. **Recommendation:** 32, in class 9, `MK_CLASS_REFS` (version 1, count, then `ref, id` each, oldest first), written with the message record on each `Send`. A `Send` whose reference is listed queues nothing and emits `Queued` again if the message is still in the outbox, else `State` with its last state. The open parameter in the companion protocol changes from 64 to 32.

### D5. The journal's logic lives in the core; the firmware gives it two files

The spec has the firmware write the journal. The format, rotation, CRC, recovery and retry rules are exactly the kind of code that needs power-cut tests at every step, and those can only run on the host. **Recommendation:** `proto::journal` in meshkeep-core over a four-call store, reached on firmware through an optional `mk_platform.journal`:

```c
typedef struct {
  void *ctx;
  uint32_t size_bytes;   /* whole journal; each file holds at most half */
  int32_t (*len)(void *ctx, uint8_t file);   /* bytes in file 0 or 1, 0 if absent, negative on failure */
  int32_t (*read)(void *ctx, uint8_t file, uint32_t off, uint8_t *buf, size_t len);
  int32_t (*append)(void *ctx, uint8_t file, const uint8_t *buf, size_t len);   /* durable on return */
  int32_t (*reset)(void *ctx, uint8_t file);   /* file removed, durable on return */
} mk_journal_ops;
```

With it set, the library journals every event before `mk_poll_output` returns it and before any later record is offered, serves `READ_EVENTS` from it, and reports it in `HELLO`. Without it (repeater-based depots) nothing changes: `READ_EVENTS` stays `UNKNOWN_OP`. The on-flash format is the one in [companion protocol](../companion-protocol.md#journal-format), unchanged.

### D6. The Meshkeep clock is kept by the library

**Recommendation:** the firmware passes `mk_now.unix_s` as the RTC if it counts as set, else 0. `SET_CLOCK` stores an offset inside the library; from then until reboot the members get that time whatever `unix_s` says. `HELLO` clock is 2 after `SET_CLOCK`, else 1 if the last `unix_s` was not 0, else 0. A new call `mk_clock_take(c, &unix_s)` returns 1 once after each `SET_CLOCK`, and the firmware then moves MeshCore's RTC forwards only. The RTC "counts as set" only if it was set during this boot by the phone (`SET_CLOCK` or stock `CMD_SET_DEVICE_TIME`) or by a GPS fix. Any RTC value MeshCore restores or derives at boot, from contacts or any other source, is unknown whatever its date, until one of those sources sets the clock.

### D7. No upstream file changes at all

ADR 0031 expects one dispatch branch and two session resets in upstream's `MyMesh.cpp`. None is needed. Every companion frame passes through a `BaseSerialInterface`, and `main.cpp` registers one per link with `MultiSerialInterface`. **Recommendation:**

- `meshkeep/companion/main.cpp`: a marked copy of `examples/companion_radio/main.cpp`, as the depot keeps one of the repeater's. Its changes: the mesh object is `MkCompanionMesh`, each interface is registered through a tap, and `mk_companion_begin` and `mk_companion_loop` are called.
- `MkSerialTap : BaseSerialInterface` wraps one real interface. `checkRecvFrame` gives every frame to `mk_proto_rx` with that link's transport and client ID; a Meshkeep frame is swallowed, anything else is returned to upstream untouched. Because `mk_proto_rx` sees the stock frames too, a `CMD_DEVICE_QUERY` or `CMD_APP_START` ends that link's session and stops its pushes, as [companion protocol, session](../companion-protocol.md#session) requires; the tap then drops any Meshkeep frame it was holding for that link and passes the handshake on to upstream. Replies and pushes from `mk_proto_poll` go out through the tap that owns the session, when its link is connected and not busy, one frame per loop pass. A drop of `isConnected` ends the session. So a stock app on another link never sees a Meshkeep frame.
- `MkCompanionMesh : MyMesh` overrides `logRxRaw` (to `mk_rx`), `logTx` and `logTxFail` (to the transmitted command), and feeds `mk_poll_tx` into `sendPacket` when nothing else is due, as `DepotMesh` does.
- Transports: BLE is `MK_TRANSPORT_BLE`, USB and hardware serial `MK_TRANSPORT_SERIAL`, upstream's TCP server (WiFi or Ethernet) `MK_TRANSPORT_STATION`. Member ops are allowed on all of them; a companion has no depot role in this plan.

The cost: upstream's `main.cpp` is about 400 lines and changes often, so each upstream merge re-syncs the copy, where a patch in `MyMesh.cpp` would have been three lines to re-apply. `UPSTREAM.md` gains the copy as a merge checkpoint beside the depot's: diff upstream's file between the old and new tag, apply the same change to the copy, and run the check script from S16. ADR 0031's consequence line is corrected (it is Proposed, so edited in place).

### D8. Member memory gets a radio profile

**Recommendation:** `MemberConfig` gains `MemberLimits` (view slots, heard hashes, known and attempt prefixes per sync, lacking, long assemblies), defaulting to today's constants for the app. The ffi builds members with a radio profile, starting at view 0 (no view is kept; `Message` events still come once per message while its hash is remembered), heard 256, known 256, attempts 256, lacking 64, long 2. A host test under a counting allocator states the worst-case heap of two channels with four depots each; that figure, against the free heap measured on the bench, fixes `heap_budget` and confirms D2. This is the part of [#183](https://github.com/meshkeep/meshkeep-spec/issues/183) the companion cannot ship without; the rest of #183 stays open.

### D9. Records and journal on the companion's larger filesystem

**Recommendation:** files under `/mk` on SPIFFS (ESP32), on the QSPI flash filesystem where the build has `QSPIFLASH` (Wio Tracker L1), else on upstream's ExtraFS. Two channels need up to 86 record files (per channel: stream, 32 messages, 8 syncs, invite, references), so the record table is 96 entries. Journal: 64 KB on ESP32-S3, 32 KB with QSPI flash, 16 KB on ExtraFS boards, each checked against measured free space. The ExtraFS figures are provisional until such a board can be tested.

### D10. Member packets queue as the companion's own messages do

**Recommendation:** `MK_TX_MEMBER` packets go to `sendPacket` at the priority upstream gives a companion's own channel message, with no delay, one at a time when nothing else is due. They are marked seen like upstream's own sends. The slice cites the upstream line.

### D11. The first cut leaves out

- The companion web page ([#199](https://github.com/meshkeep/meshkeep-spec/issues/199)) and the WiFi access point on companions. The app and `mkhost` are the clients.
- A depot that is also a companion ([#198](https://github.com/meshkeep/meshkeep-spec/issues/198)).
- RaptorQ on the radio. Capability bit 2 stays clear, so the app decodes long messages from raw packets as now.
- Ending a session on a USB DTR drop. The handshake rule already covers USB for member ops.

### D12. The app is part of the first release

A Meshkeep radio with an app that ignores it runs every channel twice. **Recommendation:** no companion firmware is released until the app at least detects it and stops its own engine for channels the radio holds (S22). Full use of the radio's outbox (S23, S24) can follow in the next app release; these slices deliver [#89](https://github.com/meshkeep/meshkeep-spec/issues/89). The server and firmware slices deliver [#75](https://github.com/meshkeep/meshkeep-spec/issues/75).

### For the owner

One question. **Which boards does the first companion release cover?** Recommendation: the Heltec V3 and the Wio Tracker L1 only, the two that can be run on the bench. CI still builds the T3-S3, RAK4631 and T1000-E images that #74 lists, but they are not published until someone has run one. The RAK4631 is the doubtful one: about 30 KB of flash to spare and records sharing 100 KB with contacts. If the answer is "also the others, untested", S17 publishes them marked as such.

The bench runs below also re-flash the bench boards between roles (the Heltec stops being the depot for some runs, a Wio stops being stock). That is covered by the usual rule: dry run first, nothing transmits and nothing is flashed until the owner says go.

## 3. Slices

Each is one PR, reviewed by Opus before merge. `Tier` is the implementer label. `After` lists slices that must be merged first. Every slice follows the engineering rules in #74: injected clocks and randomness, fake clocks in tests, fixed seeds chosen first, no `pull_request` CI triggers, plain ASCII, report exactly what was and was not done.

Lanes that can run side by side from the start: S01; S02 then S04 to S06; S03; S07; S14.

After S11, S12 and S13 have all merged, the coordinator tags meshkeep-core `fieldtest-core-v11` on a green `main` commit ([release runbook](../release.md)). S15, S16 and S21 pin that tag.

### S01. Spec: record the companion build decisions

- Repo: meshkeep-spec. Tier: impl:sonnet. After: none.
- Files: `docs/companion-protocol.md`, `docs/core-interface.md`, `docs/adr/0031-companion-sub-protocol.md`, `docs/web-interface.md` (one line), `docs/README.md` (link to `plans/`).
- Does: writes decisions D1 to D10 of this plan into the spec as the current design. Companion protocol: "postcard" becomes the core's encoding with the format 2 tables of D1 under a new section "Commands and events, format 2"; client reference list 32 (D4); the journal section says the core runs the format over two files the firmware provides (D5); `SET_CLOCK` text matches D6; a new short section "Channels on the radio" for D2 and D3 with record classes 8 and 9. Core interface: "As built" gains an "ABI 0.9" bullet listing `max_member_channels`, `mk_journal_ops`, `mk_clock_take`, classes 8 and 9, channel hash in id byte 15, format 2, and boot counting as a companion connect; "How the fork uses it" says the companion needs no upstream change (D7) and gives D9 and D10. ADR 0031: the Decision's "The firmware journals every core event in flash" becomes the core journalling through two files the firmware provides (D5), and the consequence line is corrected for D7; status stays Proposed. Web interface: the companion page is not in the first companion build.
- Acceptance: every byte table in D1 appears once in the spec and agrees with this plan; no em or en dashes; no hard-wrapped prose; links resolve (`grep` for each anchor used).
- Done evidence: PR diff; reviewer's check of each table against D1.
- Out of scope: any change to on-air formats, state machines or accepted ADRs.

### S02. Core: commands and events, format 2, in `meshkeep_core::api`

- Repo: meshkeep-core. Tier: impl:deepseek. After: none (the tables are in D1; S01 puts them in the spec).
- Files: new `crates/meshkeep-core/src/api.rs` (feature `alloc`), `src/lib.rs` (export), `crates/meshkeep-ffi/src/codec.rs` (becomes a thin user of `api`), `crates/meshkeep-vectors` (vectors), `crates/meshkeep-ffi/include/meshkeep.h` regenerated.
- Does: defines `pub enum Command<'a>` and `pub enum Event` covering every row of D1, `pub const FORMAT_1: u8 = 0x81`, `pub const FORMAT_2: u8 = 0x82`, `Command::decode(&[u8]) -> Result<Command, Error>` (formats 1 and 2; a format 1 command decodes with `channel: None`), `Command::encode(&self, peer_version: u8) -> Result<Vec<u8>, Error>`, `Event::encode(&self) -> Vec<u8>` (format 2), `Event::decode(&[u8]) -> Result<Option<Event>, Error>` (formats 1 and 2; `Ok(None)` for an unknown kind). Text longer than the record limit is cut on a character boundary as the ffi codec does now. The ffi keeps its `MK_CMD_*` and `MK_EV_*` constants, adds the new kinds and `MK_FORMAT_2`, and its node still emits format 1 until S04.
- Acceptance tests: round trip of every command and event at format 2; decode of every format 1 layout the ffi tests use today; unknown kind skipped; any other first byte is `UnknownVersion`; truncated input is `Truncated`; one vector per kind checked in under `meshkeep-vectors`; `Transmitted` round trips. `cargo test --workspace`, `cargo clippy --all-targets -- -D warnings`, header regeneration leaves no diff.
- Done evidence: test output; the vector file; `git diff --stat` showing codec.rs shrank.
- Out of scope: routing by channel (S04), client reference behaviour (S06), any proto server change.

### S03. Core: member limits and a radio profile

- Repo: meshkeep-core. Tier: impl:opus. After: none.
- Files: `crates/meshkeep-core/src/member.rs`, `view.rs`, `sync.rs`, `message.rs`, tests beside them; new `crates/meshkeep-core/tests/member_heap.rs`.
- Does: adds `pub struct MemberLimits { view_slots, heard, known, attempts, lacking, long }` with `Default` equal to today's constants and `MemberLimits::radio()` as in D8; `MemberConfig` carries it. With `view_slots` 0 the member keeps no view items but still emits `Message` once per message while its content hash is remembered, still tracks stream gaps, and still answers `outbox_state`. Smaller `known` must never make sync fetch a packet it holds within the newest `CATCHUP_LORA` (64) of a depot: state the invariant in the code and test it.
- Acceptance tests: every existing member, sync and view test passes with default limits; new tests with `radio()`: a 500-message scripted session (seed fixed in the test, fake clock) emits each `Message` once, reaches the same outbox states as with default limits, and never fetches a held packet inside the catch-up window; `member_heap.rs` runs two members with four depots each through that session under a counting global allocator and asserts the peak is under a constant the PR sets from its measurement plus 25%, printing the figure.
- Done evidence: the measured peak heap in the PR text and in a comment beside the constant.
- Out of scope: `heapless` conversion and the failing-allocator test of #183; the ffi (S04 uses the profile).

### S04. ffi: several member channels, ABI 0.9

- Repo: meshkeep-core. Tier: impl:sonnet. After: S02, S03.
- Files: `crates/meshkeep-ffi/src/node.rs`, `lib.rs`, `proto.rs`, `tests.rs`, `include/meshkeep.h`.
- Does: `MK_ABI_MINOR` 9. `mk_platform` gains `max_member_channels` at the end (0 to 4, more is `MK_ERR_ARG`). With 0 the node is exactly ABI 0.8's: no member role, events at format 1, and the one case the probe images and today's tests use still works, `mk_configure(MK_CFG_INVITE)` called directly before `mk_start` builds one member with nothing persisted. With 1 to 4 the node has the member role: it holds a list of members keyed by channel hash, each built with `MemberLimits::radio()`. `MK_CFG_INVITE`: same secret as a held channel updates it; a new secret adds a member, or `MK_ERR_FULL` at the limit or on a hash clash (D2). Member records leave and enter with the channel hash in id byte 15: set on every `Persist` going out, used to route `mk_restore`, cleared before the member sees the key. Commands: format 2 routes by `ch` (unknown channel is `MK_ERR_INPUT`); format 1 acts on the only channel, else `MK_ERR_INPUT`. With the member role every event goes out at format 2, member events with their `ch`; with `max_member_channels` 0 every event stays format 1, so the depot firmware, which drops anything but 0x81 (`meshkeep/depot/depot.cpp` `on_event`), is untouched. `mk_rx`, `mk_tick`, `mk_next_deadline` cover every member; member transmits are taken round-robin across channels, after depot packets as now. Outbox handles are made unique across members (top 2 bits of the handle name the member slot) so `mk_last_tx_handle` and the transmitted command find the right one. `mk_start` calls `companion_connected` on every member once it has started (G9). `mk_status.outbox_messages` sums the channels.
- Acceptance tests (C ABI on the host, fake clock, fixed seeds): two invites give two members whose records never share a key; restore of both sets of records after a simulated reboot gives the same outbox states; a third invite is `MK_ERR_FULL`; a node with `max_member_channels` 0 emits format 1 events byte for byte as before, depot state included; a format 2 send on each channel floods with that channel's hash and the events carry it; a format 1 send works with one channel and is refused with two; the transmitted command moves only the right message to Sent; after restart with a message `WAITING`, a zero-hop resend goes out (the reboot counted as a connect); every existing ffi test still passes, changed only where it read format 1 events; `check_stack` figures for `mk_configure` and `mk_rx` reported from `tools/stack-report.py`.
- Done evidence: test output; header diff; stack figures in the PR.
- Out of scope: persisting the invite (S05), references (S06), moving the node into core (#181).

### S05. ffi: the invite survives a reboot, and a channel can be left

- Repo: meshkeep-core. Tier: impl:deepseek. After: S04.
- Files: `crates/meshkeep-ffi/src/node.rs`, `lib.rs`, `tests.rs`, `include/meshkeep.h`.
- Does: `MK_CLASS_INVITE` 8 as in D3. A successful `MK_CFG_INVITE` after `mk_start` queues the record, then emits `Channel` (kind 15); an invite update heard on air rewrites the record and emits `Channel` again. `mk_restore` takes class 8 and `mk_start` builds each member from it before giving it its records; an invite record of a newer version is kept and reported as the others are. `MK_CFG_REMOVE_CHANNEL` (one byte, the hash): drops the member, queues a delete (empty value) for every class 1 to 3, 8 and 9 record of that channel, emits `ChannelRemoved`; an unknown hash is `MK_OK`. `mk_configure(MK_CFG_INVITE)` before `mk_start` still works and persists nothing, so the probe images are unchanged.
- Acceptance tests: join, drain outputs, rebuild a node from the persisted records alone, start: the channel is there, its outbox message is restored and continues; an on-air invite update survives the same rebuild with the new version; leave deletes every record of that channel and none of the other channel's; a send to the left channel is `MK_ERR_INPUT`; the invite text never appears in any log line the test platform's `log` hook received.
- Done evidence: test output.
- Out of scope: the proto server's `CONFIGURE` (S09).

### S06. ffi: client references and `ReportState`

- Repo: meshkeep-core. Tier: impl:sonnet. After: S05.
- Files: `crates/meshkeep-ffi/src/node.rs` (or a new `refs.rs` beside it), `tests.rs`, `include/meshkeep.h`.
- Does: `MK_CLASS_REFS` 9 as in D4, one per channel, restored and deleted with the channel. `Send` with a non-zero reference: if listed, queue nothing and emit `Queued` again for that message if the outbox still holds it, else `State` with its last known state (kept in the list entry); if new, send, then record `(ref, id)` and persist the list before the message's first transmit is released. `Queued` and `Refused` carry the reference. `ReportState` (one channel or all), in this order per channel: `Channel`; for each outbox message `Queued` then `State`; `CheckedAt` per depot that has one; `EarlierOnDepot` and `DepotNotStoring` where showing; `References`; then, once, `StorageFault` if set and `ReportDone`.
- Acceptance tests: the five rows of the [client references table](../companion-protocol.md#client-references) that concern the radio, each as a test: a `Send` repeated with the same reference queues one message and emits `Queued` twice; the same after a rebuild from records (reboot mid-send, once the record was durable); a rebuild before the record was durable has no message and accepts the resend; two install IDs never match each other; the 33rd reference drops the oldest. `ReportState` after a rebuild reproduces the states the events gave before it.
- Done evidence: test output.
- Out of scope: the app's side of the resend rule (S24).

### S07. Core: the event journal

- Repo: meshkeep-core. Tier: impl:deepseek. After: none.
- Files: new `crates/meshkeep-core/src/proto/journal.rs`, `proto/mod.rs` (module line), tests in `proto/journal_tests.rs`.
- Does: `pub trait JournalStore { fn len(&mut self, file: u8) -> Result<u32, ()>; fn read(&mut self, file: u8, off: u32, buf: &mut [u8]) -> Result<(), ()>; fn append(&mut self, file: u8, bytes: &[u8]) -> Result<(), ()>; fn reset(&mut self, file: u8) -> Result<(), ()>; }` and `pub struct Journal` implementing [journal format](../companion-protocol.md#journal-format) exactly: header `MKJ`, version 1, journal ID, first sequence, CRC-32; records `length (2), sequence (4), event, CRC-32 over journal ID and the record`; append then durable; rotation when the current file cannot take the record (reset the older file, write its header, then append); recovery at open (both headers valid with one ID, every record's CRC good, sequences consecutive across files, else a new journal with a new random ID from the RNG passed in, sequences from 0). API: `open(store, size_bytes, rng)`, `id()`, `first()`, `next()`, `append(store, event) -> Result<u32, ()>`, `read(store, sequence, out) -> Result<Option<usize>, ()>` with an internal position hint so reading forwards is not a rescan, `fault()`. A failed append leaves the journal as it was and is retried by the caller. CRC-32 is the depot store's.
- Acceptance tests, on a `MemJournal` test store that can fail or cut power at any call and tear the last append at any byte: append and read back 1000 events across many rotations; first sequence moves forward by whole files; power cut at every store call during append and during rotation, then reopen: every sequence the store acknowledged reads back byte-identical, or the journal is new with a new ID; no unacknowledged sequence is ever readable; a flipped bit anywhere gives a new journal; an event of 1024 bytes fits; a `size_bytes` too small for two headers and one largest record is refused.
- Done evidence: test output listing the cut points covered.
- Out of scope: the server and ffi wiring (S10).

### S08. Proto server: `STATUS`, `SET_CLOCK` and the Meshkeep clock

- Repo: meshkeep-core. Tier: impl:deepseek. After: S04.
- Files: `crates/meshkeep-core/src/proto/mod.rs`, `proto/tests.rs`, `crates/meshkeep-ffi/src/proto.rs`, `lib.rs`, `tests.rs`, `include/meshkeep.h`.
- Does: `Backend` gains `fn status(&self) -> StatusInfo` with the fields of [STATUS](../companion-protocol.md#status-0x02) in order (40 bytes). `OP_STATUS` answers it in a session. `OP_SET_CLOCK` (4 bytes, else `BAD_FRAME`) stores `unix_s - now.mono` in the server; `Server::unix(now) -> Option<u32>` gives the Meshkeep time. The ffi uses it, when set, as `Now.unix` for every member call in place of `mk_now.unix_s`; depots are untouched. `HelloInfo.clock` follows D6. New `int32_t mk_clock_take(mk_core *c, uint32_t *unix_s)`: 1 once after each `SET_CLOCK`, else 0. Both ops answer `NO_SESSION` outside a session and work on every transport.
- Acceptance tests: `STATUS` body byte for byte against a node with known counters; `SET_CLOCK` backwards and forwards changes what a member sees (a send outside the validity window is refused or flooded accordingly); before any `SET_CLOCK`, `unix_s` 0 means the window is advisory and a send floods; `HELLO` clock reads 0, 1 and 2 in the three cases; `mk_clock_take` returns each set once; a 3-byte body is `BAD_FRAME`.
- Done evidence: test output; header diff.
- Out of scope: firmware RTC handling (S15, S16).

### S09. Proto server: `CONFIGURE` kinds 2 and 3, and `COMMAND`

- Repo: meshkeep-core. Tier: impl:deepseek. After: S05, S08.
- Files: `crates/meshkeep-core/src/proto/mod.rs`, `proto/tests.rs`, `crates/meshkeep-ffi/src/proto.rs`, `tests.rs`.
- Does: `Backend` gains `fn configure_member(&mut self, now, kind, bytes) -> Result<(), i32>` and `fn command(&mut self, now, cmd) -> Result<(), i32>`. Chunked `CONFIGURE` with kind 2 or 3 goes to the first, on any transport, with no unlock; on a node with no member role (`max_member_channels` 0) kinds 2 and 3 and `COMMAND` stay `UNKNOWN_OP` as today, whatever the transport and whether or not the session is unlocked. Chunked `COMMAND` goes to the second; a `Transmitted` command (kind 5) is answered 0x85 without reaching the node. The reply to either is `OK` only once every record the call queued is durable (the existing wait on `persist_done`), or 0x80 + n for core error -n.
- Acceptance tests: a two-part invite joins and the `OK` waits for the invite record's `persist_done`; a failed persist delays the reply and a later success releases it; `MK_ERR_FULL` and an invalid invite come back as 0x88 and 0x85; `COMMAND` `Send` in one part and in seven parts at F 64; a part out of order is `BAD_SEQUENCE` and nothing reaches the node; kind 5 refused; both ops `NO_SESSION` before `HELLO`; a depot node (`max_member_channels` 0, a store set) answers `CONFIGURE` kind 2, kind 3 and `COMMAND` with `UNKNOWN_OP` on serial and on the access point transport, locked and unlocked, and builds no member.
- Done evidence: test output.
- Out of scope: events (S10).

### S10. Proto server and ffi: `READ_EVENTS`, the `EVENT` push and the journal on the ABI

- Repo: meshkeep-core. Tier: impl:sonnet. After: S07, S09.
- Files: `crates/meshkeep-core/src/proto/mod.rs`, `proto/tests.rs`, `crates/meshkeep-ffi/src/lib.rs`, `node.rs`, `proto.rs`, new `journal.rs` (the C store adapter), `tests.rs`, `include/meshkeep.h`.
- Does: `mk_journal_ops` and `mk_platform.journal` as in D5. With it set, `mk_init` opens the journal. Output order becomes: an event is appended (durable) before `mk_poll_output` returns it and before any later `Persist` is offered; a failed append is retried after 1 s, 10 s, 60 s, then every 10 minutes with fault bit 1 (journal fault) set in `HELLO`, `STATUS` and `mk_status.faults`, and until it succeeds no further output and so no transmit is released. `HELLO` reports the journal ID, first and next sequence. `OP_READ_EVENTS` (8 bytes): `OK` or `GAP` by the [rule](../companion-protocol.md#read_events-0x06), body first and next; the session then streams. `Server::poll` (so `mk_proto_poll`) returns `EVENT` pushes for a streaming session after any pending reply, one frame per call, parts of one event consecutive, data at most F - 8, reading each event from the journal by sequence (no copy of the journal in RAM). A second `READ_EVENTS` restarts the stream; session end stops it. Pushes go only to the session that asked.
- Acceptance tests: events appear in the journal before the record that follows them is offered; with the journal failing, nothing transmits and the fault bit shows, then clears on success; `READ_EVENTS` at cursor 0 with ID 0 is `GAP` and replays from first; at the right ID and cursor is `OK` and replays from the cursor; a cursor below first or above next is `GAP`; a 1024-byte event arrives as 7 parts at F 173 and 19 at F 64 and reassembles; a client that never sent `READ_EVENTS` and a second client on another transport get no push; after a rebuild from the same store the sequences carry on; after a damaged journal the ID differs and the old cursor gives `GAP`.
- Done evidence: test output; header diff.
- Out of scope: client side (S11).

### S11. Proto client: ops 0x02 to 0x06 and an event reader

- Repo: meshkeep-core. Tier: impl:deepseek. After: S10.
- Files: `crates/meshkeep-core/src/proto/client.rs`, new `proto/client_events.rs`, `proto/tests.rs`, `crates/meshkeep-wasm/src/client.rs` (exports only).
- Does: `Client::status()`, `set_clock(unix)`, `configure_invite(text)`, `configure_remove(ch)`, `command(bytes)`, `read_events(journal_id, cursor)` returning `Exchange` as the depot ops do, with parsers `StatusReply` and `ReadEventsReply`. `pub struct EventReader`: fed every `PUSH_CODE_MESHKEEP` frame, yields `(sequence, event bytes)` when the last part arrives, drops a partial event when a part is out of order or a new `READ_EVENTS` starts, and skips any sequence at or below the cursor it was given. `pub fn may_resend(sent_to: &[u8; 32], connected: &[u8; 32], caught_up: bool, queued_seen: bool) -> bool` for the [resend rule](../companion-protocol.md#client-references). `HelloReply` already carries the journal fields; add `needs_app_update(app_event_version)`.
- Acceptance tests against the real `Server` with a test backend, no clock: each op's request bytes and reply parse; a chunked `COMMAND` restarts after `BAD_SEQUENCE`; the reader reassembles 1, 7 and 19 parts, survives a duplicate and drops a torn event; `may_resend` truth table.
- Done evidence: test output.
- Out of scope: `mkhost` (S12), the app (S21).

### S12. `mkhost radio`: drive a Meshkeep companion over USB

- Repo: meshkeep-core. Tier: impl:deepseek. After: S11.
- Files: new `crates/meshkeep-host/src/radio_cmd.rs`, `main.rs`, `lib.rs`, tests in `radio_cmd/tests.rs`; `README.md` one line.
- Does: `mkhost radio hello|status|join|leave|send|try-again|watch|report --port <serial or host:port>`. Each runs the stock handshake, `HELLO`, `SET_CLOCK` from the injected host clock (skipped with `--no-clock`), then its op. `join --invite-file`, `leave --channel <hex>`, `send --channel <hex> --text ... [--ref <hex>]` (a random reference from the OS otherwise, printed), `watch [--from <journal>:<cursor>] [--for <seconds>]` printing one line per event (`seq 12 ch a3 state 0102...: stored 1`) and the cursor to resume from, `report` sending `ReportState` for all channels and printing until `ReportDone`. A stock radio prints `stock firmware: no Meshkeep ops` and exits 2. Output is one plain ASCII line per fact.
- Acceptance tests with the crate's fake transport and fake clock against the real `Server` over a test backend: each subcommand's happy path; the stock-radio answer; `watch` resuming from a printed cursor shows no event twice; `send` without `OK` reports "not confirmed" and exits non-zero.
- Done evidence: test output; `mkhost radio --help` text in the PR.
- Out of scope: bench scenarios (S18).

### S13. Host end to end: a radio with no app reaches Stored

- Repo: meshkeep-core. Tier: impl:sonnet. After: S06, S10.
- Files: new `crates/meshkeep-ffi/src/e2e_tests.rs` (or `tests/companion_e2e.rs`), small test helpers only.
- Does: one test rig, all through the C ABI as firmware would call it, on a fake clock: a radio node (member role, journal on a memory store, records in a map) and a core depot from the existing test kit, joined by a lossless then a lossy in-memory link with fixed seeds. No production code unless a test finds a bug, which is then fixed in this PR and named in it.
- Acceptance tests: (1) join by `CONFIGURE`, `Send` by `COMMAND`, end the session; run the clock; the journal ends with `Stored (1)` for that message and nothing was read by any client meanwhile; a new session with `READ_EVENTS` from the old cursor gets Sent and Stored in order. (2) The same with the radio rebuilt from its records and journal after the flood and before the announcement: it still reaches Stored, the sequence numbers carry on, no sequence or attempt value is sent twice as new. (3) Rebuilt before the message record was durable: no message, and the client's resend with the same reference queues it once. (4) `unix_s` 0 and no `SET_CLOCK`, invite window in the past: the message still floods (advisory window). (5) Never heard a depot: the seeking resends of ADR 0038 go out zero-hop at `SEEK0` doubling, and Stored follows the first announcement. (6) Journal store failing from the start: nothing transmits; it recovers when the store does.
- Done evidence: test output; any bug found, with its fix, listed in the PR.
- Out of scope: real radios.

### S14. Firmware: share the platform code between depot and companion

- Repo: meshkeep-firmware. Tier: impl:deepseek. After: none.
- Files: new `meshkeep/common/platform.h`, `platform.cpp` (TRNG, aligned allocator with realloc, log, panic and reboot, 64-bit time from `millis()`, heap figures), new `meshkeep/common/records.h`, `records.cpp` (record table and two-slot files over a small filesystem interface, moved from `depot.cpp`, table size a build constant, 32 for depots); `meshkeep/depot/depot.cpp` uses them; `meshkeep/platformio.ini` source filters; `meshkeep/test/run.sh` if a moved piece becomes host-testable.
- Does: a move with no behaviour change. The depot's serial output, record file names and formats, and every `mk_platform` field it passes stay byte for byte the same.
- Acceptance: `meshkeep/test/run.sh` passes; CI builds every `mk_depot_`, `mk_depot_*_bench` and `mk_probe_` env; `check_stack.py` and `check_radio.py` pass; `sizes.py` shows each depot image within 1 KB of before; `git diff` outside `meshkeep/` is empty.
- Done evidence: CI run link (workflow_dispatch on the branch); the size table before and after.
- Out of scope: any companion code.

### S15. Firmware: companion glue logic, tested on the host

- Repo: meshkeep-firmware. Tier: impl:deepseek. After: S11, S12, S13 and the `fieldtest-core-v11` tag that follows them, S14.
- Files: `meshkeep/core` submodule moved to the tag; new `meshkeep/companion/tap.h`, `tap.cpp`, `clock.h`, `clock.cpp`, `README.md`; new `meshkeep/test/companion_test.cpp`; `meshkeep/test/run.sh`; `meshkeep/depot/glue.cpp` (`mk_tx_priority` for `MK_TX_MEMBER` per D10). `meshkeep/depot/depot.cpp` is not edited: it passes `max_member_channels` 0 (the field is zeroed by its `memset`), so its events stay format 1 and its `ev[0] != MK_FORMAT` check stays right; the only depot change allowed is what the ABI 0.9 header forces to compile, and the PR lists each such line.
- Does: plain C++11 with no Arduino, so it runs on the host. `mk_tap`: per link, the transport, the client ID, whether a session is open, the last connected state and at most one held outgoing frame; functions `mk_tap_route(frame, len, is_meshkeep)` returning one of `MK_TAP_SWALLOW` (a Meshkeep frame), `MK_TAP_PASS` (a stock frame) or `MK_TAP_PASS_END` (a stock frame whose first byte is `CMD_DEVICE_QUERY` 22 or `CMD_APP_START` 1: pass it on, mark the session closed and drop the held frame), `mk_tap_connected(now_connected)` returning whether to end the session, `mk_tap_hold` and `mk_tap_take(busy)` for the one-frame-per-pass rule. `mk_clock`: `mk_clock_rtc_counts(rtc_now, trusted)` and `mk_clock_forward(rtc_now, taken)` (new RTC value or 0 for no change) per D6, with `mk_clock_sets` tracking the phone and GPS sets that make the RTC trusted. Both documented in the README with the rule each implements and its spec link.
- Acceptance tests in `companion_test.cpp`: a Meshkeep frame is swallowed and a stock frame passed, per link; `CMD_DEVICE_QUERY` and `CMD_APP_START` each give `MK_TAP_PASS_END`, close that link's session only and drop its held frame, and a later push for that link is not sent until a new session opens; a disconnect ends that link's session only; a held frame goes out only when not busy and connected, and is dropped at disconnect; the clock rule's truth table, including contact times older and newer than the build with no phone or GPS set (unknown), a phone `SET_CLOCK` and a GPS fix (trusted), a clock change asking for an immediate re-check, and a `SET_CLOCK` earlier than the RTC (no change). `run.sh` passes; CI builds every existing env on the new core.
- Done evidence: CI run link; test output.
- Out of scope: Arduino code, envs (S16).

### S16. Firmware: the companion image for the Heltec V3 and the Wio Tracker L1

- Repo: meshkeep-firmware. Tier: impl:sonnet. After: S14, S15, and [#228](https://github.com/meshkeep/meshkeep-spec/issues/228) (ESP32 entropy on before `mk_init`: the `_usb` Heltec env starts no BLE, so without it the sender epoch and journal ID would come from a PRNG).
- Files: new `meshkeep/companion/main.cpp` (marked copy of `examples/companion_radio/main.cpp`, every change marked `Meshkeep:`), `MkCompanionMesh.h`, `MkCompanionMesh.cpp`, `MkSerialTap.h`, `MkSerialTap.cpp`, `MkRtc.h`, `companion.h`, `companion.cpp`, `bench.h` use; `meshkeep/platformio.ini` (envs `mk_companion_Heltec_v3_ble`, `mk_companion_Heltec_v3_usb`, `mk_companion_WioTrackerL1_ble`, `mk_companion_WioTrackerL1_usb`, and `_bench` forms of the two `_usb` envs with the `[meshkeep_bench]` settings forced after prefs load); `.github/workflows/meshkeep.yml` (matrix rows; an nRF52 s140 v7 row is new); `meshkeep/build/check_stack.py` (companion entry points); `meshkeep/UPSTREAM.md`.
- Does: implements D7, D9 and D10. `companion.cpp`: `mk_companion_begin(own_prefix)` (platform, record filesystem, restore, journal file ops over two files `/mk/j0` and `/mk/j1`, `mk_init` with `max_member_channels` 2 and no store, `mk_start`; on any failure the core stays off, one line says why, and the image runs as a stock companion); `mk_companion_loop()` (tick at the deadline, drain outputs writing records, drain `mk_proto_poll` into the taps, `mk_clock_take`, heap note); `mk_companion_rx`, `mk_companion_poll_tx`, `mk_companion_transmitted(handle)`. `MkRtc` wraps the board's RTC to note `setCurrentTime`. Heap budget: free heap measured before `mk_init` less a reserve, both printed. Serial lines are one line, plain ASCII, prefixed `meshkeep:`; the invite and keys are never printed. The loop stack is sized as the probe images' until measured. `MESHKEEP_RELEASE` refuses the bench envs.
- Acceptance: CI builds the six envs and their upstream bases side by side and records sizes; `check_stack.py` passes on them; `run.sh` passes; `git diff --stat $(git merge-base origin/upstream HEAD) HEAD -- . ':!meshkeep'` shows only the workflow file; a new script `meshkeep/scripts/check-companion-main.sh` fails unless every line by which `meshkeep/companion/main.cpp` differs from `examples/companion_radio/main.cpp` is marked `Meshkeep:`, and CI runs it (paste its output in the PR). The image has not been run: say so.
- Done evidence: CI run link; size rows; the two diffs.
- Out of scope: other boards (S17); running on hardware (S19); WiFi access point and web page; depot role.

### S17. Firmware: remaining boards, storage budget, panic guard, release wiring

- Repo: meshkeep-firmware. Tier: impl:deepseek. After: S16.
- Files: `meshkeep/platformio.ini` (envs `mk_companion_LilyGo_T3S3_sx1262_ble`, `mk_companion_RAK_4631_ble`, `mk_companion_t1000e_ble`), `.github/workflows/meshkeep.yml`, `meshkeep/SIZES.md`, `meshkeep/companion/companion.cpp` (panic guard), `meshkeep/companion/README.md`, `meshkeep/README.md`, `meshkeep/RELEASE.md`, `meshkeep/COMPAT.md` (the companion run's node table from S18), `.github/workflows/meshkeep-release.yml`.
- Does: the three envs build in CI. `SIZES.md` gains companion rows and a storage table per board: filesystem used, free bytes upstream leaves, record table size, journal size (D9), and what is left. The panic loop guard of [core interface](../core-interface.md#how-the-fork-uses-it): a boot counter file, three panics in a row within 10 minutes of core running time move `/mk` aside to `/mk.bad`, start without records and set the storage fault. Release workflow: companion images are built on a tag only for the boards the owner's answer names (default Heltec V3 and Wio Tracker L1), and only when `COMPAT.md` records a passing companion run on that commit, as the depot gate does. `RELEASE.md` lists #228 as a condition of any ESP32 companion release.
- Acceptance: CI builds all companion envs; if the RAK4631 image does not fit, the PR says by how much and leaves the env out of the matrix with a note in `SIZES.md` rather than trimming anything; the panic guard's counter logic is host-tested in `companion_test.cpp` (three in a row trips it, a 10 minute run clears it); the release workflow's gate is exercised with `workflow_dispatch` on the branch in its dry mode.
- Done evidence: CI run link; the storage table.
- Out of scope: publishing a release.

### S18. `mkhost bench`: companion scenarios

- Repo: meshkeep-core. Tier: impl:sonnet. After: S12.
- Files: new `crates/meshkeep-host/src/bench/c1.rs`, `c2.rs`; `bench/compat.rs`, `bench/cli.rs`, `bench/rig.rs`, `bench/fake.rs`; tests beside them.
- Does: a bench file role `mkcompanion` (our companion, driven over USB with the stock protocol and the `radio` ops). `bench c1` (no app): check radio settings on every node, join, send, close the port, wait on the host clock, reopen, `READ_EVENTS` from the cursor; pass when the journal shows Sent then Stored (n at least 1) for the message and the depot's announcement was heard by the observer. `bench c2` (reboot): the same with a reset of the radio after the flood, and a second run with the reset before the send is acknowledged, resending with the same reference; pass when exactly one message with that text is announced. `bench compat --under-test companion`: the existing ordinary-traffic checks (channel message, direct message, advert, path discovery, both ways, byte-compared with the packets the observer's stock companion sends for the same action, from the rx log; the baseline is a different board, so the key, timestamp and signature differences `compat.rs` already allows apply) with our companion in the stock companion's place, plus: a stock handshake and contact sync see no frame with code 0x50 or 0xD0; a Meshkeep flood from our companion passes the stock repeater. Every scenario has the dry run that opens nothing, and transmits only with `--transmit`.
- Acceptance tests on the fake bench (fake radios, fake clock): each scenario passes on a good fake and fails with the right verdict when the fake drops the announcement, duplicates the message, or leaks a Meshkeep frame to the stock session; the dry run opens no port.
- Done evidence: test output; dry-run output of each scenario in the PR.
- Out of scope: running on the bench (S19, S20).

### S19. Bench: companion bring-up and "no app" delivery, both platforms

- Repo: meshkeep-spec (results under `docs/bench-results/`). Tier: impl:sonnet. Labels also `area:bench`, `needs:owner`. After: S16, S18.
- Does: the runs in the [bench plan](#4-bench-plan), layouts A and B, in that order. Dry run first; nothing is flashed and nothing transmits until the owner says go.
- Acceptance: on each platform: boot line with heap free, largest block, budget and loop stack free; `mkhost radio hello` and `status`; `bench c1` and `bench c2` pass; a power cut during journal appends and during a rotation (twenty cuts each, at random times from a seed written down first) never yields a journal the next boot reads wrongly: either the cursor still works or `GAP` with a new ID; heap low-water mark after a 200-message soak stays above the reserve. Figures go back into `core-interface.md` open parameters (heap reserve, loop stack) and `SIZES.md` in follow-up PRs named in the results.
- Done evidence: `docs/bench-results/<date>-companion/README.md` with the run directories' summaries, the figures, and what failed.
- Out of scope: phones and BLE (owner check in S22).

### S20. Bench: compatibility run for the companion build

- Repo: meshkeep-firmware (`meshkeep/COMPAT.md` record) and meshkeep-spec (results). Tier: impl:sonnet. Labels also `area:bench`, `needs:owner`. After: S19, S17.
- Does: `mkhost bench compat --under-test companion` on layouts C and D of the [bench plan](#4-bench-plan). Records the passing commit SHA in `COMPAT.md`, which is what the release gate reads.
- Acceptance: both layouts pass on the commit to be released; evidence directories summarised in the results page; any byte difference from stock is a failed run and an issue, never an exception in the test.
- Done evidence: `COMPAT.md` record; results page.
- Out of scope: the release itself.

### S21. App bridge: the radio client

- Repo: meshkeep-app. Tier: impl:deepseek. After: S11, S12, S13 and the `fieldtest-core-v11` tag that follows them.
- Files: `rust/Cargo.toml` (pin the tag's SHA), `docs/meshkeep/bridge.md`, new `rust/src/api/radio.rs`, `rust/src/api/mod.rs`, generated `lib/meshkeep/bridge/` files, `test/meshkeep/bridge_test.dart`.
- Does: a thin mapping, no state or decisions: `RadioCommand` and `RadioEvent` as owned mirrors of `api::Command` and `api::Event` with `encode_command(cmd, peer_version)` and `decode_event(bytes)`; the S11 builders on the existing `ProvClient` (`status`, `set_clock`, `configure_invite`, `configure_remove`, `command`, `read_events`) and parsers; `RadioEventReader` wrapping `EventReader`; `radio_may_resend`. All `#[frb(sync)]`.
- Acceptance tests (host VM): encode and decode of every command and event against the core's vectors; reader reassembly; CI (`meshkeep-ci.yml` by workflow_dispatch on the branch) green; `scripts/meshkeep/check-fork.sh` passes.
- Done evidence: CI run link.
- Out of scope: any Dart behaviour (S22 on).

### S22. App: detect a Meshkeep radio and never run a channel twice

- Repo: meshkeep-app. Tier: impl:sonnet. After: S21.
- Files: new `lib/meshkeep/radio/radio_session.dart`, `radio_probe.dart`, `radio_state.dart`; `lib/meshkeep/engine/channel_runner.dart` (engine choice); the smallest hook in the connector where the stock handshake completes; one status row in the existing Meshkeep radio or status screen; tests `test/meshkeep/radio_probe_test.dart`, `radio_session_test.dart` with a fake radio built on the bridge's test server.
- Does: after each stock handshake, with no stock command awaiting a reply and no contact iteration running: compute F from the negotiated MTU (request 176 on Android; F under 64 means stock path), send `HELLO`, wait 2 s on the injected clock; `RESP_CODE_ERR`, anything else, a wrong magic or silence means stock for the rest of the connection. On a Meshkeep radio: `SET_CLOCK` from the phone clock, then `READ_EVENTS` from the stored cursor (S23 applies them; here they are only read for `Channel` and `ChannelRemoved` events to learn which channels the radio holds). The journal alone is not enough: a join may have rotated out. So when the app holds no cursor for this radio, or the answer is `GAP`, it sends `ReportState` for all channels and takes the radio's channels from the `Channel` events up to `ReportDone`. Until the list is known (a cursor served with `OK`, or `ReportDone` seen) the app starts no Meshkeep engine of its own on this radio. Repeat `HELLO` and `READ_EVENTS` after every handshake command the app sends, and never during a chunked transfer. For a channel the radio holds and advertises outbox and member sync for, the app does not start its own engine on that radio; messages the app's own outbox already holds for it finish on raw packets as [switching radios](../companion-protocol.md#switching-radios) says. A radio whose event version is above the app's shows "Update the app to use this radio's Meshkeep features." and runs no Meshkeep channel on it. UI text follows the wording rules: one line, no exclamation marks.
- Acceptance tests (fake clock, fake radio): stock radio takes the stock path and the existing engine tests pass unchanged; Meshkeep radio is detected, clock set, session renewed after a mid-connection handshake; no `HELLO` goes out while a contact iteration runs; F 60 forces the stock path; a channel the radio holds starts no app engine, one it lacks does; with a journal that no longer holds the join (first contact, and `GAP` after rotation) the app sends `ReportState`, learns the channel from it and starts no engine for it; no engine starts before the list is known; newer event version shows the message and starts nothing.
- Done evidence: CI run link; a screenshot of the status row from the Linux build if CI produces one, else the widget test.
- Owner check, after S19: the MTU each of the owner's phones negotiates with the Heltec V3 and the Wio Tracker L1, and a full-size frame each way (the [bench checks](../companion-protocol.md#bench-checks)).
- Out of scope: showing the radio's messages (S23), sending through it (S24).

### S23. App: channels and history from the radio

- Repo: meshkeep-app. Tier: impl:sonnet. After: S22.
- Files: new `lib/meshkeep/radio/radio_channel_engine.dart`, `radio_cursor_store.dart`; `lib/meshkeep/engine/channel_runner.dart`; store additions in `rust/src/api/store.rs` if the cursor needs a durable home beside the history; tests `test/meshkeep/radio_channel_engine_test.dart`.
- Does: a second engine behind the interface the UI already uses for a channel. Join: offer to send the invite with `CONFIGURE` when a Meshkeep radio lacks a channel the app holds, and send it on a new join. Events: apply `Queued`, `State`, `Message`, `Gap`, `CheckedAt`, `EarlierOnDepot`, `DepotNotStoring`, `DepotStoring`, `Channel`, `ChannelRemoved`, `StorageFault` to the same history and view the stock engine feeds, and store the cursor (journal ID, next sequence, per radio public key) in the same durable step as their effects. Skip any event at or below the cursor. On `GAP`: `ReportState` for all, apply until `ReportDone`, and show "earlier messages on the depot" per channel; `FetchHistory` when the user asks. `Heard` events carrying a coded piece are decoded by the app's core as raw packets are now. Leave sends `CONFIGURE` kind 3.
- Acceptance tests (fake radio, fake clock): join shows the channel from the `Channel` event; a message received while the app was away appears once after reconnect; a crash between applying events and storing the cursor (simulated store failure) applies nothing twice; `GAP` leads to `ReportState` and the "earlier messages" row; a second phone's messages on the same radio show as the radio's, not as this install's sends; the stock engine's tests still pass.
- Done evidence: CI run link.
- Out of scope: sending (S24).

### S24. App: send through the radio

- Repo: meshkeep-app. Tier: impl:sonnet. After: S23.
- Files: `lib/meshkeep/radio/radio_channel_engine.dart`, new `install_id.dart`, tests in `test/meshkeep/radio_send_test.dart`; l10n strings for the new lines.
- Does: an install ID (8 random bytes from the OS, made once, kept in the app's database) and a counter give each `Send` its client reference. The message shows from its `Queued` event; "Try again" sends `TryAgain`; discard sends `Discard`. Without an `OK`: resend with the same reference only to the same radio, only after `READ_EVENTS` has caught up to the next sequence that radio's `HELLO` gave and shown no `Queued` for the reference (`radio_may_resend`). Switching radios: a message not confirmed by radio X shows "Not confirmed by radio X" with a manual send-again that warns X may also send it; messages held on an absent Meshkeep radio show "Held on radio X" or their last state; the app's own stock-path outbox keeps finishing its messages. Sending is offered only inside the validity window by the phone's clock, as now.
- Acceptance tests: the five rows of the [client references table](../companion-protocol.md#client-references), each as a test with the fake radio; "Try again" and discard round trips; a reinstall (new install ID) shows the radio's queued messages as the radio's.
- Done evidence: CI run link.
- Owner check: a real send from the owner's phone through each bench companion to Stored.
- Out of scope: the companion web page.

## 4. Bench plan

Slices that need hardware: **S19** and **S20**, plus the owner checks in **S22** and **S24** (a phone over BLE). Everything else is host tests and CI builds. S16 and S17 produce images nobody has run; S19 is where they first run.

Three boards, re-flashed between layouts. All on the [bench settings](../bench.md#radio-settings) (869.462 MHz, minimum power), every image a `_bench` or bench-script build that forces them. `mkhost bench` checks each radio's settings before it transmits.

| Layout | Heltec V3 | Wio Tracker L1 #1 (radio1) | Wio Tracker L1 #2 (radio2) | Runs |
|---|---|---|---|---|
| A: ESP32 companion | `mk_companion_Heltec_v3_usb_bench` | stock companion, serving a host depot (`mkhost depot --config`) | stock repeater | S19: bring-up, `c1`, `c2`, journal power cuts, soak |
| B: nRF52 companion | `mk_depot_Heltec_v3_bench` (the firmware depot, as today) | `mk_companion_WioTrackerL1_usb_bench` | stock repeater | S19: the same |
| C: compat, ESP32 | `mk_companion_Heltec_v3_usb_bench` | stock companion (observer) | stock repeater | S20 |
| D: compat, nRF52 | stock companion (observer), `meshkeep/bench/build-stock-companion.sh Heltec_v3_companion_radio_usb` | `mk_companion_WioTrackerL1_usb_bench` | stock repeater | S20 |

Order: A, C (the Heltec stays as flashed), then B, D (the Wio stays as flashed), then restore the standing bench: Heltec as depot, Wio #1 as stock companion. Wio #2 is never re-flashed.

Steps for each S19 layout:

1. Dry run of every command; owner's go.
2. Flash as [bench.md](../bench.md#flashing) says. ESP32: erase first. nRF52: DFU keeps the filesystem, so the bench image's forced settings are what protects the first boot; read them back over the companion protocol before anything else.
3. Boot log: `meshkeep:` lines for heap, budget, stack and records. Record them.
4. `mkhost radio hello`, `status`. Then a stock client (`mkhost client` on the stock path, or the stock app over USB) to confirm it sees a stock companion.
5. `mkhost bench c1 --transmit`, then `c2 --transmit`.
6. Journal power cuts: Heltec by toggling the port's reset line, which is a reset and not a power cut (flash writes in progress may still complete), so a true cut on either board needs the owner's hands and the results say which was done; the Wio by `CMD_REBOOT` from a second script at the seeded times, since its USB power is not switched.
7. Soak: 200 sends at the airtime the duty cycle allows, watching the heap low-water mark in `STATUS`.

What the bench cannot show, stated in the results: any nRF52 board other than the Wio Tracker L1; ExtraFS storage (the Wio has QSPI flash); BLE and phones (owner checks); a T3-S3.

## Slice index

| Slice | Issue | Repo | Tier | After |
|---|---|---|---|---|
| S01 | [#308](https://github.com/meshkeep/meshkeep-spec/issues/308) | meshkeep-spec | impl:sonnet | none |
| S02 | [#309](https://github.com/meshkeep/meshkeep-spec/issues/309) | meshkeep-core | impl:deepseek | none (the tables are in D1; S01 puts them in the spec) |
| S03 | [#310](https://github.com/meshkeep/meshkeep-spec/issues/310) | meshkeep-core | impl:opus | none |
| S04 | [#311](https://github.com/meshkeep/meshkeep-spec/issues/311) | meshkeep-core | impl:sonnet | S02, S03 |
| S05 | [#312](https://github.com/meshkeep/meshkeep-spec/issues/312) | meshkeep-core | impl:deepseek | S04 |
| S06 | [#313](https://github.com/meshkeep/meshkeep-spec/issues/313) | meshkeep-core | impl:sonnet | S05 |
| S07 | [#314](https://github.com/meshkeep/meshkeep-spec/issues/314) | meshkeep-core | impl:deepseek | none |
| S08 | [#315](https://github.com/meshkeep/meshkeep-spec/issues/315) | meshkeep-core | impl:deepseek | S04 |
| S09 | [#316](https://github.com/meshkeep/meshkeep-spec/issues/316) | meshkeep-core | impl:deepseek | S05, S08 |
| S10 | [#317](https://github.com/meshkeep/meshkeep-spec/issues/317) | meshkeep-core | impl:sonnet | S07, S09 |
| S11 | [#318](https://github.com/meshkeep/meshkeep-spec/issues/318) | meshkeep-core | impl:deepseek | S10 |
| S12 | [#319](https://github.com/meshkeep/meshkeep-spec/issues/319) | meshkeep-core | impl:deepseek | S11 |
| S13 | [#320](https://github.com/meshkeep/meshkeep-spec/issues/320) | meshkeep-core | impl:sonnet | S06, S10 |
| S14 | [#321](https://github.com/meshkeep/meshkeep-spec/issues/321) | meshkeep-firmware | impl:deepseek | none |
| S15 | [#322](https://github.com/meshkeep/meshkeep-spec/issues/322) | meshkeep-firmware | impl:deepseek | S11, S12, S13 and the `fieldtest-core-v11` tag that follows them, S14 |
| S16 | [#323](https://github.com/meshkeep/meshkeep-spec/issues/323) | meshkeep-firmware | impl:sonnet | S14, S15, and #228 |
| S17 | [#324](https://github.com/meshkeep/meshkeep-spec/issues/324) | meshkeep-firmware | impl:deepseek | S16 |
| S18 | [#325](https://github.com/meshkeep/meshkeep-spec/issues/325) | meshkeep-core | impl:sonnet | S12 |
| S19 | [#326](https://github.com/meshkeep/meshkeep-spec/issues/326) | meshkeep-spec | impl:sonnet | S16, S18 |
| S20 | [#327](https://github.com/meshkeep/meshkeep-spec/issues/327) | meshkeep-firmware | impl:sonnet | S19, S17 |
| S21 | [#328](https://github.com/meshkeep/meshkeep-spec/issues/328) | meshkeep-app | impl:deepseek | S11, S12, S13 and the `fieldtest-core-v11` tag that follows them |
| S22 | [#329](https://github.com/meshkeep/meshkeep-spec/issues/329) | meshkeep-app | impl:sonnet | S21 |
| S23 | [#330](https://github.com/meshkeep/meshkeep-spec/issues/330) | meshkeep-app | impl:sonnet | S22 |
| S24 | [#331](https://github.com/meshkeep/meshkeep-spec/issues/331) | meshkeep-app | impl:sonnet | S23 |
