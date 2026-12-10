# VCD-2105 revision validation — 2026-12-10

Qdrant v1.20.2. Local WSL Docker and kind-vcd2105. No additional cloud resources. Results transcribed from the operator's terminal output; full raw logs were not retained. This evidence supplements, not replaces, the original VKE validation.

## Read-only authentication

Isolated Docker container, loopback port, random independent admin/read-only keys, JWT RBAC enabled. Environment: QDRANT__SERVICE__API_KEY, QDRANT__SERVICE__READ_ONLY_API_KEY, QDRANT__SERVICE__JWT_RBAC=true.

| Check | HTTP | Result |
| --- | --- | --- |
| Admin create collection | 200 | PASS |
| Admin upsert | 200 | PASS |
| Read-only list collections | 200 | PASS |
| Read-only vector query | 200 | PASS |
| Read-only upsert denied | 403 | PASS |
| Read-only collection deletion denied | 403 | PASS |
| Invalid key denied | 401 | PASS |

7/7. Helm upgrade and scoped JWT behavior were not exercised by this specific run.

## Standalone snapshot restore

Temporary single-node Docker container; synthetic 8-dimensional vectors, integer IDs 1–12. Source collection source_test. Created snapshot, downloaded archive, computed SHA-256, uploaded into restored_test with priority=snapshot, wait=true, then counted both collections exactly.

- Source count: 12
- Restored count: 12
- Snapshot: source_test-3230745311760573-2026-12-10-13-10-40-0.snapshot
- SHA-256 computed: 71f22b0b592daa67cc603778f4ecfb9592510b0aa9d6cca9cc2b07ca7bfcd0b1
- Restore response: result=true, status=ok
- Result: PASS (point counts). No checksum comparison with API metadata or full point fidelity comparison in this run. Not a distributed restore.

## Kubernetes pod deletion

Existing local kind-vcd2105 cluster, Kubernetes v1.36.1; Qdrant StatefulSet 3/3 Ready. Collection vcd2105_k8s_v1, eight dimensions, 12 points; all shards had at least two active replicas before deletion. Authenticated TLS queries via port-forward to qdrant-0, using query vector [1,0,0,0,0,0,0,0], limit 1. Loop ran before, during and after deletion of qdrant-2, with 250 ms sleep between requests. Replacement pod UID differed and became Ready.

- Old UID: 1fc6c517-8e5f-464e-ac76-7302b43f82a5
- New UID: b5b8efe2-e3b2-415b-8c90-ea4ff4f951ae
- Expected top ID: eb988a8e-9af2-5d3c-a02a-234bd71a901a
- Successful queries: 110
- Failed queries: 0
- Exact point count before/after: 12/12
- Result: PASS (sampled reads through surviving peer, stable top ID, replacement readiness, count). Not a node failure, write availability or post-recovery replica placement test.

## Pending

Python SDK execution and Kubernetes Helm upgrade with read-only secret remain unverified by these runs.
