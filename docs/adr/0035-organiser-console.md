# 0035. The organiser console is a section of the app, and its web build is hosted with the website

- Status: Accepted (2026-12-17)
- Date: 2026-12-16

## Context

Organisers need one place to run an event: create the invite and show its QR code, reissue it, retire a depot, close the event, provision each depot and see what it holds, and see during the event that depots are announcing and members are being heard. Today that is spread over `mkhost` on the command line, the app's invite screen and its depot provisioning, with nothing that keeps an event's plan (depot labels, area paths, what each depot reported) between visits or moves it to another organiser's device.

The app is a Flutter fork of MeshCore Open with a web build ([ADR 0025](0025-app-forks-meshcore-open.md)). In a browser it reaches radios by Web Serial and Web Bluetooth, which only Chromium-based browsers have and only in a secure context. A page served over HTTPS cannot open a depot's plain `ws://` endpoint, and the radio's own page is a separate small page on `meshkeep-wasm`, because the Flutter build is too large for a radio and needs a secure context ([ADR 0034](0034-web-interface.md)). Nodes never use IP between them ([ADR 0012](0012-local-wifi-no-ip-links.md)), and the project runs no servers. A depot is blind: without the channel key it can report only its own counts.

The options were a separate console (a small TypeScript or Rust page on `meshkeep-wasm`), the radio's page, a console served by `mkhost` on a host depot box, or the app itself.

## Decision

As specified in [web console](../web-console.md):

- **The console is the app.** An Organiser section in meshkeep-app, on every platform, holds events. There is no second codebase: invites and depot provisioning are reached from the event they belong to. The radio's page stays as it is, for a browser on a depot's or companion's access point. `mkhost` stays a field-test and developer tool; nothing serves a console from a depot box.
- **An event is a plan.** The current invite, which carries the channel secret, plus each depot's label, area paths, state (planned, provisioned, retired) and the snapshot from its last visit. The console creates and reissues invites, retires depots, replaces the event under a new secret, and records each provisioning visit in the plan.
- **Plans move as sealed files.** Export writes the plan encrypted under a passphrase the organiser chooses; import opens it on any platform. There is no plain export, since the plan holds the channel secret. Sealing is in the Rust core, so every platform reads every other's files.
- **Health comes from two places, and is labelled with both.** On air, the organiser's own member core reports what it hears with the channel key: each pinned depot's announcements (store epoch, oldest held, when last heard) and each sender's last message. From a visit, a depot reports `DEPOT_INFO`, `DEPOT_CHANNEL` and `DEPOT_ANNOUNCEMENTS`. When a member last checked with a depot is not observable and the console does not claim it; no on-air message is added for it.
- **Transports.** Native apps reach radios as they do today and may also open a depot's `/mk` WebSocket through the depot's own access point. The web build uses Web Serial and Web Bluetooth in Chromium only, and never a depot's WebSocket. In Safari and Firefox the web build plans events, makes invites and QR codes, and imports and exports plans, with no radio.
- **Hosting.** The web build is published at `https://meshkeep.github.io/console/` from a tagged app release, as static files deployed by the website's own Pages workflow, and opens on the Organiser section. It loads nothing from any other origin, keeps working offline once loaded, and runs without custom HTTP headers.
- **Secrets in the browser.** Nothing leaves the browser. In the web build every stored secret, event plans and the member core's channel records alike, is encrypted at rest under a console passphrase entered once per tab, since every Pages site in the organisation shares one origin. Native apps keep plans in the app's own store, as they keep channel secrets.

## Consequences

- One implementation of invites, provisioning and health for phone, desktop and browser. Upstream merges stay contained, since the Organiser section is Meshkeep code under `lib/meshkeep/`.
- The web console is about 7 MB and needs Chromium for any radio work; on a phone at a repeater site the native app is the tool. The radio's page remains the no-install path.
- A forgotten console passphrase loses the web build's stored events; an exported plan file is the backup. A forgotten export passphrase loses that file.
- The console sees the network only through one radio and one organiser's position. It shows where each fact came from and when, not a live map.
- Any other Pages site the organisation publishes would share the console's origin, so the organisation publishes Pages only from the website repository, restricts Pages creation in its settings, and never registers a service worker scoped to the whole site. Ordinary MeshCore channel secrets kept by upstream code in browser storage are not covered by the console passphrase.
- Native apps gain a depot provisioning path over WiFi, so iOS can provision ESP32 depots built on the repeater without the radio's page.
