# Experimental evidence index

## Local Kubernetes acceptance

[2026-12-02 local acceptance](local-acceptance-20261202/)

Three-node kind cluster, network policy enforcement,
filtered retrieval, peer failure and PVC preservation.

## VKE experiments

[2026-12-03 research evidence](vke-research-20261203/)

- Storage provisioning and recovery
- Runtime resource inspection
- TLS authentication and peer membership
- Synthetic vector migration
- Single-peer read availability
- Snapshot integrity and shard coverage
- Initial distributed restore

## Distributed recovery investigation

[2026-12-04 recovery evidence](vke-recovery-final-20261204/)

- E08a: incomplete restored dataset
- E08b: sequential snapshot restore failure
- E08c: targeted shard repair and fidelity validation

See [final conclusions](vke-recovery-final-20261204/FINAL-CONCLUSIONS.md).

## Article validation

[2026-12-04 article validation](article-validation-20261204/VALIDATION.md)

Local verification of the consolidated Helm values,
chart integrity, HTTPS client transport and TLS
certificate generation.

[Final article review notes](article-validation-20261204/FINAL-REVIEW.md) record subsequent offline checks and remaining validation boundaries. The original checksum manifest is unchanged.

Historical experimental records are preserved
without modification.
