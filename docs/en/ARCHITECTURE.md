# Diagnostic architecture and levels

kOADiag 6.0.3 (A18) is an **observational** tool for independent kOA owner repositories. Its LevelUpDiag-style manifest defines fifteen levels (N00 through N14). The CLI's `run`, `manifest`, `ports`, `history` and `export-audit` actions provide separate entry points. The scheduler uses explicit dependencies, bounded worker processes and recorded verdicts.

## Levels in the installed manifest

| Level | Observed purpose |
|---|---|
| N00 | Reference integrity and security checks |
| N01 | Passive collection of inter-repository evidence |
| N02 | Topology and link ownership |
| N03 | Interaction Kernel contracts and schema drift |
| N04 | Outbound APIs and inbound routes |
| N05 | Events, topics and subscribers |
| N06 | Dependencies and version constraints |
| N07 | Cross-repository imports, CI and service variables |
| N08 | Boundary obligations |
| N09 | Traces, envelopes and IK receipts |
| N10 | Explicitly opt-in GET/HEAD API probes |
| N11 | Journey continuity and qualification evidence |
| N12 | E2E journey evidence and correlation |
| N13 | Per-repository, per-boundary and per-mode comprehensive validation |
| N14 | Separate Konnaxion–Orgo official business kit on an **isolated test stack** |

`N14` is **not** triggered by ordinary deep passive validation in the Validation Center. The owner-operated business kit is a separate, authorization-gated path. A manifest dependency or a test list is not permission to run it.

## Campaign selection

- `structure`: N00, N01, N02, N03, N06, N07, N08, N11, plus declared dependencies.
- `echanges`: N00, N01, N04, N05, N09, N10, N11, N12, plus dependencies.
- `e2e`: N00, N01, N09, N11, N12, plus dependencies; review supplied evidence only unless separately authorized.
- `complet`: N00–N12; includes an opt-in probe level but does **not** inherently authorize a network request.
- `validation-integrale`: manifest lists N00–N14; **do not select it blindly**, because a separate runtime-local operation exists for the official business test kit. Review the manifest and runtime flags.

The manifest, not this prose, controls the exact required/optional status and execution dependencies. Check the installed manifest for exact dependencies; this table describes the legacy LevelUpDiag engine, not the separate 6.0.3 campaign profiles.

## Verdict discipline

`PASS`, `WARN`, `PARTIAL`, `FAIL`, `BLOCKED`, `SKIP`, `ERROR`, `INFRA_ERROR`, `CONFIG_ERROR` have different meanings. `PARTIAL` does not automatically block every downstream diagnostic; affected consumers retain an explicit partial-evidence finding. It also does not turn a missing or failed check green.

A system-level conclusion is constrained by source coverage, independent trace corroboration, declared boundaries and missing owner tests. Do not confuse a diagnostic observation with architectural C0 qualification.

## Current layered architecture

- Desktop shell: `Diagnostic-kOA-Digital-Ecosystem.pyw`, `navigation_shell_ui.py`, `contracts_workspace_ui.py`, `report_actions_ui.py`.
- Alignment: `version_inventory.py`, `alignment_analysis.py`, `alignment_history.py`, `alignment_cli.py`; no owner execution by observation.
- Contracts: `contract_catalog.py`, `contract_discovery.py`, `contract_consolidation.py`; private proposal, review campaign and metadata flows. Consolidation reads a captured observation plus its exact C0 baseline; it is not a new scan or authority.
- Qualification: `alignment_qualification.py`, `alignment_operations.py`; scoped proof and explicit native commands.
- Synchronization: `alignment_sync.py`, `contract_sync.py`, `contract_discovery_sync.py`; consent and scheduling separated by UI.
- Validation: `ecosystem_campaign.py`, `campaign_ui.py`, `hub_session.py` and legacy `runner.py`. See [campaigns](CAMPAIGNS.md).

See [alignment and contracts](ALIGNMENT_CONTRACTS.md) and [daily guide](USER_GUIDE.md).

A17 adds [owner_evidence.py](../../koa_ecosystem_diag/owner_evidence.py) and [owner_evidence_ui.py](../../koa_ecosystem_diag/owner_evidence_ui.py): an independently pinned key/return/review store scoped to the selected root, with a manual matrix. It does not change A7 dependency assessment or contract adoption. See [owner evidence](OWNER_EVIDENCE.md).

A18 adds [qualification_gate.py](../../koa_ecosystem_diag/qualification_gate.py), [qualification_gate_ui.py](../../koa_ecosystem_diag/qualification_gate_ui.py) and a separate minimal local Audit projection. The readiness gate combines current observations and exact signed flow contexts but does not execute independent E2E or promote A7 receipts. [Readiness architecture](QUALIFICATION_READINESS.md).

A19 adds manual [E2E scenario planning](E2E_CAMPAIGNS.md) and a direct shortcut to the existing guarded IK owner kit. This is a planning and launcher integration increment only: no independent runtime witness, no green qualification, and no A19 Audit transfer.

## A19.2 — Internal interaction scope (2026-12-03)

C0 coordinates architecture and existing registries. Interaction Kernel is the shared
internal interaction infrastructure where a versioned inter-component exchange is
needed; it is not a universal transport or mandatory proxy. Daat is the external
integration infrastructure, hosted within kOA, and uses the appropriate IK contracts
on its internal face. Both retain autonomous repositories, owner contracts and
release cycles. No new registry, submodule or orchestration service is introduced.

The historical EncyKlopedia → Daat → Kristal path remains documented as a historical
lane, not a current internal qualification obligation. The operator has decided to
defer the two historical required relations pending actual external integration.
Apply this decision explicitly in the existing local boundary review (DEFERRED,
required unset); preserve the previous registry and reports. Do not defer other
relations by name or infer a replacement route.

The Framework 11.0.0-draft.4 and Integration Pack 0.3.0-alpha.1 snapshots match all
13 entries of the Pack's Framework pin. The existing read-view tool and its local
fixtures passed 13 tests (seven exercise the supplied Framework). This is local
source compatibility evidence, not a deployment or release claim. EncyK V9
9.0.0-dev.6 contains a private `encyk.v9.private-projection/1` export with Kristal
partner intent and 11 matching vendored Framework v11 schemas. Its native
acquisition produces private DRAFT assertions; it does not grant canonical
admission or publication. No Pack read-view consumer or Kristal admission adapter
is established by this V9 archive. Earlier EncyK read-only preflight evidence
must not be transferred to V9. Wait for the V9 owner to stabilize the intended
interface, then test the exact producer and consumer. Do not invent IK profiles
or insert Daat into a wholly internal native handoff.

The internal priority remains the reviewed Konnaxion–Orgo IK roundtrip. Recompute
A18 and A19 after any boundary decision; prior reports remain historical. The
product version stays 6.0.3; neither an internal nor a global qualification is
asserted.
