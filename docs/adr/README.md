# Decision records

Process: [ADR 0001](0001-record-decisions.md). New records use [the template](0000-template.md).

For the new service start at [0040. Protected local handover](0040-local-handover.md), accepted 31 December 2026. Its decision table identifies which trial assumptions carry forward.

## Earlier event trial

Current in this table refers to the earlier trial only. Proposed records are current but may change after bench tests. Accepted records that still wait on a measurement say which in their status line. Superseded records are kept as history; read the record that replaced them.

| # | Decision | Status | Current |
|---|---|---|---|
| 0001 | [Record architecture decisions](0001-record-decisions.md) | Accepted; amended by 0026 | Yes |
| 0002 | [Ride the existing UK MeshCore network](0002-ride-the-existing-network.md) | Accepted | Yes |
| 0003 | [What "guaranteed" means](0003-delivery-guarantee.md) | Superseded by 0017 | No |
| 0004 | [Depots store what they cannot read](0004-blind-depots.md) | Superseded by 0016 | No |
| 0005 | [Message format](0005-message-format.md) | Proposed | Yes |
| 0006 | [Depot announcements double as receipts and gap detection](0006-depot-announcements.md) | Proposed | Yes |
| 0007 | [Firmware: stock works, the fork stays compatible](0007-firmware-fork-policy.md) | Accepted | Yes |
| 0008 | [Depots run on small LoRa boards](0008-depot-hardware.md) | Proposed | Yes |
| 0009 | [Keeping traffic local](0009-keeping-traffic-local.md) | Proposed | Yes |
| 0010 | [RaptorQ for area pushes and long messages](0010-raptorq.md) | Superseded by 0019 | No |
| 0011 | [ESP-NOW for close-range links](0011-esp-now.md) | Proposed; deferred past version 1 | Yes |
| 0012 | [Local WiFi for interfaces only; no IP between nodes](0012-local-wifi-no-ip-links.md) | Accepted | Yes |
| 0013 | [Name and upstream](0013-name-and-upstream.md) | Accepted | Yes |
| 0014 | [Prototype on stock companions with host software](0014-prototype-on-stock-companions.md) | Superseded by 0022 and 0016 | No |
| 0015 | [One protocol core, in Rust](0015-rust-core.md) | Accepted | Yes |
| 0016 | [Depots admit only keyed channel traffic](0016-keyed-admission.md) | Accepted; bench test 4 passed; amended by 0032 | Yes |
| 0017 | [What "guaranteed" means, revised](0017-delivery-guarantee-v2.md) | Accepted; timers from the host simulation | Yes |
| 0018 | [Version 1 scope](0018-version-1-scope.md) | Accepted | Yes |
| 0019 | [RaptorQ in version 1](0019-raptorq-v1.md) | Accepted; licensing superseded by 0028; firmware decoding waits on the build spike | Yes, except the licensing section |
| 0020 | [Built for event organisers; invites by QR](0020-event-organisers.md) | Accepted; airtime rules superseded by 0024 | Yes, except the airtime rules |
| 0021 | [How public repeaters help an event](0021-public-repeaters.md) | Accepted; bench test 8 to run | Yes |
| 0022 | [The first demo runs on firmware](0022-firmware-first-demo.md) | Accepted; build order superseded by 0029 | Yes, except the build order |
| 0023 | [The app is also an ordinary MeshCore client](0023-app-is-a-meshcore-client.md) | Accepted | Yes |
| 0024 | [Courtesy by design, no airtime budget](0024-no-airtime-budget.md) | Accepted | Yes |
| 0025 | [The app is a fork of MeshCore Open](0025-app-forks-meshcore-open.md) | Accepted | Yes |
| 0026 | [Accept with open parameters](0026-accept-with-open-parameters.md) | Accepted | Yes |
| 0027 | [Licences](0027-licences.md) | Accepted | Yes |
| 0028 | [RaptorQ licensing: full RFC 6330 only, risk accepted](0028-raptorq-licensing.md) | Accepted | Yes |
| 0029 | [Early field test on stock companions](0029-early-field-test.md) | Accepted | Yes |
| 0030 | [The core boundary: one facade, a C ABI and two bridges](0030-core-boundary.md) | Accepted | Yes |
| 0031 | [The app talks to Meshkeep firmware through one companion sub-protocol](0031-companion-sub-protocol.md) | Proposed | Yes |
| 0032 | [Packets are named by content, without the outer MAC](0032-content-hash.md) | Accepted | Yes |
| 0033 | [Depots are provisioned through the companion sub-protocol, behind a password](0033-depot-provisioning.md) | Accepted; PBKDF2 iterations open | Yes |
| 0034 | [The radio's web page is a small page on the WASM core, over one WebSocket](0034-web-interface.md) | Proposed | Yes |
| 0035 | [The organiser console is a section of the app, and its web build is hosted with the website](0035-organiser-console.md) | Accepted | Yes |
| 0036 | [Sharing the channel: turnaround, spaced replies, one request at a time, retry on the member's own timer](0036-sharing-the-channel.md) | Accepted; timing constants wait on bench test 5 | Yes |
| 0037 | [The outbox makes room for new messages, and its not-storing mark lapses](0037-outbox-room-and-the-not-storing-mark.md) | Accepted | Yes |
| 0038 | [A sender that has never heard a depot seeks one zero-hop](0038-seeking-a-depot.md) | Accepted | Yes |
| 0039 | [The ESP32 companion keeps its event journal on raw NOR flash](0039-journal-on-nor-flash.md) | Proposed | Yes |
