# Architecture outline

This is the shape of the system. Each choice is argued in a [decision record](adr/); facts about the upstream firmware are in [firmware facts](firmware-facts.md). Bytes are in the [wire format](wire-format.md), behaviour and timers in the [state machines](state-machines.md), costs in [airtime](airtime.md), and what version 1 leaves out in the [roadmap](roadmap.md).

## Who it is for

Event organisers: a RAYNET group or similar marshalling a walk or run. Net control, checkpoint marshals and sweep vehicles, typically 5 to 20 stations, on kit and channels the organiser provisions ([ADR 0020](adr/0020-event-organisers.md)). Participants are not members. If they carry public MeshCore radios, the event's repeaters carry that traffic as usual and Meshkeep does nothing else for them.

## Goals

1. No silent loss on the organiser's private channels, up to a stated retention horizon.
2. Content confidentiality at least that of a MeshCore private channel: nothing that stores or relays a message can read it without the channel secret. The metadata exposures Meshkeep accepts beyond that are listed under [Privacy](#privacy).
3. Runs over the existing UK MeshCore network. Stock repeaters carry it unchanged.
4. Stock companion firmware works. Better firmware is optional.
5. Uses as little airtime as possible and keeps event traffic on the event's repeaters. Every Meshkeep transmitter keeps its own rolling-hour airtime count and stops at 8%; the event message budget keeps the repeaters it uses under 10%.
6. Needs no internet or IP link between nodes.

## Non-goals

- Delivery to a radio that never comes back into range.
- Anything for participants, public channels or direct messages (version 1).
- Hiding that a channel is active. Like MeshCore today, an observer can see traffic volume and timing per channel hash.
- Silent listening. A member who missed something asks a depot for it, and that request shows roughly where the member is.
- Replacing MeshCore routing.

## Parts

```
  phone/web app <--BLE/WiFi--> companion ~~LoRa~~ repeaters ~~LoRa~~ depot
                                   |                                   |
                                   +------ ESP-NOW (close range) ------+
```

**Repeaters** run stock firmware with no required changes. Those the organiser controls can carry an event region, which keeps event floods on them and allows a higher message budget, and airtime factor 9 as a backstop.

**Companions** run stock firmware or the Meshkeep build. With stock firmware the app holds the outbox and runs sync while connected. The Meshkeep build moves both onto the radio.

**Depots** are LoRa boards that store channel ciphertext they cannot read, keyed by packet hash. They store only packets carrying a valid admission trailer for a channel they were provisioned for. They announce what they hold, answer requests and push to areas on request. A depot can also be a repeater.

**The app** runs on a phone or in a browser served by the radio over local WiFi. It shows each message as Queued, Sent, Waiting for a depot, Stored or Expired.

## Before the event

1. The organiser creates the channel, provisions each depot with its keys and the event's repeater paths, and optionally sets an event region on repeaters it controls.
2. The app produces the invite: a `MESHKEEP:` string carrying the channel secret, validity window, pinned depot IDs, region and event name. It is shown as a QR code in person, or shared in a closed organisers' group, never over MeshCore.
3. Each station scans it. Anyone holding the invite is inside, so it is handled like a password.

To retire a depot the organiser issues a higher invite version without it, by QR or on air as an invite update. To close the event, or shut out a lost radio or depot, the organiser issues an invite with a new secret.

## Messages on air

A Meshkeep message is one MeshCore group datagram (`GRP_DATA`) on the channel's normal hash, encrypted with the channel key as usual, followed by a 16-byte admission trailer that only members and the channel's depots can produce. Stock receivers ignore the trailer. Inside, a second layer adds a proper tag and per-message nonce ([ADR 0005](adr/0005-message-format.md)).

The inner header carries the sender's key prefix, a random stream epoch, a sequence number and a timestamp. 101 bytes of text fit in a packet; up to 359 as a short RaptorQ-coded message of up to five pieces.

## Sending

1. The app floods the packet once, scoped to the event region if there is one.
2. Depots that hear it check the trailer, write it to storage, then announce its hash prefix: zero-hop, and back along the path the flood arrived by.
3. The sender hears the announcement, marks the message Stored by that depot in its current store epoch, and learns a path to the depot.
4. If no announcement comes, the sender asks a depot along a known path whether it holds the message, and if not resends it along that path. It never floods again. With no path it shows "Waiting for a depot" for up to 30 minutes, then "No depot in reach, message held", and keeps the copy until a depot is heard or the user tries again.
5. The sender keeps its copy until the depot would have evicted it anyway. If the depot's epoch changes or the organiser retires the depot, the message goes back to step 4.

## Catching up

A member notices a gap from a sequence jump, an announcement listing something it lacks, or simply reconnecting. On every reconnect it checks each pinned depot before showing the channel as up to date (an announcement showing nothing new will do, otherwise a list), and shows when it last checked. A late joiner pulls the last hour or so over LoRa; older history on request, or over ESP-NOW at a depot. It then fetches what it lacks along a path, after a short random wait in case another member's fetch brings it first. A member far behind asks for a push: the depot sends a RaptorQ-coded batch through the area's repeater, and everyone nearby fills their own gaps, reporting how many symbols they still need.

## Receipts

- **Sent**: transmitted once as a flood. See [state machines](state-machines.md) for why hearing a repeater pass it on is not required.
- **Stored (n)**: held by n pinned depots, each in its current epoch.
- Seen receipts are deferred ([roadmap](roadmap.md)).

## Depots in more detail

- Store each packet once, by hash, in an append-only log. Write, sync, then announce.
- Announce with the store epoch, a counter instead of a clock, the age of the oldest packet held, and a fingerprint of the set.
- Among depots of one channel in one area, the lowest ID announces.
- Answer list, get, check and push requests from members, within reply limits, a replay cache, and its own 8% rolling-hour airtime count.
- Sync with other depots over ESP-NOW when close. LoRa reconciliation is deferred.
- ESP32 depots offer a web interface over WiFi; nRF52 depots have no WiFi.

## Keeping traffic local

1. One flood per message, scoped to the event region where there is one.
2. Known paths for everything else.
3. Targeted local broadcast: a packet sent along a path that ends at a chosen repeater is transmitted once by it and heard by everyone near it.
4. 2-byte path hashes, so a path names one repeater.

See [ADR 0009](adr/0009-keeping-traffic-local.md).

## Privacy

Compared with a plain MeshCore private channel:

Equal or better:

- Content confidentiality, no ECB patterns, 64-bit authentication against outsiders. Senders learn Stored from a broadcast, so nothing links them to a message. Depot traffic is encrypted, so an observer sees a depot talking but not which packets.

Accepted exposures, worse than a plain private channel:

- Members transmit to catch up, so a request shows that someone near a repeater follows the depot. Lists ask from cursors rounded to 16, which makes repeat requests harder to tell apart, though the reply path still links them.
- A depot is an archive. Someone who steals the channel secret later can fetch what depots still hold, not just what they recorded at the time. A fresh secret per event bounds this.
- Announcements show, per depot, how busy it is and which areas it announces to.

## Firmware

The Meshkeep firmware is a fork of meshcore-dev that tracks upstream releases and stays compatible on air with the main UK network ([ADR 0007](adr/0007-firmware-fork-policy.md)).

## Plan

See [open questions](open-questions.md).
