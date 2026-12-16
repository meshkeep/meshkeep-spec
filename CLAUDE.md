# Meshkeep spec: notes for agents

Meshkeep adds guaranteed delivery to MeshCore private channels for event organisers (RAYNET-style marshalling, 5 to 20 stations).
It runs over stock MeshCore repeaters; small LoRa depots keep ciphertext they cannot read and hand it back to members who missed it.
This repo is the design: architecture, decision records, wire format, state machines. There is no code here.

## Where things are

- `docs/README.md`: reading order.
- `docs/architecture.md`: the design as it stands. Start here.
- `docs/adr/`: decision records; `docs/adr/README.md` says which are current.
- `docs/wire-format.md`, `docs/state-machines.md`: bytes and behaviour. The source of truth for implementers.
- `docs/firmware-facts.md`: upstream behaviour, each fact linked to a source line at a pinned commit.
- `docs/open-questions.md`: bench tests and open questions. `docs/roadmap.md`: deferred features.
- `docs/release.md`: release runbook (tags and order across repos).
- `docs/reviews/`: past reviews, kept as records. Do not edit them.

Read only the documents your task needs. Do not load the whole tree.

## Work tracking

Work is tracked as GitHub issues in meshkeep/meshkeep-spec. An epic is an issue labelled `epic` with sub-issues. Reference the issue in each PR.

## How work is done

Implementation is done by cheaper models working from tight specs, one issue each: Claude Sonnet or Haiku sub-agents, or DeepSeek V4.1 Flash (`deepseek/deepseek-v4.1-flash-1017`, variant max) via OpenRouter through OpenCode. So every implementation issue must be self-contained: exact scope, files and interfaces, the spec sections it implements (linked), acceptance tests, and what is out of scope.

Each issue carries a label for the intended implementer tier: `impl:haiku`, `impl:sonnet`, `impl:deepseek`, `impl:opus` or `impl:fable`. Reviews are by Opus sub-agents. Fable only for heavy design or analysis work where justified. Reviewers check claims against the code, since cheaper models sometimes report work they did not do.

## Checkouts

Several agents work at once. Never switch branches in a shared clone (for example /home/tf/src/meshkeep-spec or /home/tf/src/meshkeep-core). Make your own worktree, `git -C <clone> fetch origin && git -C <clone> worktree add ../<repo>-<issue> -b <branch> origin/main`, work only there, and remove it when your PR is merged or abandoned. Leave shared clones on main and clean.

## Decisions

Follow [ADR 0001](docs/adr/0001-record-decisions.md). A significant decision gets a numbered record from `docs/adr/0000-template.md`. Proposed records may be edited in place. Accepted records are not rewritten: a change gets a new record, and the old one's status becomes "Superseded by NNNN". Update the index in `docs/adr/README.md` and `docs/architecture.md` in the same PR.

## Upstream

Upstream is meshcore-dev only (https://github.com/meshcore-dev/MeshCore). Never use meshcore.co.uk or software derived from it. Check firmware claims in upstream source and cite file and line at a pinned commit in `docs/firmware-facts.md`.

## Writing rules

- No em dashes or en dashes anywhere. Plain ASCII.
- No hard-wrapped prose: one paragraph per line.
- Terse and clear. Say things once. No AI tropes, no exclamation marks.
- Architecture states the current design only: no history, no "previously", no review responses.

## Review and merge

Every PR gets an independent review by a separate agent running on Opus before merge. The coordinator merges; authors do not merge their own PRs.
