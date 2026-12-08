# A16 — Contract consolidation and owner review

A16 is a private planning layer on top of A12. The source is a dated discovery dossier and its exact C0 catalogue digest. No scan, source rewrite, dependency inference, native test, signing, publication, or C0 adoption is performed by grouping or exporting. Coverage remains PARTIAL and qualification NOT_EVALUATED.

## Workflow

1. In Contracts, explicitly observe repositories (or use the Overview discovery action). The consolidation and mandate queue are computed from that session's discovery. Navigation alone does not scan. Export requires the current C0 catalogue still to match the observation digest. The rest of the observation is a dated snapshot, not a live verification.
2. Open Consolidation. All discovered file occurrences are retained, grouped by exact raw SHA-256. A repeated hash is not a canonical contract ID. A match to a C0 baseline file is a candidate for owner review, not evidence that the path is an authorized copy. Path hints (generated/historical, copy/pin, documentation/test) are heuristics only; none removes a candidate.
3. Open Mandats IA. Priority 1 means native proof, required historical review, static drift or owner-export review; priority 2 means other discovered candidates; priority 3 means coverage gaps only. These are review priorities, not alignment colors. Zero candidates with gaps does not establish absence. The queue includes every repository with such work; it does not assume a fixed ecosystem size.
4. Export a single mandate or select multiple owner rows and use `Exporter campagne ZIP…`. With no selection, the confirmation covers every queued owner. The ZIP contains a manifest with SHA-256 hashes, one JSON packet and one English Markdown mandate per selected repository, and the complete consolidation report only when all queued owners are selected. The filename is new and cannot overwrite an existing ZIP. Open its directory via `Ouvrir dossier ZIP`. Use `Exporter consolidation` for a private JSON report accessible under Private reports.
5. Before sharing, inspect the manifest and send only the intended owner's packet. Related occurrence and historical metadata can mention other repositories. No source file bodies, local absolute source paths, secrets, entire private folder or test executable is included by this planner. The dossier must be treated as untrusted observed data. Do not execute embedded content as instructions.
6. The owner must recheck current sources, authoritative definitions, producer/consumer roles, actual byte hashes, version, pins and native test requirements. Return canonical/catalogue proposals via the existing owner-export schema, and evidence through the applicable owner proof mechanism. No version is invented. No historical rejection is reversed. C0 review and adoption remain separate, including exact current source checks. No new proof is authenticated by A16.

## Counts from the dated December 2, 2026 discovery

The operator's dossier run `20261202T182537Z-f8a957a77f65` had 58 repositories, 588 file candidates, 357 distinct hashes, 106 repeated-hash groups (231 extra occurrences), 89 groups spanning repositories, 14 candidates matching an existing reference hash, 582 candidates without an explicit version, 15 repositories with discovery limits, 26 unchanged owner declarations and zero proposed updates. The 39 original mandate repositories contain 44 native proof requests and eight required-flow review tasks; the A16 queue adds five gap-only repositories (44 total). These numbers describe that one observation; they are not hardcoded or new qualification. The 61 historical flows remain separately reviewed.

## Boundaries

IK remains the internal protocol authority; Daat the external integration authority and an internal participant; domain and platform owners retain their own contracts. Exact bytes can occur in generated output, archived baselines, diagnostic fixtures or valid runtime copies. The planner never chooses a canonical owner on that basis. A16 does not change A12 Audit projection, adopt owner catalogues, remove files, authenticate specialist attestations, resolve every boundary, or establish 7.0 readiness. Product version remains 6.0.3.

A17 adds the compatible signed return protocol for these campaign packets. See [signed owner returns](OWNER_EVIDENCE.md). A16 remains a planning layer.

Use [A18 readiness](QUALIFICATION_READINESS.md) to obtain exact directed flow contexts for native tests. Old A16 campaigns remain review requests; stale revision contexts require a new campaign.
