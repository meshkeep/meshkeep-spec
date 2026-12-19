# Bench run 2026-12-19/20: companion interruption, soak and layout B observer (S19 remainder, #326)

Status: plan written before any seeded trial. Results are added below as they come in.

## What the interruption trials are

These are resets, not power cuts. The bench cannot cut power, so a true power cut on either board stays with the owner.

- Heltec V3: the CP2102 RTS line pulls EN low, a hard reset that is asynchronous to the firmware. A flash write in progress may or may not complete.
- Wio Tracker L1: the Wio's USB power is not switched and it has no reset line the host can reach, so the reset is `CMD_REBOOT` written at the seeded time. The firmware handles it between serial commands, so it cannot land in the middle of a journal write. This is a weaker test than the Heltec's and is reported as such.

## Plan, fixed before the run

- Firmware under test: meshkeep-firmware tag `meshkeep-v0.2.0-upstream-1.19.0`, commit `40dff76c`. Images are the `_bench` builds from CI run 50532108283 on that commit (the release assets are not bench builds and would boot on the UK defaults).
- Seed 20261219. [draw-times.py](draw-times.py) draws the 80 reset times, [times.txt](times.txt) is its output. Heltec append x20, Heltec rotation x20, Wio append x20, Wio rotation x20, in that order, each run once. No seed or time is changed after the run.
- Append trial: stream `ReportState` commands at the companion (each journals about 21 events, with no radio traffic) and reset at the drawn time, 150 to 2500 ms after the first command.
- Rotation trial: first stream until the journal is about 40 events short of a rotation (the file switch happens when next sequence minus first sequence reaches two files' worth of events), then stream and reset at the drawn time, 200 to 2500 ms.
- Before each trial the host reads `HELLO` (journal ID, first sequence, next sequence) and keeps cursor C = next sequence. After the reset and boot it reads `HELLO` again and then `mkhost radio watch --from <journal>:C`.
- Pass: either the same journal ID, next sequence not lower than before, no GAP for a cursor the journal still holds, and every event from C to next sequence minus 1 read in order; or a new journal ID with GAP for the old cursor (the spec's recovery). Also faults 0x00 and last error 0 in `status` afterwards. Anything else is a FAIL and is reported as one. A FAIL is not rerun to make it pass; at most one rerun to separate a bench fault, with both reported.
- Soak: 200 messages sent one every 15 s (a full message is about 1.4 s of airtime, so 10% duty cycle), with a depot serving them; `STATUS` heap low-water mark read during and after.
- Layout B observer: stated in the results below.
