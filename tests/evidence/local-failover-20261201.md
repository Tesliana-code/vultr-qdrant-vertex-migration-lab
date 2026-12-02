# VCD-2105 local Qdrant failover — accepted console evidence

Date: 2026-12-01. Scope: WSL Ubuntu, isolated Docker Compose project
`vcd2105-failover`. Submitted by Founder from local WSL terminal. This record
summarizes observed console output; it is not an independent host capture.

## Environment and pinned test

- Repository branch: `lab/vcd2105-qdrant-failover-20261201`
- Script commit at execution: `388556cbc2d23d7222001e387581e9804a7ae850`
- Qdrant image: `qdrant/qdrant:v1.20.2@sha256:d277592721d2e3b73f9b797b53cf05e6a5bb2134f6d13fdbda4ca51782afbcac`
- Compose services: `q1`, `q2`, `q3` (separate named volumes), endpoints
  `http://127.0.0.1:6343`, `:6344`, `:6345`.
- Collection: `vcd2105_failover_v2`, 8-dimensional Cosine vectors, 3 shards,
  replication factor 2, write consistency factor 2.
- Fixture: pinned synthetic-v1, 12 unique points, four deterministic queries.
- First empty collection `vcd2105_failover_v1`, original Qdrant on `:6333`,
  and original single-node snapshot were not modified by this driver.

## Observed execution

```
Ran 19 tests in 0.017s
OK
PASS preserved peers ready; existing collection and volumes untouched
PASS committed-create recovery: green, empty, 3 shards x 2 Active replicas
PASS 12 fixture points uploaded
SUMMARY: SEED-EXISTING PASS; verified 3 endpoints; 12/12 vectors + 4/4 filters on each
SUMMARY: BASELINE PASS; verified 3 endpoints; 12/12 vectors + 4/4 filters on each
Container vcd2105-failover-q2-1 Stopped
PASS failed endpoint unreachable: http://127.0.0.1:6344
SUMMARY: DEGRADED PASS; verified 2 endpoints; 12/12 vectors + 4/4 filters on each
Container vcd2105-failover-q2-1 Started
SUMMARY: RECOVERED PASS; verified 3 endpoints; 12/12 vectors + 4/4 filters on each
SUMMARY: LOCAL THREE-NODE FAILOVER PASS; no cloud resources used.
```

All four query cases passed during seed, baseline, degraded and recovered
phases, and the data checker compared the 12 IDs, exact payloads and
normalized vectors. The surviving q1 and q3 endpoints answered while q2 was
stopped; q2 recovered with its original volume.

## Honest claim boundary

**Local failover PASS.** Temporary failure of one Docker container with
replicated read availability and subsequent recovery was demonstrated.
**Vultr/VKE, Helm installation, Kubernetes peer recovery, multi-AZ behavior,
TLS/authentication, permanent-node replacement and network-policy enforcement
remain NOT RUN.** No production or cloud resources were used by this test.

Docker printed `WARNING: No swap limit support`; this warning did not prevent
any measured phase. The earlier CREATE HTTP 500 was the server's internal
10-second Raft operation timeout; the v2 collection was subsequently verified
green/empty with 3 shards and 2 Active replicas each, then seeded using the
explicit guarded resume operation. Both CREATE failures remain recorded in
`tests/README-failover.md`; neither should be obscured in an article write-up.
