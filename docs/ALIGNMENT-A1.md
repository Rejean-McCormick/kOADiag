# Alignment Center — A0 technical review / A1 candidate

Status: experimental read-only inventory on the 6.0.3 snapshot. No release, owner approval, qualification or publication. A0 candidate schemas passed the supplied fixture validator; owner adoption remains open. This is a separate local observation route, not an N00–N14 campaign or a change to the Development profile.

## Operator usage

- Start the usual Tkinter launcher, select **Alignement**, verify the root and click **Observer**. Search or filter by C0 / companion; select a row to inspect Git state, provenance and gaps. The status colors describe observation coverage or local dirty state, not compatibility. Export explicitly to a private local folder.
- CLI: `py -3 Diagnostic-kOA-Digital-Ecosystem-CLI.py alignment observe --root C:\mycode --json`.
- For a private run folder add `--out C:\mycode\kOA_Digital_Ecosystem\kOADiag\reports\Diagnostic-kOA-Digital-Ecosystem\alignment`. This creates `RUN_ID/inventory.json`, `observation-details.json`, `SHA256SUMS.json`. `--registry` is an optional directory inside the authorized root containing both C0 source files.
- Exit codes: 10 = observation returned but compatibility not evaluated, 20 = input/execution error, 130 = cancelled. No success code meaning qualified. The report has no automatic latest pointer, and is not consumed by Audit.
- Python 3.11+ recommended (TOML support). Existing jsonschema dependency and Git CLI required for full Git/TOML observation. Without supported sources the result remains partial or unknown. No installation/fetch, no owner test execution, no automatic change in other repositories.

## A0 review and design choices

The four design schemas and fixture invariants pass the supplied validator. The runtime inventory reuses the exact candidate inventory schema; sidecar `koa.alignment.observation-details.v1` is an experimental diagnostic envelope, not an adopted owner contract. Identity comes from C0's canonical `repositories.json` and separate `companion-tools.v1.json`; no fallback to a stale embedded count. A missing registry is an explicit input failure, not an empty ecosystem. Reuse of `ik_diag_core.relative_repo_path` and `revisions.checkout_revision` (fallback); N01 scanner and historic manifest parsing unchanged. A separate narrow manifest adapter is required for multiple package identities, byte hashes, and safe paths; no second N01 campaign is launched. Reusing an N01 observation as input is deferred to A2/A3: the historical package rows do not carry all per-source hashes or stable component IDs. No C0/Audit modifications.

- One repo row for every registry entry; separate package rows with stable path+dialect identifiers. Root `VERSION` and the specific kOADiag static version declaration can also populate the repo row. No arbitrary selection of a package version as a global version. Package name retained in details. Adapters: npm, PEP621, Poetry, Cargo, root VERSION, kOADiag literal VERSION; unknown for other/dynamic formats. Scans limited to depth 4, 500 dirs, 4000 entries/directory, 600 kB/file and 5-second traversal budget (not a hard whole-run deadline). Excludes docs/tests/build/hidden and generated paths; coverage remains PARTIAL even on healthy repo. Limits may omit valid sources, never evidence of nonexistence.
- Git reads run against operator-trusted registered local checkouts. Disable optional locks, fsmonitor, hooks, recursion, global/system Git config, lazy fetch; reject config includes/filters, alternates and selected unsafe metadata paths. Worktree gitdir/commondir must be inside root. No raw origin URL persisted. Cached tracking refs and ancestor comparison in sidecar only; remote position remains null, including if tracking is SAME. Git status ignores submodules; this is not a full tree digest. Filesystem checks are not a sandbox against hostile concurrent mutation, Git metadata, or external Git extensions. Do not scan untrusted checkouts. Dirty observation isn't a proof. No claim of atomic worktree snapshot: recheck HEAD, dirty state, cached tracking ref and observed manifest hashes; change during scan invalidates observed revisions/versions, and no qualification is possible. Changes after observation may occur.
- Registry sources, package manifest SHA256 and observation dates kept. Unknown versions/positions remain null. No owner proof data consumed. No automatic propagation, compatibility evaluation or baseline creation. UI provides an early A1 inventory view; A4 complete localization, matrices and filtering by compatibility remain planned.
- Export only by explicit request, atomic directory rename, hashes, no overwrite in ordinary operation. Private files may contain repository identities, branch names and versions; do not export publicly. Concurrent hostile writers and OS crash durability are out of scope. No latest update.

## Acceptance status

| Criterion | A1 evidence / remaining gate |
|---|---|
| T01 | Tested dynamic C0/companion/missing; 58 actual registry records in staged snapshot. |
| T02 | Tested multi-package, dynamic null and source digest. Additional dialects later. |
| T03 | Tested dirty/clean, detached, packed refs, worktree; missing/no Git; real Windows ACL and junction test pending. |
| T04 | Tested SAME and LOCAL_AHEAD for cached tracking; not remote query. Remote-ahead/diverged logic requires further coverage. |
| T05–T18 | Deferred to compatibility/impact/baseline lots. No false qualification. |
| T19 | Tested cancellation and changing HEAD; no latest. Full atomic tree observation not claimed. |
| T20 | Tested symlink, invalid JSON and oversized manifest. Additional hostile input and Windows tests pending. |
| T21 | Audit export deferred; explicit private local export only. |
| T22 | Text statuses plus colors; French UI only in this prototype, full localization pending. |
| T23 | CLI and Tk share observe/validate; Linux Tk smoke and CLI contract tests. Full UI/CLI parity fixture suite pending. |
| T24 | Existing unittest suite executed, see release report. Real Windows/native owner campaigns not run. |
| T25–T26 | Deferred to A5. |

Do not close A0 or promote to 7.0 before C0/owner review. Next A2: approved capability-level dependencies and safe reuse of exact N01 data, then A3 impact engine and evidence staleness, then A4 complete matrix.
