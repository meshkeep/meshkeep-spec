# Release runbook

Internal, for maintainers. How a Meshkeep release is cut across repos so the app, the depot and the core match ([#108](https://github.com/meshkeep/meshkeep-spec/issues/108)). Anything not built yet is marked "not yet" with its issue.

## Repos, tags and what they build

| Repo | Tag or trigger | Workflow | Result |
| --- | --- | --- | --- |
| meshkeep-core | `fieldtest-core-vN` (N from 1) | `ci` | CI on the tag; the commit the app pins for a field test |
| meshkeep-core | `v*` | `ci`, `ffi`, `rfc6330`, `raptorq-spike` | CI and the conformance suite only today. Binaries, tarballs and `.deb` per architecture: not yet ([#177](https://github.com/meshkeep/meshkeep-spec/issues/177), `release.yml`) |
| meshkeep-core | `vectors-v1` | none | Marks the conformance vector set. Not a release |
| meshkeep-app | `fieldtest-v*` | `meshkeep-ios` | Signed iOS build to TestFlight |
| meshkeep-app | `fieldtest-v*` | `meshkeep-android-release` | Signed APK on a GitHub Release and AAB on the Play internal track |
| meshkeep-app | `fieldtest-v*` | `meshkeep-web` | The web console archive `meshkeep-console-<tag>.tar.gz` on the GitHub Release, for the website to deploy |
| meshkeep-app | `v*` | `meshkeep-ci` | CI only; no signing, no store |
| meshkeep-app | `meshkeep-v*` | none | Release builds, not yet ([#90](https://github.com/meshkeep/meshkeep-spec/issues/90), [#91](https://github.com/meshkeep/meshkeep-spec/issues/91)) |
| meshkeep-firmware | push to `main`, other `meshkeep-*` tags | `Meshkeep builds` | CI build of every env; not run on `meshkeep-v*` tags |
| meshkeep-firmware | `meshkeep-vX.Y.Z-upstream-A.B.C` | `Meshkeep release` | Pre-release with flashable images per board, licence notices and `SHA256SUMS`; needs an annotated tag and a tested-commit record in `meshkeep/COMPAT.md` (the tag may differ from it only in that file); the bundle includes `THIRD-PARTY-NOTICES.txt` ([RELEASE.md](https://github.com/meshkeep/meshkeep-firmware/blob/main/meshkeep/RELEASE.md)) |
| meshkeep-proxy | `v*` | `ci` | apt package, renamed from `meshkeep` to `meshkeep-proxy` with a transitional `meshkeep` package ([#159](https://github.com/meshkeep/meshkeep-spec/issues/159)) |
| meshkeep.github.io | push to `main` | GitHub Pages | The site, including `status.html`, and the console release named in `console.lock` |

Firmware tags are annotated, with the release notes as the tag message. They follow [meshkeep/UPSTREAM.md](https://github.com/meshkeep/meshkeep-firmware/blob/main/meshkeep/UPSTREAM.md): take the upstream `companion-vX.Y.Z` tag, pass the compatibility test, merge, then tag `main`.

## Versions

- App ID is `m0lte.meshkeep` on iOS and Android ([#159](https://github.com/meshkeep/meshkeep-spec/issues/159)).
- The app version name comes from the tag: `fieldtest-vX.Y.Z` builds as `X.Y.Z` (manual runs use `0.0.0`), passed as `--build-name` by both store workflows, with the build number from the workflow run number so each upload is above the last. `pubspec.yaml`'s `version:` stays upstream's and is not used, so upstream merges do not conflict. The About screen shows the build name.
- The depot version is `CORE_VERSION`, `git describe --tags --always --abbrev=12` at build time, and `CORE_COMMIT`, the 12-digit commit. `mkhost --version` prints both and `mkhost depot` logs the same line first.
- The app pins the core by git `rev` in `rust/Cargo.toml`, set to the full SHA of the core tag, with the tag name in a comment. Cargo does not fetch tags for a git dependency, so the app shows a short SHA where the depot shows the tag name. Compare `CORE_COMMIT`: it is identical when they are the same commit.

## Order

1. Core: CI green on `main`. Tag `fieldtest-core-vN` (or `vX.Y.Z` once [#177](https://github.com/meshkeep/meshkeep-spec/issues/177) lands) on that commit.
2. App: set `rev` and the tag comment in `rust/Cargo.toml` to the core tag's full SHA, update `lib/meshkeep/ui/core_version.dart` to match and the version note in `docs/meshkeep/bridge.md` (the `Cargo.toml` pin changes only together with it), and merge with `meshkeep-ci` green.
3. App: tag `fieldtest-v*` on the merge commit. iOS goes to TestFlight. Android to GitHub Releases and Play internal ([#174](https://github.com/meshkeep/meshkeep-spec/issues/174)). Manual iOS runs export without uploading.
4. Depot: release the package from the same core tag (not yet, [#177](https://github.com/meshkeep/meshkeep-spec/issues/177)). Until then, build `mkhost` from the tag.
5. Site: set `console.lock` in meshkeep.github.io to the app tag and the SHA-256 of its `meshkeep-console-<tag>.tar.gz`, update `status.html`, and push to `main`.
6. Firmware, when it changed: follow UPSTREAM.md, tag last.

## Checks before tagging

- CI green on the exact commit being tagged.
- Core: `rfc6330` passed on that commit. It runs on pushes to `main`, not on `fieldtest-core-v*` tags, so check the `main` run before tagging.
- The depot's first log line and the app's About screen show the same core commit (the About screen shows a 7-character prefix of the 12-digit `CORE_COMMIT`; compare the prefix).
- The app's pinned `rev` is a commit that carries a core tag.

Known mismatch: the comment in the app's `core_version.dart` says the version becomes the tag name once the core is tagged. It stays a short SHA, as above.

## Who does what

The owner holds every signing secret (App Store Connect key, Android upload key, Play service account, apt publishing keys) and approves store submissions, including TestFlight external review. Agents prepare the commits, give the tag commands and never see secrets.

## Tag commands

Always give them pinned to the full 40-character SHA, never a branch name, and check the SHA is the commit CI passed on first. Example for the core:

```
git -C meshkeep-core fetch origin
git -C meshkeep-core tag -a fieldtest-core-v2 <full-sha> -m "field test core v2"
git -C meshkeep-core push origin fieldtest-core-v2
```

The same shape applies to every repo: `git tag -a <tag> <full-sha> -m "<message>"`, then `git push origin <tag>`.
