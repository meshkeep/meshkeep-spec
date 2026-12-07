# 0026. Accept with open parameters

- Status: Accepted
- Date: 2026-12-07
- Amends: [0001](0001-record-decisions.md)

## Context

Several decisions are settled in design but have values (timers, sizes, a bench confirmation) that only a bench test or build spike can fix. Leaving them Proposed hides that the design itself is agreed.

## Decision

A record may be Accepted while named parameters remain open. Its status line lists what is still open and which test or issue settles it. Settling an open parameter edits the record in place; changing the decision itself still needs a new record.

## Consequences

Implementers can build on Accepted records, treating the listed parameters as provisional.
