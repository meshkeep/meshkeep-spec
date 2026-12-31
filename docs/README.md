# Earlier event trial

Start with the [current service contract](../handover/README.md). This directory preserves the earlier trial design and [trial guides](https://meshkeep.github.io/guides/).

Read in this order, and stop when you have what you need.

1. [Architecture](architecture.md): the whole design on a few pages.
2. [Decision records](adr/README.md): why each choice was made, and which records are current.
3. [State machines](state-machines.md): outbox, member sync and depot behaviour, with timers.
4. [Wire format](wire-format.md): every byte on air, keys, provisioning and the invite.
5. [Firmware facts](firmware-facts.md): upstream MeshCore behaviour the design relies on, with source links.
6. [Core interface](core-interface.md): how firmware, app and browser call the Rust core. [Depot store](depot-store.md): the depot's log format, recovery and eviction. [Companion protocol](companion-protocol.md): how the app drives a radio running Meshkeep firmware. [Web interface](web-interface.md): the page ESP32 radios serve over local WiFi. [Web console](web-console.md): the organiser's events, plans and health dashboard in the app and its web build.
7. [Open questions](open-questions.md): bench tests and open questions. [Bench](bench.md) has the bench setup. [Plans](plans/) holds build plans, such as the [companion firmware plan](plans/companion-firmware.md).
8. [Airtime](airtime.md): what an event costs on air, for planning.
9. [Roadmap](roadmap.md): what version 1 leaves out.
10. [Release runbook](release.md): tags and the order of a release across repos, for maintainers.

The [December 2026 ecosystem review](reviews/2026-12-21-ecosystem.md) reports simulated delays, remaining risks and field trial checks. [Reviews](reviews/) records findings at specific commits.

[Disconnected delivery experiments](plans/disconnected.md) describes the proposed host tests and timing criteria. The existing protocol remains the baseline.

[Results from the five experiments](reviews/2026-12-22-disconnected.md) cover local custody, isolated depots, confirmation deadlines, simulated packet and hidden senders.
