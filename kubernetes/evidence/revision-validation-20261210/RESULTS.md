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

## Python SDK validation

Qdrant client v1.20.0 installed in a temporary Python virtual environment. Authenticated TLS connection to qdrant-0 through local port forwarding with temporary hostname resolution. Collection vcd2105_k8s_v1; query vector [0,0,1,0,0,0,0,0], category=analytics, visibility=public, year >= 2026.

- Expected source IDs: ['doc-009']
- Returned source IDs: ['doc-009']
- Result: PASS. SDK query logic exercised against the local cluster, not the VKE in-cluster client endpoint; administrator credential used.

## Helm read-only upgrade

Local kind-vcd2105, Helm v4.3.1, chart 1.20.2 and Qdrant v1.20.2. Verified chart SHA-256 against the pinned archive checksum. Preserved existing release values, appended QDRANT__SERVICE__READ_ONLY_API_KEY referencing the new qdrant-readonly Secret, and upgraded the release.

- Revision: 1 -> 2, deployed
- StatefulSet: rolling update complete, three new pods, 3/3 Ready
- Admin list: HTTP 200
- Read-only list: HTTP 200
- Read-only vector query: HTTP 200, expected top ID verified
- Read-only upsert (empty batch): HTTP 403
- Read-only deletion (nonexistent collection): HTTP 403
- Exact point count after upgrade: 12, matching prior baseline
- Result: PASS. Local configuration retained. No extra cloud resources. Scoped JWT enforcement, all-peer read-only requests, and full distributed snapshot recovery are outside these tests.

