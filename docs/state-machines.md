# State machines

Where the delivery guarantee ([ADR 0017](adr/0017-delivery-guarantee-v2.md)) actually lives. Three machines: the sender's outbox, a member's sync with each depot, and the depot. Packets are in the [wire format](wire-format.md); costs in [airtime](airtime.md). Every timer value is **Proposed** and needs a host simulation with lossy links before it is fixed.

Notation: "jitter" means a uniformly random extra of 0 to 25% of the timer.

## Shared timers

| Name | Value | Used by |
|---|---|---|
| `HOLD` | 20 s | depot: wait after a new arrival before announcing |
| `ANN_GAP` | 60 s | depot: minimum gap between two announcements carrying the same prefix |
| `CHECK0` | 180 s | outbox: first check after sending; must exceed `HOLD + 2 ANN_GAP` (140 s) |
| `CHECK_MAX` | 60 min | outbox: backoff ceiling |
| `DEPOSIT_WAIT` | 60 s, doubling per resend | outbox: from a resend along a path to the next check |
| `NO_DEPOT_WAIT` | 30 min | outbox: longest wait for a depot before showing "No depot in reach" |
| `ZERO_HOP_GAP` | 10 min | outbox: minimum gap between zero-hop resends of one message |
| `REQ_WAIT` | 30 s | member: from a request to giving up on its replies |
| `FETCH_BACKOFF` | 2 to 10 s, random | member: wait before a get, cancelled if the packet is overheard |
| `RECONNECT_WAIT` | 2 min | member: wait after reconnect for an announcement before listing |
| `CATCHUP_LORA` | 64 packets | member: most a late joiner pulls over LoRa without being asked |
| `IDLE_ANN` | 30 min | depot: idle announcement, zero-hop and along provisioned area paths |
| `PATH_STALE` | 3 unanswered requests | member: path to a depot is dropped |
| `REPLAY_CACHE` | 2 h, 512 tags | depot: tags of answered requests, each kept until its time stamp is 2 h old |
| `FRESH` | 2 h, 60 s ahead, 24 h horizon | depot: request time stamps answered; dropped beyond 60 s ahead or 24 h old |
| `TIME_RESERVE` | 30 min | depot: step of a time ceiling raise |
| `START_SKIP` | 2 min | depot: added to the highest time ceiling at each start |
| `KEEP_MAX` | 30 days | outbox: longest a Stored message's copy is kept |

## 1. Outbox (sender, per message)

Runs in the app on a stock companion while it is connected, and on the radio with Meshkeep firmware. The outbox survives restarts.

### Pieces

A text message is one piece. A long message is K + 1 pieces (K source symbols and one repair symbol), all sharing one sequence and one digest. The outbox tracks custody per piece, as (depot, epoch, attempt) records, where attempt is the attempt value whose hash the announcement prefix or status bit confirmed, and attempt values per piece. The message's state is the least advanced of its pieces: it is Stored only when every piece is held by at least one pinned depot or marked evicted. A piece marked evicted is left out of n. Checks may carry hashes for several pieces (8 hashes per check).

### States

| State | Shown as | Meaning |
|---|---|---|
| `QUEUED` | Queued | in the outbox, not confirmed transmitted |
| `SENT` | Sent | flooded; `CHECK0` running before the first check |
| `WAITING` | Waiting for a depot | not confirmed, no path to a pinned depot yet, waiting at most `NO_DEPOT_WAIT` |
| `CHECKING` | Sent | a path is known; asking a depot along it |
| `HELD` | No depot in reach, message held | gave up waiting; copy kept; nothing sent until something changes |
| `STORED` | Stored (n) | every piece held by at least one pinned depot; n is the fewest depots holding any piece |
| `RETIRED` | Stored, or Expired | copy dropped; nothing left to do |

No visible progress state comes from a timer. `SENT`, `WAITING` and `CHECKING` are shown as Queued until the message is confirmed transmitted (below); the machine moves on by its timers whatever is shown. Two timer-driven changes are shown, as warnings, not progress: `HELD` (on `NO_DEPOT_WAIT`, the validity window or `KEEP_MAX`), an honest report that nothing confirmed storage in time, which the user needs in order to act; and, once confirmed transmitted, `WAITING` (on `CHECK0` with no path, or `PATH_STALE`), an honest step back from Sent.

