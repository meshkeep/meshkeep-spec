# Bench run 2026-12-18 r5: depot web page flow on the loop-stack fix

Host `pi@radio1`, uplink on eth0. Times are UTC. meshkeep-firmware main 7aa0f9a2 (#23, explicit loop task stack; core 9.0.0), built as `mk_depot_Heltec_v3_bench` on the coordinator's container (`pio run -c meshkeep/platformio.ini -e mk_depot_Heltec_v3_bench`, `~/.cargo/bin` first on PATH, `MESHKEEP_RUST_TOOLCHAIN=esp`, own worktree, `meshkeep/core` submodule initialised). Hashes in [sha256.txt](sha256.txt). The board was erased (`esptool erase-flash`) and then flashed with bootloader, partitions and firmware at 0x0, 0x8000 and 0x10000. AP password redacted in the logs.

The client was radio1's wlan0 on a temporary NetworkManager connection (static 192.168.4.50, `never-default`, no autoconnect), deleted afterwards; the home wlan0 connection was restored and eth0 stayed the default route throughout. The browser was headless Chromium on radio1, driven by Playwright ([tools/r5.js](tools/r5.js)), at the real origin `http://192.168.4.1`. The test password and [test invite](web/test-invite.txt) (`mkhost invite create`) are for this bench only.

## Results

| Step | Result |
|---|---|
| Build | Pass |
| Erase and flash | Pass |
| First boot on the bench settings | Pass: 869.461975 (869.462), 62.5 kHz, SF 8, CR 4/8, -9 dBm, repeat off, `sent` 0 (already off, nothing to set) |
| Claim with a test password, then unlock (after a page reload) | Pass |
| Add channel with the test invite | Pass: "Channel added as depot 788fc5b6." |
| Reissued invite | Pass: "Version 2, with this depot pinned" ([reissued-invite.txt](web/reissued-invite.txt)), version 1 to 2 |
| QR code decodes to the same text | Pass: jsQR result equals the reissued invite exactly ([qr.png](web/qr.png)) |
| Remove the channel | Pass: "Removed 788fc5b6.", 0 of 9, "No channels" ([flow.log](web/flow.log)) |
| No reboot | Pass: `stats-core` uptime 217 s before, 239 s after; one boot banner in the serial log; no panic, canary or reset lines |
| `meshkeep status` after the flow | Loop stack 12288 bytes, 7980 never used (4308 used). Heap free 209112, largest 196596, minimum since boot 189588, at start 283096 |
| `DEPOT_RESET` over USB (`mkhost depot reset --yes`) | Pass: "depot wiped, rebooting"; `depot info` then "password not set, channels 0/9" |
| Board left clean | Unclaimed, bench image, radio 869.461975,62.5,8,8, -9 dBm, repeat off, sent 0 |

Compared with [2026-12-18](../2026-12-18/README.md): on the earlier main image the depot crashed on the first CONFIGURE (spec #296). With the 12288 byte loop stack the whole flow runs without a reboot. Before the flow `meshkeep status` showed loop stack 12288, 9004 never used (3284 used); the claim and CONFIGURE took it to 4308 used, so about 65 percent of the stack is still free at the deepest point seen. The `meshkeep status` heap figure is a minimum since boot, so it includes the claim, add and remove.

## Commands

```
~/.venvs/pio/bin/pio run -c meshkeep/platformio.ini -e mk_depot_Heltec_v3_bench
esptool -p <heltec by-path> erase-flash
esptool -p <heltec by-path> -b 921600 write-flash 0x0 bootloader.bin 0x8000 partitions.bin 0x10000 firmware.bin
mkhost invite create --event bench-r5 --from 2026-12-18 --until 2026-12-25 --out invite.txt
node r5.js invite1.txt web/        # on radio1, over the temporary wlan0 connection
mkhost depot reset --yes --port <heltec by-path>
```

Logs: [serial during the run](logs/heltec-r5-serial.log), [serial after reset](logs/heltec-r5-post.log), [USB info and reset](logs/r5-usb-reset.log).
