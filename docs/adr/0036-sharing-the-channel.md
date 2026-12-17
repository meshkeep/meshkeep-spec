# 0036. Sharing the channel: turnaround, spaced replies, one request at a time, retry on the member's own timer

- Status: Accepted; `TURNAROUND`, `BURST_GAP` and `PUSH_QUIET` open until bench tests 5 and 6 measure carrier sense and the repeater's forwarding delay
- Date: 2026-12-16

## Context

Meshkeep runs behind stock companions and over stock repeaters. A companion sends a raw packet as soon as the app hands it over and the radio is not receiving; the radio only knows it is receiving once it has detected a preamble, and after 4 s of a busy channel it sends regardless. A repeater passes on a direct packet after a random delay of up to 1.5 airtimes. The app is never told when a packet went ([firmware facts](../firmware-facts.md#repeaters)).

The simulator, with carrier sense that hears a signal after 20 to 30 ms and a host round trip of 5 to 20 ms, showed what follows from that ([issue 202](https://github.com/meshkeep/meshkeep-spec/issues/202), [issue 203](https://github.com/meshkeep/meshkeep-spec/issues/203)):

- A member that answered an announcement at once collided with the depot's second announcement, sent back to back, on every seed. The same happens to a depot answering the first of two requests a repeater forwards back to back, and to a member asking again while a reply is still arriving.
- A depot's reply sent back to back through a repeater is mostly lost: the repeater cannot forward one packet while the next arrives, and after 4 s it transmits over them.
- Every member that hears an announcement answered it at the same instant.
- A confirming list that went unanswered was not sent again, and further announcements inside 10 minutes prompted nothing, so the member waited for the next idle announcement, about 30 minutes. Three unanswered requests dropped the only path, with the same result.
- Retries began at 2 minutes and doubled, so a link losing one packet in five took hours to catch up.

## Decision

Five rules, set out in [sharing the channel](../state-machines.md#sharing-the-channel). None changes a byte on air or asks anything of a repeater.

1. Turnaround: nothing is handed to the radio within `TURNAROUND` (200 ms) of a packet heard.
2. A depot spaces its packets: after each, its airtime plus `BURST_GAP` (400 ms) zero-hop, or the time for the first one or two repeaters on the path to pass it on.
3. One request at a time: a member sends no other request, and no resend along a path, while a reply is due or arriving.
4. A request prompted by an announcement waits `FETCH_BACKOFF`.
5. Member sync asks again on its own timer: `RETRY` (10 to 20 s, random) after `REQ_WAIT`, doubling only after `PATH_STALE` unanswered in a row, to `RETRY_MAX` (10 min), along the last path dropped if no other is known.

Rejected: an acknowledgement or a transmit report from the companion (needs firmware; stock companions are the first target, [ADR 0029](0029-early-field-test.md)); a marker for the end of a reply (a wire change, and a lost marker leaves the same timeout); keeping the 2 minute backoff with a 30 minute ceiling (hours to recover at one packet in five lost); a depot that listens for the repeater's copy before sending the next packet (shorter on average, but a second timer path and nothing to hear on the second hop).

## Consequences

- Recovery at realistic settings went from 0 of 100 seeds to 201 of 201 in every setting tried. [Sharing the channel](../state-machines.md#sharing-the-channel) tabulates how long it takes as the worst and the 99th percentile of 201 runs. Those are not bounds: under loss the time has a long tail (12 packets missed with 1 in 5 lost through one repeater: 99 in 100 within 50 minutes, the worst of 4001 runs 3 hours 40 minutes). All of it is simulated, not measured: bench tests 5 and 6 must confirm the carrier sense delay and the repeater's forwarding delay.
- Replies take longer to arrive, most through two or more repeaters: about six airtimes per packet. Airtime is unchanged.
- A member out of reach of its depot goes on sending one request per `RETRY_MAX` instead of falling silent after three. Twelve such members cost a repeater on their path about 1% of its hour.
- A depot holds up to 64 packets waiting for the radio, about 10 kB.
- The depot's spacing follows the radio: a host depot takes the spreading factor, bandwidth and coding rate its companion reports at `app_start`, with the firmware's preamble for that spreading factor. A depot built into firmware does not pass them yet and spaces for UK/EU Narrow ([issue 237](https://github.com/meshkeep/meshkeep-spec/issues/237)). `TURNAROUND` and `PUSH_QUIET` are fixed values sized for UK/EU Narrow; a slower setting needs them scaled with its symbol time, and both are Proposed.
- The reply limits (32 packets per path in 10 minutes, 17 per request) now set the pace of a large catch-up, and a push of more than 14 lacking cannot complete in one round. Both are left as they are and tracked separately.
