# Bench run 2026-12-19: depot compatibility on firmware 542d3f26

`mkhost bench compat` (depot under test) per meshkeep-firmware `meshkeep/COMPAT.md`: verdict PASS on the first and only run. Every step passes and none was skipped.

- Firmware under test: meshkeep-firmware main `542d3f26b1a79212d2a460cbbc33daa3e88fdc82`, image `mk_depot_Heltec_v3_bench` from CI run 50520564662 (artifact `mk_depot_Heltec_v3_bench`).
- `mkhost` from meshkeep-core main `35f1c17`, cross-built for aarch64 (same binary as the second S20 run).
- Stock: meshcore-dev `a2921870`, bench settings. Wio 1 stock companion and Wio 2 stock repeater (repeat on, advert location policy none) were left as they stood from the S20 runs; neither was flashed.
- Hosts: `pi@radio1` (Heltec V3 depot, Wio 1 observer), `pi@radio2` (Wio 2 stock repeater, through a loopback line bridge on port 7002 and an ssh tunnel from radio1; both stopped afterwards).
- Bench file: [compat.toml](compat.toml). Dry run first; the guard confirmed 869.462 MHz, 62.5 kHz, SF 8, CR 4/8, -9 dBm on all three nodes before the transmit run. Nothing else was transmitted.
- Heltec: erase-flash, then bootloader, partition table and `firmware.bin` ([flash.log](flash.log)). The partition table is built from `meshkeep/partitions/8mb.csv` at 542d3f26 with `gen_esp32part.py` (CI artifacts hold `firmware.bin` only); it is byte-identical to the one used for the UK depot. A first flash with the companion image's table (no `mkstore` partition) left the depot off; reflashed with the right table before any run. Then `mkhost depot claim` and `mkhost depot add` with a fresh test invite (depot e2ab597b).

| Run | Result |
|---|---|
| [run1/compat-1797708961](run1/) | PASS |

Steps, all pass: stock flood advert heard; depot flood advert matches stock; stock repeater relays the depot advert; companion accepts the depot advert; zero-hop adverts match; repeaters list each other as neighbours; stock repeater relays the companion's advert and channel text; depot relay equals stock relay; both repeaters count the companion's packets; trace through the stock repeater and through the depot; depot announces (6 announcement packets); stock repeater forwards a depot announcement. See `run1/notes.txt`, `frames.txt`, `summary.txt` as the harness wrote them.

## Hashes

Images and tool (not stored here):

| File | sha256 |
|---|---|
| `mkhost` (meshkeep-core 35f1c17, aarch64) | `05833577c03e8f31d77ca13970149c68d7925be431a0b1d1c17bbdb5fe00be4d` |
| `firmware.bin` (`mk_depot_Heltec_v3_bench`, CI run 50520564662) | `4e3cba9feba03521ee1902082cbb29d5cabd1519810f4f2d19cc7b85ccaf203a` |
| `bootloader.bin` | `1776e4dd896a69d0a5c2e79957b0e2a88aa4129b1381d6478683515a1f6af343` |
| `partitions.bin` (from `8mb.csv`) | `3946a1c00ed144193de1ae0f4a609426feaac7311cf34fe1b26d8ffdd7c1069c` |

[sha256.txt](sha256.txt) covers the evidence files in this directory: `sha256sum -c sha256.txt` here.

## Restored afterwards

- Heltec: plain UK depot (main bf6ad8ea image, erased and reflashed, `uk/go.sh`, then a reboot): 869.618 MHz, 62.5 kHz, SF 8, CR 4/8, tx 10, repeat off, name "Meshkeep test depot", read back after the reboot ([log](log/heltec-uk-serial-restore3.log)).
- Wio 1: not flashed in this run; still the stock bench companion (`mkhost radio hello` reports stock firmware).
- Wio 2: not flashed; the radio2 bridge and the tunnel were stopped.
