# 0039. The ESP32 companion keeps its event journal on raw NOR flash

- Status: Proposed
- Date: 2026-12-20

## Context

The first ESP32 journal was SPIFFS files, one open-append-close per record. The reset trials of [spec #354](https://github.com/meshkeep/meshkeep-spec/pull/354) showed three faults: a reset inside a write leaves data programmed but the file size not committed, so the next boot's appends land on non-blank flash and read back as garbage; the file comes back shorter, so sequence numbers are reused under one journal ID; and a damaged file fails the core's open, which keeps the companion off until a flash erase. The core also treated any unreadable record as a reason to start a new journal and discard everything, and a read that failed while pushing stalled the phone's stream with no `GAP` and no fault ([issue #355](https://github.com/meshkeep/meshkeep-spec/issues/355)).

NOR flash clears bits on a program, sets them only on an erase of a whole block, and a cut leaves a torn program or erase whose bits may read differently at later boots. A filesystem hides this and does not promise the ordering the journal needs.

## Decision

On a radio with a flash partition of its own, the journal is a ring of erase blocks in that partition, run by the core over the same block device interface as the depot store ([depot store](../depot-store.md)). Each block is a segment with the existing file header and records ([companion protocol, journal format](../companion-protocol.md#journal-format)), padded to the program unit. The durable end is found by scanning CRC-checked records; nothing is programmed over non-blank flash; a cut leaves at most one torn record. The newest segment is sealed at every open and its last record is copied into a new segment, so a torn record that reads valid at one boot and invalid at the next cannot take the sequence back or drop its segment. Recovery tolerates an older segment that overlaps its successor by the record of a failed append. A new journal writes its header before the rest is erased, so a cut shows mixed IDs and never revives the old ID with a lower next sequence. A read that keeps failing ends in a new journal and `GAP`, with the journal fault bit set meanwhile, instead of a stalled stream. The file-backed journal stays for hosts and for filesystem-backed firmware; the phone-facing protocol does not change.

## Consequences

- No reset or power cut loses an acknowledged event or reuses a sequence number under one journal ID, checked on the core's NOR simulator at every program, erase and sync step, with weak bits that read either way at each boot.
- A boot that follows an append costs one block erase, and when every block is in use, the oldest segment: a sequence reused silently is worse than losing the oldest block of a bounded history, which the phone has normally read long before. A boot with nothing appended since the last one costs nothing, because the newest segment's only record is recognised as the copy already made. That rule accepts one double fault: both copies of the last record decaying.
- Eviction is one block at a time, finer than the two-file journal, so the same size holds more history after a cut.
- The firmware needs a data partition and read, program, erase and sync callbacks, and a new platform ABI entry; the core's `open` still fails on a device read error, so the firmware answers it with the core's new-journal reset (`mk_journal_nor_reset`, header first, as for a restart) and opens again, and uses the same reset when the panic guard clears the records. A raw erase of the region would not do: a cut partway through could bring the old ID back with a lower next sequence. The reset reads only headers and orders its erases so that holds, except when no block lacks a valid header and no two readable headers differ in first sequence: then no order is safe, it goes ahead (refusing would leave the radio without a journal), and a cut after its first erase, with the headers readable again afterwards, can bring the old ID back with a lower next sequence.
- A failed restart leaves the journal refusing appends until a later one works, so nothing transmits meanwhile.
- Bit rot in a newest segment's header, as opposed to a cut, can still reuse sequences. It is outside the failure model.
