# Web interface

The page an ESP32 radio running Meshkeep firmware serves over local WiFi, so a phone or laptop can use it with no app installed ([ADR 0012](adr/0012-local-wifi-no-ip-links.md), [ADR 0034](adr/0034-web-interface.md)). nRF52 boards have no WiFi and no page: they are driven over BLE or USB only.

Every value here is **Proposed** until the first firmware release.

## Principles

- **One page per radio, from flash.** The firmware image carries the page; nothing is fetched from the internet (no fonts, scripts or CDNs).
- **The companion protocol over WiFi.** The page is a client of the [companion protocol](companion-protocol.md), carried over one WebSocket, on companions and depots alike: a depot is provisioned through the same sub-protocol ([wire format, depot provisioning](wire-format.md#8-depot-provisioning)). The page has no protocol of its own.
- **WiFi is for people, not nodes.** WiFi carries the page, its WebSocket and upstream's TCP companion server. Nodes never exchange Meshkeep traffic over IP; radio to radio is ESP-NOW ([ADR 0011](adr/0011-esp-now.md)).
- **Plain HTTP.** A radio has no certificate a browser would trust, so the page runs in an insecure context and uses nothing that needs a secure one ([browser limits](#browser-limits)).

## WiFi

| Interface | Rule |
|---|---|
| Access point | SSID `Meshkeep-XXXX`, the last 2 bytes of the access point MAC in upper-case hex. WPA2-PSK with the [AP password](#passwords). Address `192.168.4.1`, DHCP for clients, at most 4 stations. No captive portal and no DNS. |
| Station | Optional. Joins the network set with upstream's `wifi.ssid` and `wifi.pwd` ([firmware facts](firmware-facts.md#wifi-and-web)). Off when no SSID is set. |
| Both | At the same time when a station network is set. The radio has one WiFi channel: the access point and ESP-NOW use the ESP-NOW channel setting, and joining a station network moves the radio, and so both of them, to that network's channel ([ESP-NOW](https://github.com/meshkeep/meshkeep-spec/issues/21)). |

The radio shows its SSID, AP password and addresses on its display, where it has one, while WiFi is on. `get wifi.ip` (upstream) gives the station address.

## When WiFi is on

### Companions

WiFi is on at boot when upstream's `wifi.enabled` is set, which now covers the access point as well as the station. `wifi on` and `wifi off` switch it at once until the next boot. Upstream's TCP companion server on port 5000 runs on both interfaces as upstream has it.

### Depots

A depot runs WiFi on demand, whatever its power source:

1. **Boot.** On for `WIFI_WINDOW` after every boot, so a depot can be provisioned as soon as it is powered.
2. **Button.** A short press of the user button (GPIO 0 on every ESP32-S3 depot board, [firmware facts](firmware-facts.md#wifi-and-web)) turns it on for `WIFI_WINDOW`, or restarts the window if on.
3. **CLI.** `wifi on [minutes]` turns it on for that long (default `WIFI_WINDOW`, at most 24 hours), wherever the depot takes CLI commands: its USB serial CLI on a repeater build, `CMD_RUN_CLI_COMMAND` on a companion build ([wire format, transport](wire-format.md#transport)), and on a repeater build also the repeater's existing remote admin login over LoRa. `wifi off` turns it off.

At the end of the window WiFi stays on while any station is associated or any WebSocket is open, and turns off `WIFI_IDLE` after the last one goes.

There is no schedule: a depot has no wall clock ([ADR 0008](adr/0008-depot-hardware.md)). No new on-air message exists for WiFi; a depot that is not a repeater can only be woken in person.

| Constant | Value |
|---|---|
| `WIFI_WINDOW` | 10 minutes |
| `WIFI_IDLE` | 2 minutes |

## Passwords

**AP password.** The one password the web interface adds. WPA2-PSK, so it guards joining the access point. At first boot the radio draws 10 characters from `23456789abcdefghjkmnpqrstuvwxyz` with its hardware TRNG, about 49 bits, and keeps them in its settings. It is readable only on the radio's display or through its CLI, so knowing it means someone with the radio in hand, or the organiser, gave it out. Set by hand it is 8 to 63 printable ASCII characters (the WPA2 rule). A change restarts the access point and drops its clients.

**Companion: the network is the gate.** Anyone who can reach a companion over WiFi already has the whole companion protocol through upstream's unauthenticated TCP server on port 5000, which stock apps need. The page asks for nothing more.

**Depot: the provisioning password.** A depot's page needs no login to open. Anything beyond depot-wide status needs the session unlocked with the depot's [provisioning password](wire-format.md#who-may-provision), which the page asks for when first needed, as the app does. Wiping a depot is refused over WiFi. There is no separate admin password.

**Setting it.** On a companion page's settings view, or by CLI:

| Command | Effect |
|---|---|
| `get wifi.ap.pwd` | show the AP password |
| `set wifi.ap.pwd <password>` | set it, 8 to 63 characters |
| `set wifi.ap.pwd` | draw a new random one |
| `wifi on [minutes]`, `wifi off` | [above](#when-wifi-is-on) |

On a companion the app and the page run these through upstream's `CMD_RUN_CLI_COMMAND`, which also reaches upstream's `wifi.*` commands. A depot takes them as it takes `wifi on`; its page has no settings view, since a repeater build answers only `CMD_MESHKEEP` frames. A lost AP password is read or replaced over USB: physical access is the recovery.

## HTTP

Port 80. Only these paths; anything else is 404.

| Path | Content |
|---|---|
| `/` | `index.html`, with the CSS inline |
| `/mk.js` | the page's script and the `wasm-bindgen` glue |
| `/mk.wasm` | `meshkeep-wasm` ([core interface](core-interface.md#app-and-browser)) |
| `/mk` | the WebSocket |

Files are stored gzipped and sent with `Content-Encoding: gzip`, `ETag` set to the firmware build ID and `Cache-Control: no-cache`, so a browser revalidates and never runs a page from another radio or an older build at the same address. The server is ESP-IDF's `esp_http_server` (Apache-2.0), already in the framework the fork builds with, with its WebSocket support; upstream's OTA web server (ESPAsyncWebServer, LGPL-3.0) is not used ([firmware facts](firmware-facts.md#wifi-and-web)). At most 4 open sockets.

## WebSocket

`GET /mk` upgrades to a WebSocket. Each binary message in either direction is exactly one companion protocol frame, without the serial `<` or `>` header and length; text messages are ignored. Frames over 176 bytes are dropped, as upstream drops them on its other transports. This is the depot's web endpoint in [wire format, transport](wire-format.md#transport), served the same way on companions.

Each WebSocket is one client to the radio, as a TCP or BLE connection is: the [companion protocol session](companion-protocol.md#session), any partial transfer and its pushes belong to it, and closing it ends the session. The frame budget F is 173. The page tells a companion from a depot by the roles in `HELLO`.

The radio sends a WebSocket ping every 30 s and closes a WebSocket that has not answered within 60 s. A WebSocket beyond the limit is closed at once with code 1013.

| Constant | Value |
|---|---|
| WebSockets at once | 2 |

## Companion page

A minimal Meshkeep client for someone without the app. It shows the radio's Meshkeep channels only; ordinary MeshCore channels and direct messages stay in the app ([ADR 0023](adr/0023-app-is-a-meshcore-client.md)).

| View | Uses |
|---|---|
| Channels, grouped under the event name | events |
| Messages with their states and "checked with depot at", by the [display rules](state-machines.md#display-rules) | events |
| Compose and Send; "Try again" on a held message | `COMMAND` `Send`, `TryAgain` |
| "Earlier messages on the depot" | `COMMAND` `FetchHistory` |
| Join by pasting a `MESHKEEP:` invite; leave a channel | `CONFIGURE` |
| Radio status and faults | `STATUS`, `HELLO` |
| WiFi settings | `CMD_RUN_CLI_COMMAND` |

Sequence on load: `HELLO` with F = 173, `SET_CLOCK` from the browser's clock, `READ_EVENTS` with journal ID 0 and cursor 0, which always answers `GAP` and replays the whole journal, then `ReportState` for all channels. The page keeps no cursor and no history between loads: the radio's journal and core are the record.

- **Client references.** The page draws an install ID with `crypto.getRandomValues` on first use and keeps it, with its counter, in `localStorage`. The [resend rule](companion-protocol.md#client-references) applies as in the app. Cleared storage is a new install, as the companion protocol already allows.
- **Commands it sends.** Only `CMD_MESHKEEP` and `CMD_RUN_CLI_COMMAND`. It never reads upstream's offline message queue, so it never takes messages from an app using the same radio.
- **Long messages.** `meshkeep-wasm` on the page is built without `raptorq`. On a radio without RaptorQ decoding, a long message shows as "Long message. Open the app to read it."
- **Versions.** The page ships in the same image as the core it talks to, so versions match; it still checks `HELLO` and shows "Page and radio versions differ." if they do not.

## Depot page

| View | Content | Ops |
|---|---|---|
| Depot | firmware version, running time, store state and faults, store used of store bytes; refreshed every 10 s while open | `HELLO`, `DEPOT_INFO` |
| Channels | per channel: channel hash, depot ID, store epoch, held packets, oldest held age | `DEPOT_CHANNEL`, unlocked |
| Announcements | per channel, the last 8 announcements | `DEPOT_ANNOUNCEMENTS`, unlocked |
| Provisioning | claim the depot, add or remove a channel, set area paths | `SET_PASSWORD`, `UNLOCK`, `CONFIGURE` kinds 1 and 4 |

Ops other than `DEPOT_ANNOUNCEMENTS` are [#23](https://github.com/meshkeep/meshkeep-spec/issues/23)'s, under its rules on who may provision. The page derives each depot channel record in the browser with `meshkeep-wasm` from an invite the organiser pastes, so only the record crosses the link; the channel secret never reaches the depot.

**DEPOT_ANNOUNCEMENTS (0x0C).** Appended after the depot ops; needs an unlocked session, as `DEPOT_CHANNEL` does. Request body: index (1), the depot channel in slot order. Response body: channels (1), count k (1), then k entries, newest first:

| Bytes | Field | Notes |
|---|---|---|
| 4 | depot time | running time in seconds when sent |
| 1 | kind | 0 idle, 1 new prefixes |
| 1 | where | 0 zero-hop, 1 to 8 area path n, 0xFF a reversed arrival path |
| 1 | prefixes | number listed |

At most 8 entries, 2 + 7k bytes, so 58 at most: within F - 4 at the smallest F. An index at or beyond the channel count gets `OK` with channels and a count of 0. The depot keeps the last 8 announcements per channel in RAM; a reboot clears them.

## Size and storage

The page is embedded in the firmware image, gzipped, so one flash or OTA updates radio and page together and they always match. Budget: 256 KB gzipped for all files, checked by the firmware build.

The app's own web build is not served from the radio. MeshCore Open's web release, which the app forks, needs about 7.5 MB gzipped before any Meshkeep code: `main.dart.js` 4.5 MB, the CanvasKit renderer 2.1 to 2.9 MB, fonts about 1 MB ([firmware facts](firmware-facts.md#meshcore-open)). That is more than the whole app partition on any depot board, and Flutter's faster renderer needs headers and a secure context the radio cannot give.

| Board | Flash | Upstream partitions |
|---|---|---|
| LilyGo T3-S3 | 4 MB | two 1.25 MB app slots, 1.4 MB SPIFFS |
| Heltec V3, T-Beam Supreme | 8 MB | two 3.2 MB app slots, 1.5 MB SPIFFS |
| Heltec V4 | 16 MB | two 6.25 MB app slots, 3.4 MB SPIFFS |

The fork's partition tables, which also hold the depot store ([ADR 0008](adr/0008-depot-hardware.md)), are set in the firmware issue.

## Browser limits

The page is served over plain HTTP from a local address, an insecure context. Browsers then withhold the camera, service workers, `crypto.subtle`, Web Bluetooth and Web Serial. The page uses none of them: hashing and key derivation run in `meshkeep-wasm`, and randomness comes from `crypto.getRandomValues`, which insecure contexts keep. WebAssembly, WebSockets and `localStorage` work. Invites are pasted, not scanned.

## Exposure

- **Access point.** WPA2 protects frames from anyone without the AP password. Everyone on the access point sees everything a companion shows, as with upstream's TCP server.
- **Station network.** The page and its WebSocket are plaintext there. Anyone on that network can read a companion's messages, an invite pasted into a companion page crosses it in clear with the channel secret, and a depot's `UNLOCK` carries the provisioning password in clear. Join a station network only if the organiser controls it, and provision over the access point or USB.

## Open parameters

Per [ADR 0026](adr/0026-accept-with-open-parameters.md):

- `WIFI_WINDOW` 10 minutes, `WIFI_IDLE` 2 minutes.
- WebSockets at once (2), access point stations (4), open sockets (4): checked against free heap with BLE, WiFi and the core active ([core interface, open parameters](core-interface.md#open-parameters)).
- Page budget, 256 KB gzipped.
- `DEPOT_ANNOUNCEMENTS` op value 0x0C, the next after #23's depot ops.

## Bench checks

- Free heap on an ESP32-S3 companion with BLE connected, access point and station up, two WebSockets open and the core linked in.
- Current draw of a depot with the access point idle and with a client, to size `WIFI_WINDOW` for solar depots.
- Android and iOS stay on an access point with no internet and reach `192.168.4.1` while mobile data is on.
- ESP-NOW sync while a WebSocket is busy on the same channel.
