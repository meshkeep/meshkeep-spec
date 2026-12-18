# UK-channel trial: Heltec V3 as a normal depot, 2026-12-18

Approved by Tom for this one board. `pi@radio1`, Heltec V3 by its by-path port. Times are UTC. Image: `mk_depot_Heltec_v3` (not the bench env) from meshkeep-firmware main bf6ad8ea (#24), core 9.0.0, built with `pio run -c meshkeep/platformio.ini -e mk_depot_Heltec_v3`. Hashes in [sha256.txt](sha256.txt). Erased, then bootloader, partitions and firmware flashed at 0x0, 0x8000, 0x10000. Serial log: [logs/heltec-uk-serial.log](logs/heltec-uk-serial.log) (command echoes included; repeated `get radio` lines are the poll that waited for the CLI).

## Boot timings

| Event | Time |
|---|---|
| Flash done, board resets, serial bridge opened | 11:03:24.97 |
| Repeater ID printed (CLI not yet answering) | 11:03:37.76 (+13 s) |
| Depot on | 11:03:43.73 (+19 s) |
| First `get radio` answered | 11:03:44.86 (+20 s) |
| `set radio` / `set tx 10` / `set repeat off` / `set name` | 11:03:45.27 / 11:03:46.28 / 11:03:47.28 / 11:03:48.28 (+21 to +24 s) |
| Reboot to apply the radio setting | 11:04:05.87 |

The firmware defaults were 869.618 MHz, 62.5 kHz, SF 8, CR 4/5, so only the coding rate differed from the requested 4/8. `set radio 869.618,62.5,8,8` answered "OK - reboot to apply"; it takes effect after the reboot, so the first boot ran at the defaults for about 40 s (to 11:04:05) at default power with repeat on until 11:03:47. The serial log shows no advert line in that window, but the firmware does not log adverts, so whether one went out is not proven. After the reboot `stats-packets` reads recv 5, sent 1 (direct_tx 1, flood_tx 0), i.e. one transmission since the second boot, probably in reply to something received; it was not identified.

## Settings after the reboot

| Command | Result |
|---|---|
| `get radio` | 869.6179809,62.5,8,8 (869.618 MHz, 62.5 kHz, SF 8, CR 4/8) |
| `get tx` | 10 |
| `get repeat` | off |
| `get name` | Meshkeep test depot |
| `meshkeep status` | depot on and running, no channels, store 4 of 384 KB, heap free 215972 (largest 204788), loop stack 12288 bytes with 8812 never used |

The depot is left running and unclaimed on the UK channel for Tom to claim from his phone. The Wio was not touched.
