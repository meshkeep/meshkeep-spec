# State machines

Where the delivery guarantee ([ADR 0017](adr/0017-delivery-guarantee-v2.md)) actually lives. Three machines: the sender's outbox, a member's sync with each depot, and the depot. Packets are in the [wire format](wire-format.md); costs in [airtime](airtime.md). Every timer value is **Proposed** and needs a host simulation with lossy links before it is fixed.

Notation: `->` is a transition. "Jitter" means a uniformly random extra of 0 to 25% of the timer.

## Shared timers

| Name | Value | Used by |
|---|---|---|
| `HOLD` | 20 s | depot: wait after a new arrival before announcing |
| `ANN_GAP` | 60 s | depot: minimum gap between two announcements carrying the same prefix |
| `CHECK0` | 180 s | outbox: first check after sending; must exceed `HOLD + 2 ANN_GAP` (140 s) |
| `CHECK_MAX` | 60 min | outbox: backoff ceiling |
| `DEPOSIT_WAIT` | 60 s | outbox: from a resend along a path to the next check |
| `REQ_WAIT` | 30 s | member: from a request to giving up on its replies |
| `FETCH_BACKOFF` | 2 to 10 s, random | member: wait before a get, cancelled if the packet is overheard |
| `IDLE_ANN` | 30 min | depot: idle zero-hop announcement |
| `AREA_TTL` | 6 h | depot: how long a reply or arrival path counts as an area with members |
| `PATH_STALE` | 3 unanswered requests | member: path to a depot is dropped |
| `TAG_MEMORY` | 2 h | depot: request tags remembered |
| `KEEP_MIN`, `KEEP_MAX` | 7 days, 30 days | outbox: how long a Stored message's copy is kept |

## 1. Outbox (sender, per message)

Runs in the app on a stock companion while it is connected, and on the radio with Meshkeep firmware. The outbox survives restarts.

### States

| State | Shown as | Meaning |
|---|---|---|
| `QUEUED` | Queued | in the outbox, not yet transmitted, or held over the event budget |
| `SENT` | Sent | transmitted once as a flood |
| `NO_PATH` | Waiting for a depot | no depot has confirmed it and no path to a pinned depot is known |
| `CHECKING` | Sent | a path is known; asking a depot along it |
| `STORED` | Stored (n) | held by n pinned depots, each recorded as (depot, epoch) |
| `KEPT` | Stored (n) | as `STORED`, past the point the sender would normally care; copy still kept |
| `RETIRED` | Stored, or Expired | copy dropped; nothing left to do |

There is no failed state. A message that cannot be stored stays in `NO_PATH` or `CHECKING`, visible, until the user deletes it. That is what keeps loss from being silent.

### Sent means transmitted

On a stock companion `CMD_SEND_RAW_PACKET` only says the radio accepted the packet; the dispatcher may still delay it. The app moves to `SENT` when it hears its own packet repeated (same hash in the receive log, path length at least 1) or when any depot lists it. With Meshkeep firmware the radio reports transmission directly.

### Transitions

