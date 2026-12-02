# VCD-2105 — Local Kubernetes Acceptance

Date: 2026-12-02
Status: PASS
Environment: local kind / WSL
Qdrant: 1.20.2
CNI: Calico
Topology: three Qdrant peers, three workers
Cloud expenditure: USD 0.00

## Collection

- Name: vcd2105_k8s_v1
- 12 synthetic vectors, 8 dimensions, Cosine
- Three shards, replication factor 2
- Write consistency factor 2

## Verified results

- Authenticated HTTPS: all three peers.
- NetworkPolicy: 12/12 allowed-denied-restored checks.
- Initial CREATE returned HTTP 500 due to a consensus timeout.
- Subsequent inspection confirmed a committed, empty,
  green collection with six active shard replicas.
- Guarded seed-existing recovery: PASS.
- Baseline: 12 vectors and four filters on each peer.
- Controlled StatefulSet scale-down: 3 to 2 pods.
- Degraded: 12 vectors and four filters on both survivors.
- Scale-up recovery: all three peers passed validation.
- All three original PVC/PV identities preserved.
- Interrupted pod recreated; surviving pod UIDs unchanged.

## Limitations

- Local WSL environment exhibited intermittent I/O
  contention and Kubernetes readiness failures.
- Root cause of the Qdrant consensus timeout not established.
- Controlled pod removal, not physical worker or disk loss.
- Read availability verified; degraded writes not tested.
- Local storage is not equivalent to Vultr block storage.
- Live Vultr VKE and Vertex AI validation remain pending.
- Synthetic fixture is not an export of a live Vertex index.
