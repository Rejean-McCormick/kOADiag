# Evidence, provenance and qualification boundaries

**A report records a scoped observation; it is not an architecture certification.** kOADiag compares locally collected code/configuration surfaces, registry declarations and optional owner-supplied evidence. The source, its date, scope and independent corroboration determine what can be concluded.

## Observations versus owner proof

- **Static:** repository presence, links, imports, routes, schemas and proposed contracts can show a *potential or declared interface*, not a successful transaction.
- **Network probe:** an authorized GET/HEAD health response shows one endpoint's responsiveness at one time, not inter-repository business completion.
- **Passive trace pairing:** producer and consumer records must be independently sourced and match appropriate journey/correlation identifiers before a hop can be called corroborated.
- **Business E2E:** owner-operated tests on a verified isolated stack may provide stronger *specific* evidence. They still do not qualify all kOA products or automatically promote an entire maturity category.

## Interpretation of incomplete coverage

`PARTIAL` is an essential finding. It may reflect oversized/truncated files, missing IK exports, incomplete inventory alignment, a missing owner contract or an unverified journey. A downstream checker can continue where evidence exists but must carry the upstream partial warning. `BLOCKED`, `FAIL`, `ERROR` and `CONFIG_ERROR` remain distinct.

## Native report files

The configured report folder is `reports/Diagnostic-kOA-Digital-Ecosystem/`. A campaign may write:

- `latest/summary.json` and `latest/levels/Nxx/result.json` for the last observed run;
- separate timestamped run directories under the control root;
- detailed validation center reports, `causes.csv`, `niveaux.csv`, `remediations.csv` and `tests_applicatifs.csv`, as supported by the selected legacy center action;
- passive evidence maps and plan-of-action views, with effective configuration and scan-gap summaries;
- privacy-minimized audit ZIP packages under the separately documented handoff path.

Older stored reports preserve their original suite versions. Never present them as a new 6.0.3 run.

## Protect private and historical materials

Do not copy raw `.env`, auth tokens, owner database content, full HTTP messages or private trace payloads into documentation. Leave `reports/`, signed proof and owner-specific governance decisions unchanged when translating README or guides. kOADiag does not independently authorize release, publication, `C0/C1/C2/C3` promotion or a declaration of global maturity.

## Alignment and contract evidence

Private root-scoped archives have integrity manifests; the latest archive is dated and read-only in Overview. A11 checks exact bytes; A12 discovery is partial and candidate-only. A7 proof assessment and owner review are separate from static checks. No global qualification. See [alignment and contracts](ALIGNMENT_CONTRACTS.md).

A17 supports authenticated signed owner statements with separate explicit local review. Only the statement provenance and checked bytes/revision are verified; execution and compatibility are not independently proven. See [signed owner evidence](OWNER_EVIDENCE.md).

A18 requires exact directed flow context binding for native claims from the owner and both endpoints. READY_FOR_E2E is not independently verified execution; [readiness gate](QUALIFICATION_READINESS.md).

## Checking a new passive campaign against its obligations

Run the existing `run validation-integrale` command on an authorized local
tree. Read the original run folder printed by that command. Check the local
review and documentary scope before interpreting `validation-integrale.json`
and `cloture.json`. Each expected directed boundary needs exactly one row for
each of `autonome` and `integre`. A different boundary, duplicate or missing
row leaves work outstanding. Both modes must be corroborated for
`required_scope_complete`. A complete review candidate still needs human
judgement. Global certification remains false.

Strict API evidence requires an independently sourced terminal reply even
when a journey declaration disables responses. HTTP 202 or “accepted” alone
cannot verify processing. A genuine one-way event retains event semantics.
Use approved references for both repositories, the original dated source
and destination exports, a common correlation and mode, the attempt identity
and verified digests. Each observed revision pair must match the references.
A conflict between checkout and configured revision remains unresolved.
The ordered send, receive and reply times must meet the configured age limit
(default 168 hours). An old PASS, a kit marker or an HTTP health probe cannot
replace these observations.

For a positive passive verdict, the validation hub checks the current run
folder, declared root, profile, times, selected and required levels, original
level IDs and verdicts. Full validation additionally checks mandatory counts
and closure status. Missing summaries, unexpected statuses and timed-out
runs never establish success. Preserve historical reports separately.

## Active inventory and retired history

The cross-repository inventory excludes rows whose current C0 lifecycle is
explicitly `retired`. The dated reference and the row itself remain historical
evidence. Missing directories, unknown lifecycle values and legacy rows without
a lifecycle still require review as before. The selection does not reconcile
N00's dated Audit snapshot with the current catalogue and does not waive
collection limits, owner reviews or either execution mode of a mandatory boundary.
Recalculate the obligation denominator from the selected current registry;
never amend a previous campaign's counts.

## Locating incomplete work

Read `summary.json` for the same run and target. Under `coverage.inventory`,
`missing_repositories` lists absent roots and `partial_repositories` identifies
present roots with an incomplete traversal, no scanned files or skipped
eligible files. A file omitted when preparing a copy is invisible to this
scanner. Compare the copy inventory separately before drawing a conclusion.

N01 reports `collection.files.oversized` separately from
`collection.files.unreadable`. The first indicates the size policy applied
before reading. The second indicates a failed read or file status check.
`scan-gaps.json` retains up to twelve relative examples per project in
`repos[].file_gap_examples`, including ordinary data files. `TAILLE` includes
`bytes` and `limit_bytes`. `LECTURE` carries no exception text. The counts
include examples omitted for length, unusual characters or the sample limit.
Treat relative names as private. Review any size or scope exception with the
owner and keep the original evidence.

For full campaigns, `summary.json` also reports `cloture.expected_boundary_ids`,
`remaining_counts` and `human_review_pending_count`. Read `cloture.json`
for individual blockers. Each remaining repository row includes
`collection_gaps.examples` and `omitted_examples` for size and read failures.
Unselected files have their own count. For remaining boundary rows, compare
the directed source, target, declared contract and mode. An identity mismatch
can leave an obligation without a result row. The register remains the
authority for its intended scope. Each mode still needs independent evidence.
Older reports may lack these fields. Missing fields do not establish complete
coverage.
