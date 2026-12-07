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

- Each node's airtime limit is set well under 10%.
- Test scripts count airtime per device per rolling hour and stop at 6%.
- At these settings a full packet takes about 1.8 s, so 6% allows about 120 full packets per device per hour.

## Hardware

| Node | Board | Role |
|---|---|---|
| Bench mule | Seeed tracker (USB powered) | Repeater or companion |
| Second Seeed tracker | Seeed tracker | Companion |
| To find | ESP32 boards | Second repeater, depot, ESP-NOW tests |

The live companion that serves meshkeep-proxy stays on the UK network and is not used.
