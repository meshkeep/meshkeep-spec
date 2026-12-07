# Architecture outline

This is the shape of the system. Each choice is argued in a [decision record](adr/); facts about the upstream firmware are collected in [firmware facts](firmware-facts.md). The byte-level layout is drafted in [wire format](wire-format.md).

## Goals

1. No silent loss on private channels and direct messages, up to a stated retention horizon.
2. The same privacy as a MeshCore private channel. Nothing that stores or relays a message can read it without the channel key.
3. Runs over the existing UK MeshCore network. Stock repeaters carry it unchanged.
4. Stock companion firmware works. Better firmware is optional.
5. Uses as little airtime as possible, and keeps local traffic local.
6. Needs no internet or IP link between nodes.

## Non-goals

- Delivery to a radio that never comes back into range.
- Hiding that a channel is active. Like MeshCore today, an observer can see traffic volume and timing per channel hash.
- Replacing MeshCore routing.

## Parts

```
  phone/web app <--BLE/WiFi--> companion ~~LoRa~~ repeaters ~~LoRa~~ depot
                                   |                                   |
                                   +------ ESP-NOW (close range) ------+
```

**Repeaters** run stock or Meshkeep firmware. Meshkeep never depends on repeater changes.

**Companions** run stock firmware or the Meshkeep build. With stock firmware the app holds the outbox and runs retries and sync while connected. The Meshkeep build moves both onto the radio.

**Depots** are LoRa boards that store channel ciphertext they cannot read, keyed by packet hash. They announce what they hold, serve missed messages, and sync with each other over LoRa or ESP-NOW. A depot can also be a repeater.

**The app** runs on a phone or in a browser served by the radio over local WiFi. It shows each message as Queued, Sent, Stored or Seen.

## Messages on air

A Meshkeep message is one MeshCore group datagram (`GRP_DATA`) on the channel's normal hash, encrypted with the channel key as usual. Inside, a second layer keyed from the same secret adds a proper authentication tag and per-message nonce. See [ADR 0005](adr/0005-message-format.md).

The inner header carries the sender's key prefix, a per-sender sequence number, a timestamp and piggybacked "seen up to" receipts. Roughly 140 bytes per packet are left for text. Longer messages and files are sent as RaptorQ-coded packets ([ADR 0010](adr/0010-raptorq.md)).

## Sending

1. The companion sends the datagram as a flood, so members in range get it at once.
2. Depots that hear it store it.
3. The depot's next announcement lists the packet's hash. The sender sees it and marks the message Stored.
4. If no depot lists it within the retry window, the companion repeats the send with backoff. The outbox survives reboots.

## Missing something

Members notice a gap in two ways: a jump in a sender's sequence number, or a depot announcement listing a hash they never received. They then ask the depot for the missing packets, which come back along a known path, not as a flood.

A depot can also push recent traffic to an area: it sends RaptorQ-coded packets through a chosen repeater, which transmits them once to everyone nearby. Each listener rebuilds whatever they personally missed. See [ADR 0009](adr/0009-keeping-traffic-local.md).

## Receipts

- **Sent**: the radio transmitted it.
- **Stored**: at least one depot listed its hash.
- **Seen by n**: other members' "seen up to" receipts, carried only on messages they were sending anyway.

## Direct messages

Same model, encrypted to the recipient. The recipient's MeshCore acknowledgement means Delivered. If that fails after a few tries, the message goes to the recipient's home depot, named in their profile, which passes it on when it next hears them.

## Depots in more detail

- Store each packet once, by hash, for a retention period (for example 30 days).
- Announce at a low rate, and soon after new traffic: depot ID, and for each channel hash a count and the recent packet hashes.
- Serve requests for specific packets, and pushes to an area.
- Sync with other depots by set reconciliation over LoRa at quiet times, or over ESP-NOW when close.
- Offer a web interface over WiFi, as an access point and on an existing network.

## Keeping traffic local

Three tools, used together:

1. **Known paths** for everything except the original send.
2. **Targeted local broadcast** for events: a packet sent along a path that ends at a chosen repeater is transmitted once by that repeater and heard by everyone near it. Stock repeaters already do this.
3. **Regions**, where the local network uses them. Optional.

## Firmware

The Meshkeep firmware is a fork of meshcore-dev that tracks upstream releases and stays compatible on air with the main UK network. See [ADR 0007](adr/0007-firmware-fork-policy.md).

## Bench tests before the spec is fixed

See [open questions](open-questions.md).
