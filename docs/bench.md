# Bench

Where and how the bench tests in [open questions](open-questions.md) run.

## Radio settings

| Setting | Value |
|---|---|
| Frequency | 869.462 MHz |
| Bandwidth | 62.5 kHz |
| Spreading factor | 8 |
| Coding rate | 4/8 |
| TX power | minimum the board allows |

This sits in the UK licence-exempt band 869.40 to 869.65 MHz (500 mW ERP, 10% duty cycle, IR 2030 and ERC Recommendation 70-03 band h1.4). The occupied channel, 869.431 to 869.493 MHz, keeps clear of the UK MeshCore channel at 869.618 MHz, so bench traffic is never carried by the live network.

## Airtime

- Nodes run with the firmware's default airtime factor.
- Test scripts log airtime per device, for comparison with [airtime](airtime.md). A full Meshkeep message (149 raw bytes) takes 1.43 s.

## Hardware

All boards hang off `pi@radio1` (Debian 13 arm64), which also carries other kit: use only the ports below. Identify a board by USB path and ID before opening its port. The Heltec's CP2102 has serial `0001`, the same as another CP2102 on radio1, so its `/dev/serial/by-id` link is ambiguous: use the `by-path` link.

| Board | Role | USB ID, serial | Port on radio1 | Firmware |
|---|---|---|---|---|
| Heltec V3 (ESP32-S3, 8 MB flash, no PSRAM) | Depot | 10c4:ea60 (CP2102), `0001` | `/dev/serial/by-path/platform-fd500000.pcie-pci-0000:01:00.0-usb-0:1.2:1.0-port0` | meshkeep-firmware `mk_depot_Heltec_v3_bench` (main 7fec6495 on 2026-12-17), or a stock companion for bench test 4 |
| Seeed Wio Tracker L1 Pro (nRF52840, UF2 bootloader 0.9.2, S140 7.3.0) | Stock companion | 2886:1667, `96C541B5A173E1AE` | `/dev/serial/by-id/usb-Seeed_Studio_Seeed_Wio_Tracker_L1_96C541B5A173E1AE-if00` | meshcore-dev `a2921870`, `WioTrackerL1_companion_radio_usb`, built by `meshkeep/bench/build-stock-companion.sh` |
| To find | ESP32 boards | | | Second repeater, ESP-NOW tests (deferred) |

meshkeep-firmware has no Wio Tracker L1 env; the Wio runs stock firmware. The live companion that serves meshkeep-proxy stays on the UK network and is not used. Run logs: [2026-12-17](bench-results/2026-12-17/README.md), [2026-12-17 round 3](bench-results/2026-12-17-r3/README.md), [2026-12-18](bench-results/2026-12-18/README.md).

### Flashing

Build images off the Pi; copy them to radio1 and flash from there.

- Heltec V3: `esptool` 5.x (a venv on radio1). Full image: `esptool -p <port> -b 921600 write-flash 0x0 bootloader.bin 0x8000 partitions.bin 0x10000 firmware.bin` from `.pio/build/mk_depot_Heltec_v3_bench/` (CI artifacts hold `firmware.bin` only). App only, keeping prefs: `write-flash 0x10000 firmware.bin`. Opening the port can reset the board; keep one process holding the port for a session.
- Wio Tracker L1: serial DFU with `adafruit-nrfutil` (a venv on radio1). Enter the bootloader with a 1200 baud open and close of the port; then `adafruit-nrfutil dfu serial --package firmware.zip -p <port> -b 115200 --singlebank`. The bootloader also offers a UF2 drive (`TRACKER L1`, `CURRENT.UF2` reads the app and prefs area back), but UF2 copies did not complete on 2026-12-17.

### Flashing rules

- Every image boots on the radio settings above at minimum power with repeat off. Depots: the `mk_depot_*_bench` envs in meshkeep-firmware apply the `[meshkeep_bench]` flags after the stored prefs load, with repeat off and no adverts, and refuse `tempradio` and `set tx`. Stock companions: `meshkeep/bench/build-stock-companion.sh <env>` builds meshcore-dev `a2921870` with the same flags and a patch that makes them win over stored prefs. Other stock builds: `-D LORA_FREQ=869.462 -D LORA_BW=62.5 -D LORA_SF=8 -D LORA_CR=8 -D LORA_TX_POWER=-9` in `PLATFORMIO_BUILD_FLAGS`, plus `-D ENABLE_ADVERT_ON_BOOT=0` for repeaters (PlatformIO mangles `-U` there), and `set repeat off` on first boot. Upstream defaults put a board on the UK channel at full power, and the repeater adverts 16 s after boot.
- Old prefs are wiped before first boot where possible. ESP32: `esptool erase-flash` before the full image. nRF52: DFU keeps the internal file system, so use an image that overrides stored prefs (the bench envs and the stock companion script do), or check and fix the settings over the companion protocol before anything can transmit (a companion sends nothing without an app).
- Check the settings on first boot before any test: repeater CLI `get radio`, `get tx`, `get repeat`, `stats-packets`; companion `CMD_APP_START` self info. `mkhost bench` checks every radio against these settings before it transmits.
- The frequency is a whole number of kHz because the companion protocol carries frequency in kHz (`CMD_SET_RADIO_PARAMS`), so every node can be set to it the same way.

## Known limits of the host depot

A host depot on a stock companion sees only packets of at most 173 raw bytes, so it cannot capture a full message whose flood path is longer than 24 bytes (20 when scoped): 24 hops with 1-byte hashes, 12 with 2-byte. It can send a replay only along a path of at most 13 bytes. Record these in bench results so they are not mistaken for loss.
