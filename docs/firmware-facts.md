# Firmware facts

What the upstream firmware actually does, checked in the source. Line links point at meshcore-dev/MeshCore commit [`a292187`](https://github.com/meshcore-dev/MeshCore/tree/a2921870ce519bc05db29e1a8aa6d717ba19624c) (main, 2026-12-03). Recheck these when upstream moves.

## Packet header and paths

| Fact | Source |
|---|---|
| The header byte is route type in bits 1-0 (0 transport flood, 1 flood, 2 direct, 3 transport direct), payload type in bits 5-2, version in bits 7-6 (0 for version 1). So a direct `GRP_DATA` (0x06) is 0x1A and a direct `RAW_CUSTOM` (0x0F) is 0x3E. | [src/Packet.h L8-17, L25, L32, L34][M-hdr] |
| `path_len` is the hash count in bits 5-0 and hash size - 1 in bits 7-6. Size 4 is reserved; a received packet with bits 7-6 set to 3 is dropped. | [src/Packet.h L79-83][M-plen], [src/Dispatcher.cpp L165-176][M-parse] |
| Zero-hop is a direct packet with hash count 0. Stock firmware writes `path_len` 0 (`sendZeroHop`), the value legacy firmware uses ([src/Dispatcher.cpp L166][M-parse]), but receivers test only the count, so 0x40 is also zero-hop. | [src/Mesh.cpp L717-726][M-zh], [L78][M-direct] |
| A zero-hop `GRP_DATA` is deduplicated by the seen table, decrypted with every matching channel and passed to the app, then dropped: `routeRecvPacket` forwards floods only. The companion reports its path byte to the app as 0xFF. | [src/Mesh.cpp L225-250][M-grp0], [L344-357][M-route], [examples/companion_radio/MyMesh.cpp L604][M-cdpath] |
| A zero-hop `RAW_CUSTOM` is deduplicated and passed to a connected app (`PUSH_CODE_RAW_DATA`), never forwarded. A direct `RAW_CUSTOM` with hashes left in its path is only forwarded, by the node it names next and only if that node forwards (`allowPacketForward`: false in the base class, the repeat setting on companions, true on repeaters unless forwarding is disabled); it never reaches any app except through `PUSH_CODE_LOG_RX_DATA`. | [src/Mesh.cpp L292-299][M-raw0], [L78-110][M-direct], [examples/companion_radio/MyMesh.cpp L819-838][M-rawpush], [src/Mesh.cpp L14-16][M-fwdbase], [L89][M-fwd], [examples/companion_radio/MyMesh.cpp L474-476][M-crep] |

## Repeaters

| Fact | Source |
|---|---|
| Any packet sent along a known path is forwarded by the next hop, whatever its payload type, with two exceptions: TRACE has its own branch, and direct CONTROL packets with bit 0x80 set in the first payload byte are zero-hop only and never forwarded. | [src/Mesh.cpp L78][M-direct], [L42-68][M-trace], [L70-76][M-ctl] |
| Group datagrams (`GRP_DATA`) are flood-forwarded like group text, whether or not the repeater has the channel key. | [src/Mesh.cpp L225-248][M-grp] |
| Custom raw packets (`RAW_CUSTOM`) are only accepted along a known path and never flooded. | [src/Mesh.cpp L292-295][M-raw] |
| Unknown payload types are never flooded. | [src/Mesh.cpp L328][M-unknown] |
| A packet's identity for duplicate suppression is SHA-256 over payload type and payload, truncated to 8 bytes, not the route. TRACE packets also hash `path_len`. | [src/Packet.cpp L41-48][M-hash], [src/MeshCore.h L7][M-hashsize] |
| Repeaters remember the last 160 packet hashes and will not forward a repeat. | [src/helpers/SimpleMeshTables.h L9][M-seen] |
| Regions and scopes apply only to floods. A packet sent along a path is forwarded by the repeater its path names next, whatever transport codes it carries and whatever regions the repeater holds; every region check in `allowPacketForward` is guarded by `isRouteFlood()`. Apart from the seen table, only `disable_fwd` stops it. So a stock public repeater relays Meshkeep's path-routed traffic with no configuration. | [src/Mesh.cpp L78-110][M-direct] (the forward test is [L89][M-fwd]), [examples/simple_repeater/MyMesh.cpp L562-571][M-allowfwd], [L682-694][M-rxregion] |
| A direct packet with an empty path is processed by every node that hears it and forwarded by none. | [src/Mesh.cpp L78-110][M-direct], [L344-357][M-route] |
| Repeaters default to an airtime factor of 1.0. The dispatcher's budget is a token bucket, not a rolling-hour count: capacity is one hour times `1 / (1 + factor)` (30 min at 1.0, 6 min at 9), full at boot, refilled continuously at the same rate. So in one rolling hour a node can transmit up to about twice the nominal share: up to 100% at factor 1.0, about 20% at factor 9. The factor is clamped to 0 to 9. | [examples/simple_repeater/MyMesh.cpp L1027][M-rpaf], [src/Dispatcher.cpp L25-27, L38-53][M-budget], [src/Dispatcher.h L174][M-window], [src/helpers/CommonCLI.cpp L111][M-afclamp] |
| A repeater passes on a direct packet after a random delay, uniform from 0 to 5 t, where t is the packet's estimated airtime times `direct_tx_delay_factor` (default 0.3): up to 1.5 airtimes. Floods use `tx_delay_factor` the same way. | [examples/simple_repeater/MyMesh.cpp L675-682][M-rtdelay], [L1030][M-dtxf] |
| Before sending, the dispatcher asks the radio whether it is receiving. If so it tries again after a random 120, 240 or 360 ms, and once the channel has been busy for more than 4 s it sends anyway. | [src/Dispatcher.cpp L289-305][M-cad], [L62-64][M-cadmax], [src/Mesh.cpp L29-31][M-cadretry] |
| An SX1262 reports that it is receiving from its preamble-detected or header-valid flag, so a transmission is not noticed until the radio has detected its preamble: carrier sense is blind for the first symbols of every packet. The preamble is 32 symbols at SF8 and below and 16 above ([UK network](#uk-network), [src/helpers/radiolib/RadioLibWrappers.h L60][M-pre]): 148.5 ms with its sync symbols on UK/EU Narrow. | [src/helpers/radiolib/CustomSX1262.h L108-140][M-isrx] |
| Default flood limits are 64 hops, scoped or not, and 8 hops for adverts. Operators can lower them, and some do. | [examples/simple_repeater/MyMesh.cpp L1042-1044][M-fmax] |

## Regions (flood scopes)

| Fact | Source |
|---|---|
| A scoped flood carries a 16-bit code: HMAC-SHA256 of payload type and payload under the region key. The region key is 16 bytes. For a hashtag region it is the first 16 bytes of SHA-256 of the name including the leading `#`; a name stored without `#` gets one added before hashing. Names starting `$` are private regions with stored keys. | [src/helpers/TransportKeyStore.h L8][M-tkh], [src/helpers/TransportKeyStore.cpp L37-50][M-tk], [src/helpers/RegionMap.cpp L172-188][M-rkeys] |
| Region names allow only `-`, `$`, `#`, digits and bytes from `A` upwards (letters, `_` and others); space, `.`, `/`, `:` and most punctuation are refused. A name is stored in 31 bytes, so at most 30 characters including any `#`; a longer one is cut short silently, which changes its key. Names are case-sensitive for the key. A repeater holds at most 32 regions. | [src/helpers/RegionMap.cpp L52-55, L149-170][M-rname], [src/helpers/RegionMap.h L7-18][M-rmh] |
| `region put <name>` adds a region that allows floods and takes effect at once. It is written to flash only by `region save` or `region default <name>`; regions load from flash at boot. `region remove <name>` deletes it; the leading `#` is ignored when matching. | [src/helpers/CommonCLI.cpp L929, L974-985, L994-1017][M-rcli], [examples/simple_repeater/MyMesh.cpp L1088][M-rload], [src/helpers/RegionMap.cpp L208-212][M-rfind] |
| Unscoped floods pass by default (wildcard allows flood). | [src/helpers/RegionMap.cpp L48][M-wild] |
| A repeater drops a scoped flood whose code matches none of its configured regions. A repeater with no regions drops all scoped floods. | [src/helpers/RegionMap.cpp L190-205][M-match], [examples/simple_repeater/MyMesh.cpp L568][M-drop] |
| Repeaters before 1.10 have no regions and forward scoped floods like any other (reported by operators, not checked in source). | |
| A scoped flood's transport codes are the region code and 0. The region code is the first 2 bytes of the HMAC, with 0x0000 and 0xFFFF reserved (mapped to 0x0001 and 0xFFFE). | [src/helpers/TransportKeyStore.cpp L4-18][M-tk], [examples/companion_radio/MyMesh.cpp L478-487][M-codes] |
| The companion applies one scope to all its floods, channel data included. Per-channel scope is a TODO upstream. | [examples/companion_radio/MyMesh.cpp L502][M-scope], [src/helpers/BaseChatMesh.cpp L578-579][M-gdscope] |
| The companion scopes its own floods with the app's session override (`CMD_SET_FLOOD_SCOPE_KEY`) if set, else its default scope. The app can read the default scope, name and 16-byte key, with `CMD_GET_DEFAULT_FLOOD_SCOPE`; an empty reply means none. | [examples/companion_radio/MyMesh.cpp L495-498, L509][M-scopepick], [L1969-1976][M-scopeset], [L1997-2005][M-scopeget] |
| The app can force unscoped sends. | [examples/companion_radio/MyMesh.cpp L1978][M-unscoped] |

## Stock companion

| Fact | Source |
|---|---|
| The app can send channel datagrams, flooded or along a path (`CMD_SEND_CHANNEL_DATA`, present in companion 1.18). The firmware builds the payload itself, so nothing can follow the ciphertext; Meshkeep sends its own packets with `CMD_SEND_RAW_PACKET` instead. | [examples/companion_radio/MyMesh.cpp L1189][M-cd], [src/helpers/BaseChatMesh.cpp L556-585][M-sgd] |
| Channel receivers reject ciphertext that is not a multiple of 16 bytes, check the 2-byte MAC over all ciphertext bytes, then decrypt all of them. | [src/Utils.cpp L147-175][M-mtd] |
| `GRP_DATA` is rejected only if `data_len` exceeds the decrypted length minus 3; extra decrypted blocks are ignored. The app is given exactly `data_len` bytes, and data over 167 bytes is dropped. | [src/helpers/BaseChatMesh.cpp L443-460][M-gdr], [examples/companion_radio/MyMesh.cpp L106, L588-614][M-cdr] |
| Maximum channel datagram data is 165 bytes. | [src/MeshCore.h L21][M-max] |
| Companion protocol frames are at most 176 bytes. So a received packet reaches the app only if its raw length is at most 173 bytes, and the app can transmit a raw packet of at most 174 bytes. | [src/helpers/BaseSerialInterface.h L5][M-frame], [MyMesh.cpp L293][M-rxlog], [MyMesh.cpp L2036][M-rawpkt] |
| Channel secrets set or read over the companion protocol are 16 bytes. A 32-byte set returns unsupported. | [examples/companion_radio/MyMesh.cpp L1743-1769][M-chan] |
| A companion has a fixed number of channel slots, set per build (`MAX_GROUP_CHANNELS`, 40 in most companion builds) and reported to the app in device info. A slot with an empty name is free. `CMD_SET_CHANNEL` writes a name (32 bytes) and a 16-byte secret to a given slot and saves it; an index out of range returns not found. | [examples/companion_radio/MyMesh.cpp L1052][M-maxch], [L1758-1771][M-setch], [src/helpers/BaseChatMesh.cpp L952-964][M-setch2] |
| The companion decrypts group packets only for channels held in a slot: the channel hash is matched against non-empty slots only. So channel data is queued for an absent app only for a channel in a slot. | [src/Mesh.cpp L237][M-grpsearch], [src/helpers/BaseChatMesh.cpp L405-419][M-chsearch] |
| Channel data reaches the app as `RESP_CODE_CHANNEL_DATA_RECV` (27) with its 16-bit `data_type`, a different frame from channel text (`RESP_CODE_CHANNEL_MSG_RECV_V3`, 17). | [examples/companion_radio/MyMesh.cpp L588-624][M-cdrframe] |
| Received channel data is queued for the app while it is away, but the queue holds 16 frames and drops the oldest channel message when full. | [examples/companion_radio/MyMesh.h L62][M-oq], [MyMesh.cpp L225-231][M-oqdrop] |
| Raw packets reach the app only while it is connected; otherwise they are dropped. A raw payload reaches the app only if it is at most 172 bytes: the frame is payload plus 4, and every serial, BLE and WiFi `writeFrame` drops frames over 176. | [examples/companion_radio/MyMesh.cpp L818-835][M-rawapp] |
| Companions also default to an airtime factor of 1.0, with the same token bucket. The app can set it (`CMD_SET_TUNING_PARAMS`). | [examples/companion_radio/MyMesh.cpp L904][M-cpaf], [L1461-1470][M-tune] |
| The app can set the path hash size used for floods the companion firmware builds: 1, 2 or 3 bytes (`CMD_SET_PATH_HASH_MODE`). It does not apply to `CMD_SEND_RAW_PACKET`, whose path size is whatever the app writes in `path_len` (bits 7-6 are hash size - 1). Repeaters append hashes of the size the packet carries. | [src/Packet.h L79][M-phs], [src/Mesh.cpp L344-357][M-route], [examples/companion_radio/MyMesh.cpp L1495-1500][M-phm], [L478-504][M-codes] |
| Anonymous requests are not signed. They carry the sender's public key in clear and are encrypted with a 2-byte MAC under the shared secret of the two keys, so the recipient learns who asked. | [src/helpers/BaseChatMesh.cpp L663][M-anon], [src/Mesh.cpp L526-533][M-anonfmt] |
| The app can transmit any packet it builds (`CMD_SEND_RAW_PACKET`, present in companion 1.18). Unlike the firmware's own sends, it does not mark the packet seen, so the sender's companion processes its own flood when a repeater passes it back. | [examples/companion_radio/MyMesh.cpp L2036][M-rawpkt], [src/Mesh.cpp L651][M-mark] |
| `CMD_SEND_RAW_PACKET` queues the packet with the priority given and no delay: it goes as soon as the dispatcher finds the channel clear, and the app is not told when. | [examples/companion_radio/MyMesh.cpp L2036-2041][M-rawsend] |
| The companion reports every packet it receives to a connected app, before any filtering, if its raw length is at most 173 bytes (`PUSH_CODE_LOG_RX_DATA`). | [examples/companion_radio/MyMesh.cpp L292][M-rxlog], [src/Dispatcher.cpp L199][M-disp] |
| WiFi builds join an existing network as a client and serve the companion protocol over TCP. No access point mode, no web page. | [examples/companion_radio/main.cpp L258][M-wifi], [src/helpers/wifi/SerialWifiInterface.cpp L6][M-tcp] |

## Companion protocol codes

What the [companion protocol](companion-protocol.md) extends.

| Fact | Source |
|---|---|
| Command codes in use are 1 to 43, 50 to 52 and 54 to 66 (`CMD_RUN_CLI_COMMAND`, v14+). 44 to 49 are parked, "potentially for WiFi operations"; 53 is unassigned. | [examples/companion_radio/MyMesh.cpp L9-68][M-cmds] |
| Response codes in use are 0 to 29; push codes are 0x80 to 0x90. Nothing is assigned from 0x30 to 0x7F or above 0x90. | [examples/companion_radio/MyMesh.cpp L75-104, L117-133][M-resps] |
| An unknown command is answered `RESP_CODE_ERR` (1) with `ERR_CODE_UNSUPPORTED_CMD` (1), a 2-byte frame. | [examples/companion_radio/MyMesh.cpp L2050-2052][M-unkcmd], [L135][M-errcodes], [L158-163][M-errframe] |
| There is no binary extension mechanism. `CMD_RUN_CLI_COMMAND` passes a text line to the companion's CLI; `CMD_APP_START` bytes 1 to 7 are "reserved future". | [examples/companion_radio/MyMesh.cpp L1107-1113][M-cli], [L1064-1067][M-appstart] |
| `CMD_DEVICE_QUERY` is answered with `FIRMWARE_VER_CODE` (14 at this commit), the channel slot count, the build date, manufacturer and a 20-byte version string. | [examples/companion_radio/MyMesh.cpp L1044-1063][M-devinfo], [examples/companion_radio/MyMesh.h L7][M-verc] |
| The command buffer is 177 bytes. Over USB serial a longer incoming frame is truncated to 176 bytes; over WiFi it is skipped; over nRF52 BLE an overflow is drained. | [examples/companion_radio/MyMesh.h L243][M-cmdbuf], [src/helpers/ArduinoSerialInterface.cpp L58-66][M-serrx], [src/helpers/wifi/SerialWifiInterface.cpp L130-133][M-wifirx], [src/helpers/nrf52/SerialBLEInterface.cpp L387-388][M-blerx] |
| ESP32 BLE builds set the local MTU to `MAX_FRAME_SIZE` (176), so the negotiated ATT MTU is at most 176 and one write or notification carries at most 173 bytes of frame. nRF52 builds request maximum bandwidth (`BANDWIDTH_MAX`), which allows a larger MTU. | [src/helpers/esp32/SerialBLEInterface.cpp L29][M-blemtu], [src/helpers/nrf52/SerialBLEInterface.cpp L138][M-blebw] |
| USB serial cannot tell whether an app is attached: `isConnected` always returns true. WiFi reports its TCP client. | [src/helpers/ArduinoSerialInterface.cpp L16-18][M-sercon], [src/helpers/wifi/SerialWifiInterface.cpp L170-172][M-wificon] |
| BLE companions require pairing with a passkey and MITM protection: ESP32 sets a static PIN with `ESP_LE_AUTH_REQ_SC_MITM_BOND`; nRF52 sets the UART service to `SECMODE_ENC_WITH_MITM`. | [src/helpers/esp32/SerialBLEInterface.cpp L31-33][M-blesec32], [src/helpers/nrf52/SerialBLEInterface.cpp L184][M-blesec52] |
| `CMD_REBOOT` needs only the word `reboot` after the code, with no authentication, on every companion interface. | [examples/companion_radio/MyMesh.cpp L1503][M-reboot] |
| `CMD_SET_DEVICE_TIME` refuses a time earlier than the RTC's current time with `ERR_CODE_ILLEGAL_ARG`. | [examples/companion_radio/MyMesh.cpp L1278-1287][M-settime] |
| Over serial a frame from the app is `<`, a 2-byte little-endian length and the frame; one to the app is `>`, the length and the frame. Bytes before a `<` are skipped. | [src/helpers/ArduinoSerialInterface.cpp L24-72][M-serframe] |
| A companion serves several interfaces at once (`MultiSerialInterface`). USB serial is one of them only in builds that define `ENABLE_USB_INTERFACE`; for the Heltec V3 and V4, RAK4631 and T3-S3 upstream defines it only in the `companion_radio_usb` builds, not the BLE or WiFi ones. | [examples/companion_radio/main.cpp L20-22, L72-76, L266-271][M-multi], [variants/heltec_v3/platformio.ini L151-220][M-hv3envs] |
| The repeater's USB serial is a line CLI, not companion framing: characters are echoed, a line ends at `\r`, the buffer is 160 bytes, and the reply is printed as text. No command the CLI matches starts with `<`. | [examples/simple_repeater/main.cpp L20, L120-165][M-rptcli], [examples/simple_repeater/MyMesh.cpp L1334-1421][M-rptcmd], [src/helpers/CommonCLI.cpp L183-450][M-clicmds] |

## MeshCore Open

Checked at zjs81/meshcore-open commit [`0d460af`](https://github.com/zjs81/meshcore-open/tree/0d460af69ec002747618df64e2014fdb5206d758) (main, 2026-12-07).

| Fact | Source |
|---|---|
| Channel data frames are acted on only for data type 0xAE1C (images, when enabled) and 0x0100 (its games); any other data type is not shown. | [lib/connector/meshcore_connector.dart L7566-7585][O-cd], [lib/services/image_chunk_transport.dart L1384][O-img], [lib/games/chess/chess_link.dart L76][O-chess], [lib/games/game_packet.dart L8][O-gtype] |
| The app reads every channel slot of the connected companion to build its channel list. | [lib/connector/meshcore_connector.dart L6957-6990][O-getch] |
| The web release BETA-99.0.5 (`meshcore-open-99.0.5+31-web.zip`) holds `main.dart.js` of 15.2 MB (4.5 MB gzipped), CanvasKit renderers of 3.6 to 7.3 MB (1.5 to 2.9 MB gzipped; the smallest, skwasm, needs cross-origin isolation) and 2.2 MB of fonts. Measured from the release asset. | [release BETA-99.0.5][O-web] |

## Firmware hooks

What the fork uses to link in the core ([core interface](core-interface.md)).

| Fact | Source |
|---|---|
| `Dispatcher::logRxRaw(snr, rssi, raw, len)` is a virtual hook, empty in the base class, called with every raw frame the radio receives, before it is parsed or deduplicated. SNR and RSSI are floats. | [src/Dispatcher.h L160][M-rxhook], [src/Dispatcher.cpp L199][M-disp] |
| A parsed packet keeps its SNR as a signed byte holding SNR times four; the companion reports SNR to the app the same way, and RSSI as a signed byte. | [src/Packet.h L51, L92][M-snr], [src/Dispatcher.cpp L206][M-snrset], [examples/companion_radio/MyMesh.cpp L292-298][M-rxlog] |
| `sendPacket(packet, priority, delay_millis)` queues a packet for transmission. The queue sends, among packets that are due, the one with the lowest priority number. The packet manager reports how many queued packets are due (`getOutboundCount`). | [src/Dispatcher.h L182][M-send], [src/helpers/StaticPoolPacketManager.cpp L22-30][M-pq], [src/Dispatcher.h L94][M-obc] |
| Randomness comes from an `RNG` interface with `random(dest, sz)`. | [src/Utils.h L9-11][M-rng] |
| The RNG the companion hands its mesh is `StdRNG`: Arduino `random()`, seeded once at boot with 31 bits read from the radio. It is a PRNG, not a cryptographic source, so Meshkeep never uses it for keys, nonces or IDs. | [examples/companion_radio/main.cpp L115, L117, L162][M-stdrng], [src/helpers/ArduinoHelpers.h L27-35][M-stdrngc], [src/helpers/radiolib/RadioLibWrappers.cpp L46-47][M-seed] |
| On nRF52 builds with `USE_CC310_HW_CRYPTO`, `RadioNoiseListener` draws from the CC310 hardware generator (`nRFCrypto.Random`) and mixes in radio noise. | [src/helpers/radiolib/RadioLibWrappers.h L93-108][M-noise] |
| The repeater also overrides `logRxRaw`, as the companion does. | [examples/simple_repeater/MyMesh.cpp L598][M-replog], [examples/companion_radio/MyMesh.cpp L292][M-rxlog] |
| The millisecond clock returns `unsigned long`, 32 bits on both targets, so it wraps after about 49.7 days. | [src/Dispatcher.h L14-17][M-ms] |

## Storage

What the [depot store](depot-store.md) does not reuse.

| Fact | Source |
|---|---|
| ESP32 builds keep their files on SPIFFS. nRF52 builds keep them on LittleFS in internal flash (`InternalFS`), with a second LittleFS either on QSPI flash (`QSPIFLASH`) or, with `EXTRAFS`, on 100 KB of internal flash at 0xD4000 (`ExtraFS`). | [examples/companion_radio/main.cpp L91-111, L163-185][M-fs] |
| `EXTRAFS` is in the nRF52 base build flags (a build may unset it); ExtraFS builds use a linker script that ends the application at 0xD4000 instead of 0xED000. | [platformio.ini L93][M-extrafs], [boards/nrf52840_s140_v6.ld L8][M-ld], [boards/nrf52840_s140_v6_extrafs.ld L8][M-ldx] |
| The RAK4631 has no flash of its own; its variant names QSPI pins for an external chip and declares `EXTERNAL_FLASH_DEVICES IS25LP080D`, an 8 Mbit part that is not the RAK15001's, so a driver must identify the chip by its JEDEC ID. Upstream RAK4631 USB and BLE companion builds use ExtraFS; the Ethernet companion unsets `EXTRAFS` and uses the plain linker script. None uses external flash. | [variants/rak4631/variant.h L171-183][M-rakq], [variants/rak4631/platformio.ini L179-181, L201-207, L233-235][M-rakfs] |

## Room server

| Fact | Source |
|---|---|
| Keeps the last 32 posts in a RAM ring. Not a basis for depot storage. | [examples/simple_room_server/MyMesh.h L70, L110][M-room] |

## ESP-NOW

ESP-IDF and PlatformIO facts link to the tagged versions the pinned commit builds with.

| Fact | Source |
|---|---|
| Repeaters can be built with an ESP-NOW bridge that rebroadcasts mesh packets to other bridges. | [examples/simple_repeater/MyMesh.cpp L219][M-bridge] |
| The bridge separates networks with XOR against a shared secret and a Fletcher-16 check. That is isolation, not security. | [src/helpers/bridges/ESPNowBridge.h L18][M-xor] |
| There is also an ESP-NOW radio driver, so a mesh node can run over ESP-NOW alone. | [src/helpers/esp32/ESPNOWRadio.cpp][M-enr] |
| The bridge runs WiFi as a station, sets the channel from its `bridge_channel` setting (default 1 on repeaters), and sends to the broadcast address with no ESP-NOW encryption. Its frames start with the magic `C0 3E`. | [src/helpers/bridges/ESPNowBridge.cpp L33-61][M-brinit], [examples/simple_repeater/MyMesh.cpp L1054][M-brch], [src/helpers/bridges/BridgeBase.h L38][M-brmagic] |
| ESP32 builds use PlatformIO `espressif32@6.11.0` with the Arduino framework. That platform takes `framework-arduinoespressif32` 3.20017 (Arduino core 2.0.17), which is built on ESP-IDF v4.4.7. | [platformio.ini L57-59][M-pio], [platform-espressif32 v6.11.0 platform.json L81-86][E-plat], [arduino-esp32 2.0.17 tools/sdk/versions.txt L1][E-ver] |
| In ESP-IDF v4.4.7 an ESP-NOW frame carries at most 250 bytes of data, and a node holds at most 20 peers, of which at most 6 encrypted (the Arduino ESP32-S3 build configures 7). Encrypted broadcast is not supported. | [esp_now.h L48-51][E-limits], [Arduino ESP32-S3 sdkconfig L1258][E-enc], [ESP-NOW guide L56][E-guide] |
| A peer with channel 0 uses the channel the station or soft AP is on; any other value must equal it. So ESP-NOW shares the radio's one WiFi channel. | [esp_now.h L67-69][E-peer], [ESP-NOW guide L77][E-guide] |
| The default ESP-NOW rate is 1 Mbps. A unicast send succeeds once the frame is acknowledged at the MAC layer; delivery to the application is not guaranteed, so applications acknowledge and retransmit themselves. Espressif recommends sending the next frame only after the previous send callback. | [ESP-NOW guide L15, L82-85][E-guide] |

## WiFi and web

What the [web interface](web-interface.md) builds on.

| Fact | Source |
|---|---|
| ESP32 builds use `platformio/espressif32@6.11.0`, which builds with arduino-esp32 2.0.17 (ESP-IDF 4.4). Its prebuilt ESP32-S3 SDK enables access point mode and `esp_http_server` WebSocket support (`CONFIG_ESP_WIFI_SOFTAP_SUPPORT`, `CONFIG_HTTPD_WS_SUPPORT`); checked in the framework-arduinoespressif32 3.20017 package, `tools/sdk/esp32s3/sdkconfig` L1049, L1256. | [platformio.ini L59][M-esp32plat] |
| Repeater and room server builds on ESP32 have `start ota`: it opens an open access point `MeshCore-OTA` (no password) and serves an OTA page with ESPAsyncWebServer and AsyncElegantOTA. ESPAsyncWebServer and AsyncTCP are LGPL-3.0. The code is compiled only with `ADMIN_PASSWORD` set and `DISABLE_WIFI_OTA` unset; repeater builds take the libraries through `esp32_ota.lib_deps`. | [src/helpers/ESP32Board.cpp L10-L44][M-ota], [src/helpers/CommonCLI.cpp L221-L224][M-otacli], [platformio.ini L67-L70][M-otadeps] |
| The companion's TCP server listens on port 5000 (`TCP_PORT`), takes the companion protocol with no authentication, and is advertised over mDNS as `_meshcore._tcp`. | [examples/companion_radio/main.cpp L51-L52, L260, L298][M-tcpport] |
| The companion CLI, reached with `CMD_RUN_CLI_COMMAND` or over USB serial in CLI rescue, has `set wifi.ssid`, `set wifi.pwd`, `get wifi.pwd`, `set wifi.clear`, `set wifi.enabled`, `get wifi.status` and `get wifi.ip`; settings apply after a reboot. WiFi starts at boot only if `wifi_enabled` is set and an SSID is known, as a station. | [examples/companion_radio/MyMesh.cpp L1107-L1118, L2169-L2215][M-wificli], [examples/companion_radio/main.cpp L224-L262][M-wifiboot] |
| A repeater runs CLI commands sent as text messages by a logged-in admin over LoRa. | [examples/simple_repeater/MyMesh.cpp L830-L873][M-remcli] |
| Heltec V3, Heltec V4, LilyGo T3-S3 and T-Beam Supreme builds all define `PIN_USER_BTN=0`. | [variants/heltec_v3/platformio.ini L24][M-btnv3], [variants/heltec_v4/platformio.ini L26][M-btnv4], [variants/lilygo_t3s3/platformio.ini L17][M-btnt3], [variants/lilygo_tbeam_supreme_SX1262/platformio.ini L29][M-btntb] |
| Upstream release images at `a292187` (v1.19.0), app image without bootloader: T3-S3 SX1262 repeater 1,117,776 bytes and BLE companion 1,221,024 bytes (no WiFi interface); Heltec V3 repeater 1,187,632 bytes and BLE companion, which includes the WiFi interface, 1,680,064 bytes. | [repeater-v1.19.0][M-rel-rep], [companion-v1.19.0][M-rel-comp] |
| Flash and partition tables: T3-S3 4 MB with `default.csv`; T-Beam Supreme 8 MB with `default_8MB.csv`; Heltec V4 16 MB with `default_16MB.csv`; Heltec V3 uses PlatformIO's `esp32-s3-devkitc-1`, 8 MB with `default_8MB.csv`. In arduino-esp32 2.0.17 those give two app slots of 1.25, 3.19 and 6.25 MB and SPIFFS of 1.38, 1.5 and 3.38 MB. | [boards/t3_s3_v1_x.json L5, L35][M-fl-t3], [variants/lilygo_tbeam_supreme_SX1262/platformio.ini L39-L40][M-btntb], [boards/heltec_v4.json L5, L33][M-fl-v4], [variants/heltec_v3/platformio.ini L3][M-fl-v3], [arduino-esp32 2.0.17 tools/partitions][A-parts] |

## UK network

Community guides give the UK/EU Narrow preset: 869.618 MHz, 62.5 kHz, SF8, CR 4/8.

| Fact | Source |
|---|---|
| The firmware uses a 32-symbol preamble at SF8 and below, 16 above. | [src/helpers/radiolib/RadioLibWrappers.h L60][M-pre] |
| So a full Meshkeep message (149 raw bytes) takes 1.43 s on air and the largest possible packet (250 bytes) 2.25 s. Worked in [airtime](airtime.md). | calculated |

[M-direct]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L78-L110
[M-fwd]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L89
[M-allowfwd]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L562-L571
[M-rxregion]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L682-L694
[M-grp]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L225-L248
[M-raw]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L292-L295
[M-unknown]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L328
[M-hash]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Packet.cpp#L41-L48
[M-seen]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/SimpleMeshTables.h#L9
[M-fmax]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L1042-L1044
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
[M-rawapp]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L818-L835
[M-anon]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/BaseChatMesh.cpp#L663
[M-wifi]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/main.cpp#L258
[M-tcp]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/wifi/SerialWifiInterface.cpp#L6
[M-room]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_room_server/MyMesh.h#L70
[M-bridge]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L219
[M-xor]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/bridges/ESPNowBridge.h#L18
[M-enr]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/esp32/ESPNOWRadio.cpp
[M-brinit]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/bridges/ESPNowBridge.cpp#L33-L61
[M-brch]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L1054
[M-brmagic]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/bridges/BridgeBase.h#L38
[M-pio]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/platformio.ini#L57-L59
[E-plat]: https://github.com/platformio/platform-espressif32/blob/v6.11.0/platform.json#L81-L86
[E-ver]: https://github.com/espressif/arduino-esp32/blob/2.0.17/tools/sdk/versions.txt#L1
[E-limits]: https://github.com/espressif/esp-idf/blob/v4.4.7/components/esp_wifi/include/esp_now.h#L48-L51
[E-peer]: https://github.com/espressif/esp-idf/blob/v4.4.7/components/esp_wifi/include/esp_now.h#L67-L69
[E-enc]: https://github.com/espressif/arduino-esp32/blob/2.0.17/tools/sdk/esp32s3/sdkconfig#L1258
[E-guide]: https://github.com/espressif/esp-idf/blob/v4.4.7/docs/en/api-reference/network/esp_now.rst
[M-rawpkt]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L2036
[M-rxlog]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L292
[M-rtdelay]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L675-L682
[M-dtxf]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L1030
[M-cad]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Dispatcher.cpp#L289-L305
[M-cadmax]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Dispatcher.cpp#L62-L64
[M-cadretry]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L29-L31
[M-isrx]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/radiolib/CustomSX1262.h#L108-L140
[M-rawsend]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L2036-L2041
[M-disp]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Dispatcher.cpp#L199
[M-trace]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L42-L68
[M-ctl]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L70-L76
[M-hashsize]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/MeshCore.h#L7
[M-frame]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/BaseSerialInterface.h#L5
[M-chan]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1743-L1769
[M-anonfmt]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L526-L533
[M-route]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L344-L357
[M-rpaf]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L1027
[M-budget]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Dispatcher.cpp#L25-L53
[M-window]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Dispatcher.h#L174
[M-afclamp]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/CommonCLI.cpp#L111
[M-codes]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L478-L504
[M-sgd]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/BaseChatMesh.cpp#L556-L585
[M-mtd]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Utils.cpp#L147-L175
[M-gdr]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/BaseChatMesh.cpp#L443-L460
[M-cdr]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L588-L614
[M-cpaf]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L904
[M-tune]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1461-L1470
[M-phm]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1495-L1500
[M-pre]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/radiolib/RadioLibWrappers.h#L60
[M-phs]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Packet.h#L79
[M-mark]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L651
[M-tkh]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/TransportKeyStore.h#L8
[M-rkeys]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/RegionMap.cpp#L172-L188
[M-rname]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/RegionMap.cpp#L52-L170
[M-rmh]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/RegionMap.h#L7-L18
[M-rcli]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/CommonCLI.cpp#L929-L1017
[M-rload]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L1088
[M-rfind]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/RegionMap.cpp#L208-L212
[M-hdr]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Packet.h#L8-L34
[M-plen]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Packet.h#L79-L83
[M-parse]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Dispatcher.cpp#L165-L176
[M-zh]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L717-L726
[M-crep]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L474-L476
[M-fwdbase]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L14-L16
[M-grp0]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L225-L250
[M-cdpath]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L604
[M-raw0]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L292-L299
[M-rawpush]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L819-L838
[M-maxch]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1052
[M-setch]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1758-L1771
[M-setch2]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/BaseChatMesh.cpp#L952-L964
[M-grpsearch]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Mesh.cpp#L237
[M-chsearch]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/BaseChatMesh.cpp#L405-L419
[M-cdrframe]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L588-L624
[O-cd]: https://github.com/zjs81/meshcore-open/blob/0d460af69ec002747618df64e2014fdb5206d758/lib/connector/meshcore_connector.dart#L7566-L7585
[O-img]: https://github.com/zjs81/meshcore-open/blob/0d460af69ec002747618df64e2014fdb5206d758/lib/services/image_chunk_transport.dart#L1384
[O-chess]: https://github.com/zjs81/meshcore-open/blob/0d460af69ec002747618df64e2014fdb5206d758/lib/games/chess/chess_link.dart#L76
[O-gtype]: https://github.com/zjs81/meshcore-open/blob/0d460af69ec002747618df64e2014fdb5206d758/lib/games/game_packet.dart#L8
[O-getch]: https://github.com/zjs81/meshcore-open/blob/0d460af69ec002747618df64e2014fdb5206d758/lib/connector/meshcore_connector.dart#L6957-L6990
[M-scopepick]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L495-L509
[M-scopeset]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1969-L1976
[M-scopeget]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1997-L2005
[M-rxhook]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Dispatcher.h#L160
[M-snr]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Packet.h#L51
[M-snrset]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Dispatcher.cpp#L206
[M-send]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Dispatcher.h#L182
[M-pq]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/StaticPoolPacketManager.cpp#L22-L30
[M-obc]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Dispatcher.h#L94
[M-rng]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Utils.h#L9-L11
[M-ms]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/Dispatcher.h#L14-L17
[M-stdrng]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/main.cpp#L115-L162
[M-stdrngc]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/ArduinoHelpers.h#L27-L35
[M-seed]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/radiolib/RadioLibWrappers.cpp#L46-L47
[M-noise]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/radiolib/RadioLibWrappers.h#L93-L108
[M-replog]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L598
[M-fs]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/main.cpp#L91-L185
[M-extrafs]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/platformio.ini#L93
[M-ld]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/boards/nrf52840_s140_v6.ld#L8
[M-ldx]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/boards/nrf52840_s140_v6_extrafs.ld#L8
[M-rakq]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/variants/rak4631/variant.h#L171-L183
[M-rakfs]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/variants/rak4631/platformio.ini#L179-L235
[M-cmds]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L9-L68
[M-resps]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L75-L133
[M-unkcmd]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L2050-L2052
[M-errcodes]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L135
[M-errframe]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L158-L163
[M-cli]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1107-L1113
[M-appstart]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1064-L1067
[M-devinfo]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1044-L1063
[M-verc]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.h#L7
[M-cmdbuf]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.h#L243
[M-serrx]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/ArduinoSerialInterface.cpp#L58-L66
[M-wifirx]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/wifi/SerialWifiInterface.cpp#L130-L133
[M-blerx]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/nrf52/SerialBLEInterface.cpp#L387-L388
[M-sercon]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/ArduinoSerialInterface.cpp#L16-L18
[M-blesec32]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/esp32/SerialBLEInterface.cpp#L31-L33
[M-blesec52]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/nrf52/SerialBLEInterface.cpp#L184
[M-reboot]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1503
[M-serframe]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/ArduinoSerialInterface.cpp#L24-L72
[M-multi]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/main.cpp#L20-L271
[M-hv3envs]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/variants/heltec_v3/platformio.ini#L151-L220
[M-rptcli]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/main.cpp#L120-L165
[M-rptcmd]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L1334-L1421
[M-clicmds]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/CommonCLI.cpp#L183-L450
[M-wificon]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/wifi/SerialWifiInterface.cpp#L170-L172
[M-settime]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L1278-L1287
[M-blemtu]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/esp32/SerialBLEInterface.cpp#L29
[M-blebw]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/nrf52/SerialBLEInterface.cpp#L138
[M-esp32plat]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/platformio.ini#L59
[M-ota]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/ESP32Board.cpp#L10-L44
[M-otacli]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/src/helpers/CommonCLI.cpp#L221-L224
[M-otadeps]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/platformio.ini#L67-L70
[M-tcpport]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/main.cpp#L51-L52
[M-wificli]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/MyMesh.cpp#L2169-L2215
[M-wifiboot]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/companion_radio/main.cpp#L224-L262
[M-remcli]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/examples/simple_repeater/MyMesh.cpp#L830-L873
[M-btnv3]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/variants/heltec_v3/platformio.ini#L24
[M-btnv4]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/variants/heltec_v4/platformio.ini#L26
[M-btnt3]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/variants/lilygo_t3s3/platformio.ini#L17
[M-btntb]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/variants/lilygo_tbeam_supreme_SX1262/platformio.ini#L29-L40
[M-fl-t3]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/boards/t3_s3_v1_x.json#L5-L35
[M-fl-v4]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/boards/heltec_v4.json#L5-L33
[M-fl-v3]: https://github.com/meshcore-dev/MeshCore/blob/a2921870ce519bc05db29e1a8aa6d717ba19624c/variants/heltec_v3/platformio.ini#L3
[A-parts]: https://github.com/espressif/arduino-esp32/tree/2.0.17/tools/partitions
[O-web]: https://github.com/zjs81/meshcore-open/releases/tag/BETA-99.0.5
[M-rel-rep]: https://github.com/meshcore-dev/MeshCore/releases/tag/repeater-v1.19.0
[M-rel-comp]: https://github.com/meshcore-dev/MeshCore/releases/tag/companion-v1.19.0