There is no failed state and no unbounded retry. A message that cannot be stored ends in `HELD`: visible, copy kept, sent again only when a depot becomes reachable or the user asks. That keeps loss from being silent without spending airtime on a hopeless case.

### Sent means transmitted

On a stock companion `CMD_SEND_RAW_PACKET` only says the radio accepted the packet; the dispatcher may still delay it. A piece is confirmed transmitted when the app hears its own flood repeated (same content hash in the receive log, path length at least 1; a copy with other MAC bytes counts, since it can only follow the sender's own transmission), when a depot lists it (an announcement prefix or a check answer saying it is held), or, with Meshkeep firmware, when the radio reports transmitting it. A message is confirmed transmitted when every piece is. Nothing else confirms it: in particular, not `CHECK0` expiring.

### Transitions

| From | Event | To | Action |
|---|---|---|---|
| (new) | user sends | `QUEUED` | assign epoch and sequence; build attempt 0 of each piece |
| `QUEUED` | inside the validity window | `QUEUED` | flood each piece once |
| `QUEUED` | confirmed transmitted | `SENT` | start `CHECK0` |
| `QUEUED` | no confirmation after `CHECK0` | `SENT` | move on to checking; still shown Queued until confirmed transmitted |
| `SENT`, `CHECKING`, `WAITING`, `HELD` | a piece confirmed transmitted, and now every piece is | same | persist the confirmation; show the state's own label from now on |
| `SENT`, `CHECKING`, `WAITING`, `HELD` | announcement from pinned D, confirmed epoch, lists a piece's prefix | same, or `STORED` when every piece is held | record (D, epoch, attempt) for the piece; learn the path from the via path |
| `SENT` | `CHECK0` expires, path to a pinned depot known | `CHECKING` | check the newest 8 hashes of the pieces not yet held |
| `SENT` | `CHECK0` expires, no path | `WAITING` | |
| `WAITING` | path to a pinned depot learned (an announcement heard at any hop) | `CHECKING` | check after a jitter of 0 to 25% of `REQ_WAIT`, and no sooner than the backoff allows |
| `WAITING` | a path to a pinned depot still held from an earlier announcement and not yet stale | `CHECKING` | check along it; a learned path is a candidate until a reply comes back along it |
| `WAITING` | companion connects or reboots, and `ZERO_HOP_GAP` since the last zero-hop send | `WAITING` | resend zero-hop, reusing the newest attempt value already sent; a depot in earshot stores it and announces |
| `WAITING` | `NO_DEPOT_WAIT` expires | `HELD` | |
| `CHECKING` | status code 0, piece held | `CHECKING` or `STORED` | record (D, epoch, attempt) |
| `CHECKING` | status code 0, piece not held, fewer than 2 resends to D confirmed sent | `CHECKING` | resend the piece along the path with a new attempt value; next check after `DEPOSIT_WAIT`, doubled per resend, at most `CHECK_MAX` |
| `CHECKING` | piece still not held after 2 resends to D confirmed sent, or status code 3 | `CHECKING` or `HELD` | mark D faulty for this channel and show "Depot D is not storing"; stop resending to D; carry on with other pinned depots, else `HELD` |
| `SENT`, `CHECKING`, `WAITING`, `HELD` | ESP-NOW session with pinned D ([wire format](wire-format.md#member-to-depot)) | same, or `STORED` when every piece is held | check, then put each piece D lacks, using the newest attempt value already sent; a held bit records (D, epoch, attempt). The put is the resend: no new attempt value, not counted towards the two resends, and a not-held answer sends nothing on LoRa. Code 3 marks D faulty as below |
| `CHECKING` | no answer after `REQ_WAIT` | `CHECKING` | back off: `CHECK0` doubling to `CHECK_MAX`, with jitter; the backoff is kept through `WAITING` and reset only by an answer |
| `CHECKING` | status code 1 answering this sender's tag, naming an epoch of D never confirmed | `CHECKING` | confirm the epoch, as member sync does, and check again; report it to member sync, which keeps the one record of confirmed epochs |
| `CHECKING` | `PATH_STALE` reached on every known path | `WAITING` | start `NO_DEPOT_WAIT`, unless one is already running since the last answer from a depot |
| `CHECKING` | attempt values for a piece used up, or validity window ended, or `KEEP_MAX` | `HELD` | |
| `HELD` | path to a pinned depot learned, inside the validity window and before `KEEP_MAX` | `CHECKING` | as from `WAITING`; a message held with no attempt value left, or no resend that fits the path, keeps its backoff when an answer returns it to `HELD`, so it checks at most once per `CHECK_MAX` |
| `HELD` | user taps "Try again" | `WAITING` | one zero-hop resend reusing an attempt value; restart `NO_DEPOT_WAIT` |
| any but `STORED` | user discards the message | (removed) | drop the copy and its record; shown Discarded. Never automatic |
| `STORED` | another pinned depot confirms a piece | `STORED` | add (D', epoch, attempt) |
| `STORED` | a recorded depot confirms a new epoch, or an invite update drops it | `STORED` or `CHECKING` | drop those records; if any piece not marked evicted is left unheld, `CHECKING`, re-supplying by resending attempt values already used (they are new to the new store); a piece marked evicted is never re-supplied |
| `STORED` | announcement from a recorded depot D, in its recorded epoch, with an oldest held age less than the message's age | `STORED` | check D for the recorded attempt hash of each piece it holds, at most once per D per `CHECK_MAX`, batched with other messages' hashes |
| `STORED` | status code 0 from a recorded depot D, in its recorded epoch, recorded attempt hash not held | `STORED` | mark the piece evicted at D; never resend or re-supply it, to D or any depot |
| `STORED` | every recorded depot has marked every piece it held evicted, or `KEEP_MAX` | `RETIRED` | drop the copy; shown Expired if the evictions came first |

**Release needs a check.** Oldest held age excludes time a depot was powered off, so it can report a held packet as younger than it is. It only prompts a check; a copy is dropped only when each recorded depot has answered a check, in the same confirmed epoch, that it no longer holds the piece. A release check names the attempt hash D was recorded holding, not the newest attempts sent, since D may hold an older attempt than any checked elsewhere. A depot evicts oldest first and never deletes otherwise, so "not held" in the recorded epoch means evicted.

**A message is flooded once.** Every later send goes along a path to a pinned depot, or zero-hop. Nothing in this machine floods again, not even after a restart: if power is lost after the message's record is durable but before the flood goes out, the first check finds it not held and resends it along a path.

**Scope.** When the invite names a region, the flood is scoped with its transport codes ([wire format](wire-format.md#raw-packet-as-sent)); otherwise it is unscoped.

**Validity window.** Judged by the wall clock. A radio with no wall clock treats the window as advisory; the app sets the radio's clock from the phone. `KEEP_MAX` counts the larger of the wall-clock age and the running time since the outbox last started.

"Confirmed sent" for a resend along a path means the app heard the first hop pass it on. A resend the radio never transmitted does not count against a depot.

### Restart and persistence

The outbox persists records, never timers ([core interface](core-interface.md#rules)), and keeps its retry bounds across restarts:

- **Sender stream.** The stream, with its next sequence, is made durable before any transmit that uses that sequence, so no sequence is sent twice.
- **Attempt values.** Each message record carries the attempt values sent per piece, and each new value is written to it before it is transmitted: one durable write per retry, which is rare and only along a path. Checks name only values sent and persisted. After a restart the next new value is the last persisted plus one, so no value is ever sent twice as new.
- **Confirmed transmitted.** Written to the record once, when the message is first confirmed transmitted. A restored message without it, flooded or not, is shown Queued until a confirmation arrives.
- **Confirmed resends.** The count of confirmed resends per piece per depot is in the record, written when it changes (at most twice per depot), so the two-resend rule survives a restart. The "Depot D is not storing" mark is not persisted; it is set again at the next check, and cleared when D confirms a new epoch.
- **Invite and epochs.** The outbox restarts under the invite now held (pinned depots, window, region) and the epochs member sync has confirmed, which member sync persists. Custody recorded at a depot that is no longer pinned is dropped at restart and on every invite change. Custody in an epoch that is not the depot's newest is dropped at restart and when the new epoch is confirmed. Either way the piece is supplied again.
- **Discard.** If power is lost before the deleted record is durable, the message returns after the restart; the app discards it again.

The member sync machine below feeds this one: lists and statuses carry the depot's epoch, so a sender learns of a wiped depot at its next sync even if it never hears an announcement.

## 2. Member sync (per member, per pinned depot)

Keeps a member up to date with one depot. Per depot it holds: confirmed epochs (current and all earlier), last accepted send counter, the largest depot time learned ([wire format](wire-format.md#request-freshness)), list cursor, history floor (the lowest arrival index listed in the confirmed epoch, for older history over [ESP-NOW](wire-format.md#member-to-depot); reset with the cursor), known paths with their age, "last checked at", and a faulty flag.

### States

| State | Meaning |
|---|---|
| `UNKNOWN` | never heard from this depot; no path |
| `IDLE` | up to date as of "last checked at" |
| `RECONNECTING` | companion just connected; listening for an announcement |
| `LISTING` | list requested, collecting entries |
| `FETCHING` | gets in flight |
| `PUSHING` | a push batch is arriving |
| `BACKOFF` | waiting after a failure or an over-limit status |

### Transitions

| From | Event | To | Action |
|---|---|---|---|
| any | announcement from an epoch not yet confirmed | `LISTING` | at most once per depot per 10 minutes: list with a fresh tag; change nothing until the reply |
| any | MACed list or status, answering this member's tag, or an ESP-NOW summary, with a new epoch never seen before for D | `LISTING` | confirm the epoch; reset the cursor to 0; tell the outbox |
| any | reply with an epoch confirmed earlier and since replaced | same | ignore; never go back |
| any | announcement in the current confirmed epoch whose MAC verifies, a status answering this member's tag, or an ESP-NOW summary | same | keep the larger of its depot time and the one held; on confirming a new epoch, take the reply's depot time instead; stamp 0 once the value is over 2 h old by the local clock |
| `UNKNOWN` | accepted announcement from D | `IDLE` | store the path from its via path |
| `IDLE` | companion connects or reboots | `RECONNECTING` | start `RECONNECT_WAIT` |
| `RECONNECTING` | announcement whose newest index equals the cursor | `IDLE` | up to date; no list sent |
| `RECONNECTING` | announcement with newest index above the cursor, or `RECONNECT_WAIT` expires | `LISTING` | |
| `IDLE` | announcement with newest index above the cursor | `LISTING` | |
| `IDLE` | announcement lists a prefix the member lacks and cannot explain as an attempt of a piece it holds | `FETCHING` | after `FETCH_BACKOFF` |
| `IDLE` | sequence gap within 32 in a stream | `LISTING` | |
| `IDLE` | 30 min connected with no announcement from D | `LISTING` | |
| `LISTING` | cursor is 0 (late joiner, storage cleared, or a new epoch) | `LISTING` | list only the newest `CATCHUP_LORA`: from `max(first index, newest index - 63)`, with `since` rounded down to 16 as the wire requires, fetching only entries in that window not already held; a lost page is asked for again from where the catch-up left off, never widening the window; older history only when the user asks, or over [ESP-NOW](wire-format.md#member-to-depot) at a depot |
| `LISTING` | cursor is 0 and the newest index is unknown (epoch confirmed from a code 1 status) | `IDLE` | wait at most 30 minutes for an announcement in the epoch, then catch up as a late joiner; not shown as checked |
| `IDLE` | 30 minutes waiting for that announcement with none heard | `LISTING` | scan by lists from the epoch's first index (statuses carry no newest index); fetch only the newest `CATCHUP_LORA` of what it lacks, by the highest index listed, with normal backoff and caps; a lost page resumes from the cursor |
| `LISTING` | list reply | `LISTING`, `FETCHING` or `IDLE` | advance cursor to `through`; more flag: list again; unknown prefixes: fetch |
| `FETCHING` | more than 8 packets lacking | `PUSHING` | send a push op instead of gets |
| `PUSHING` | code 0 status with n 0 to the push (nothing after `since`, or a depot without RaptorQ) | `BACKOFF` | then get the lacking packets; the push was answered, so the path is confirmed, not struck |
| `FETCHING` | `FETCH_BACKOFF` expires, packet not overheard | `FETCHING` | get, up to 16 prefixes |
| `FETCHING` | replay or overheard packet | `FETCHING` or `IDLE` | verify and store; done when nothing lacks |
| `PUSHING` | batch heard (own or another member's) | `PUSHING` | fill held source symbols; send need after random 2 to 10 s unless a need that serves it is heard: an empty bitmap with a count at least its own, or a bitmap naming every source symbol it misses ([wire format](wire-format.md#order-and-feedback)) |
| `PUSHING` | decoded, or 3 rounds done | `IDLE` or `FETCHING` | verify each packet; get what is still missing |
| any request state | no answer after `REQ_WAIT` | `BACKOFF` | count towards `PATH_STALE` |
| any request state | status code 1 (stale) | same | resend once with a fresh tag, stamped with the status's depot time |
| any request state | status code 2 (over limit) | `BACKOFF` | |
| `BACKOFF` | 2 min doubling to 30 min, with jitter | previous | |

**Verify** means: the content hash is one the member lacks (for a replay, one it asked for), the trailer verifies under K_depot, and the inner tag verifies. The outer MAC is not a test: the member computes it from K when it needs the MeshCore packet. An overheard copy with wrong MAC bytes is therefore as good as the genuine one, and names the same packet.

The app shows, per channel, "checked with depot at hh:mm" from the newest `IDLE` entry, and "not checked since ..." when no depot has answered since the companion connected.

### Display rules

- Per stream, messages appear in sequence order from 0. A missing one shows as a gap marker; a late arrival is inserted in place. Later messages are never held back.
- Pieces of one long message are collected under one entry; the message appears once decoded and its digest checks.
- Across senders, order by sender timestamp when it is within 10 minutes of when the member first received the message, otherwise by receive time.
- A conflict (same slot, different digest) shows both messages side by side, flagged.
- A gap shows as "expired", never as hidden, once every pinned depot has listed its whole store in its confirmed epoch, the member holds every packet listed, and the gap is older than the oldest of those packets. Oldest held age alone never marks a gap expired: it undercounts time a depot was powered off. A whole-store list is more than a LoRa catch-up pulls, so in practice the label appears after a user-requested or ESP-NOW full sync.
- Older history not pulled at catch-up shows as "earlier messages on the depot", fetchable on request.

## 3. Depot (per channel)

### Store

Format, recovery, eviction and what persists: [depot store](depot-store.md).

| State | Meaning |
|---|---|
| `UNPROVISIONED` | ignores the channel |
| `RUNNING(E)` | storing in epoch E |
| `FULL(E)` | storing, evicting oldest first; oldest held age shrinks accordingly |
| `STUCK(E)` | cannot store (full and cannot evict, storage fault); answers checks with status code 3 |

| From | Event | To | Action |
|---|---|---|---|
| `UNPROVISIONED` | provisioned | `RUNNING(E)` | new random epoch E; counters and running time 0 |
| any | store lost or unreadable at boot, including a lost head segment ([depot store](depot-store.md#losing-the-head)) | `RUNNING(E')` | new random epoch; never reuse E; counters restart |
| `RUNNING` | storage over 95%: the first eviction ([depot store](depot-store.md#eviction)) | `FULL` | |
| `RUNNING`, `FULL` | write fails | `STUCK` | |
| `STUCK` | every 10 minutes, [recovery](depot-store.md#recovery) succeeds | `RUNNING` or `FULL`, same epoch if the log is intact, else `RUNNING(E')` | recovery writes nothing until it must |
| `RUNNING`, `FULL` | `GRP_DATA` heard, provisioned channel hash, length valid, trailer verifies, [content hash](wire-format.md#4-packet-identity) not held | same | **append the canonical form, flush to storage, then queue the prefix** with its arrival path |
| any | trailer fails, or content hash held, whatever the MAC bytes or the path | same | ignore: nothing stored, nothing queued, no path added |
| any | running time reaches the time ceiling | same | raise it by `TIME_RESERVE`, durably, before using any later time; hold the clock until then |
| any | start | same | running time resumes at the highest time ceiling plus `START_SKIP`: the restart point ([wire format](wire-format.md#request-freshness)) |

Write, sync, then announce: a prefix is never announced before the packet is durable.

**One record per content.** A depot cannot check the outer MAC, so it never looks at it: it zeroes the MAC field before it hashes, stores, replays or encodes a packet. Copies of one packet with different MAC bytes are one packet, and only the first to arrive does anything. So an outsider altering MAC bytes can neither add to the store nor keep a genuine packet out of it, and a prefix a depot announces always stands for content a member can fetch and use.

### Announcer

| State | Event | Action |
|---|---|---|
| `QUIET` | prefix queued | start `HOLD` -> `HOLDING` |
| `HOLDING` | `HOLD` expires | send one announcement zero-hop and one along the reverse of each queued prefix's arrival path, merging paths that share a chain; each carries up to 16 queued prefixes in arrival order; requeue each prefix once for a second announcement at least `ANN_GAP` later -> `QUIET` or `HOLDING` |
| `QUIET` | `IDLE_ANN` | announcement zero-hop and along each provisioned area path, listing the newest prefixes in arrival order (no peer suppression in v1, ADR 0032) |

Every depot announces on its own timers, whatever other depots of the channel announce: a depot holds only its own link keys, so it cannot authenticate a peer's announcement. A packet obtained by depot sync is never queued as new; one a member puts over ESP-NOW is, with an empty arrival path, so it is announced zero-hop ([ESP-NOW sync](wire-format.md#10-esp-now-sync)). A queued prefix whose packet is evicted before it is announced is dropped from the queue.

**Where announcements go.** Zero-hop, along provisioned area paths, and along the reversed arrival paths of the prefixes being announced; nothing else, and never flooded. Paths are not remembered beyond the queue: reply paths are not used for announcements. A member who missed a flood that arrived along another path learns of it from an idle announcement, an overheard one, or its own list after 30 minutes without an announcement.

### Requests

| Event | Action |
|---|---|
| request, MAC fails | ignore |
| tag in the replay cache | ignore |
| wrong epoch, whatever its time stamp | not answered; status code 1, naming the current epoch, from the stale allowance only (1 per path per 10 min, 6 per hour) |
| time stamp more than 60 s ahead | ignore |
| time stamp other than 0 and over 24 h old | ignore |
| at or after the restart point, from 2 h old to 60 s ahead, replay cache full | ignore; not cached |
| at or after the restart point, from 2 h old to 60 s ahead | cache the tag (not for a code 3 answer), then answer as below |
| 0, 2 to 24 h old, or before the restart point | not answered; status code 1, from the stale allowance only |
| over a reply limit | status code 2, at most once per path per 10 min and 20 per hour in total |
| list | list reply |
| get | replays for held prefixes; status if any not held |
| check | status with the bitmap; code 3 when `STUCK` |
| push | batch and symbols per the [wire format](wire-format.md#6-area-push); a depot without RaptorQ answers a code 0 status with n 0 |
| need | more repair symbols, at most 3 rounds per batch |

### Transmit order

When several packets wait for the radio: statuses and lists, then announcements, then replays and push batch packets, then push symbols. A batch packet therefore always goes before its symbols. The firmware's airtime factor stays at its default. Reply limits exist to bound abuse, not airtime ([wire format](wire-format.md#reply-limits)); how much a depot transmits at an event is planning information in [airtime](airtime.md).
