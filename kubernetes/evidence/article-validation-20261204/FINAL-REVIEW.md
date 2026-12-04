# Final article technical review — 2026-12-04

Original experimental/configuration revision: `a6a549f07ee52242bb514b1628e8002041c24535`.

## Founder-observed offline rechecks (WSL)

These are summarized from terminal outputs supplied by the Founder, not a new execution on VKE.

| Check | Observed marker/result |
| --- | --- |
| Collection configuration | COLLECTION_CONFIG_PASS |
| Collection PUT HTTPS mock transport | COLLECTION_HTTPS_REQUEST_PASS |
| Shard distribution | SHARD_DISTRIBUTION_PASS; 6 shards, 12 active replicas |
| Insert and point fidelity | INSERT_ACCEPTANCE_PASS; 12/12 |
| Filtered query evidence | FILTERED_QUERY_ACCEPTANCE_PASS; 4/4 |
| Read availability and PVC identity | FAILOVER_ACCEPTANCE_PASS; 28/28, 3/3 preserved |
| Snapshot manifest | SNAPSHOT_MANIFEST_PASS; 3 archives, 760320 bytes |
| Local snapshot binaries | SNAPSHOT_BINARY_INTEGRITY_PASS; size, SHA-256, tar readability 3/3 |
| Recovery evidence | RECOVERY_EVIDENCE_VALIDATION_PASS; partial/failure stages confirmed, final retrieval 24/24 across source and target |

The binary snapshots were checked in the local evidence directory, not committed to this repository.

## Independent exact cosine reference

The original Vertex-format JSONL records were filtered and ranked by exhaustive cosine similarity in an independent JavaScript calculation against the four saved VKE query responses. The expected ID lists were not used as the reference oracle.

| Query | Reference count | Observed count | Recall@10 |
| --- | ---: | ---: | --- |
| all_operations | 4 | 4 | 1.0 |
| public_security | 2 | 2 | 1.0 |
| recent_public_analytics | 1 | 1 | 1.0 |
| empty_filter | 0 | 0 | N/A |

All returned scores matched within absolute tolerance 1e-5. The companion Python verifier reproduces this calculation without network access. Its execution from the updated checkout still requires confirmation.

## Article integration

The article uses the validated Helm values, TLS script, combined NetworkPolicy and committed synthetic fixture. It documents the original read-availability and recovery results and provides a shorter authenticated curl helper. Payload indexing is optional and was not used in the measured workload. The SDK example is illustrative; no live Google index was deployed.

Original checksum manifests and raw evidence are unchanged. The consolidated article procedure has not been executed end-to-end on VKE, and independent disaster recovery was not proven. The new reproduction guide requires final syntax/transport review; full-history secret scanning, licensing and publication approval remain pending.
