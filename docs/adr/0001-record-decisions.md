# 0001. Record architecture decisions

- Status: Accepted
- Date: 2026-12-07

## Context

Meshkeep spans firmware, depots and apps, built over time by different people and agents. The reasons behind choices get lost.

## Decision

Record each significant decision as a short numbered file in `docs/adr/`, using [the template](0000-template.md). Decisions are Proposed until a bench test or review settles them, then Accepted. A changed decision gets a new record that supersedes the old one; old records are not rewritten.

## Consequences

Anyone can see why the system is the way it is, and what would need revisiting if a premise changes.