| From | Event | To | Action |
|---|---|---|---|
| (new) | user sends | `QUEUED` | assign epoch and sequence; build attempt 0 |
| `QUEUED` | within budget and window | `QUEUED` | flood attempt 0 once |
| `QUEUED` | own flood heard repeated | `SENT` | start `CHECK0` |
| `QUEUED` | no echo after `CHECK0` | `SENT` | assume sent; the check will tell |
| `SENT` | announcement from pinned D lists the prefix | `STORED` | record (D, epoch); learn the path from the via path |
| `SENT` | `CHECK0` expires, path to a pinned depot known | `CHECKING` | send a check with the hashes of every attempt sent |
| `SENT` | `CHECK0` expires, no path | `NO_PATH` | |
| `NO_PATH` | path to a pinned depot learned (any announcement, any status) | `CHECKING` | check at once, with jitter |
| `NO_PATH` | companion connects or reboots | `NO_PATH` | send the next attempt zero-hop once; a depot in earshot stores it and announces |
| `CHECKING` | status: held | `STORED` | record (D, epoch) |
| `CHECKING` | status: not held | `CHECKING` | resend as attempt n+1 along the path; check again after `DEPOSIT_WAIT` |
| `CHECKING` | no answer after `REQ_WAIT` | `CHECKING` | back off: `CHECK0` doubling to `CHECK_MAX`, with jitter |
| `CHECKING` | `PATH_STALE` reached on every known path | `NO_PATH` | |
| `CHECKING` | attempt 15 sent and not held | `CHECKING` | no more resends; keep checking at `CHECK_MAX` in case it arrives another way |
| `STORED` | another pinned depot lists or confirms it | `STORED` | add (D', epoch) |
| `STORED` | a depot it was recorded with shows a new epoch | `STORED` or `CHECKING` | drop that record; if none left, `CHECKING` |
| `STORED` | invite update drops a depot it was recorded with | `STORED` or `CHECKING` | as above |
| `STORED` | `KEEP_MIN` passes | `KEPT` | |
| `KEPT` | every recorded depot's oldest held age exceeds the message's age, or `KEEP_MAX` | `RETIRED` | drop the copy |
| `KEPT` | as `STORED`, epoch change or depot dropped | `CHECKING` | |

**A message is flooded once.** Every later attempt goes along a path to a pinned depot, or zero-hop. Nothing in this machine floods again.

The member sync machine below feeds this one: every list or status from a depot carries its epoch, so a sender learns of a wiped depot at its next sync even if it never hears an announcement.

## 2. Member sync (per member, per pinned depot)

Keeps a member up to date with one depot. Per depot it holds: last accepted (epoch, send counter), list cursor, known paths with their age, and "last checked at".

### States

| State | Meaning |
|---|---|
| `UNKNOWN` | never heard from this depot; no path |
| `IDLE` | up to date as of "last checked at" |
| `LISTING` | list requested, collecting entries |
| `FETCHING` | gets in flight |
| `PUSHING` | a push batch is arriving |
| `BACKOFF` | waiting after a failure or an over-limit status |

### Transitions

| From | Event | To | Action |
|---|---|---|---|
| any | announcement or status with a new epoch | `LISTING` | reset cursor to 0; tell the outbox |
| `UNKNOWN` | any announcement or status from D | `IDLE` | store the path |
| `IDLE` | companion connects or reboots | `LISTING` | **always**, before the channel shows as up to date |
| `IDLE` | announcement with newest index above the cursor | `LISTING` | |
| `IDLE` | announcement lists a prefix the member lacks and cannot explain as an attempt it holds | `FETCHING` | after `FETCH_BACKOFF` |
| `IDLE` | sequence gap within 32 in a stream | `LISTING` | |
| `IDLE` | 30 min connected with no announcement from D | `LISTING` | |
| `LISTING` | list reply | `LISTING`, `FETCHING` or `IDLE` | advance cursor to `through`; more flag: list again; unknown prefixes: fetch |
| `FETCHING` | more than 8 packets lacking | `PUSHING` | send a push op instead of gets |
| `FETCHING` | `FETCH_BACKOFF` expires, packet not overheard | `FETCHING` | get, up to 16 prefixes |
| `FETCHING` | replay or overheard packet | `FETCHING` or `IDLE` | verify and store; done when nothing lacks |
| `PUSHING` | batch heard (own or another member's) | `PUSHING` | fill held source symbols; send need after random 2 to 10 s unless a need at least as large is heard |
| `PUSHING` | decoded, or 3 rounds done | `IDLE` or `FETCHING` | verify each packet; get what is still missing |
| any request state | no answer after `REQ_WAIT` | `BACKOFF` | count towards `PATH_STALE` |
| any request state | status code 1 (stale) | same | refresh counter and epoch, resend once |
| any request state | status code 2 (over limit) | `BACKOFF` | |
| `BACKOFF` | 2 min doubling to 30 min, with jitter | previous | |

The app shows, per channel, "checked with depot at hh:mm" from the newest `IDLE` entry, and "not checked since ..." when no depot has answered since the companion connected.

### Display rules

- Per stream, messages appear in sequence order. A missing one shows as a gap marker; a late arrival is inserted in place. Later messages are never held back.
- Across senders, order by sender timestamp when it is within 10 minutes of when the member first received the message, otherwise by receive time.
- A conflict (same slot, different tag) shows both messages side by side, flagged.
- A gap whose depots report an oldest held age newer than the gap shows as "expired", never as hidden.

## 3. Depot (per channel)

### Store

| State | Meaning |
|---|---|
| `UNPROVISIONED` | ignores the channel |
| `RUNNING(E)` | storing in epoch E |
| `FULL(E)` | storing, evicting oldest first; oldest held age shrinks accordingly |

| From | Event | To | Action |
|---|---|---|---|
| `UNPROVISIONED` | provisioned | `RUNNING(E)` | new random epoch E; counters 0 |
| `RUNNING`, `FULL` | store lost or unreadable at boot | `RUNNING(E')` | new random epoch; never reuse E |
| `RUNNING` | storage over 95% | `FULL` | |
| `RUNNING`, `FULL` | `GRP_DATA` heard, provisioned channel hash, length valid, trailer verifies, hash not held | same | **append, flush to storage, then queue the prefix**; record the arrival path as an area |
| any | trailer fails, or hash held | same | ignore |

Write, sync, then announce: a prefix is never announced before the packet is durable.

### Announcer

| State | Event | Action |
|---|---|---|
| `QUIET` | prefix queued | start `HOLD` -> `HOLDING` |
| `HOLDING` | `HOLD` expires, budget allows | send one announcement zero-hop and one along each area path whose arrival brought a queued prefix, merging paths that share a chain; each carries up to 16 queued prefixes, oldest first; requeue each prefix once for a second announcement at least `ANN_GAP` later -> `QUIET` or `HOLDING` |
| `QUIET` | `IDLE_ANN` | zero-hop announcement with the newest prefixes, unless suppressed |
| any | budget exhausted | defer; prefixes wait |

**One depot per area.** A depot that heard another pinned depot of the same channel announce zero-hop within the last 10 minutes with a lower depot ID skips its idle and zero-hop announcements, unless it holds prefixes the other did not list. A packet obtained by depot sync is never queued as new.

**Areas with members.** Each arrival path and each reply path is remembered for `AREA_TTL`. Area announcements go only to remembered areas.

### Requests

| Event | Action |
|---|---|
| request, MAC fails | ignore |
| tag seen within `TAG_MEMORY` | ignore |
| wrong epoch or seen counter older than 2 h | status code 1, within limits |
| over a reply limit or the budget | status code 2, at most once per path per 10 min |
| list | list reply |
| get | replays for held prefixes; status if any not held |
| check | status with the bitmap |
| push | batch and symbols per the [wire format](wire-format.md#6-area-push) |
| need | more repair symbols, at most 3 rounds per batch |

### Budget

Rolling one-hour count of the depot's own transmissions, stop at 8% (288 s). Priority when short: statuses and checks, then announcements, then replays, then push symbols.
