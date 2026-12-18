# Bench run 2026-12-18: depot web page on the Heltec V3

Host `pi@radio1`, uplink on eth0. Times are UTC. meshkeep-firmware main 999a3d74 (#21, the depot web page; core fieldtest-core-v8), built as `mk_depot_Heltec_v3_bench` on the coordinator's container with `~/.cargo/bin` first on PATH and `MESHKEEP_RUST_TOOLCHAIN=esp`. Every flash erased the board first. Hashes in [sha256.txt](sha256.txt). AP passwords are redacted in the logs.

The client was radio1's wlan0 on a temporary NetworkManager connection (never the default route), deleted afterwards with the home connection restored. The browser was headless Chromium 156 on radio1, driven by Playwright ([tools/r4.js](tools/r4.js)), so the page ran at its real origin `http://192.168.4.1`, which is not a secure context, as on a phone. The test password and the [test invite](web-diag/test-invite.txt) (made with `mkhost invite create`, core v8) are for this bench only.

## Results

| Check | Result |
|---|---|
| First boot on the bench settings | Pass: 869.462, 62.5 kHz, SF 8, CR 4/8, -9 dBm, repeat off, sent 0 |
| `GET /` serves the real page | Pass: 200, 2505 bytes gzipped |
| `/mk.js`, `/mk.wasm` | Pass: 200, 18513 and 43936 bytes |
| `HEAD /mk.js`, `HEAD /mk.wasm` | 405 (meshkeep-spec#297) |
| Page connects over `ws://192.168.4.1/mk` | Pass: Connected, core 8.0.0, 0 of 9 channels, unclaimed |
| Claim with a test password | Password stored, then the depot crashed (below) |
| Add channel | Fail on the main image: the depot crashes on every CONFIGURE (meshkeep-spec#296) |
| Same flow on a diagnostic build with a 16 KB loop stack | Pass, below |
| `DEPOT_RESET` over USB (`mkhost depot reset --yes`) | Pass: `depot wiped, rebooting`, then `password not set, channels 0/9` |
| Board left clean | Erased and reflashed with the main image; bench settings, sent 0, unclaimed |

## The crash

On the main image the claim stored the password (09:07:29), then the board panicked: `Stack canary watchpoint triggered (loopTask)`, in `Node::configure` called from the `/mk` WebSocket handler ([log](logs/heltec-r4-serial.log), [page log](web/claim.log)). The page then reported "No reply from the depot" on Add. Over USB, `mkhost depot add` got `CONFIGURE: no reply from the radio` and the board rebooted at that moment ([log](logs/r4-usb-add.log)). Decoded backtrace and sizing in meshkeep-spec#296.

## Diagnostic build: 16 KB loop stack

Not committed: main 999a3d74 plus [tools/mkbench-loop-stack-16k.patch](tools/mkbench-loop-stack-16k.patch) (`SET_LOOP_TASK_STACK_SIZE(16 * 1024)` and a print of the loop task's stack high-water mark). Results below are from this build ([serial log](logs/heltec-r4diag-serial.log)).

| Step | Result |
|---|---|
| Claim | Pass |
| Add channel with the test invite | Pass: "Channel added as depot ae33251b." ([screenshot](web-diag/claim-3-added.png)) |
| Reissued invite | "Version 2, with this depot pinned": [reissued-invite.txt](web-diag/reissued-invite.txt). Decoded, the bytes match the original except the version (1 to 2) and the depot list (none to `ae33251b`) |
| QR code | Decodes (jsQR) to exactly the reissued invite text ([qr.png](web-diag/qr.png)) |
| Reload, Unlock | Pass: "set, locked", then unlocked |
| Remove the channel (Remove, Confirm remove) | Pass: "Removed ae33251b.", 0 of 9 ([screenshot](web-diag/remove-5-removed.png)) |
| Loop stack free (minimum), after boot | 9708 of 16384 (6676 used) |
| Loop stack free (minimum), after claim and CONFIGURE | 5132 of 16384 (11252 used) |

## Free heap

From `meshkeep status`.

| State | Free | Largest block | Minimum since boot |
|---|---|---|---|
| Main image, depot start check | 283920 | | |
| Main image, AP up, no station | 217200 | 208884 | 217160 |
| Diagnostic image, depot start check | 275692 | | |
| Diagnostic image, page loaded and unlocked, one channel, one WebSocket | 200340 | 188404 | 174216 |
| Diagnostic image, after removing the channel | 200008 | 188404 | 174216 |

The 16 KB stack costs about 8 KB at the start check. The minimum since boot (174216) was reached during the claim and CONFIGURE. `meshkeep status` shows `running 0s` throughout, including with a channel held for a minute; the depot clock had not started.

## Owner checklist: the phone version

1. On the phone, join `Meshkeep-8690` with the password from `get wifi.ap.pwd`. The AP is up for 10 minutes after boot, or `wifi on 60` over serial.
2. Open `http://192.168.4.1/`: the page shows Connected, core 8.0.0, 0 of 9 channels, "not set: depot is unclaimed". Mobile data should still work.
3. Provisioning: claim with a test password. Wait for #296 to be fixed first: on the current main image the depot reboots here.
4. Paste a test invite and Add to depot. The page shows "Version 2, with this depot pinned" and a QR code. Scan the QR code with a second phone's camera: it should read the same `MESHKEEP:` text.
5. Copy: the invite lands on the clipboard (copy may behave differently because the page is not a secure context).
6. Channels: Remove, then Confirm remove; the list shows no channels.
7. Afterwards a reset over USB (`mkhost depot reset --yes`) leaves the depot unclaimed.
