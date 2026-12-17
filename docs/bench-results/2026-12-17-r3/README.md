# Bench run 2026-12-17, round 3: bench depot image, stock companions, bench test 4

Host `pi@radio1`, uplink on eth0. Times are UTC. meshkeep-firmware main 7fec6495 (#16 bench envs and stock companion script, #17 DHCP and HEAD), meshkeep-core main 77f4a7a (`mkhost bench`, #81). Images and `mkhost` (aarch64, debug) were built on the coordinator's container; hashes in [sha256.txt](sha256.txt). The AP password is redacted in the logs.

## Results

| Check | Result |
|---|---|
| `mk_depot_Heltec_v3_bench` after `erase-flash`: first boot on the bench settings | Pass: `bench radio 869.462 MHz, bw 62.5, sf 8, cr 4/8, tx -9 dBm, repeat off, no adverts`; `get radio` 869.461975,62.5,8,8; `get tx` -9; `get repeat` off; advert intervals 0 |
| Nothing sent at boot | Pass: `stats-packets` sent 0 |
| `meshkeep status` shows heap | Pass: `heap free 217408, largest 208884, min 217368, at start 283984` |
| Refused: `tempradio 869.618,62.5,8,8,5`, `set tx 22`, `01\|set tx 22`, `  SET TX 22`, `01\| set tx 22`, `set tx` | Pass: each `ERR: refused on a bench image`; `get tx` stays -9, `get radio` unchanged ([log](logs/r3-refusals.log)) |
| `set repeat on` on a bench image | Accepted, takes effect at once (meshkeep-spec#287); set back off |
| DHCP lease has no router | Pass |
| DHCP lease has no DNS | Fail: `domain_name_servers = 192.168.4.1` still offered (meshkeep-spec#286) ([log](logs/r3-client.log)) |
| `curl -I http://192.168.4.1/` | Pass: 200 with the same headers as `GET` |
| `hello.py` | Pass: 101, 44-byte reply |
| Heltec as stock `Heltec_v3_companion_radio_usb` (script build), after `erase-flash` | Pass: 869.462, 62.5 kHz, SF 8, CR 8, -9 dBm, repeat 0, sent 0 ([log](logs/r3-heltec-stock-info.log)) |
| Wio as stock `WioTrackerL1_companion_radio_usb` (script build), serial DFU | Pass: same settings, sent 0 ([log](logs/r3-wio-stock-info.log)) |
| `mkhost bench b4` dry | Pass: nothing opened, four packets planned ([log](logs/r3-b4-dry.log)) |
| `mkhost bench b4 --transmit` | PASS ([run](runs/b4-1797546270/)) |
| Heltec restored to `mk_depot_Heltec_v3_bench` after `erase-flash` | Pass: bench settings, sent 0, depot on |

## Bench test 4

Sender: the Heltec as stock companion. Receiver: the Wio. Bench file: [bench-r3.toml](bench-r3.toml). Guard: both radios reported 869462 kHz, 62500 Hz, SF 8, CR 4/8, -9 dBm before anything was sent.

| Part | Sent | Result |
|---|---|---|
| Live flood `GRP_DATA` | 149 bytes, 1.43 s | Channel data, `data_len` 125, tag verified, `path_len` 0 |
| Zero-hop `GRP_DATA` | 85 bytes, 0.90 s | Channel data, `data_len` 55, tag verified, direct |
| Zero-hop `RAW_CUSTOM` | 23 bytes, 0.41 s | Raw data push, 21 bytes |
| Flood `GRP_DATA` with the receiver disconnected | 149 bytes, 1.43 s | Fetched after reconnect with `CMD_SYNC_NEXT_MESSAGE`, `data_len` 125, tag verified |

Airtime: Heltec sent 4 packets, 4.17 s; Wio heard 3 while connected, 2.74 s. Not run: whether a stock repeater forwards the zero-hop packets (no repeater on the bench). The summary prints the companions' maximum TX power as 247 dBm: it is -9 read unsigned (meshkeep-spec#288).

## State left

Heltec: `mk_depot_Heltec_v3_bench`, settings erased first, bench radio, repeat off, AP in its boot window from 22:25. Wio: stock bench companion, 869.462, repeat 0. radio1's wlan0 is back on its home connection; the temporary connection was deleted.
