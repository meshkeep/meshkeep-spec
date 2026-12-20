# Web interface

The page an ESP32 radio running Meshkeep firmware serves over local WiFi, so a phone or laptop can use it with no app installed ([ADR 0012](adr/0012-local-wifi-no-ip-links.md), [ADR 0034](adr/0034-web-interface.md)). nRF52 boards have no WiFi and no page: they are driven over BLE or USB only.

The depot page ships in the ESP32 depot firmware 0.1.0 release; the companion page is not in the first companion build. Open parameters are listed below.

## Principles

- **One page per radio, from flash.** The firmware image carries the page; nothing is fetched from the internet (no fonts, scripts or CDNs).
- **The companion protocol over WiFi.** The page is a client of the [companion protocol](companion-protocol.md), carried over one WebSocket, on companions and depots alike: a depot is provisioned through the same sub-protocol ([wire format, transport](wire-format.md#transport)). The page has no protocol of its own.
- **WiFi is for people, not nodes.** WiFi carries the page, its WebSocket and, on companions, upstream's TCP companion server. Nodes never exchange Meshkeep traffic over IP; radio to radio close-range sync is ESP-NOW, deferred past version 1 ([wire format, ESP-NOW sync](wire-format.md#10-esp-now-sync)).
- **Plain HTTP.** A radio has no certificate a browser would trust, so the page runs in an insecure context and uses nothing that needs a secure one ([browser limits](#browser-limits)).

## WiFi

| Interface | Rule |
|---|---|
| Access point | SSID `Meshkeep-XXXX`, the last 2 bytes of the access point MAC in upper-case hex. WPA2-PSK with the [AP password](#ap-password). Address `192.168.4.1`, DHCP for clients, at most 4 stations. No captive portal and no DNS server. DHCP offers no router; it still carries a DNS option naming the access point, which ESP-IDF 4.4 always sends, and nothing answers on port 53. |
| Station | Companions only. Joins the network set with upstream's `wifi.ssid` and `wifi.pwd` ([firmware facts](firmware-facts.md#wifi-and-web)); off when no SSID is set. Depots do not join WiFi networks: their page is served on their own access point only, where the [provisioning password](wire-format.md#who-may-provision) is protected by WPA2. |
| Channel | The radio has one WiFi channel. The access point uses the ESP-NOW channel ([ESP-NOW sync, radio](wire-format.md#10-esp-now-sync)); a companion that joins a network moves to that network's channel. |

The radio shows its SSID, AP password and address on its display, where it has one, while the access point is on. `get wifi.ip` (upstream) gives a companion's station address.

**ESP-NOW is separate and deferred.** ESP-NOW sync is deferred past version 1 ([ADR 0011](adr/0011-esp-now.md)); the channel setting stays on the page and in the depot settings. What follows switches the access point and the web server only. When built, ESP-NOW will run on the WiFi radio in station mode, unassociated, under its own rule: on depots whenever the depot setting `espnow` is on (default on), on companions only when the member turns it on ([ESP-NOW sync](wire-format.md#10-esp-now-sync)). Turning the access point off leaves ESP-NOW as it was.

## When the access point is on

### Companions

The access point and web server are on at boot when upstream's `wifi.enabled` is set, which now covers them as well as the station. `wifi on` and `wifi off` switch them at once until the next boot. Upstream's TCP companion server on port 5000 runs as upstream has it.

### Depots

A depot runs its access point and web server on demand, whatever its power source:

1. **Boot.** On for `WIFI_WINDOW` after every boot, so a depot can be provisioned as soon as it is powered.
2. **Button.** A short press of the user button (GPIO 0 on every ESP32-S3 depot board, [firmware facts](firmware-facts.md#wifi-and-web)) turns them on for `WIFI_WINDOW`, or restarts the window if on.
3. **CLI.** `wifi on [minutes]` turns them on for that long (default `WIFI_WINDOW`, at most `WIFI_MAX`), wherever the depot takes CLI commands: its USB serial CLI on a repeater build, `CMD_RUN_CLI_COMMAND` over USB or BLE on a companion build ([wire format, transport](wire-format.md#transport)), and on a repeater build also the repeater's existing remote admin login over LoRa. `wifi off` turns them off.

At the end of the window the access point stays on while any station is associated or any WebSocket is open, and turns off `WIFI_IDLE` after the last one goes.

There is no schedule: a depot has no wall clock ([ADR 0008](adr/0008-depot-hardware.md)). No new on-air message exists for WiFi; a depot that is not a repeater can only be woken in person. Remote admin uses the repeater's admin password, whose upstream default is well known: an organiser who leaves it unchanged lets anyone in LoRa range drain a solar depot's battery `WIFI_MAX` at a time. The access point still needs its own password.

A radio that is both a companion and a depot follows the depot rule.

| Constant | Value |
|---|---|
| `WIFI_WINDOW` | 10 minutes |
| `WIFI_IDLE` | 2 minutes |
| `WIFI_MAX` | 60 minutes |

## Passwords

### AP password

The one password the web interface adds. WPA2-PSK, so it guards joining the access point. At first boot the radio draws 10 characters from `23456789abcdefghjkmnpqrstuvwxyz` with its hardware TRNG, about 49 bits, and keeps them in its settings. Set by hand it is 8 to 63 printable ASCII characters (the WPA2 rule). A change restarts the access point and drops its clients.

It is shown on the radio's display, and read or set only over a trusted transport: USB or hardware serial, or BLE with upstream's passkey pairing. The same holds for every `wifi.*` secret, including upstream's station password: on a companion, `get wifi.ap.pwd`, `set wifi.ap.pwd`, `get wifi.pwd` and `set wifi.pwd` through `CMD_RUN_CLI_COMMAND` are refused over WiFi TCP and over the WebSocket. So knowing the AP password means someone had the radio in hand or a paired phone, or the organiser gave it out.

| Command | Effect |
|---|---|
| `get wifi.ap.pwd` | show the AP password |
| `set wifi.ap.pwd <password>` | set it, 8 to 63 characters |
| `set wifi.ap.pwd` | draw a new random one |
| `wifi on [minutes]`, `wifi off` | [above](#when-the-access-point-is-on) |

A lost AP password is read or replaced over USB: physical access is the recovery.

### Companion

The network is the gate. Anyone who can reach a companion over WiFi already has the companion protocol through upstream's unauthenticated TCP server on port 5000, which stock apps need. The page asks for nothing more.

### Depot

The page needs no login to open. Anything beyond depot-wide status needs the session unlocked with the depot's [provisioning password](wire-format.md#who-may-provision), which the page asks for when first needed, as the app does. Depots run no TCP companion server, and wiping a depot is refused over WiFi. There is no separate admin password.

## HTTP

Port 80. Only these paths; anything else is 404.

| Path | Content-Type | Content |
|---|---|---|
| `/` | `text/html; charset=utf-8` | `index.html`, with the CSS inline |
| `/mk.js` | `text/javascript` | the page's script and the `wasm-bindgen` glue |
| `/mk.wasm` | `application/wasm` | `meshkeep-wasm` ([core interface](core-interface.md#app-and-browser)), as `WebAssembly.instantiateStreaming` requires |
| `/mk` | | the WebSocket |

Files are stored gzipped and sent with `Content-Encoding: gzip`, `ETag` set to the firmware build ID, `Cache-Control: no-cache` and `Connection: close`, so a browser revalidates and never runs a page from another radio or an older build at the same address, and each HTTP socket is freed as soon as its file is sent.

The server is ESP-IDF's `esp_http_server` with its WebSocket support, already in the framework the fork builds with ([firmware facts](firmware-facts.md#wifi-and-web)). `max_open_sockets` 7 (within `LWIP_MAX_SOCKETS` 16 less the 3 httpd keeps): 2 for WebSockets, 5 for page fetches. LRU purge is off, so a burst of fetches never closes a WebSocket; a fetch beyond the limit waits or is refused, and the browser retries.

**No upstream OTA.** Meshkeep depot and companion builds define `DISABLE_WIFI_OTA` and drop upstream's OTA web server and its libraries (ESPAsyncWebServer and AsyncTCP, LGPL-3.0). That keeps a second server and an open `MeshCore-OTA` access point off port 80, and adds no LGPL-3.0 code; the images still link arduino-esp32 (LGPL-2.1), as upstream's do. OTA updates are deferred past version 1: radios are updated by USB flashing. Binaries ship ESP-IDF's Apache-2.0 licence text with the other notices.

## WebSocket

`GET /mk` upgrades to a WebSocket. Each binary message in either direction is exactly one companion protocol frame, without the serial `<` or `>` header and length; text messages are ignored. Frames over 176 bytes are dropped, as upstream drops them on its other transports. This is the depot's web endpoint in [wire format, transport](wire-format.md#transport), served the same way on companions.

Each WebSocket is one client to the radio, as a TCP or BLE connection is: the [companion protocol session](companion-protocol.md#session), any partial transfer and its pushes belong to it, and closing it ends the session. The frame budget F is 173. The page tells a companion from a depot by the roles in `HELLO`.

The radio sends a WebSocket ping every 30 s and closes a WebSocket that has not answered within 60 s. A WebSocket beyond the limit of 2 is closed at once with code 1013.

## Companion page

A minimal Meshkeep client for someone without the app. It shows the radio's Meshkeep channels only; ordinary MeshCore channels and direct messages stay in the app ([ADR 0023](adr/0023-app-is-a-meshcore-client.md)). WiFi settings stay in the app and the CLI, since the page reaches the radio over WiFi.

| View | Uses |
|---|---|
| Channels, grouped under the event name | events |
| Messages with their states and "checked with depot at", by the [display rules](state-machines.md#display-rules) | events |
| Compose and Send; "Try again" on a held message | `COMMAND` `Send`, `TryAgain` |
| "Earlier messages on the depot" | `COMMAND` `FetchHistory` |
| Join by pasting a `MESHKEEP:` invite; leave a channel | `CONFIGURE` |
| Radio status and faults | `STATUS`, `HELLO` |

Sequence on load: `HELLO` with F = 173, `SET_CLOCK` from the browser's clock, `READ_EVENTS` with journal ID 0 and cursor 0, which always answers `GAP` and replays the whole journal, then `ReportState` for all channels. The page keeps no cursor and no history between loads: the radio's journal and core are the record.

- **Client references.** The page draws an install ID with `crypto.getRandomValues` on first use and keeps it, with its counter, in `localStorage`. The [resend rule](companion-protocol.md#client-references) applies as in the app. Cleared storage is a new install, as the companion protocol already allows.
- **Commands it sends.** Only `CMD_MESHKEEP`. It never reads upstream's offline message queue, so it never takes messages from an app using the same radio.
- **Long messages.** `meshkeep-wasm` on the page is built without `raptorq`. On a radio without RaptorQ decoding, a long message shows as "Long message. Open the app to read it."
- **Versions.** The page ships in the same image as the core it talks to, so versions match; it still checks `HELLO` and shows "Page and radio versions differ." if they do not.

## Depot page

| View | Content | Ops |
|---|---|---|
| Depot | firmware version, running time, store state and faults, store used of store bytes, ESP-NOW on or off and channel; refreshed every 10 s while open | `HELLO`, `DEPOT_INFO` |
| Channels | per channel: channel hash, depot ID, store epoch, held packets, oldest held age | `DEPOT_CHANNEL`, unlocked |
| Announcements | per channel, the last 8 announcements | `DEPOT_ANNOUNCEMENTS`, unlocked |
| Provisioning | claim the depot, add or remove a channel, set area paths | `SET_PASSWORD`, `UNLOCK`, `CONFIGURE` kinds 1 and 4 |
| Settings | ESP-NOW on or off, ESP-NOW channel | `DEPOT_SETTINGS`, unlocked |

Ops other than `DEPOT_ANNOUNCEMENTS` are [depot provisioning](wire-format.md#depot-ops)'s, under its rules on who may provision.

**Adding a channel** follows [depot ID, from the depot web page](wire-format.md#depot-id), including its check of held channels before adding: the page draws D with `crypto.getRandomValues`, derives the record in the browser with `meshkeep-wasm` from the pasted invite, so the channel secret never reaches the depot, and on `OK` shows the updated invite, one version higher with D added, as a `MESHKEEP:` string and a QR code, for the organiser to import into the app and share again. Until members hold it they do not pin D. An invite that already pins 8 depots is refused: "Invite already pins 8 depots."

The depot keeps the last 8 announcements per channel in RAM for `DEPOT_ANNOUNCEMENTS` ([depot ops](wire-format.md#depot-ops)); a reboot clears them.

## Size and storage

The page is embedded in the firmware image, gzipped, so one USB flash updates radio and page together and they always match. Budget: 256 KB gzipped for all files, checked by the firmware build.

The app's own web build is not served from the radio. MeshCore Open's web release, which the app forks, needs about 7 MB gzipped before any Meshkeep code: `main.dart.js` 4.5 MB, a CanvasKit renderer 1.5 to 2.9 MB, fonts about 1 MB ([firmware facts](firmware-facts.md#meshcore-open)). That is more than the largest app slot on any depot board, Flutter's smallest renderer needs headers and a secure context the radio cannot give, and the app reaches radios by Web Bluetooth and Web Serial, which plain HTTP withholds.

With OTA deferred, a radio needs one app slot. 4 MB boards (LilyGo T3-S3) cannot use upstream's `default.csv`: its 1.25 MB slots already hold upstream's BLE companion (1.22 MB) with little to spare ([firmware facts](firmware-facts.md#wifi-and-web)). They use this table:

| Name | Type | Offset | Size |
|---|---|---|---|
| nvs | data, nvs | 0x9000 | 0x5000 (20 KB) |
| app | app, factory | 0x10000 | 0x2F0000 (2.94 MB) |
| spiffs | data, spiffs | 0x300000 | 0xF0000 (960 KB) |
| coredump | data, coredump | 0x3F0000 | 0x10000 (64 KB) |

The app slot holds the image with the page. Upstream's Heltec V3 BLE companion, which includes the WiFi interface, is 1.68 MB; with the core and the 256 KB page the estimate is about 2.5 MB, leaving about 0.4 MB, until the build spike measures the core ([open questions](open-questions.md)). SPIFFS holds settings and the core's records. The companion on a 4 MB board uses the same table with the app slot cut to 0x2E0000 (2.88 MB) and a 64 KB `mkjournal` data partition at 0x2F0000 for the event journal ([ADR 0039](adr/0039-journal-on-nor-flash.md)); on the 8 MB Heltec V3 companion the same partition is cut from the second OTA slot (0x660000). SPIFFS keeps its offset and size. The T3-S3's depot store is on microSD ([ADR 0008](adr/0008-depot-hardware.md)), so it needs no flash partition. A 4 MB board is excluded only if the measured image does not fit 2.88 MB.

The 8 and 16 MB boards also need only one app slot. The Heltec V3 (8 MB) and V4 (16 MB) carry the 3 MB depot store partition `mkstore` (data, subtype 0x40), read through the partition API ([depot store](depot-store.md#platform-interface)); the T-Beam Supreme (8 MB) keeps its store on microSD.

| Name | Heltec V3, 8 MB | Heltec V4, 16 MB | T-Beam Supreme, 8 MB |
|---|---|---|---|
| nvs | 0x9000, 0x5000 (20 KB) | 0x9000, 0x5000 (20 KB) | 0x9000, 0x5000 (20 KB) |
| app (factory) | 0x10000, 0x3F0000 (3.94 MB) | 0x10000, 0x7F0000 (7.94 MB) | 0x10000, 0x6F0000 (6.94 MB) |
| mkstore | 0x400000, 0x300000 (3 MB) | 0x800000, 0x300000 (3 MB) | none |
| spiffs | 0x700000, 0xF0000 (960 KB) | 0xB00000, 0x4F0000 (4.94 MB) | 0x700000, 0xF0000 (960 KB) |
| coredump | 0x7F0000, 0x10000 (64 KB) | 0xFF0000, 0x10000 (64 KB) | 0x7F0000, 0x10000 (64 KB) |

The files are `meshkeep/partitions/8mb.csv`, `16mb.csv` and `8mb-sd.csv` in the firmware fork.

## Browser limits

The page is served over plain HTTP from a local address, an insecure context. Browsers then withhold the camera, service workers, `crypto.subtle`, Web Bluetooth and Web Serial. The page uses none of them: hashing and key derivation run in `meshkeep-wasm`, randomness comes from `crypto.getRandomValues`, which insecure contexts keep, and the QR code is drawn by the page. WebAssembly, WebSockets and `localStorage` work. Invites are pasted, not scanned.

## Exposure

- **Access point.** WPA2 protects frames from anyone without the AP password. Everyone on a companion's access point sees everything the companion shows, as with upstream's TCP server.
- **Station network (companions).** The page and its WebSocket are plaintext there. Anyone on that network can read the companion's messages, and an invite pasted into the page crosses it in clear with the channel secret. Join a station network only if the organiser controls it.

## Open parameters

Per [ADR 0026](adr/0026-accept-with-open-parameters.md):

- `WIFI_WINDOW` 10 minutes, `WIFI_IDLE` 2 minutes, `WIFI_MAX` 60 minutes.
- WebSockets at once (2), access point stations (4), `max_open_sockets` (7): checked against free heap with BLE, WiFi and the core active ([core interface, open parameters](core-interface.md#open-parameters)).
- Page budget, 256 KB gzipped.
- The 4 MB partition table, until the build spike measures the image.

## Bench checks

- Free heap on an ESP32-S3 companion with BLE connected, access point and station up, two WebSockets open and the core linked in.
- Current draw of a depot with the access point idle and with a client, on top of ESP-NOW, to size `WIFI_WINDOW` for solar depots.
- Android and iOS stay on an access point with no internet and reach `192.168.4.1` while mobile data is on.
- ESP-NOW sync while a WebSocket is busy on the same channel.
