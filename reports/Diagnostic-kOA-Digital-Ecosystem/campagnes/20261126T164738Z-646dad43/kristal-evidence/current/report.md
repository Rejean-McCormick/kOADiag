# KristalDiag report — FAIL

- Run: `20261126T164811Z-02294a92`
- Target: `C:\mycode\Kristal\Kristal-Framework`
- Profile: `diagnostic`
- Kristal target: `10.0.0-draft.3.1`

## Levels

| Level | Verdict | Name |
|---|---|---|
| N00 | **PASS** | Diagnostic Integrity |
| N01 | **PASS** | Target Context |
| N02 | **PASS** | Repository Inventory |
| K32 | **FAIL** | V10 Standard / Contract-Set Alignment |
| K14 | **FAIL** | Conformance & Release Gate |

## Findings

### K32 — V10 Standard / Contract-Set Alignment

#### FAIL `K32-ALIGN-001`

Standard release/contract-set alignment failures were found.


```json
[
  {
    "path": "contracts/release.json",
    "reason": "version",
    "observed": "11.0.0-draft.4",
    "expected": "10.0.0-draft.3.1"
  },
  {
    "path": "contracts/contract-set.json",
    "reason": "version",
    "observed": "11.0.0-draft.4",
    "expected": "10.0.0-draft.3.1"
  }
]
```

### K14 — Conformance & Release Gate

#### FAIL `K14-GATE-002`

Conformance gate evaluated 4 required levels for diagnostic/campaign.

- Impact: This verdict qualifies evidence; it does not grant execution authority.

```json
[
  {
    "level": "N00",
    "verdict": "PASS",
    "effective_verdict": "PASS"
  },
  {
    "level": "N01",
    "verdict": "PASS",
    "effective_verdict": "PASS"
  },
  {
    "level": "N02",
    "verdict": "PASS",
    "effective_verdict": "PASS"
  },
  {
    "level": "K32",
    "verdict": "FAIL",
    "effective_verdict": "FAIL"
  }
]
```

## Conformance

Final verdict: **FAIL**

