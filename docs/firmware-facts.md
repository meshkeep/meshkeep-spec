# Firmware facts

What the upstream firmware actually does, checked in the source. Line links point at meshcore-dev/MeshCore commit [`a292187`](https://github.com/meshcore-dev/MeshCore/tree/a2921870ce519bc05db29e1a8aa6d717ba19624c) (main, 2026-12-03). Recheck these when upstream moves.


## Repeaters

| Fact | Source |
|---|---|
| Any packet sent along a known path is forwarded by the next hop, whatever its payload type. | [src/Mesh.cpp L78][M-direct] |
| Group datagrams (`GRP_DATA`) are flood-forwarded like group text, whether or not the repeater has the channel key. | [src/Mesh.cpp L225-248][M-grp] |
| Custom raw packets (`RAW_CUSTOM`) are only accepted along a known path and never flooded. | [src/Mesh.cpp L292-295][M-raw] |
| Unknown payload types are never flooded. | [src/Mesh.cpp L328][M-unknown] |
| A packet's identity for duplicate suppression is SHA-256 over payload type and payload, not the route. | [src/Packet.cpp L41-48][M-hash] |
| Repeaters remember the last 160 packet hashes and will not forward a repeat. | [src/helpers/SimpleMeshTables.h L9][M-seen] |
| Default flood limits are 64 hops, scoped or not. Operators can lower them, and some do. | [examples/simple_repeater/MyMesh.cpp L1042-1043][M-fmax] |

## Regions (flood scopes)

| Fact | Source |
|---|---|
| A scoped flood carries a 16-bit code: HMAC-SHA256 of payload type and payload under the region key. Hashtag region keys are SHA-256 of the name. | [src/helpers/TransportKeyStore.cpp][M-tk] |
| Unscoped floods pass by default (wildcard allows flood). | [src/helpers/RegionMap.cpp L48][M-wild] |
| A repeater drops a scoped flood whose code matches none of its configured regions. A repeater with no regions drops all scoped floods. | [src/helpers/RegionMap.cpp L190-205][M-match], [examples/simple_repeater/MyMesh.cpp L568][M-drop] |
| Repeaters before 1.10 have no regions and forward scoped floods like any other (reported by operators, not checked in source). | |
| The companion applies one scope to all its floods, channel data included. Per-channel scope is a TODO upstream. | [examples/companion_radio/MyMesh.cpp L502][M-scope], [src/helpers/BaseChatMesh.cpp L578-579][M-gdscope] |
| The app can force unscoped sends. | [examples/companion_radio/MyMesh.cpp L1978][M-unscoped] |

## Stock companion

| Fact | Source |
|---|---|
| The app can send channel datagrams, flooded or along a path (`CMD_SEND_CHANNEL_DATA`, present in companion 1.18). | [examples/companion_radio/MyMesh.cpp L1189][M-cd] |
| Maximum channel datagram data is 165 bytes. | [src/MeshCore.h L21][M-max] |
| Received channel data is queued for the app while it is away, but the queue holds 16 frames and drops the oldest channel message when full. | [examples/companion_radio/MyMesh.h L62][M-oq], [MyMesh.cpp L225-231][M-oqdrop] |
| Raw packets reach the app only while it is connected; otherwise they are dropped. | [examples/companion_radio/MyMesh.cpp L819-835][M-rawapp] |
| Anonymous requests are signed with the node's own key, so the recipient learns who asked. | [src/helpers/BaseChatMesh.cpp L663][M-anon] |
| The app can transmit any packet it builds (`CMD_SEND_RAW_PACKET`, present in companion 1.18). | [examples/companion_radio/MyMesh.cpp L2036][M-rawpkt] |
| The companion reports every packet it receives to a connected app, before any filtering (`PUSH_CODE_LOG_RX_DATA`). | [examples/companion_radio/MyMesh.cpp L292][M-rxlog], [src/Dispatcher.cpp L199][M-disp] |
| WiFi builds join an existing network as a client and serve the companion protocol over TCP. No access point mode, no web page. | [examples/companion_radio/main.cpp L258][M-wifi], [src/helpers/wifi/SerialWifiInterface.cpp L6][M-tcp] |

## Room server

| Fact | Source |
|---|---|
| Keeps the last 32 posts in a RAM ring. Not a basis for depot storage. | [examples/simple_room_server/MyMesh.h L70, L110][M-room] |

## ESP-NOW

| Fact | Source |
|---|---|
| Repeaters can be built with an ESP-NOW bridge that rebroadcasts mesh packets to other bridges. | [examples/simple_repeater/MyMesh.cpp L219][M-bridge] |
| The bridge separates networks with XOR against a shared secret and a Fletcher-16 check. That is isolation, not security. | [src/helpers/bridges/ESPNowBridge.h L18][M-xor] |
| There is also an ESP-NOW radio driver, so a mesh node can run over ESP-NOW alone. | [src/helpers/esp32/ESPNOWRadio.cpp][M-enr] |

## UK network

Community guides give the UK/EU Narrow preset: 869.618 MHz, 62.5 kHz, SF8, CR 4/8. At those settings a full packet takes about 1.8 s on air.

[M-direct]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L78
[M-grp]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L225-L248
[M-raw]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L292-L295
[M-unknown]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L328
[M-hash]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Packet.cpp#L41-L48
[M-seen]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/SimpleMeshTables.h#L9
[M-fmax]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L1042-L1043
[M-tk]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/TransportKeyStore.cpp
[M-wild]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/RegionMap.cpp#L48
[M-match]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/RegionMap.cpp#L190-L205
[M-drop]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L568
[M-scope]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L502
[M-gdscope]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/BaseChatMesh.cpp#L578-L579
[M-unscoped]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1978
[M-cd]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1189
[M-max]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/MeshCore.h#L21
[M-oq]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.h#L62
[M-oqdrop]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L225-L231
[M-rawapp]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L819-L835
[M-anon]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/BaseChatMesh.cpp#L663
[M-wifi]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/main.cpp#L258
[M-tcp]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/wifi/SerialWifiInterface.cpp#L6
[M-room]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_room_server/MyMesh.h#L70
[M-bridge]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L219
[M-xor]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/bridges/ESPNowBridge.h#L18
[M-enr]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/esp32/ESPNOWRadio.cpp
[M-rawpkt]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L2036
[M-rxlog]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L292
[M-disp]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Dispatcher.cpp#L199
