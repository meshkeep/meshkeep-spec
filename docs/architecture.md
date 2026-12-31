# Earlier event trial architecture

See [ADR 0040](adr/0040-local-handover.md) for the replacement scope.

The earlier trial aimed to add delivery guarantees to MeshCore private channels over the existing UK network. Reasons are in the [decision records](adr/), bytes in the [wire format](wire-format.md), behaviour and timers in the [state machines](state-machines.md), upstream behaviour in [firmware facts](firmware-facts.md).

## Goals

1. No silent loss on an event's channels, up to depot retention ([ADR 0017](adr/0017-delivery-guarantee-v2.md)).
2. Content as confidential as a MeshCore private channel: nothing that stores or relays a message can read it. The extra exposures are under [Privacy](#privacy).
3. Runs over stock repeaters with no configuration ([ADR 0002](adr/0002-ride-the-existing-network.md)).
4. Works on stock companion firmware; the Meshkeep build is optional ([ADR 0007](adr/0007-firmware-fork-policy.md)).
5. A good neighbour on a shared network: one initial flood, bounded restart recovery, then path-routed or zero-hop traffic. There is no airtime budget ([ADR 0024](adr/0024-no-airtime-budget.md)).
6. No internet or IP link between nodes ([ADR 0012](adr/0012-local-wifi-no-ip-links.md)).

## Non-goals

- Delivery to a radio that never comes back into range.
- Anything for event participants, and any guarantee on ordinary MeshCore channels or direct messages.
- Hiding that a channel is active, or silent listening: catching up means transmitting.
- Replacing MeshCore routing.

Version 1 covers private channels only. Direct messages, Seen receipts, longer messages and the rest are in the [roadmap](roadmap.md) ([ADR 0018](adr/0018-version-1-scope.md)).

## Users

Event organisers: a RAYNET group or similar marshalling a walk or run. Net control, checkpoint marshals and sweep vehicles, typically 5 to 20 stations, on kit and channels the organiser provisions ([ADR 0020](adr/0020-event-organisers.md)). Participants are not members. If they carry MeshCore radios, the repeaters carry their traffic as usual and Meshkeep does nothing else for them.

## Parts

```
  app <--BLE/USB/WiFi--> companion ~~LoRa~~ repeaters ~~LoRa~~ depot
                              |                                 |
                              +--- close-range sync (deferred) --+
```

- **Repeaters** run stock firmware. The organiser's own may carry an event region; public ones are used as they are.
- **Companions** run stock firmware, with the outbox and sync in the app while it is connected, or the Meshkeep build, which runs both on the radio.
- **Depots** are ESP32-S3 or nRF52 LoRa boards that store channel ciphertext they cannot read and hand it back ([ADR 0008](adr/0008-depot-hardware.md)). A depot can also be a repeater.
- **The app** is a fork of MeshCore Open (below).
- **Close-range sync (deferred).** ESP-NOW links an ESP32 companion or depot to a depot within tens of metres, for bulk sync: depots beacon, a session authenticated with the channel's depot keys lists by arrival index and exchanges by content hash, and a companion stores its outbox first. Depots listen whenever on, unless the organiser turns it off; companions only when the member turns it on ([ADR 0011](adr/0011-esp-now.md), [wire format](wire-format.md#10-esp-now-sync)). Deferred past version 1.

## Trust and provisioning

Before the event the organiser creates the channel and provisions each depot off air with its keys and the event's area paths, from the app over USB or BLE or from the depot's web page, through the companion sub-protocol and behind a password the organiser sets when first claiming the depot ([wire format](wire-format.md#8-depot-provisioning), [ADR 0033](adr/0033-depot-provisioning.md)). The app chooses each depot's ID and pins it in the invite. The app produces the invite: a `MESHKEEP:` string carrying the channel secret, validity window, pinned depot IDs, region and event name, shown as a QR code in person or shared in a closed organisers' group, never over MeshCore ([wire format](wire-format.md#9-invite)).

Anyone holding the invite is a member, so it is handled like a password. Members are trusted: any member could impersonate another or forge a Stored mark, and the design makes that visible rather than impossible. Depots hold only keys derived one way from the channel secret, so a stolen depot reads nothing ([ADR 0016](adr/0016-keyed-admission.md)).

A higher invite version, by QR or on air, retires a depot. A new channel secret closes the event or shuts out a lost radio or depot.

## Messages

A message is one MeshCore group datagram (`GRP_DATA`) on the channel's normal hash, encrypted with the channel key as usual, plus a 16-byte admission trailer that only members and the channel's depots can produce. Stock receivers ignore the trailer. Inside, a second layer adds a 64-bit tag and a per-message nonce ([ADR 0005](adr/0005-message-format.md)). A message is identified by sender key prefix, sender epoch, sequence and digest. Up to 101 bytes of text fit in one packet; up to 359 as one RaptorQ-coded message of up to five pieces ([ADR 0019](adr/0019-raptorq-v1.md)).

### Lifecycle

1. The sender floods the message, scoped to the event region if there is one. After a restart, a saved flood without transmission confirmation may go out once more. The sender records that second attempt before handing it to the radio, so further restarts cannot repeat it ([outbox](state-machines.md#1-outbox-sender-per-message)).
2. Depots that hear it check the trailer, write it, then announce its hash prefix zero-hop and back along the path it arrived by ([ADR 0006](adr/0006-depot-announcements.md)). The hash leaves out the 2-byte MeshCore MAC, which a depot cannot check, so copies that differ only there are one packet ([ADR 0032](adr/0032-content-hash.md)).
3. The sender learns a path from the announcement. It counts the announced pieces only after confirming the pinned depot's store epoch. Every piece needs a confirmed copy before the message shows Stored.
4. With no announcement, the sender checks with a depot along a known path and resends along it if the depot lacks it. With no known path it can seek a pinned depot zero-hop ([ADR 0038](adr/0038-seeking-a-depot.md)).
5. The sender keeps its copy until every depot holding it answers a check, in the same store epoch, that it has evicted it, or 30 days, or until its outbox of 32 messages needs the room for a new one, oldest Stored first ([ADR 0037](adr/0037-outbox-room-and-the-not-storing-mark.md)). If a depot's epoch changes or it is retired, the message goes back to step 4.

Stock companions send the moment they are handed a packet, so every Meshkeep node shares the channel by rule: it waits a turnaround after anything it hears, a depot spaces the packets of a reply so the repeaters on the path can pass each one on, a member makes one request at a time, and a member that is behind asks again on its own timer instead of waiting for an announcement ([ADR 0036](adr/0036-sharing-the-channel.md), [state machines](state-machines.md#sharing-the-channel)).

### States

| State | Meaning |
|---|---|
| Queued | in the outbox, not yet confirmed transmitted |
| Sent | heard repeated, listed by a depot, or reported transmitted by a Meshkeep radio |
| Waiting for a depot | no path to a pinned depot yet, for up to 30 minutes; a sender that has never heard one resends zero-hop to find it ([ADR 0038](adr/0038-seeking-a-depot.md)) |
| No depot in reach | copy held; sent again when a depot is reachable or the user asks |
| Stored (n) | every piece held by at least n pinned depots |
| Expired | every depot that held it has confirmed it evicted |

No visible progress state comes from a timer: the outbox keeps checking in the background, but the user sees Sent, or Waiting for a depot, only after one of those confirmations. Two timer-driven states are warnings, not progress: No depot in reach, when no confirmation or depot answer came in time, and Waiting for a depot, when a confirmed message finds no path to a depot. There is no failed state and no unbounded retry. The full machine is in [state machines](state-machines.md#1-outbox-sender-per-message).

### Catching up

On every reconnect a member checks each pinned depot before showing the channel as up to date (an announcement showing nothing new will do, otherwise a list), and shows when it last checked. It also notices gaps from sequence jumps and announcements listing something it lacks. It fetches what it lacks along a path after a short random wait, in case another member's fetch brings it first. A member far behind asks for an area push: the depot sends a RaptorQ-coded batch through the area's repeater and everyone nearby fills their own gaps. A late joiner pulls the last 64 packets over LoRa; older history on request. Close-range sync at a depot is deferred past version 1.

## Depots

- Store each admitted packet once, by hash, in an append-only log shared by all channels, evicting oldest first ([depot store](depot-store.md)). Write, sync, then announce.
- Announce with a store epoch, send counter and running time instead of a clock, the age of the oldest packet held, and a fingerprint of the set. Each depot announces on its own timers, whatever the channel's other depots do.
- Answer list, get, check, need and push requests, within reply limits and a replay cache that bound abuse; requests are stamped with the depot's running time, so a recorded one goes stale whatever the depot sends.
- Sync with other depots (close-range over ESP-NOW and LoRa reconciliation) is deferred from version 1; packets taken from another depot are not announced.
- ESP32 depots serve a status and provisioning page on their own WiFi access point, switched on for a while after boot, a button press or a CLI command ([web interface](web-interface.md)); nRF52 depots have no WiFi.

## Keeping traffic local

1. Scope the initial flood and any restart repeat to the event region when one is configured.
2. Use known paths or zero-hop transmissions for checks and repair.
3. Targeted local broadcast: a packet sent along a path ending at a chosen repeater is transmitted once by it and heard by everyone near it.
4. 2-byte path hashes, so a path names one repeater.

See [ADR 0009](adr/0009-keeping-traffic-local.md). Without a region, floods reach public repeaters across a wide area; [airtime](airtime.md) gives the cost.

## Public repeaters

Public repeaters are used exactly as their owners run them; nobody is asked to change anything ([ADR 0021](adr/0021-public-repeaters.md)). A configured event region limits floods to repeaters carrying the region, except on firmware older than 1.10 ([open questions](open-questions.md)). Stock repeaters forward path-routed packets regardless of regions ([firmware facts](firmware-facts.md#repeaters)), so checks, catch-up, announcements and resends go through a public repeater whenever that is a station's best route to the depot: a checkpoint in a dip reaching net control through a hilltop public repeater, say.

A station learns such a path only from depot announcements: ones the depot sends along area paths the organiser provisioned, ones sent back along an unscoped flood's arrival path, or either overheard at any hop. A learned path is a candidate until a reply comes back along it.

A public repeater sees only ciphertext, cannot get anything stored or forge depot traffic, and at worst drops, delays or replays packets, which the guarantee already handles.

## The app

meshkeep-app is a fork of [MeshCore Open](https://github.com/zjs81/meshcore-open), the MIT-licensed Flutter client for Android, iOS, desktop and the web (Web Bluetooth or Web Serial), tracking its releases ([ADR 0025](adr/0025-app-forks-meshcore-open.md)). It is also an ordinary MeshCore client: ordinary channels and direct messages work exactly as upstream, best effort ([ADR 0023](adr/0023-app-is-a-meshcore-client.md)). Meshkeep channels are added on top through a Flutter-Rust bridge to the protocol core ([ADR 0015](adr/0015-rust-core.md)). They are grouped under the event name and show per-message states and "checked with depot at"; ordinary chats never show Stored, and their compose field reads "Best effort". On ESP32 radios with Meshkeep firmware a browser can also use a small page the radio serves over local WiFi, built on the WebAssembly core and talking the companion protocol over a WebSocket; it covers Meshkeep channels only ([web interface](web-interface.md), [ADR 0034](adr/0034-web-interface.md)).

Organisers run events from the app's Organiser section, the organiser console: each event is a plan holding the current invite and each depot's label, area paths, state and last visit. From it the organiser creates, reissues and shares invites, retires depots, replaces the event under a new secret, provisions depots and watches a health dashboard built from what the organiser's radio hears on air and what each depot reported at its last visit. Plans move between devices and organisers as files sealed under a passphrase. The app's web build, opening on this section, is published with the website at `meshkeep.github.io/console`; it reaches radios by Web Serial and Web Bluetooth in Chromium, and keeps every stored secret encrypted under a console passphrase ([web console](web-console.md), [ADR 0035](adr/0035-organiser-console.md)).

## Firmware

The Meshkeep firmware is a fork of meshcore-dev that tracks upstream releases and never diverges on air; each release is tested against stock repeaters and companions ([ADR 0007](adr/0007-firmware-fork-policy.md)). The protocol is one Rust library, linked into the firmware, compiled to WebAssembly for the browser and bridged into the app ([ADR 0015](adr/0015-rust-core.md)). The boundary is one sans-IO facade with a C ABI for the firmware and bridges for the app and browser ([core interface](core-interface.md), [ADR 0030](adr/0030-core-boundary.md)). The app drives a Meshkeep radio through one sub-protocol added to the stock companion protocol, which stock apps never see ([companion protocol](companion-protocol.md), [ADR 0031](adr/0031-companion-sub-protocol.md)). Upstream is meshcore-dev only ([ADR 0013](adr/0013-name-and-upstream.md)).

## Privacy

Compared with a plain MeshCore private channel, Meshkeep is equal or better on content: no ECB patterns, 64-bit authentication against outsiders, and Stored learned from a broadcast that links no sender to a message. Depot traffic is encrypted, so an observer sees a depot talking but not which packets.

It accepts three exposures:

- Members transmit to catch up, so a request shows that someone near a repeater follows the depot.
- A depot is an archive: someone who steals the channel secret later can fetch what depots still hold. A fresh secret per event bounds this.
- Announcements show, per depot, how busy it is and which areas it announces to.

## Build order

The build order and progress are tracked in [the roadmap](https://github.com/meshkeep/meshkeep-spec/issues/96) and its epics. See [ADR 0022](adr/0022-firmware-first-demo.md) and [ADR 0029](adr/0029-early-field-test.md).
