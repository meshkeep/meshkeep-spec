# Depot store

How a depot keeps packets so that the host depot and the firmware depots run one implementation over one format. The core owns the format and every decision in this document; a platform supplies only a block device ([platform interface](#platform-interface)). Behaviour around the store is in [state machines](state-machines.md#store); what the store reports on air is in [wire format](wire-format.md#announce-link-kind-1). Values marked **Proposed** are settled by the [bench tests](#bench-tests) below, per [ADR 0026](adr/0026-accept-with-open-parameters.md).

Integers are little-endian. CRC-32 is the IEEE 802.3 polynomial as zlib computes it.

## Requirements

1. **Power loss at any instant.** No append, erase or checkpoint leaves the store in a state recovery cannot classify.
2. **Not held means evicted.** A depot answers "not held" for a packet in its current epoch only if eviction removed it ([state machines](state-machines.md#transitions), release needs a check). Any other loss of a stored packet starts a new store epoch, so senders re-supply instead of retiring.
3. **Durable before announced.** A packet's record is synced before its prefix is queued; a send counter value is durable before it is transmitted ([core interface](core-interface.md#failed-writes)).
4. **Flash wear.** Writes spread over the whole device and nothing is rewritten in place.

## Layout

The store is one log shared by every channel the depot serves. The device is divided into equal **segments**, one per block of the [platform interface](#platform-interface). A segment is written from its start, record after record, and is erased only as a whole. Segments carry a sequence number; the live log is the run of segments from the **tail** (oldest) to the **head** (newest).

One shared log, not one per channel: there is one write head, wear is even, and space goes to channels in arrival order without a quota per channel. Each record names its channel by slot and epoch.

**Program units.** The device reports a program unit (`prog_size`). Every record starts on a program unit boundary and is padded to a whole number of them. A program unit that holds a durable record is never programmed again, so a torn write can damage only the record being written. Padding bytes are not significant; writers leave them as 0xFF.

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
| 2 | 1 | kind: 1 packet, 2 checkpoint |
| 3 | L - 7 | body, by kind |
| L - 4 | 4 | CRC-32 of store ID (4), segment sequence (4) and bytes 0 to L - 5 |

Binding the CRC to the store ID and sequence means data left from an earlier use of a segment never validates, so the core never needs to know what an erased block reads as.

**Packet (kind 1).**

| Offset | Bytes | Field | Notes |
|---|---|---|---|
| 3 | 1 | channel slot | assigned at provisioning ([below](#what-persists-and-where)) |
| 4 | 2 | store epoch | the channel's epoch when stored |
| 6 | 4 | arrival index | per channel and epoch, from 1 ([wire format](wire-format.md#depot-identity-and-the-store-epoch)) |
| 10 | 4 | running time at arrival | seconds |
| 14 | 8 | packet hash | `SHA-256(0x06 \|\| payload)[0..8]` |
| 22 | 1 | arrival path_len | MeshCore encoding; 0x00 for zero-hop or a packet from depot sync |
| 23 | P | arrival path | |
| 23 + P | L - 27 - P | payload | the `GRP_DATA` payload exactly as heard |

Size `27 + P + payload`: 180 bytes for the largest v1 payload (147 bytes) with a 3-hop path of 2-byte hashes.

**Checkpoint (kind 2).**

| Offset | Bytes | Field | Notes |
|---|---|---|---|
| 3 | 1 | n | channels that follow |
| 4 | 4 | running time | seconds |
| 8 | 4 | tail sequence | oldest segment in the live log when written |
| 12 | 4 | previous segment end | offset just past the last valid record of the segment before this one; 0 in a log's first segment |
| 16 | 107n | channels | per channel: slot (1), epoch (2), newest arrival index (4), send counter reserved (4), send counter at each of the last 24 hour boundaries of running time (96, newest first) |

Size `20 + 107n`. A checkpoint is the first record of every segment, and is appended whenever 10 minutes of running time have passed since the last, whenever the send counter reaches its reservation, and whenever a channel is provisioned or removed.

## Writing

**Append.** Program the record at the next free offset of the head, then `sync`. Only then is the arrival index used and the prefix queued for announcement. Several packets that arrive before one sync may share the append.

**New segment.** When a record does not fit in the head, the depot takes the next free block in ring order, erases it, writes a header with the next sequence and a checkpoint, syncs, then writes the record there. The rest of the old head is left unwritten. The erase happens on demand: about 45 ms on NOR flash for a 4 KB block, well inside `HOLD`.

**Every start opens a new segment**, after recovery. The old head is never appended to again, since bytes after its last valid record may have been half-programmed by a torn write.

**Send counter.** The checkpoint reserves send counter values up to a ceiling, `SEND_RESERVE` (**Proposed** 256) above the current value. A value above the durable ceiling is never transmitted: on reaching it the depot appends a checkpoint with a new ceiling first. After a restart the counter resumes at the ceiling, so members, who accept only increasing counters, never see a value twice.

**Write failures.** A failed program or erase retires that block until the next start, and the depot repeats the write once in a fresh segment. If that fails too, or fewer than `RESERVE + 2` usable blocks remain, the channel stores move to `STUCK`. In `STUCK` the depot reruns [recovery](#recovery) every 10 minutes; if it succeeds the store carries on, in the same epochs if the log is intact, otherwise in new ones. A failed read never yields "not held": the request is dropped, and a read that fails twice in a row moves the store to `STUCK`.

## Eviction

The eviction unit is the segment. `RESERVE` blocks (**Proposed**: 5% of the blocks, at least 2) stay out of the live log, as room for retired blocks and for the segment each start opens. When opening a new segment would leave fewer free, the depot first evicts the tail segment: every record in it, of every channel, stops being held, and the tail sequence advances. The block keeps its old contents until it is erased for reuse; the tail sequence in later checkpoints marks it as evicted.

This is the 95% of the [store machine](state-machines.md#store): a channel's store is `FULL` from the first eviction in its epoch and stays `FULL`, since the log never shrinks except by eviction. Nothing else deletes a record, so held arrival indices of a channel are always one contiguous run, oldest to newest.

What the announcement reports follows directly:

| Field | Maintained as |
|---|---|
| held | count of the channel's records in the live log, less one per record evicted |
| oldest held age | running time now minus the arrival running time of the channel's oldest held record, in 10-minute units |
| newest index | last arrival index assigned in the epoch; eviction never lowers it |
| fingerprint | XOR of hash prefixes, updated on each append and, for each evicted record, by reading its hash from the segment before it is released |

Records of a removed channel, or of a channel's earlier epoch, are dead: they are skipped at recovery, count as used space and leave by eviction like any other.

## Recovery

At every start, before the store accepts anything:

1. **Headers.** Read the header of every block. Among valid headers, the head is the one with the highest sequence that also has a valid checkpoint as its first record; its store ID names the log. Segments of other store IDs are free.
2. **Tail.** Walk the head's records to its last checkpoint. Its tail sequence T says where the log starts. Every sequence from T to the head must be present exactly once, with this store ID. Segments with lower sequences were evicted and are free.
3. **Records.** Walk every record of every live segment, checking each CRC. In each segment but the head, the walk must end exactly at the previous segment end recorded in the next segment's first checkpoint. In the head, the walk stops at the first invalid record: that and everything after it is a **torn tail**, discarded. A torn tail was never announced, so discarding it is safe, and its arrival index is assigned again.
4. **State.** Rebuild the index, held counts, oldest held ages and fingerprints from the packet records whose (slot, epoch) matches a provisioned channel. Running time is the larger of the newest checkpoint's and the newest packet's arrival time. Newest arrival index is the larger of the checkpoint's and the newest record's. Send counter and hour-boundary counters come from the newest checkpoint. Learned areas come from the arrival paths of packets that arrived within `AREA_TTL` of running time.
5. **Open** a new segment with a checkpoint, as above, and sync.

**Unrecoverable.** A missing sequence between T and the head, a record walk that ends anywhere but the recorded end, or a CRC failure anywhere but the head's torn tail means records were lost by something other than eviction. So does a record that fails its CRC when read later to answer a request. The depot then creates a new log (new store ID, sequence above any found) and gives every channel a new epoch ([state machines](state-machines.md#store)). An empty device, or one written with another geometry, is a new log in the same way.

**Epochs at start.** A provisioned channel keeps its epoch only if the newest checkpoint lists it with that epoch. Otherwise (log new, unrecoverable, or the channel missing from it) it draws a new random epoch different from every epoch its record remembers, persists the record, and only then appends a checkpoint carrying the epoch and starts storing ([core interface](core-interface.md#failed-writes)).

## What persists and where

| State | Where | Written |
|---|---|---|
| Provisioning (wire format [section 8](wire-format.md#8-depot-provisioning)) | depot-channel keyed record | on provisioning and removal |
| Channel slot | depot-channel keyed record | on provisioning: the lowest free slot, with an epoch no live record in that slot carries |
| Store epoch | depot-channel keyed record, holding the current epoch and the last 16 (**Proposed**); also in every packet record and checkpoint | when the epoch changes |
| Arrival index | packet records; newest also in checkpoints | per packet |
| Send counter | checkpoint, as a reserved ceiling | every `SEND_RESERVE` values |
| Batch counter | none: the batch ID is the low 16 bits of the send counter, and batches live in RAM ([wire format](wire-format.md#batch-link-kind-6)) | |
| 24 hour-boundary counters | checkpoint | every checkpoint |
| Running time | checkpoint, and each packet's arrival time | every 10 minutes of running time |
| Learned areas | arrival paths in packet records; reply paths are RAM only | per packet |
| Replay cache, reply-limit counts, announcer queue, push batches | RAM only | |

The keyed record is the authority for the epoch, because a lost log must not let the depot draw its old epoch again unnoticed. Counters and running time live in the log, not in keyed records: they change per transmit or per timer, which keyed records must not ([core interface](core-interface.md#rules)), and the log spreads them over the whole device.

## Index

The index is rebuilt at every start and lives in RAM. The format does not depend on its shape; this one is **Proposed** because RAM sets the capacities below.

- Per channel, a ring of 2-byte hash fragments (bytes 0-1 of each held packet's hash) in arrival order, and per live segment the count of that channel's records in it. Position j in the ring is arrival index `oldest + j`, and the counts locate its segment.
- **By hash** (arrival dedup, check, get): scan the ring for the fragment, then read each candidate's record and compare the full hash or prefix. With 15,000 entries about one candidate in four is false. A fragment with no match is "not held" with no read at all.
- **By arrival index** (list, push): position, then segment, then a walk within the segment.

About 2 bytes per held packet plus 2 bytes per segment per channel.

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
    fn prog(&mut self, block: u32, off: u32, data: &[u8]) -> Result<(), StorageError>;
    fn erase(&mut self, block: u32) -> Result<(), StorageError>;
    fn sync(&mut self) -> Result<(), StorageError>;
}
```

- `read` returns any range of a block.
- `prog` writes a range whose offset and length are multiples of `prog_size`, at most once between erases. A torn `prog` may damage only the range written.
- `erase` makes the whole block programmable. What it reads afterwards is unspecified; on a file it may be a no-op.
- `sync` returns once everything programmed before it is durable.

The C ABI's `mk_storage_ops` ([core interface](core-interface.md#header-sketch)) maps one to one; its functions return 0 or a negative error.

| Target | Device | Block | Program unit | `sync` |
|---|---|---|---|---|
| ESP32-S3 flash (Heltec V3/V4) | a dedicated data partition `mkstore` in the fork's partition table, through the partition API; never SPIFFS, which upstream uses for its own files ([firmware facts](firmware-facts.md#storage)) | 4 KB | 4 (16 with flash encryption) | no-op: partition writes are complete on return |
| nRF52840 with RAK15001 | the whole external NOR chip, driven raw over the QSPI pins, not through LittleFS | 4 KB | 4 | wait until the chip reports not busy |
| ESP32-S3 with microSD (T3-S3, T-Beam Supreme) | one contiguous file, `MESHKEEP.STO`, allocated once at full size on the FAT card; then read and written by sector address through the card driver, so the file system is never written again | 64 KB | 512 | wait until the card reports not busy |
| Host depot | one preallocated file, `pread`/`pwrite` | 64 KB | 4096 | `fdatasync` |

The host uses the same log file format as the firmware, not SQLite: one implementation and one set of test vectors, and a store copied off a microSD card reads on a host. Keyed records stay wherever the host keeps them ([core interface](core-interface.md#persistence-records)).

nRF52 boards without external flash are not depots: upstream's ExtraFS is 100 KB of internal flash, about 500 packets.

## Retention defaults

A depot keeps every packet until eviction needs its segment; there is no age limit. Retention is therefore the store size. All **Proposed**, assuming full-size packets (180-byte records, one channel); shorter packets fit more.

| Board | Store | Blocks | `RESERVE` | Packets per block | Packets held when full | Index RAM |
|---|---|---|---|---|---|---|
| Heltec V3/V4 | 3 MB flash partition | 768 x 4 KB | 39 | 21 | about 15,000 | about 32 KB |
| RAK4631 with RAK15001 | 2 MB NOR | 512 x 4 KB | 26 | 21 | about 10,000 | about 22 KB |
| T3-S3, T-Beam Supreme | 16 MB file on microSD | 256 x 64 KB | 13 | 126 | about 30,000 | about 62 KB, in PSRAM |
| Host | 256 MB file | 4096 x 64 KB | 205 | 14 | about 54,000 | under 1 MB |

The microSD size is bounded by recovery time and index RAM, not by the card: a start reads the whole store. A larger card store needs an index kept on the card, which version 1 does not have.

**Wear.** Each block is erased once per pass through the log. On the Heltec a pass is about 15,000 packets, so NOR flash rated for 100,000 erase cycles lasts about 1.5 billion packets. Checkpoints add about 18 KB a day and each start one segment; both are negligible.

## Bench tests

1. **Power cut.** On each target, cut power at random points while packets arrive, a few thousand times. After every start: the log recovers, no announced packet is missing, and no record is reported held that does not read back intact. Settles the program unit per target and confirms a torn `prog` stays within its range.
2. **Start time.** Time recovery of a full store on each target: RAK15001 over QSPI and the 16 MB microSD store are the slow cases. Settles the microSD store size.
3. **Index RAM.** Measure free RAM with the depot build and a full index, with the build spike ([open questions](open-questions.md#plan-in-order), step 4). Settles the capacities above.
4. **Erase stall.** On ESP32-S3, check that a 4 KB erase during reception loses no packet. Settles whether erases must be scheduled between receptions.
5. **Contiguous file.** Confirm the microSD file can be allocated contiguously on a FAT32 card and written by sector address with the card still readable on a PC.

## Open parameters

Per [ADR 0026](adr/0026-accept-with-open-parameters.md): block size and program unit per target, `RESERVE`, `SEND_RESERVE`, the number of earlier epochs remembered, the store size per board and the index shape. The record and segment formats are fixed by this document and change only with a new format version.
