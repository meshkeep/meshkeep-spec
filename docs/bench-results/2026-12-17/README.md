# Bench run 2026-12-17: inventory, depot Wi-Fi, stock companion

Host: `pi@radio1` (Debian 13 arm64). Boards: Heltec V3 (depot) and Seeed Wio Tracker L1 Pro (stock companion). Times are UTC. Part 1 (20:26 to 21:08) ran on 869.4625 MHz; part 2 (from 21:13, after a reboot of radio1) ran on 869.462 MHz, the bench frequency the owner approved in meshkeep-spec#280. Images were built on the coordinator's container with PlatformIO 6.2.0, never on the Pi; hashes in [sha256.txt](sha256.txt). Logs in [logs/](logs/), helper scripts in [tools/](tools/). AP passwords in the logs are redacted.

## Results

| Check | Result |
|---|---|
| Heltec V3 identified, backed up, flashed as `mk_depot_Heltec_v3` (8aed909d) | Pass |
| Depot on: flash `mkstore` 3072 KB, 96 of 768 blocks, heap budget 131072 | Pass |
| AP `Meshkeep-8690` visible, WPA2-PSK, channel 1, BSSID 36:b7:da:54:86:90 | Pass (house APs' neighbour scan) |
| SSID is the last 2 bytes of the MAC, upper-case hex | Pass (MAC 34:b7:da:54:86:90) |
| AP password: 10 characters from the issue's alphabet | Pass (two draws) |
| Password survives a reboot | Pass (same value before and after `reboot` at 20:34:48) |
| `set wifi.ap.pwd <pwd>` and `set wifi.ap.pwd` restart the AP with the new one | Pass on serial: AP off then on about 1 s later, `get` returns the new value |
| `set wifi.ap.pwd short` refused | Pass: `Err - 8 to 63 printable characters` |
| `wifi off` | Pass: AP off at 20:38:44, gone from the scan |
| `wifi on 2` | Pass: AP on at 20:41:21, in the scan, off at 20:43:20 (2 min) |
| Boot window | Pass: AP on 20:51:06.9, off 21:01:05.9 with no station (10 min) |
| A client joins with the password, gets 192.168.4.x, no internet | Pass in part 2 (below) |
| New password works for a client after `set wifi.ap.pwd` | Pass in part 2: old password refused, new one joins |
| Display shows SSID, password, address; GPIO 0 button | Not run: needs the owner |
| Free heap with the AP up | Measured, below |
| Wio identified, backed up, flashed as stock companion (a2921870) | Pass, with the stale-prefs incident below |
| Firmware #68 compatibility test | Not started (below) |
| Web server and `/mk` WebSocket (main 2232d79e) | Pass, two issues filed (part 2) |

## Free heap, Heltec V3 (no PSRAM)

`heap_caps_get_free_size(MALLOC_CAP_8BIT)` from a measurement build: the depot image plus [tools/mkbench-heap-print.patch](tools/mkbench-heap-print.patch), which prints free heap at the depot start check and every 15 s. Not committed anywhere; meshkeep-spec#282 asks for the figure in `meshkeep status`.

| State | 8aed909d (#13) | 6108fda4 (#14) |
|---|---|---|
| Depot start check | 284424 (largest block 262132) | 284384 (largest 262132) |
| Depot on, AP up, no station | 229260 (largest 221172) | 229220 (largest 221172) |
| Depot on, after `wifi off` | 267476 | 267700 (after the window closed) |
| Depot on, after `wifi on 5` | 228988 (largest 217076) | |

- The AP costs about 38.5 KB (267476 to 228988), under the provisional 48 KB `MKW_AP_HEAP`.
- #14's start gate needs 131072 + 65536 + 49152 = 245760; 284384 free passes it by 38624.
- The core takes its budget lazily (`heap 420 of 131072` with no channels). With a full budget and the AP up about 98 KB would remain, before any station or WebSocket.
- Not measured: with stations associated or WebSockets open.

## Incidents

**Depot booted on upstream defaults.** After `erase-flash` the first boot (20:32:03) used upstream's prefs: 869.618 MHz, 62.5 kHz, SF 8, 22 dBm, repeat on, the UK channel. Repeat went off at 20:32:38; the bench radio settings took effect at the reboot at 20:33:28. The repeater sends a zero-hop advert 16 s after boot (`ENABLE_ADVERT_ON_BOOT`), and the later counters show one sent packet per boot, so two adverts probably went out on the UK channel, at about 20:32:19 and 20:32:44, and the board could have repeated traffic for 35 s. Rule added to [bench](../../bench.md#flashing-rules); meshkeep-spec#281 asks for bench build envs.

**Companion booted on stale prefs.** The Wio shipped with Meshtastic but held old MeshCore prefs in its internal file system (name `M0LTE`, 869.618). The stock image built with bench defaults loaded those instead and booted on 869.618 at 20:57:00. Its counters showed `sent 0` (received 4) when I set the bench radio with repeat off at 20:57:38, so nothing was transmitted. Two UF2 copies to the bootloader drive (one also filling the prefs region 0xED000 to 0xF4000 with 0xFF, one app only) never completed: the board stayed in the bootloader. Cause not found. The image went in by serial DFU (`adafruit-nrfutil`), which cannot wipe the prefs.

**Companion frequency resolution.** `CMD_SET_RADIO_PARAMS` carries kHz, so the companion protocol sets 869.462, not 869.4625. The limit is upstream's wire format, not Meshkeep code. The owner approved 869.462 MHz as the bench frequency (meshkeep-spec#280); this run used 869.4625 on the depot.

**Both boards dropped off USB.** A companion factory reset (`CMD_FACTORY_RESET`, 20:58:29, to reach the exact build defaults) left the Wio failing USB enumeration (`device descriptor read/all, error -110`, port given up). At about 21:01:18 the Heltec's CP2102 started timing out (`cp210x ttyUSB3: failed to get comm status: -110`), while the owner may have been recabling radio1. Both need replugging. The Heltec was last seen running the heap-print build on the bench settings.

## Part 2: main 2232d79e on 869.462, Wi-Fi client checks

radio1 was rebooted at 21:13 with the owner's approval, after a check that nothing else was running: its USB controller had stopped enumerating both boards (`unable to enumerate USB device`, `invalid context state for evaluate context command`). After the reboot eth0 was the default route and every USB device came back ([lsusb before](logs/lsusb-before-reboot.txt), [after](logs/lsusb-after-reboot.txt)). `pdn-soundmodem@tait-top.service` was running after the reboot but not before; it was left alone and reported.

**Flashing.** Both images carry the bench defaults (`-D LORA_FREQ=869.462 -D LORA_BW=62.5 -D LORA_SF=8 -D LORA_CR=8 -D LORA_TX_POWER=-9`, and `-D ENABLE_ADVERT_ON_BOOT=0` for the depot). The Heltec was erased and flashed with main 2232d79e (#15 merged): first boot on 869.461975 (the float nearest 869.462), -9 dBm, `sent 0`; repeat was on, as upstream defaults it, and was set off at once ([log](logs/heltec-2232d79e-serial.log)). The Wio had been factory reset (new identity) and got the 869.462 stock companion by serial DFU, then `CMD_SET_RADIO_PARAMS` 869462, repeat 0 ([log](logs/wio-462.log)). Its self info reports frequency truncated to whole kHz, so it cannot show 869.4625 from 869.462.

**Client.** radio1's wlan0, through a temporary NetworkManager connection (not autoconnect, never the default route), removed afterwards with the home connection restored ([log](logs/client-checks.log)).

| Check | Result |
|---|---|
| Join with the password from `get wifi.ap.pwd` | 192.168.4.2/24 |
| Ping 192.168.4.1 | 3 of 3, 6 to 10 ms |
| Internet over wlan0 (ping 8.8.8.8, HTTP to 1.1.1.1) | None |
| DHCP options | `routers` 192.168.4.1, `domain_name_servers` 192.168.4.1, lease 7200 s |
| DNS query to 192.168.4.1 | No reply: nothing serves DNS, yet DHCP offers it (meshkeep-spec#284) |
| `curl -I http://192.168.4.1/` | 405 Method Not Allowed (meshkeep-spec#285) |
| `GET /` | 200, 260 bytes, `Content-Encoding: gzip`, `ETag`, `Cache-Control: no-cache`, `Connection: close` |
| `GET /nothing` | 404 |
| `hello.py` | 101, then a 44-byte reply `50 01 01 00 4d 4b 01 07 ...` |
| Third WebSocket | 101, then close 1013 at once ([log](logs/ws-checks.log)) |
| Keepalive | A ping every 30 s on each socket |
| Idle close | The socket that answered pings stayed open 150 s; the silent one got close 1001 after 60 s |
| `set wifi.ap.pwd` with the client joined | AP restarts; the old password fails, the new one joins |

**Free heap, main 2232d79e** (heap-print build, [patch](tools/mkbench-heap-print-2232d79e.patch), [log](logs/ws-hold-heap.log)):

| State | Free | Largest block |
|---|---|---|
| Depot start check | 283992 | 262132 |
| AP and web server up, no station | 217456 | 208884 |
| One station associated | 215088 | 204788 |
| Two WebSockets with HELLO sessions | 213536 (minimum 200756) | 200692 |
| After closing them | 214484 | 200692 |

The web server costs about 12 KB beside #14's 229220. #14's gate (245760) passes by 38232. With the core's full 131072 budget about 83 KB would remain with two sockets open, about 70 KB at the observed minimum.

**Radio link.** The depot's `advert` (a flood advert, -9 dBm, 869.462) was received by the Wio: its `recv_flood` went from 0 to 1 ([log](logs/radio-link.log)). The Wio's `recv_direct 1` before the advert has no known source.

The Heltec was left on plain main 2232d79e (app re-flashed, settings kept), AP on for its 10 minute boot window from 21:30, repeat off. The Wio is on the stock companion, 869.462, repeat off.

## Not done

- #68 compatibility test: it needs our companion build, a stock companion and two stock repeaters. The bench has one Meshkeep depot and one stock companion, and there is no Meshkeep companion env for the Wio Tracker L1 yet. meshkeep-core has no `mkhost bench` harness (main cb4fe43).

## Owner checklist

1. Heltec display while the AP is on: does it show `Meshkeep-8690`, the password and `192.168.4.1`?
2. Heltec PRG button (GPIO 0) short press with the AP off: does the AP come back for 10 minutes?
3. With a phone: join `Meshkeep-8690` with the password from `get wifi.ap.pwd`; check the page at http://192.168.4.1/ and that the phone keeps internet over mobile data (see meshkeep-spec#284).
