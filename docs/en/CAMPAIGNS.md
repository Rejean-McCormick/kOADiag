# Validation campaigns and native tests

Use Validation for intentional execution. Development (`developpement`) is the default 6.0.3 profile; it runs reviewed owner commands against current trusted checkouts, not frozen 6.0.2 release pins. Never execute untrusted checkouts. Plan before execution; inspect owner, exact command, prerequisites, budget and expected writes.

| Profile | Reference budget | Scope |
|---|---:|---|
| `rapide` | 2 min | Essential services, ports, health, IK preflight |
| `intermediaire` | 15 min | Bounded cross-product checks and owner evidence |
| `approfondie` | 60 min | Wider native and cross-application checks; transactional IK is separate |
| `documentaire` | 10 min | Doc Server tests, dynamic resolution, C0 inventory sync check |
| `developpement` | 65 min | Current reviewed native owner tests, independent steps continue after failure/block |

Budgets and command lists are governed by the installed registry/plan; counts are not constants. Development does not require fixed script digests or frozen test counts. This does not weaken owner locks, A7 evidence policies or A11 contract byte checks. Owner `.venv` is preferred where available; no automatic dependency install. Owner suites can create ordinary test/build outputs. GF real tests require explicit `KOA_DIAG_REAL_GF=1` and valid owner GF/RGL paths; without prerequisites they remain blocked. Konstellation/Koreograph native Node tests do not launch a real browser campaign or publish. Use owner recipes for live qualification.

```powershell
py -3 .\Diagnostic-kOA-Digital-Ecosystem-CLI.py campagne developpement --plan --root C:\mycode
# Execute only after reviewing the plan:
py -3 .\Diagnostic-kOA-Digital-Ecosystem-CLI.py campagne developpement --root C:\mycode
```

Stop requests cancel the owned campaign processes; completed writes are not undone. Check final `summary.json`, bounded logs and `native-*.json` in the displayed campaign folder under `reports/Diagnostic-kOA-Digital-Ecosystem/campagnes/`. A cancelled run may lack a final report. Campaign CLI exit codes: 0 PASS, 10 PARTIAL, 20 FAIL; the older LevelUpDiag CLI has different codes. Inspect each step, including skipped/blocked controls. Do not run another campaign concurrently. A8 targeted native tests use their own allowlist, review digest and cancellation controls, distinct from broad Validation campaigns.

See [ports and E2E](PORTS_E2E.md) for explicit isolated transactional authorization. Test success proves only the tested scope. Owner proofs and deployments remain independent.
