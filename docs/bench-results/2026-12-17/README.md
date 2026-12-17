# Bench run 2026-12-17: inventory, depot Wi-Fi, stock companion

Host: `pi@radio1` (Debian 13 arm64). Boards: Heltec V3 (depot) and Seeed Wio Tracker L1 Pro (stock companion). Times are UTC. Images were built on the coordinator's container with PlatformIO 6.2.0, never on the Pi; hashes in [sha256.txt](sha256.txt). Logs in [logs/](logs/), helper scripts in [tools/](tools/). AP passwords in the logs are redacted.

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
| A client joins with the password, gets 192.168.4.x, no internet | Not run: no Wi-Fi client (below) |
| New password works for a client after `set wifi.ap.pwd` | Not run: no Wi-Fi client |
| Display shows SSID, password, address; GPIO 0 button | Not run: needs the owner |
| Free heap with the AP up | Measured, below |
| Wio identified, backed up, flashed as stock companion (a2921870) | Pass, with the stale-prefs incident below |
| Firmware #68 compatibility test | Not started (below) |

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

## Not done

- Client join, DHCP and no-internet checks, and the new-password client check: radio1 and radio2 both use wlan0 as their only uplink. The owner is moving radio1 to Ethernet; then wlan0 can be the client with a temporary connection.
- #68 compatibility test: it needs our companion build, a stock companion and two stock repeaters. The bench has one Meshkeep depot and one stock companion, and there is no Meshkeep companion env for the Wio Tracker L1 yet. meshkeep-core has no `mkhost bench` harness (main cb4fe43).
- A radio link check between the two boards: lost with the USB drop.

## Owner checklist

1. Replug the Wio and the Heltec (and press the Wio's reset if a battery is fitted).
2. Heltec display while the AP is on: does it show `Meshkeep-8690`, the password and `192.168.4.1`?
3. Heltec PRG button (GPIO 0) short press with the AP off: does the AP come back for 10 minutes?
4. With a phone: join `Meshkeep-8690` with the password from `get wifi.ap.pwd`; check the address is 192.168.4.x and that the phone reports no internet.
