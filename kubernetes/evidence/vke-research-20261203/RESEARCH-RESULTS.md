# VCD-2105 — Experimental Results
Date: 2026-12-03 UTC

Qdrant: v1.20.2
Architecture: 3 peers, 6 shards, replication factor 2
Storage: 3 x 40 GiB HDD PVC

## Results
- Deployment and storage recovery: PASS
- Peer discovery: 3/3 PASS
- TLS and API authentication: PASS
- Synthetic Vertex-format migration: 12/12 records
- Retrieval correctness: 4/4 PASS
- Single-peer read availability: 28/28 PASS
- Original PVC identities: preserved
- Snapshot integrity: 3/3 PASS
- Snapshot shard coverage: 6/6, two copies each
- Distributed restore: PARTIAL, acceptance not met
- Restored records: 9/12
- Restored active replicas: 6/12
- Restored query correctness: 2/4
- Original collection: 12/12 records, 4/4 queries

## Observed failures
- Initial storage provisioning failure
- Snapshot restore request timeouts
- WAL delta transfer fallback
- Inter-peer HTTPS snapshot transfer errors
- Restricted ingress initially excluded peer REST traffic
- Targeted NetworkPolicy remediation
- Partial recovery after remediation

## Limitations
Synthetic dataset, not a live Vertex AI index migration.
No representative throughput or ANN performance benchmark.
No write availability or independent disaster recovery proof.
Restore was incomplete at final observation.

## Research conclusions
Availability is not recoverability.
Backup integrity is not recovery correctness.
Green is not recovered.
