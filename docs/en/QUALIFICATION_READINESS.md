# A18 — Qualification readiness gate (product 6.0.3)

This is an explicitly requested, point-in-time assessment, **not an independent E2E test runner or global qualification engine**. It keeps the existing A7 dependency proof assessment, A11/A12 catalogue and A17 signed owner claims distinct. Neither a static match nor a signed claim is compatibility. C0 retains governance, IK owns internal interaction protocols, Daat external integration protocols, and domain/platform owners retain native authority. No canonical adoption, activation, release or publication is performed.

## Operator workflow

1. Open the direct **Qualification** sidebar route. Navigation lists registered A17 campaigns only; no observation starts. Choose an optional trusted registered campaign; a blank selection gives a readiness assessment without owner returns. No automatic observation, signing, test execution, or Audit transfer is added.
2. Click **Évaluer les entrées locales**. This explicit operation runs the existing bounded inventory and dependency observation, reads the current C0 catalogue and policy and reconciles the historical flow registry; it rechecks the selected A17 returns and relevant local source bytes and revisions. The worker supports cancellation at existing observation/gate boundaries (not an immediate cancellation of an in-progress Git or evidence operation). No owner code is executed. No new A9 queued archive is created. The last ordinary alignment archive, if available and valid, is the change reference. Root or campaign changes clear the current display. The result is dated; it is not live verification. Re-run after any change.
3. Inspect Flux, Dépendances, Contrats, Versions, Impacts potentiels and Couverture. Repository versions remain observed versions (including multiple package versions), not invented unified versions. The dependencies table preserves the A2/A3 static verdict and separate A18 readiness. A7 dependency receipts are not automatically promoted or mapped to A17 contracts. Potential impact propagation uses only explicitly approved required non-contextual and unambiguous dependencies, from provider toward consumers. Flows are not reversed or converted into dependency edges.
4. Use **Exporter rapport / contextes** for the complete private assessment (immutable, dated JSON). Use the report actions to open its folder, open/copy the path or export a selected ZIP. For owner handoff select a single row under Flux and use **Exporter contexte du flux sélectionné…**; only that exact flow's context and digest are exported. Review private metadata and share only with intended owners. Do not send all owner keys, reports or logs.
5. Optional Audit handoff: enable the existing private transfer authorization in Synchronization, keep scheduling off if manual-only, then explicitly confirm **Transférer à Audit…** on this page. The pinned local importer accepts the minimal historical readiness projection only. No new scheduler or automatic sync queue is added; retry the same observation manually. No raw contract paths, signature, evidence hashes, keys, logs, context, or owner notes leave the private store. Audit does not independently verify the assessment or establish qualification. Its private index links to the A18 historical page. Existing A9/A11/A12 projections continue unchanged. Public Pages remain independent.

## Gate rules and colors

| State | Meaning | Color |
|---|---|---|
| NOT_REQUIRED | Rejected, deferred or approved optional flow; no new activation | Gray |
| UNKNOWN | Unapproved, unresolved, unversioned or unbound static scope | Gray |
| BLOCKED | Required input unavailable or clean registered participant revision not established | Purple |
| STATIC_DRIFT | Exact reference bytes or consumer copy/pin differ; not runtime failure | Red |
| MISSING_EVIDENCE | Exact eligible flow lacks native returns; dependency needs separate proof | Amber |
| REVIEW_REQUIRED | Partial, conflicting, stale, invalid or context-unbound returns | Amber |
| OWNER_FAIL | Accepted current signed failure explicitly bound to this flow | Red |
| READY_FOR_E2E | All required scoped owner statements pass; independent E2E is still missing | Blue |
| STATIC_MATCH_ONLY | Contract reference bytes match; not compatibility | Blue |

The flow gate only admits approved required, exact indexed profile + registered directed endpoints with known contract version. No participants-only match, logical participant substitution, unapproved candidate, or rejected flow can reach readiness. The canonical owner and both registered endpoints must each return an exact matching native proof request in the same registered campaign (one identity may have multiple roles). All referenced copy repositories must have clean known revisions too. A17 validates signatures, hashes, explicit local review, source freshness, and positive/negative test records; A18 additionally compares the full directed context, versions, baseline and contract/copy bytes. Multiple or pending competing responses are not passing. Invalid or unscoped returns conservatively block readiness; known immutable returns in another registered campaign do not block the current campaign. Changed/unavailable catalogue reference bytes also block readiness. Review the A17 matrix and Coverage tab. A bound failure is a reported owner failure, not independently established incompatibility. Current context rechecks are point-in-time, not a transaction lock against outside filesystem changes.

## Owner response extension (backward compatible with A17)

The A17 response ZIP format remains unchanged. After obtaining an exact selected flow context export and a native request template from A17, run actual authorized native tests for that **exact** directed context (including counterpart revisions), recording positive and negative cases, environment and real logs. If a counterpart or version differs, request a new context/campaign instead of editing the exported digest. The result's `artifact_sha256` must refer to an artifact of this shape:

```json
{
  "format": "koa.flow-test-attestation.v1",
  "contexts": ["<exact context_sha256 from the selected flow export>"],
  "report": "Actual observed native test outcome, participants, execution context and limitations."
}
```

The placeholder is not a valid digest or proof. Include the artifact as `artifacts/<SHA-256 of its bytes>` and reference its hash in the native result; sign the full A17 response as before. One contract request may bind several exact flow contexts if all were actually tested. An old A17 result lacking this artifact remains reviewable in A17 but cannot establish A18 readiness. The A18 context includes C0 baseline digests, directed boundary identity and source digest, owner + endpoint + copy repository revisions and versions, file/copy hashes and rule revision; an unrelated boundary registry change may conservatively invalidate all contexts. Do not invent a digest, version or native test. See [owner evidence](OWNER_EVIDENCE.md) and [contract consolidation](CONTRACT_CONSOLIDATION.md).

## Independent E2E boundary and limitations

No green `COMPATIBLE` or `QUALIFIED` state exists in A18. Signed owner returns are authenticated declarations, not independent execution or verified deployment. No A7 receipt-to-flow mapping or independently witnessed E2E acceptance policy has been established; the next gate needs an explicitly approved execution plan, exact context and independently observed test evidence. The catalogue and discovery coverage remain partial. The selected campaign is not the complete ecosystem. No version bump, C0 status mutation or automatic qualification follows. A17's production Git identity adapter is corrected: the raw Git reader returns `_origin_id`; the adapter resolves it against the exact registered repository ID before freshness checks. Mismatched, missing, dirty or unknown identity remains inadmissible.

## Tests

`py -3 -m unittest discover -s tests -p test_alignment_qualification_gate.py -v` tests real temporary Git fixture identity and synthetic signed returns, exact context, drift, revocation, rejected flow and minimal Audit projection. The full alignment suite and Audit regression suite cover navigation and legacy import paths. Tests do not certify the user's actual repositories or deployment. See [maintenance](MAINTENANCE.md).

A19 adds manual [E2E scenario planning](E2E_CAMPAIGNS.md) and a direct shortcut to the existing guarded IK owner kit. This is a planning and launcher integration increment only: no independent runtime witness, no green qualification, and no A19 Audit transfer.

## Stabilized operation (A19.2)

Use the [manual operating runbook](../ai/OPERATIONS.md) for the exact private Audit acknowledgement and HTML verification recipe. A17 is optional for ordinary readiness observation, but A18's existing signed exact-context gate still applies when claiming READY_FOR_E2E. No new qualification state is added. The Daat deferral is a local reviewed scope decision; recompute after changes.
