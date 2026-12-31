# 0040. Protected local handover

- Status: Accepted for development. Engineering values await validation.
- Date: 2026-12-31
- Supersedes the success and scope rules of [0017](0017-delivery-guarantee-v2.md), [0018](0018-version-1-scope.md) and [0020](0020-event-organisers.md) for the new service. Earlier trial records remain intact.

## Context

A late reader needs a report at a site they can reach. An earlier observation of storage does not establish that. For example, give two of four packets to each of two sites for a report requiring three. The [trial sender](https://github.com/meshkeep/meshkeep-core/blob/f227e783354aba3a4b3300bd11f1d9ebee9dafa2/crates/meshkeep-core/src/outbox.rs#L400-L418) can count one holder of every packet. Neither site can supply a readable report. Even a single packet can be displaced after a truthful announcement.

The [interruption experiments](../reviews/2026-12-22-disconnected.md) also show that the sender may hear nothing whether the outward report or the return receipt was lost. The sender has to make a decision using only evidence available locally.

## Decision

| Earlier assumptions in the [trial index](README.md) | Direction for the new service | Reason |
| --- | --- | --- |
| 0017–0019, 0037 | Start with one complete short report protected at a named site through a stated time. Retain the original independently. | Pieces spread across sites and old cache receipts cannot prove later availability. |
| 0020, 0023, 0025, 0035 | Persistent conversations with explicit periods of membership. An offline administrator and nominated successor can manage access. Events are an optional preset. | Neither everyday use nor a local exchange requires an organiser on air. |
| 0002, 0007–0009, 0021, 0030–0031, 0039 | Use a shared Rust library, thin local interface, Linux hosts and stock MeshCore companions. Preserve ordinary network operation. | Isolate the service from hardware journal and power constraints. Recheck the stock network boundary. |
| 0004, 0016, 0032–0033 | Blind depots with independently verifiable site identities. Trust members for their own names initially. | Group access cannot establish that a particular depot made a commitment. |
| 0011–0012, 0018 | Local operation without internet or another site. Qualify selected transfers separately, starting with an ordinary DAPPS application over packet radio. | An optional link cannot determine whether the local task succeeded. No automatic forwarding. |
| 0024, 0027–0028, 0036–0038 | Keep licensing, network limits, bounded transmissions and conformance obligations. Measure the new promise against the existing deadlines. | [Simulation misses](https://meshkeep.github.io/status.html#experiments) must remain visible. |

## Consequences

[The contract](../../handover/README.md) defines what to build and what can falsify it. Retain earlier recordings and test inputs. No old store, invite, receipt, application or packet format automatically qualifies for this service. Publish results even on failure. A release requires a separate decision, tested versions and a matching guide.
