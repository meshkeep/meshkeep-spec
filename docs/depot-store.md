# Depot store

How a depot keeps packets so that the host depot and the firmware depots run one implementation over one format. The core owns the format and every decision in this document; a platform supplies only a block device ([platform interface](#platform-interface)). Behaviour around the store is in [state machines](state-machines.md#store); what the store reports on air is in [wire format](wire-format.md#announce-link-kind-1). Values marked **Proposed** are settled by the [bench tests](#bench-tests) below, per [ADR 0026](adr/0026-accept-with-open-parameters.md).

Integers are little-endian. CRC-32 is the IEEE 802.3 polynomial as zlib computes it.

## Requirements

1. **Power loss at any instant.** No append, erase or checkpoint leaves the store in a state recovery cannot classify.
2. **Not held means evicted.** A depot answers "not held" for a packet in its current epoch only if eviction removed it ([state machines](state-machines.md#transitions), release needs a check). Any other loss of a stored packet, including loss of the whole head segment, starts a new store epoch, so senders re-supply instead of retiring.
3. **Durable before used.** A packet's record is synced before its prefix is queued; a send counter value is covered by a durable ceiling before it is transmitted ([core interface](core-interface.md#failed-writes)).
4. **Flash wear and restarts.** Writes spread over the whole device and nothing is rewritten in place. A start costs a bounded, small amount of log space ([starting](#starting)), so a restart loop evicts packets only slowly, never a segment per start.

## Layout

The store is one log shared by every channel the depot serves. The device is divided into equal **segments**, one per block of the [platform interface](#platform-interface). A segment is written from its start, record after record, and is erased only as a whole. Segments carry a sequence number; the live log is the run of segments from the **tail** (oldest) to the **head** (newest).

One shared log, not one per channel: there is one write head, wear is even, and space goes to channels in arrival order without a quota per channel. Each record names its channel by slot and epoch.

**Program units.** The device reports a program unit (`prog_size`). Every record starts on a program unit boundary and is padded to a whole number of them. A program unit that holds a durable record is never programmed again. Padding bytes are not significant; writers leave them as 0xFF.

**Appends.** One append writes exactly one record with a single `prog` and then a `sync`, so the only record a power cut can tear is the one in flight. A record is at most `MAX_APPEND` bytes (**Proposed** 1024, rounded up to the program unit), so a torn append touches only the `MAX_APPEND` bytes from where it started. One record per append also keeps recovery exact where a card may write the sectors of one `prog` out of order.

### Segment header

At offset 0 of every segment, padded to the program unit.

| Offset | Bytes | Field | Notes |
|---|---|---|---|
| 0 | 4 | magic | `MKST` |
| 4 | 1 | format version | 1 |
| 5 | 1 | log2 block size | must match the device |
| 6 | 1 | log2 program unit | must match the device |
| 7 | 1 | reserved | 0 |
| 8 | 4 | store ID | random, chosen when the log is created |
| 12 | 4 | sequence | one more than the previous segment's; the first segment of a log is 1, or one more than any sequence found on the device |
| 16 | 4 | CRC-32 | of bytes 0-15 |

A header is valid when its magic, version, geometry and CRC check. A segment counts as part of the log only once its header and its first record, a checkpoint, are both valid.

### Records

Every record has this frame:

| Offset | Bytes | Field |
|---|---|---|
| 0 | 2 | length L: bytes 0 to the end of the CRC, without padding |
| 2 | 1 | kind: 1 packet, 2 checkpoint, 3 successor mark |
| 3 | L - 7 | body, by kind |
| L - 4 | 4 | CRC-32 of store ID (4), segment sequence (4) and bytes 0 to L - 5 |

Binding the CRC to the store ID and sequence means data left from an earlier use of a segment never validates, so the core never needs to know what an erased block reads as.

**Packet (kind 1).**

| Offset | Bytes | Field | Notes |
|---|---|---|---|
| 3 | 1 | channel slot | assigned at provisioning ([below](#what-persists-and-where)) |
| 4 | 2 | store epoch | the channel's epoch when stored |
| 6 | 4 | arrival index | per channel and epoch, from 1 ([wire format](wire-format.md#depot-identity-and-the-store-epoch)) |
| 10 | 4 | running time at arrival | seconds; for a packet from depot sync, now minus the peer's age for it, at least 0 ([ESP-NOW sync](wire-format.md#depot-to-depot)) |
| 14 | 8 | content hash | `SHA-256(0x06 \|\| payload)[0..8]` over the payload as stored ([wire format](wire-format.md#4-packet-identity)) |
| 22 | 1 | arrival path_len | MeshCore encoding; 0x00 for zero-hop or a packet from ESP-NOW (depot sync or a member's put) |
| 23 | P | arrival path | |
| 23 + P | L - 27 - P | payload | the `GRP_DATA` payload in canonical form: as heard, with the MAC field (bytes 1-2) set to zero |

Size `27 + P + payload`: 180 bytes for the largest v1 payload (147 bytes) with a 3-hop path of 2-byte hashes.

**Checkpoint (kind 2).**

| Offset | Bytes | Field | Notes |
|---|---|---|---|
| 3 | 1 | n | channels that follow |
| 4 | 4 | running time | seconds |
| 8 | 4 | time ceiling | seconds of running time; the depot's clock never passes it ([request freshness](wire-format.md#request-freshness)) |
| 12 | 4 | tail sequence | oldest segment in the live log when written |
| 16 | 4 | gap from | first checkpoint of a segment: offset just past the last valid record of the previous segment, 0 in a log's first segment. Resume checkpoint: offset just past the last valid record before it in this segment. Otherwise 0 |
| 20 | 11n | channels | per channel: slot (1), epoch (2), newest arrival index (4), send counter ceiling (4) |

Size `24 + 11n`. A depot serves at most 9 channels (**Proposed**), so a checkpoint is at most 123 bytes; provisioning a 10th is refused. A checkpoint is appended as the first record of every segment, as the first record after each start ([resume](#starting)), whenever a send counter or running time reaches its ceiling, and whenever a channel is provisioned or removed.

**Successor mark (kind 3).** The last `MARK` bytes of every segment (16 bytes rounded up to the program unit) are the mark slot. Nothing else is written there, records end before it, and the only record it may hold is the segment's successor mark.

| Offset | Bytes | Field | Notes |
|---|---|---|---|
| 3 | 4 | successor sequence | this segment's sequence plus 1 |
| 7 | 4 | successor block | the block that holds it |

Size 15. Its CRC binds it to this segment's store ID and sequence, like any record. A mark says the next segment was opened, so its loss can be seen from outside it ([losing the head](#losing-the-head)).

## Writing

**Append.** Program the record at the next free offset of the head, then `sync`. Only then is its arrival index used and its prefix queued for announcement.

**New segment.** When an append does not fit in the head before its mark slot, the depot takes the next free block in ring order, erases it, writes a header with the next sequence and a checkpoint, and syncs. It then writes the successor mark in the old head's mark slot and syncs again. Only then is anything in the new segment relied on: the append goes there, and its checkpoint counts as a durable ceiling copy. The rest of the old head is left unwritten.

**Marked predecessor.** The segment before the head always carries a valid successor mark before anything in the head is relied on. If a mark cannot be written (its program fails, or at a start its slot is neither a valid mark nor blank), the depot opens one more segment at once, so the new head's predecessor carries the mark instead. A start whose head's predecessor has a blank mark slot (power was cut between opening the head and marking) writes that mark first, as part of its first write ([starting](#starting)). The erase happens on demand: typically about 45 ms for a 4 KB NOR block and up to about 400 ms, well inside `HOLD`.

**Send counter.** Per channel, the send counter ceiling is a high-water mark kept ahead of use: no value above the newest durable ceiling is ever transmitted. A **raise** moves the ceiling up by exactly `SEND_RESERVE` (**Proposed** 256) and is written as two checkpoints carrying the new ceiling, appended and synced one after the other. Values above the old ceiling are sent only once both are durable, so the newest ceiling survives the loss of any one record. The depot raises when the counter reaches the ceiling, and once at each start before its first transmit ([starting](#starting)).

On microSD, where a card may lose a run of trailing synced records ([residual](#recovery)), each raise is also written, before the two checkpoints, to the platform-held keyed ceiling record behind `mk_ceiling_ops` ([what persists and where](#what-persists-and-where)). Recovery takes the larger ceiling. This is one small record write per `SEND_RESERVE` values and per transmitting start.

**Time ceiling.** Running time has one ceiling per depot, raised the same way: by exactly `TIME_RESERVE` (**Proposed** 30 minutes), as two checkpoints, and on microSD first in the platform's ceiling record. No running time above the newest durable ceiling is reported, compared against a request or used as a clock value: when running time reaches the ceiling the clock holds until the raise is durable. A start raises once before it first reports a time or answers a request, from its restart point (the highest ceiling found plus `START_SKIP`, 2 minutes). A counter raise and a time raise due together share their two checkpoints.

**Write failures.** A failed program or erase retires that block until the next start, and a failed `sync` after an append retires the head the same way; either way the depot repeats the append once in a fresh segment. If the repeated append fails too, or fewer than `RESERVE + 2` usable blocks remain, the channel stores move to `STUCK`. A failed `sync` while opening a segment leaves that block free: its header may still reach the medium and supersede the head, so the old head takes no more writes, the next write opens that sequence again in the same block, and no sequence is ever written to two blocks. In `STUCK` the depot reruns [recovery](#recovery) every 10 minutes; as at a start, recovery writes nothing until it must ([starting](#starting)), so retries cost no log space. If recovery succeeds the store carries on, in the same epochs if the log is intact, otherwise in new ones. A failed read is retried once; a read that fails twice moves the store to `STUCK`. A failed read never yields "not held": the request it served is dropped.

## Eviction

The eviction unit is the segment. `RESERVE` blocks (**Proposed**: 5% of the blocks, at least 2) stay out of the live log, as room for retired blocks. When opening a new segment would leave fewer free, the depot first evicts the tail segment: every record in it, of every channel, stops being held, and the tail sequence advances. The block keeps its old contents until it is erased for reuse; the tail sequence in later checkpoints marks it as evicted.

This is the 95% of the [store machine](state-machines.md#store): a channel's store is `FULL` from the first eviction of one of its records in its epoch and stays `FULL`, since the log never shrinks except by eviction. An eviction that takes only other channels' records leaves it as it was; recovery sees `FULL` as fewer records held than arrival indices assigned. Nothing else deletes a record, so held arrival indices of a channel are always one contiguous run, oldest to newest.

What the announcement reports follows directly:

| Field | Maintained as |
|---|---|
| held | count of the channel's records in the live log |
| oldest held age | running time now minus the arrival running time of the channel's oldest held record, in 10-minute units |
| newest index | last arrival index assigned in the epoch; eviction never lowers it |
| fingerprint | XOR of hash prefixes, updated on each append and, for each evicted record, by reading its hash from the segment before it is released |

Records of a removed channel, or of a channel's earlier epoch, are dead: they are skipped at recovery, count as used space and leave by eviction like any other.

## Recovery

At every start, and on each `STUCK` retry, before the store accepts anything:

1. **Headers.** Read the header of every block. Among valid headers, the head is the one with the highest sequence that also has a valid checkpoint as its first record; its store ID names the log. Segments of other store IDs are free.
2. **Successor.** Read the head's mark slot. A valid mark there means the segment it names was opened and relied on, yet no higher valid segment exists: it has been lost, and the log is unrecoverable ([losing the head](#losing-the-head)).
3. **Tail.** Walk the head's records to its last checkpoint. Its tail sequence T says where the log starts. Every sequence from T to the head must be present exactly once, with this store ID. Segments with lower sequences were evicted and are free.
4. **Records.** Walk the records of every live segment from its first, checking each CRC. When the walk meets an invalid record at offset E, scan every program-unit offset from E to the end of the segment for a valid record:
   - The first valid record found is a checkpoint whose gap from is E: a start resumed there after a torn append. Carry on walking from it. (A resume checkpoint written at E itself is simply the next valid record.)
   - No valid record: E is the end of the segment's valid records.
   - Any other valid record: a record that was durable has been damaged. The log is unrecoverable.

   The walk and the scan stop at the mark slot, which is read on its own. In each segment but the head, the walk stops at the gap from in the next segment's first checkpoint, and the end found must equal it. Anything past it is a write whose `sync` failed: it may have reached the medium, but it was repeated in the next segment and never relied on, so it is ignored, valid or not. In the head, the bytes from E on are a **torn tail**: the append that was in flight when power failed. It was never synced, so never announced, and is discarded in the same epoch.
5. **State.** Rebuild the index, held counts, oldest held ages and fingerprints from the packet records whose (slot, epoch) matches a provisioned channel. At a start running time resumes at the restart point: the highest time ceiling in any valid checkpoint (and, on microSD, in the platform's ceiling record) plus `START_SKIP` ([request freshness](wire-format.md#request-freshness)). On a `STUCK` retry it carries on unchanged. Newest arrival index is the larger of the checkpoint's and the newest record's. The send counter resumes from H, the highest ceiling in any valid checkpoint of the channel's epoch (and, on microSD, in the platform's ceiling record): the next value sent is H + 1, after the start's raise to H + `SEND_RESERVE` is durable. Every value sent was at most a durable ceiling, and each ceiling is held twice, so H is at least every value already sent; both copies may be in the head, whose loss step 2 detects.

**Unrecoverable.** A valid mark in the head, a missing sequence between T and the head, a segment whose end does not match the recorded gap from, or a damaged durable record as in step 4 means records were lost by something other than eviction. The depot then creates a new log (new store ID, sequence above any found, running time from the highest time ceiling found, or else the highest running time in any valid record) and gives every channel a new epoch ([state machines](state-machines.md#store)). An empty device, or one written with another geometry, is a new log in the same way.

**Damage found later.** A record that fails its CRC when read to answer a request, after one retried read, also makes the log unrecoverable, with one exception: a record in the tail segment that is about to be evicted is just evicted, since it stops being held either way. Only the fingerprint can then differ from the true set until the segment goes.

**Residual.** Damage confined to a run of trailing synced records, together with the record in flight after them, looks exactly like a torn tail. If those records had been announced, the depot loses them in the same epoch. This needs a card that corrupts earlier data during a later write: some consumer microSD cards do, losing a whole internal page of many sectors; NOR flash does not, since a torn program touches only the bytes written. Send counters and the time ceiling are protected from it by the double raise and, on microSD, the platform's ceiling record. Bench test 1 measures it and decides whether consumer cards are acceptable for depots.

### Losing the head

The head holds the newest packets and usually both copies of the newest ceiling, so a head that is erased, unreadable or fails its header or first checkpoint would otherwise leave an older segment looking like an intact head: its packets silently gone in the same epoch, and send counters resuming below values already sent. The successor mark prevents this. A segment is relied on only once its predecessor carries a mark naming it, and the highest valid segment carries a mark only if its successor was lost. Losing any segment from the tail to the head is therefore always seen: a middle one by the sequence check, the head by its predecessor's mark.

The response is the unrecoverable path: a new log and a new epoch for every channel, drawn to differ from every epoch the keyed record remembers. So:

- **No false Stored.** Members treat everything held in the old epoch as not held and senders re-supply ([ADR 0017](adr/0017-delivery-guarantee-v2.md)); the depot never reports a lost packet held.
- **No counter reuse.** Send counters restart with the epoch, and every use of a counter (announcement and batch ordering, link nonces, batch IDs, request epochs) is per (depot ID, epoch), so no value repeats under one epoch. No ceiling skip-ahead is needed.
- **Requests.** Every request recorded before the loss names an old epoch and gets at most a code 1 status ([request freshness](wire-format.md#request-freshness)).

A power cut after a segment is opened and before it is marked loses nothing: nothing in the new segment was relied on, and the next start marks it. Not covered: losing both the head and its predecessor when a failed mark left the segment before them unmarked, and the microSD [residual](#recovery).

## Starting

After recovery, the depot writes nothing until it first needs to append a packet, transmit with a send counter value, or report a running time, which every announcement and status does ([request freshness](wire-format.md#request-freshness)). Then it writes a **resume checkpoint**, which is the first checkpoint of the start's raise of the counter and time ceilings, and syncs; the second follows it:

- In the head at E, the end of the head's valid records, if `blank` reports the `MAX_APPEND` bytes from E free (always so on a file, which may overwrite a torn tail). Otherwise at the first program-unit offset at or after `E + MAX_APPEND`, past anything a torn append can have touched. Its gap from is E.
- In a new segment, only if the head cannot hold the resume checkpoint and one more append before its mark slot.

If the head's predecessor lacks its mark, the first write marks it first ([marked predecessor](#writing)).

So a start uses two checkpoints of log space (96 bytes on flash with one channel, two program units on microSD or the host), plus at most `MAX_APPEND` after a torn append on NOR, and nothing at all if it stores and sends nothing. A restart loop on a Heltec at one start a minute, each start sending an announcement, uses about 140 KB a day, the space of about 750 packets; one that crashes before transmitting uses none. `blank` cannot see weakly programmed NOR cells left by a torn write; a resume checkpoint written over them may fail its CRC later, which costs a new epoch but loses nothing.

Each transmitting start leaves up to `SEND_RESERVE` counter values unused, so in a restart loop the 16-bit batch ID ([wire format](wire-format.md#batch-link-kind-6)) comes round after about 256 starts rather than 65,536 sends. Batches live in RAM and a depot ignores needs for batches it does not hold, so a repeat costs at most a stale need answered with nothing. The bound is tested by the restart-loop test ([bench tests](#bench-tests)).

**Epochs at start.** A provisioned channel keeps its epoch only if the newest checkpoint lists it with that epoch. Otherwise (log new, unrecoverable, or the channel missing from it) it draws a new random epoch that differs from every epoch its record remembers and from every epoch a live record in its slot carries, persists the record, and only then appends a checkpoint carrying the epoch and starts storing ([core interface](core-interface.md#failed-writes)).

## What persists and where

| State | Where | Written |
|---|---|---|
| Provisioning (wire format [section 8](wire-format.md#8-depot-provisioning)) | depot channel record as received, a keyed record of its own (class 7) | on provisioning, on a change of area paths, and on removal |
| Channel slot | depot-channel keyed record | on provisioning: the lowest free slot, with an epoch no live record in that slot carries |
| Store epoch | depot-channel keyed record, holding the current epoch and the last 16 (**Proposed**); also in every packet record and checkpoint | when the epoch changes |
| Arrival index | packet records; newest also in checkpoints | per packet |
| Send counter | two checkpoints per raise, as a ceiling ahead of use; on microSD also the platform's ceiling record | every `SEND_RESERVE` values and at each transmitting start |
| Batch counter | none: the batch ID is the low 16 bits of the send counter, and batches live in RAM ([wire format](wire-format.md#batch-link-kind-6)) | |
| Running time | a time ceiling in two checkpoints per raise, ahead of use; on microSD also the platform's ceiling record; each packet's arrival time | every `TIME_RESERVE` of running time and at each start |
| Replay cache, reply-limit counts, announcer queue, push batches | RAM only | |

Each depot channel has two keyed records, both keyed by depot ID: the provisioning record (class 7) and the depot-channel keyed record (class 4) for slot and epochs. They are written in no fixed order; at a start a channel exists only if its provisioning record does, and an epoch record without one is ignored. The provisioning password (class 5) and depot settings (class 6) are depot-wide keyed records ([core interface](core-interface.md#as-built)).

On microSD, the ceiling copies live in a separate platform-held keyed record behind `mk_ceiling_ops`, not in a core record. On firmware microSD builds it is one firmware-private record (class 0xC0) in internal flash, holding the time ceiling and one (slot, epoch, send ceiling) entry per slot, at most 16 entries. Time only increases; a slot's send ceiling only increases within its epoch, and its entry is overwritten when the epoch changes. The core reads the record through `mk_ceiling_ops` during recovery, not through `mk_restore` like the core's own records. DEPOT_RESET removes it with the rest of the depot's records.

The depot-channel keyed record is the authority for the epoch, because a lost log must not let the depot draw its old epoch again unnoticed. Counters and running time live in the log, not in keyed records: they change per transmit or per timer, which keyed records must not ([core interface](core-interface.md#rules)), and the log spreads them over the whole device. The microSD ceiling copies are the one exception, in the platform's ceiling record: one write per `SEND_RESERVE` values, per `TIME_RESERVE` of running time (48 a day) and per start, bounded like the log's own cost.

## Index

The index is rebuilt at every start and lives in RAM. The format does not depend on its shape; this one is **Proposed** because RAM sets the capacities below.

- Per channel, a ring of 2-byte hash fragments (bytes 0-1 of each held packet's hash) in arrival order, and per live segment the count of that channel's records in it. Position j in the ring is arrival index `oldest + j`, and the counts locate its segment.
- **By hash** (arrival dedup, check, get): scan the ring for the fragment, then read each candidate's record and compare the full hash or prefix. With 15,000 entries about one candidate in four is false. A fragment with no match is "not held" with no read at all.
- **By arrival index** (list, push): position, then segment, then a walk within the segment.

About 2 bytes per held packet plus 2 bytes per segment per channel.

The core refuses a device whose worst case exceeds half the platform's heap budget ([core interface](core-interface.md#firmware-the-c-abi)). The worst case is every segment full of the smallest admissible packet (a 27-byte record plus a 35-byte payload, 62 bytes, padded to the program unit), each segment holding a count for every channel, and every list at its largest capacity; it depends on the channel limit the platform passes at init (`max_channels`, 1 to 9). It also counts the per-segment records (`Seg`, at most four skips, and at most `2 * max_channels - 1` epoch pairs: a new epoch opens a segment once the head holds `max_channels` pairs). It excludes allocator overhead and, on a platform without `realloc`, the old and new copy of a list while it grows.

## Platform interface

The core reaches the log through one synchronous block device. Files are supported by presenting one preallocated file as that device.

```rust
pub struct Geometry {
    pub block_size: u32,   // segment size: a power of two, 4 KB to 1 MB, a multiple of the erase unit
    pub block_count: u32,
    pub prog_size: u32,    // program unit: a power of two, 1 to 4096
}

pub struct StorageError;   // detail goes to the platform's log

pub trait Storage {
    fn geometry(&self) -> Geometry;
    fn read(&mut self, block: u32, off: u32, buf: &mut [u8]) -> Result<(), StorageError>;
    fn blank(&mut self, block: u32, off: u32, len: u32) -> Result<bool, StorageError>;
    fn prog(&mut self, block: u32, off: u32, data: &[u8]) -> Result<(), StorageError>;
    fn erase(&mut self, block: u32) -> Result<(), StorageError>;
    fn sync(&mut self) -> Result<(), StorageError>;
}
```

- `read` returns any range of a block.
- `blank` says whether a range can be programmed without an erase: on NOR flash, whether it reads as erased; on a file, always true.
- `prog` writes a range whose offset and length are multiples of `prog_size`, only where `blank` would say true. A torn `prog` may damage only the range written.
- `erase` makes the whole block programmable. What it reads afterwards is unspecified; on a file it may be a no-op.
- `sync` returns once everything programmed before it is durable.

The C ABI's `mk_storage_ops` ([core interface](core-interface.md#header-sketch)) maps one to one; its functions return 0 or a negative error, and `blank` returns 1 or 0.

| Target | Device | Block | Program unit | `sync` |
|---|---|---|---|---|
| ESP32-S3 flash (Heltec V3/V4) | a dedicated data partition `mkstore` in the fork's partition table, through the partition API; never SPIFFS, which upstream uses for its own files ([firmware facts](firmware-facts.md#storage)) | 4 KB | 4 (16 with flash encryption) | no-op: partition writes are complete on return |
| nRF52840 with RAK15001 | the whole external NOR chip, driven raw over the QSPI pins and identified by its JEDEC ID, not through LittleFS | 4 KB | 4 | wait until the chip reports not busy |
| ESP32-S3 with microSD (T3-S3, T-Beam Supreme) | one contiguous file, `MESHKEEP.STO`, allocated once at full size on the FAT card; then read and written by sector address through the card driver, so the file system is never written again | 64 KB | 512 | wait until the card reports not busy |
| Host depot | one preallocated file, `pread`/`pwrite` | 64 KB | 4096 | `fdatasync` |

The host uses the same log file format as the firmware, not SQLite: one implementation and one set of test vectors, and a store copied off a microSD card reads on a host. Keyed records stay wherever the host keeps them ([core interface](core-interface.md#persistence-records)).

nRF52 boards without external flash are not depots: upstream's ExtraFS is 100 KB of internal flash, about 500 packets.

## Retention defaults

A depot keeps every packet until eviction needs its segment; there is no age limit. Retention is therefore the store size. All **Proposed**, assuming full-size packets (180-byte records, one channel); shorter packets fit more.

| Board | Store | Blocks | `RESERVE` | Packets per block | Packets held when full | Index RAM | Worst case, 1 / 9 channels |
|---|---|---|---|---|---|---|---|
| Heltec V3/V4 | 3 MB flash partition | 768 x 4 KB | 39 | 22 | about 16,000 | about 32 KB | 232 / 425 KB |
| RAK4631 with RAK15001 | 2 MB NOR | 512 x 4 KB | 26 | 22 | about 10,500 | about 22 KB | 155 / 283 KB |
| T3-S3, T-Beam Supreme | 16 MB file on microSD | 256 x 64 KB | 13 | 125 | about 30,000 | about 62 KB, in PSRAM | 125 / 189 KB |
| Host | 256 MB file | 4096 x 64 KB | 205 | 13 | about 50,000 | under 1 MB | 0.8 / 1.8 MB |

The worst case is for 62-byte packets at the program unit (63 per 4 KB block, 126 per 64 KB block at program unit 512, 14 at 4096), sized for 32-bit targets (a 64-bit host holds a larger `Seg`). Index RAM is what full-size packets use. The boards' heap budgets decide how much of the store the guard presents.

The microSD size is bounded by start-up time, since a start reads the whole store; both boards have PSRAM to spare for the index. A larger card store needs an index kept on the card, which version 1 does not have. The host's 4096-byte program unit holds one record per unit, so its file is larger than the packet count suggests; disk space is cheap there and the file can grow freely.

**Wear.** Each block is erased once per pass through the log. On the Heltec a pass is about 16,000 packets, so NOR flash rated for 100,000 erase cycles lasts about 1.6 billion packets. Time ceiling raises add about 5 KB of checkpoints a day on flash; negligible.

## Bench tests

1. **Power cut.** On each target, cut power at random points while packets arrive, a few thousand times. After every start: the log recovers, no announced packet is missing, and no record is reported held that does not read back intact. Also destroy the head segment, and separately the mark write, after some cuts: losing the head must start new epochs, and a cut before the mark must not. On microSD, also check that earlier sectors of the head still validate after each cut, not only the record in flight, to measure the [residual](#recovery). Settles the program unit per target and confirms a torn `prog` stays within its range.
2. **Restart loop.** On the host with a simulated device, and on each target, restart repeatedly with and without traffic and power cuts. No segment is evicted by restarts alone, each start uses two checkpoints of log space, plus at most `MAX_APPEND` after a torn append, a start that stores and sends nothing uses none, send counters never repeat and running time never falls below a reported value across starts, including when the newest checkpoint, or on microSD a run of trailing records, is destroyed after each cut.
3. **Start time.** Time recovery of a full store on each target: RAK15001 over QSPI and the 16 MB microSD store are the slow cases. Settles the microSD store size.
4. **Index RAM.** Measure free RAM with the depot build and a full index, with the build spike ([open questions](open-questions.md)). Settles the capacities above.
5. **Erase stall.** On the ESP32-S3 and the RAK4631, check that a 4 KB erase at its datasheet maximum (about 400 ms) during reception loses no packet. Settles whether erases must be scheduled between receptions.
6. **Contiguous file.** Confirm the microSD file can be allocated contiguously on a FAT32 card and written by sector address with the card still readable on a PC.

## Open parameters

Per [ADR 0026](adr/0026-accept-with-open-parameters.md): block size and program unit per target, `MAX_APPEND`, `RESERVE`, `SEND_RESERVE`, the number of earlier epochs remembered, the store size per board and the index shape. The record and segment formats are fixed by this document and change only with a new format version.
