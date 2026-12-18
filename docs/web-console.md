# Web console

The organiser console: the app's Organiser section, where an organiser plans an event, makes and reissues its invite, provisions its depots and watches its health. The same section runs on Android, iOS, desktop and in the app's web build, which is published as the web console ([ADR 0035](adr/0035-organiser-console.md)). It is not the radio's own page ([web interface](web-interface.md)).

The console is live at https://meshkeep.github.io/console/; its open parameters are listed below.

## Events

An event is one channel and its plan:

| Part | Content |
|---|---|
| Invite | the current `MESHKEEP:` string: channel secret, version, validity window, pinned depots, region, event name, ESP-NOW channel ([invite](wire-format.md#9-invite)) |
| Depots | per depot ID: a label (up to 32 characters, such as "Church tower"), area paths, state, notes, last visit |
| Retired depots | depot IDs dropped from the invite, kept so a visit can remove the channel from them |
| Replaced | set when the event is replaced under a new secret; the plan is then read-only |

**Depot state.** Planned (a label and area paths, no ID yet), Provisioned (an ID pinned in the invite), Retired (dropped by a reissue). A depot is provisioned from its entry, through the flow in [depot provisioning](wire-format.md#sequences), and the console reissues the invite with the new ID. Organisers never type depot IDs: an ID comes from a provisioning visit, or from an invite reissued elsewhere (by `mkhost` for a host depot) that the console takes in. Only those make a depot Provisioned.

**Region.** A new invite has no region unless the organiser asks for one (the console offers a name generated from the event name). Repeaters without the region drop the event's scoped floods, and public repeaters do not opt in to event regions ([ADR 0021](adr/0021-public-repeaters.md)), so a default region would silence the event wherever the organiser has no repeaters of their own.

**Last visit.** Each provisioning visit stores what the depot returned: the time by the device's clock, `DEPOT_INFO`, the `DEPOT_CHANNEL` entry for this event's depot ID and its `DEPOT_ANNOUNCEMENTS`. An area paths digest that differs from the plan's is shown as "Area paths differ from the plan."

**Area paths.** Picked from repeaters the connected radio knows, as path_len and path, at most 8 per depot ([depot provisioning](wire-format.md#8-depot-provisioning)). Changing them marks the depot for a visit; they reach the depot only when the record is sent again.

### Actions

| Action | Effect |
|---|---|
| Create | a new channel secret, no pinned depots, no region unless the organiser asks for one, invite version 1 |
| Reissue | the same secret, version + 1, with the current pinned depots and window; the app calls it Update invite, and each provisioning visit does it too |
| Retire depot | reissue without it; the depot moves to Retired |
| New secret | a new event with a new secret, copying labels and area paths; the old plan becomes Replaced. Each depot then needs a visit to remove the old channel and add the new one. Used to lock out a lost radio or depot |
| Remove after the event | per depot, a visit that sends `CONFIGURE` kind 4 for this event's depot ID. An event ends when its validity window runs out and its depots are cleared this way |
| Share | the invite as a QR code and a string, with the warning that it is a password; never over MeshCore |

## Plan files

Export writes one sealed file, `<event-name>.mkplan`; import opens it and adds the event, or replaces a plan with the same channel secret and a lower or equal invite version after asking. A file never holds more than one event.

| Bytes | Field |
|---|---|
| 4 | `MKPL` |
| 1 | format, 1 |
| 4 | PBKDF2 iterations, little-endian |
| 16 | salt |
| 12 | nonce |
| n | ChaCha20-Poly1305 ciphertext and 16-byte tag; the associated data is the 9 bytes before the salt |

The key is PBKDF2-HMAC-SHA256 of the passphrase, 32 bytes. The passphrase is normalised to Unicode NFC, then encoded as UTF-8, and must be 8 to 128 bytes after that, so a file sealed on one platform opens on another. Iterations: 600000 when writing; a reader accepts 100000 to 10000000. Salt and nonce come from the operating system's CSPRNG. The plaintext is UTF-8 JSON, defined by the app, starting with `"format": 1`. A wrong passphrase and a damaged file are one error: "Wrong passphrase or damaged file." Sealing and opening are in the Rust core, so every platform reads every other's files.

## Health

The dashboard shows each fact with its source and age. Nothing is inferred from silence beyond "not heard since".

| Source | What it gives | Needs |
|---|---|---|
| On air, through the organiser's radio | per pinned depot: last announcement heard, its store epoch, oldest held age, and whether a path to it is known; per sender: last message heard | the channel key, so the console is a member of the event's channel |
| Last visit | per depot: firmware, faults, store used of store bytes, held packets, oldest held, epoch, last 8 announcements, ESP-NOW settings | a provisioning visit |
| The organiser's outbox | the organiser's own messages by state, including Stored (n), Waiting for a depot and No depot in reach | the channel key |

Flags: a depot not heard for 30 minutes during the validity window; a store epoch that differs from the last visit's (the depot was wiped or reflashed); store used above 90 %; a fault set; an area paths digest that differs from the plan.

What it cannot show: when a member last checked with a depot (requests carry no member identity the console can see, and nothing on air reports it), and anything heard only out of the organiser's radio's range.

## Transports

| Platform | Radio as member | Depot visit |
|---|---|---|
| Android | as the app: BLE, USB OTG | USB OTG; BLE to depots built on the companion; the depot's access point |
| iOS | as the app: BLE | BLE to depots built on the companion; the depot's access point |
| Windows, macOS, Linux | as the app: BLE, USB | USB; BLE to depots built on the companion; the depot's access point |
| Web console, Chromium | Web Bluetooth, Web Serial | Web Serial; Web Bluetooth to depots built on the companion |
| Web console, Safari or Firefox | none | none |

**The depot's access point** is the `/mk` WebSocket at `ws://192.168.4.1/mk`, reached after the device joins the depot's `Meshkeep-XXXX` network ([web interface](web-interface.md#websocket)). It is a trusted transport ([who may provision](wire-format.md#who-may-provision)). Native apps only: the web console is served over HTTPS and cannot open a plain `ws://` address. `DEPOT_RESET` stays USB only.

Without a radio, the web console still creates and reissues invites, shows QR codes, edits plans and exports and imports plan files.

## Hosting

The web console is the app's web build, published at `https://meshkeep.github.io/console/` from a tagged meshkeep-app release. The `meshkeep.github.io` repository's Pages workflow downloads that release's web archive, checks its SHA-256 and deploys it under `/console/` with the website, so the organisation has one Pages publisher. It opens on the Organiser section.

- Static files only. No server, analytics, accounts or sync.
- Nothing loaded from another origin: the renderer, fonts and the core's WebAssembly are part of the build. A Content-Security-Policy in `index.html`: `default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; base-uri 'self'`.
- No custom HTTP headers, which Pages cannot set. If the Rust bridge needs cross-origin isolation, the web build uses `meshkeep-wasm` through `dart:js_interop` instead ([core interface](core-interface.md#app-and-browser)).
- A service worker scoped to `/console/` caches the build so it opens without internet once loaded. The website never registers a service worker scoped to `/`.
- The footer shows the app version and core version.

## Secrets

- **Native apps.** Plans live in the app's own store, as channel secrets already do.
- **Web console.** Every Meshkeep record holding a secret, plans and the member core's channel records alike, is stored in IndexedDB sealed under a console passphrase, set on first use and entered once per tab:
  - On first use the console draws a random 32-byte data key and stores it sealed with the passphrase exactly as a [plan file](#plan-files) is sealed (`MKPL`, same KDF and normalisation). Unlocking opens it: one key derivation per tab.
  - Each record is stored as `MKSK` (4), format 1 (1), nonce (12), then ChaCha20-Poly1305 ciphertext and tag under the data key, the associated data being the first 5 bytes. A fresh random nonce on every write.
  - The data key stays in memory only. "Lock" forgets it. A forgotten passphrase is recovered only by clearing the console's storage, which loses every event not exported.
- **One origin.** Every Pages site in the `meshkeep` organisation is served from `meshkeep.github.io` and shares its storage, so the organisation publishes Pages only from the `meshkeep.github.io` repository, which loads no third-party scripts. The owner restricts Pages creation in the organisation's settings so no other repository can publish.
- **Not covered.** Ordinary MeshCore channel secrets that upstream code keeps in browser storage.

## Open parameters

Per [ADR 0026](adr/0026-accept-with-open-parameters.md):

- PBKDF2 iterations for plan files and the console passphrase (600000), checked against unlock time on a low-end Android phone and in the web build.
- Depot not-heard flag (30 minutes) and store-used flag (90 %).

## Bench checks

- Web Bluetooth to a passkey-paired depot on Windows, ChromeOS, Android and Linux Chromium.
- An Android and an iOS phone holding the depot's access point (no internet) while the app's WebSocket is open, with mobile data on. Android routes sockets over mobile data when the joined WiFi has no internet, so the transport binds its socket to the WiFi network.
