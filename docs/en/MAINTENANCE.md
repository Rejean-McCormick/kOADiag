# Maintenance and regression checks

A19.2 stabilization policy: prefer operation over expansion. Do not start A20, another orchestration layer, new register or mandatory evidence process without a reproducible gap and explicit scope. Follow the [AI operations runbook](../ai/OPERATIONS.md). Documentation-only changes need scoped document/link checks and relevant regressions, not live transactions.

Before overlay installation, close kOADiag and identify its exact checkout. Use the supplied SHA-256-verified archive and PowerShell 7 wrapper. Install only declared files; refuse unexpected hashes, links/reparse points and concurrent modifications. Preserve original bytes outside the repositories, run the required tests, verify final payload hashes and restore on failure. No Git commands, owner dependency installation or publication. Do not normalize contract hashes; LF/CRLF equivalence is limited to reviewed code/documentation preconditions.

From the trusted kOADiag checkout, with dependencies already available:

```powershell
py -3 -m unittest discover -s tests -p 'test_alignment*.py' -v
py -3 -m unittest discover -s tests -p 'test_hub_session.py' -v
py -3 -m unittest discover -s tests -p 'test_c0_reboot_v553.py' -v
```

The graphical tests require Tk and a display. The Linux-only reboot refusal test is skipped on Windows. Use isolated temporary private storage in tests. Never run owner or live-service validation merely to validate a documentation/UI change.

## UI lifecycle and regression recipe

A15 targets the pending Tk `poll`, `drain`, `tick` callbacks observed in the A14 Windows test log. Scheduled callbacks must be owned by the widget that created them and canceled on destruction, not merely guarded after the callback begins. Do not suppress errors globally. Existing close guards for ongoing native/contract/sync/campaign activity remain in place. Closing a view does not undo any completed work. Test destruction and reopening in a single Tk interpreter, then repeat the A14 manual navigation recipe: archive read, root switch, contracts and mandates, selected report export and manual Audit transfer. Verify no implicit execution, no leaked callbacks, no false qualification.

Maintain English current docs, agent context, source-map links and changelog in the same overlay as changes. Preserve historical guides and archived evidence. Run link and source consistency checks on the current reading path; report legacy links separately. C0 and wiki pages are coordination mirrors, not release authority. Do not regenerate historical target mirrors from an incomplete snapshot.

A16 regression checks include exact-hash grouping, stale-baseline refusal, coverage-gap queue, scoped campaign ZIP and the Tk export path in `tests/test_alignment_consolidation.py`. The full alignment suite includes these tests. Verify ZIP manifest hashes before sending an owner packet.

A17 regressions: `py -3 -m unittest discover -s tests -p test_alignment_owner_evidence.py -v`. Use a graphical session for Tk coverage and the declared cryptography dependency. Tests use synthetic keys and fixtures, not real owner attestations. See [owner evidence](OWNER_EVIDENCE.md).

A18 regression tests: `py -3 -m unittest discover -s tests -p test_alignment_qualification_gate.py -v`. Run full alignment and Audit suites when updating the pinned importer. Fixtures use synthetic proofs and temporary local Git repositories. [Readiness gate](QUALIFICATION_READINESS.md).

A19 adds manual [E2E scenario planning](E2E_CAMPAIGNS.md) and a direct shortcut to the existing guarded IK owner kit. This is a planning and launcher integration increment only: no independent runtime witness, no green qualification, and no A19 Audit transfer.


## Katalyse native coverage

See [Katalyse native tests and owner-chain boundary](KATALYSE_NATIVE.md).

## Campaign evidence regression checks

On an isolated, trusted copy use
`python -B -m unittest discover -s tests -p test_obligations_r2.py -v`.
Repeat with `test_campaign_coverage_regression.py`, `test_autonomie_v54.py`,
`test_ecosystem_campaign.py`, `test_cloture_v542.py` and
`test_validation_integrale_v541.py`. Native reference checks use
`KOA_REFERENCE_IK`, `KOA_REFERENCE_LINUX` and the local IK Python runtime
(`KOA_TEST_NATIVE_RUNTIME=1` only when available). Read any skips.
Keep an original copy of changed files before applying the overlay. To undo
it, restore that copy and remove only the newly added tests. Preserve local
reviews, configuration and private reports.

## Passive identity and collection checks

Use a temporary copy with the local Python environment. Run each selection
from the diagnostic root.

```powershell
python -B -m unittest discover -s tests -p test_levelup_triage_v561.py -v
python -B -m unittest discover -s tests -p test_obligations_r2.py -v
```

A valid partial summary must retain its seven triage causes. The hub must
reject absent or conflicting selection and target information and a wrong
run ID before it calls triage. Direct interpretation of historical evidence
still works. The inventory checks separate oversized files from read failures,
limit examples and retain both directed contract identities across both modes.
See [the reporting fields](EVIDENCE.md#locating-incomplete-work).
