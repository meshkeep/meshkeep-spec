# Bench

Where and how the bench tests in [open questions](open-questions.md) run.

## Radio settings

| Setting | Value |
|---|---|
| Frequency | 869.4625 MHz |
| Bandwidth | 62.5 kHz |
| Spreading factor | 8 |
| Coding rate | 4/8 |
| TX power | minimum the board allows |

This sits in the UK licence-exempt band 869.40 to 869.65 MHz (500 mW ERP, 10% duty cycle, IR 2030 and ERC Recommendation 70-03 band h1.4). The occupied channel, 869.431 to 869.494 MHz, keeps clear of the UK MeshCore channel at 869.618 MHz, so bench traffic is never carried by the live network.

## Duty cycle

- Test scripts keep a true rolling-hour count of airtime per device and stop at 6%. That count is the control.
- Each node's airtime factor is also set to 9, as a backstop only: the firmware's token bucket starts full and can allow about 20% in a rolling hour at factor 9, and up to 100% at the default 1.0 ([airtime](airtime.md#duty-cycle)).
- At these settings a full Meshkeep message (149 raw bytes) takes 1.43 s, so 6% allows about 150 per device per hour. Figures are in [airtime](airtime.md).

## Hardware

| Node | Board | Role |
|---|---|---|
| Bench mule | Seeed tracker (USB powered) | Repeater or companion |
| Second Seeed tracker | Seeed tracker | Companion |
| To find | ESP32 boards | Second repeater, depot, ESP-NOW tests |

The live companion that serves meshkeep-proxy stays on the UK network and is not used.

## Known limits of the host depot

A host depot on a stock companion sees only packets of at most 173 raw bytes, so it cannot capture a full message whose flood path is longer than 24 bytes (20 when scoped): 24 hops with 1-byte hashes, 12 with 2-byte. It can send a replay only along a path of at most 13 bytes. Record these in bench results so they are not mistaken for loss.
