# VCD-2105 — Final distributed recovery results

Date: 2026-12-04 UTC
Qdrant: v1.20.2

## E08a — Original distributed restore
- Collection status: green
- Exact records: 9/12
- Missing: doc-001, doc-005, doc-006
- Remaining point fidelity: PASS
- Distributed recovery acceptance: FAIL

## E08b — Sequential snapshot restore
- Original snapshot checksums: 3/3 PASS
- Snapshot uploads: 3/3 HTTP 200
- Peer snapshot transfer policy present before restore
- Both replicas of shard 1 became Dead
- Collection and count endpoints: HTTP 500
- Distributed recovery acceptance: FAIL

## E08c — Targeted shard repair
- Fresh shard-1 snapshot from intact source collection
- Snapshot SHA-256:
  ea308752b2c245898e1f7259514cd7fac1d372a3a1c924a1a7aae386557f3371
- Recovery request: HTTP 200
- Recovery API duration: 2.607 seconds
- Exact records: 12/12
- Restored retrieval checks: 12/12 across three endpoints
- Source and restored point fidelity: 6/6 PASS
- Active restored replicas: 14/14
- Active transfers: 0
- Shards 2 and 3 have three replicas instead of two
- Original collection remains intact

## Disposition
Functional recovery after targeted repair: PASS.
Original-backup-only distributed recovery: NOT PROVEN.
Expected replica topology: NOT MET.
Independent disaster recovery: NOT TESTED.

Backup integrity, restore API success, data fidelity,
query correctness and replica placement must be
verified independently.

No confirmed upstream root cause.
No production-scale performance claim.
Synthetic dataset, not a live Vertex AI migration.
