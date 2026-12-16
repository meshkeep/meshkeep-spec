# Meshkeep field test: member guide

We are trying a channel that makes sure messages arrive, even if you were out of range when they were sent. It runs alongside the group's usual channel. Your usual channel stays exactly as it is and remains the one to rely on during the test.

## Install

- Android: the organiser sends you a link to the Meshkeep app (an APK). Open it and allow the install when your phone asks.
- iPhone: the organiser sends a TestFlight invite. Accept it in TestFlight and install Meshkeep.

Meshkeep is also an ordinary MeshCore app, so your usual channel works in it as before.

## Connect your radio

Connect your companion radio as you always do. Nothing on the radio needs changing.

## Join the test channel

The organiser sends you an invite. Treat it like a password: never post it on a MeshCore channel.

1. On the Channels screen, tap the add button.
2. Under JOIN EXISTING, tap Join a Meshkeep channel.
3. Tap Scan and point the camera at the invite QR code, or tap Paste if you were sent text starting `MESHKEEP:`.
4. Check the event name and dates shown, then tap Join.

Scanning the invite QR code with the app's scanner opens the same screen.

The channel now appears at the top of the Channels list under the event name. It uses one of the radio's channel slots. If you see "No free channel slot on the radio. Remove a channel, then join again.", remove a channel you do not need and join again.

## Use it for test traffic only

Send only test messages on the Meshkeep channel. Do not use it for anything that matters. Messages are limited to 101 bytes, which is roughly one or two short sentences.

## What the message states mean

Each message you send shows one of these under it.

- Queued: waiting on your phone to go out.
- Sent: transmitted by your radio.
- Waiting for a depot: sent, no depot has confirmed it yet.
- No depot in reach: no depot heard you. Tap Try again.
- Stored (n): n depots now hold the message, so anyone who missed it can still get it.
- Expired: no longer kept.

A depot is a small unattended box that holds copies of messages for people who missed them.

Notes in the message list:

- "Checked with depot at hh:mm": the last time your app asked the depot what you missed.
- "Message missing" or "Messages may be missing": something was sent that you have not received yet. It is replaced when the app catches up.
- "Earlier messages on the depot": tap Load to fetch them.

To fetch what you missed on demand, open the menu at the top right and choose Catch up.

## After each session

Open the menu at the top right of the channel, choose Export log and send the file to the organiser. The file is named like `meshkeep-log-<radio>-<date>.csv`. It has no message text.

## Something wrong?

Message the organiser. Say what you were doing, which phone and radio you use, and what the app showed. To stop, use the menu and choose Leave channel; it frees the radio slot.
