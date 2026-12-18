# Field test: miss rate and BLE reconnects

Bench test 6 ([open questions](../open-questions.md#bench-tests)) as a field exercise: how often a station misses a flood on a real event layout, and how often phones drop Bluetooth to their companions.

## Stations

Use the event's own layout. Minimum: five stations, each a person with a phone running the field-test app and a stock companion, at real posts across the area, plus every repeater the layout uses. Include net control, a station at the edge of each repeater area, and the depot if the layout has one. More is better; the twelve stations and three repeaters in the [airtime example](../airtime.md#event-example) are a good target.

Before starting record each station's label (S1, ...), role and position, phone and radio model, companion firmware, and the repeaters it hears; for each repeater and depot, its position, firmware, and radio settings read from the radio. All phones run the test app build and the test Meshkeep channel; the group's normal channel carries on.

## What each person does

1. Organiser, before: choose layout and labels, issue the test invite, set the UTC start and end (at least two hours apart, plus five quiet minutes after the last send), and give each station an offset 15 to 20 seconds apart in the five minute send slot.
2. Station holder, before: start with a clean log (leave the Meshkeep channel and rejoin with the invite, or use a fresh install). Connect the companion, join the Meshkeep channel and leave it open. Keep Bluetooth on and the app running throughout; do not disconnect the radio, leave the channel or close the app. Pocket the phone as normal.
3. Station holder, during: at your offset every five minutes, send one short test message, `B6 S<label> <number>`, numbered from `01` (S1 `B6 S1 01` at the start, S2 `B6 S2 01` 20 seconds later, and so on). Test messages only, on this channel only. If the link drops, let the app reconnect or reconnect it in the app; if you restart the app, note when.
4. Organiser, at the end: after the five quiet minutes call the end. Each holder opens the channel menu at top right, chooses Export log, and sends the file to the organiser before closing the app or disconnecting. Organiser saves each file under its station label, notes the exact start and end UTC, and computes the figures.

## How long it runs

At least two hours of scheduled sends (24 messages per station), then five quiet minutes. Three hours or more is better, a full event day best. All stations start and stop together. Use hours, not minutes.

## What is logged and where

Each phone writes the app's results log to its support directory as `meshkeep/log.csv`; Export log saves `meshkeep-log-<device>-<date>.csv`. It has a `# meshkeep-core <rev>` line, the header `wall_time_utc,mono_ms,message_id,event,state,depot_count,how_received,snr_db,rssi_dbm`, then one row per event, with no message text or keys. Rows used here:

- `event=sent`, `state=queued`: one row per sent message, with `message_id` (`<sender prefix>-<sender epoch>-<sequence>`).
- `event=received`: one row per message from another station, `how_received` = `live` (flood heard on air), `depot` or `companion_queue` (handed over by the companion, including its offline queue).
- `event=companion_connected` and `event=companion_disconnected`: each ready or not-ready change of the phone-companion BLE link.

If a laptop runs `mkhost client` as an extra observer, give it its own `--state` directory (default `~/.meshkeep-client`) and keep its `log` plus the output of `mkhost client watch` (and `history` at the end). Its `log` has `h <received unix seconds> <payload hex>` per unique channel packet heard and `o <received unix seconds> <id hex> <sender_ts> <text hex>` per message sent. `watch` prints history then live message, state and gap lines, and writes none of them to a file. It uses USB serial or TCP, not Bluetooth, and has no how-received field; keep its files as a cross-check and use phone logs for the figures.

## How the figures are computed

Miss rate per station:

1. From every phone CSV, collect the `message_id` of each `sent` row between start and end; each is one flood sent by that station (a message is flooded once). Attribute it to the station whose file has the `sent` row.
2. For station S, let N be those messages sent by other stations and L be how many have a `received` row in S's CSV with `how_received=live`. `miss_rate(S) = (N - L) / N` as a percentage. Report each station and the mean. Of the N - L missed, also report how many appear as `depot`, as `companion_queue`, and never: `companion_queue` means the radio heard it while the phone link was down and no depot repair was needed; `depot` is a repaired flood.

Disconnects per hour:

3. For station S, count `companion_disconnected` rows with `wall_time_utc` between start and end (not the teardown after export). Divide by the station's covered hours, start to end (if it missed part of the run, use the time its log covers and say so). `drops_per_hour(S) = disconnects / hours`. Report each station and total disconnects divided by total station-hours. Count `companion_connected` rows after the first for reconnects; if a drop never returns, count it and note it.

The `mkhost client` observer's `o` lines count its sends; `h` lines count unique channel packets heard, including its own flood when a repeater repeats it; `history` shows its own messages as `me`. Use it only as a cross-check.

## Pass figure

Pass is the issue's criterion: miss rate per station and disconnects per hour recorded for at least one realistic layout. There is no target to meet. Compare with the planning values in [airtime](../airtime.md#event-example): q = 10% miss rate and c = 4 reconnects per station per hour.

Record results in [open questions](../open-questions.md) with the station table, firmware versions of every node, settings read from each radio, logs and verdict.
