# Compatibility test 2026-12-18

`mkhost bench compat` (meshkeep-core) on the bench in [bench.md](../../bench.md), per meshkeep-firmware `meshkeep/COMPAT.md`. Host `pi@radio1`, times UTC. Bench file: [compat.toml](compat.toml). The Wio repeater was reached through a one-client loopback bridge on radio2 (the Wio's serial port only) and an ssh tunnel from radio1, both removed afterwards. Every depot flash erased the board first; the depot was provisioned with a fresh test invite each run.

| Run | Firmware | mkhost | Stock repeater | Verdict | Evidence |
|---|---|---|---|---|---|
| 1, before the fixes | main cca897e2, `mk_depot_Heltec_v3_bench` | meshkeep-core de641f8 | stock a2921870, bench settings, location policy `none` | FAIL | [run1-before-fixes](run1-before-fixes/) |
| 2 | main f4f6e4f4, `mk_depot_Heltec_v3_bench` | meshkeep-core bd59c4f | stock a2921870 rebuilt with `meshkeep/bench/build-stock-repeater.sh` from f4f6e4f4 (patch forces the policy) | PASS | [run2](run2/) |

Run 1 failed four checks. Both adverts differed in flags and location block (depot `92` plus 8 zero bytes, stock `82`): the depot image left the advert location policy at `prefs`, the stock repeater was on `none`. The depot announcement was not detected (the detector expected the wrong packet type, fixed by core #90 as RAW_CUSTOM link packets), and the forwarded-announcement check failed with it. Fixes: firmware #30 (both bench images force the policy to `none`) and core #90.

Each run directory holds `notes.txt`, `frames.txt` and `summary.txt` as the harness wrote them.
