# Daily workbench guide (A19.2 stabilization)

For the minimal day-to-day process use [the operating runbook](../ai/OPERATIONS.md): consult, observe only when needed, inspect impacts, run existing authorized native tests and optionally transfer private readiness. You do not have to discover contracts, export mandates or enroll signing keys for ordinary observation. No proof requirement is weakened. The runbook includes the exact Audit receipt recipe.

The English names below describe the current French UI. The left navigation is persistent; switching views is not permission to scan or execute tests.

| Access | Use |
|---|---|
| Overview (Vue d’ensemble) | Verify/read the latest local archive; refresh archives, open its folder or historical matrix. Date and historical context are explicit. |
| Alignment (Alignement) | Observe/Cancel, filter repository rows, choose reference, select columns, inspect dependencies, actions/exports and targeted native tests. |
| Contracts (Contrats) | Load the selected root, inspect C0 catalogue or run discovery voluntarily. |
| Qualification | Explicit readiness assessment, separate versions/contracts/dependencies/flows/impacts, scoped context export and manual private Audit handoff; no independent E2E. |
| Owner evidence (Preuves propriétaires) | Register trusted A16 campaigns, pin owner keys, import signed returns, inspect/review and refresh the separate evidence matrix. |
| AI mandates (Mandats IA) | Direct access to the A16 priority queue after discovery; export one mandate or a selected/all owner campaign ZIP. |
| E2E campaigns (Campagnes E2E) | Prepare the local plan; open the existing guarded IK launcher on explicit request. |
| Validation | Choose a campaign, inspect plan, explicitly run/stop and inspect per-step evidence. |
| Contract matrices (Matrices contractuelles) | Inspect declared contract roles, filter by family, version and search. |
| Alignment history (Historique alignement) | Browse archived inventory and comparison/baseline functions. |
| Validation history (Historique validation) | Browse campaign results separately. |
| Private reports (Rapports privés) | Latest exported discovery and catalogue reports, folder/file/path/ZIP actions; validation report directory. |
| Synchronization (Synchronisation) | Explicit Audit authorization and scheduling, manual transfer, optional historical A6 path. |
| Settings (Paramètres) | Root-specific observation schedule and proof watch; shared Audit controls. |
| Advanced tools (Outils avancés) | Selector for the twelve pre-existing technical views; navigation itself does not execute commands. |

## Manual daily workflow

1. Launch. Read Overview's archive date and coverage. If no archive exists, observe explicitly; if the latest archive is corrupt, investigate instead of substituting an older one silently.
2. In Settings disable `Observer au démarrage`, set automatic interval to `0`, disable proof watch. In Synchronization disable automatic sync. Existing explicitly enabled settings can persist; inspect them before assuming manual mode.
3. Choose the repository tree root (typically `C:\mycode`, not the C0 repository itself). Use Overview → `Observer les dépôts` or Alignment → `Observer`. Wait for completion; an aborted scan is not archived as successful.
4. Open Contracts; load the correct root if needed. `Observer les dépôts` in discovery and `Observer les contrats` in catalogue are distinct operations. Inspect coverage, discoveries, C0 proposals, matrix, historical flows and mandates. The Overview's `Découvrir les contrats` explicitly triggers discovery.
5. Export `Exporter revue + mandats IA` for a discovery dossier. Use the report actions to open the folder, open the file, copy its path or create a ZIP. No need to browse AppData manually. Review selected reports before sharing; do not share the entire private root.
6. For manual Audit handoff, authorize private transfers, select Audit checkout, explicitly grant C0 and discovery consent as desired and keep automatic sync disabled. Click `Synchroniser maintenant`. The operation can perform contract reads associated with archived observations. Inspect Audit’s private observatory separately.

## Context and limitations

A root change invalidates live alignment context, clears the Overview and requires loading the new contract context before acting. Archived rows are not current session results. A14 does not restore unexported discovery results after restart; previous exports remain available under Private reports. Column selections last for the session. Dependency matrix/history comparisons retain existing secondary windows. UI labels are not fully localized. Never treat `NON EXÉCUTÉ` in a validation context as an alignment verdict.

## A16 owner review

After explicit discovery, use Contracts → Consolidation for exact-byte groups and Mandats IA for the priority queue. Select owner rows, then `Exporter campagne ZIP…` (no selection means all queued owners, after confirmation). `Ouvrir dossier ZIP` opens the export directory. Export consolidation in its tab to retrieve the private JSON via Private reports. No new scan is triggered by navigation or export. See [contract consolidation](CONTRACT_CONSOLIDATION.md).

Use the direct Owner evidence sidebar route for A17. No implicit observation or test. See [signed owner returns](OWNER_EVIDENCE.md) for the complete procedure and private export.

Use the direct Qualification route for A18. See [qualification readiness](QUALIFICATION_READINESS.md).

A19 adds manual [E2E scenario planning](E2E_CAMPAIGNS.md) and a direct shortcut to the existing guarded IK owner kit. This is a planning and launcher integration increment only: no independent runtime witness, no green qualification, and no A19 Audit transfer.
