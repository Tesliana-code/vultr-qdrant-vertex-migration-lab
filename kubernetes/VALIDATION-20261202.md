# VCD-2105 — Kubernetes and security validation

Date: 2026-12-02

## Versions

- Qdrant: 1.20.2
- Qdrant Helm chart: 1.20.2
- Helm: 4.3.1
- kubectl: 1.36.7

## Verified locally

- Helm lint and manifest rendering: PASS
- Three-replica StatefulSet: PASS (static)
- External API key Secret reference: PASS (static)
- Client and peer TLS configuration: PASS (static)
- NetworkPolicy selector: PASS (static)
- Certificate DNS validation: 17/17 PASS
- Certificate IP validation: PASS
- Unauthorized hostname: rejected
- Single-node Docker runtime security: 12/12 PASS
- Existing Qdrant containers preserved

## Remaining validation

- Kubernetes StatefulSet runtime
- Distributed peer-to-peer TLS
- NetworkPolicy enforcement
- Vultr VKE deployment
- Actual Vertex AI migration

## Security

Private keys, API keys and JWT tokens are excluded
from the repository.

## Limitations

Docker reported unavailable swap-limit capabilities.
Static manifest validation is not Kubernetes
runtime acceptance.

Cloud expenditure: USD 0.00.

## Final local acceptance

- kind 0.32.0 / Kubernetes 1.36.1 / Calico 3.32.1.
- Three Qdrant pods on distinct workers: PASS.
- Authenticated HTTPS and Raft membership: PASS.
- NetworkPolicy enforcement: 12/12 PASS.
- Consensus timeout recovery: PASS.
- Baseline: 36/36 vectors, 12/12 filters.
- Degraded: 24/24 vectors, 8/8 filters.
- Recovered: 36/36 vectors, 12/12 filters.
- Original PVC/PV identities preserved: 3/3 PASS.

Evidence: [Local acceptance](evidence/local-acceptance-20261202/ACCEPTANCE.md).

Reproduction configuration:
- kind-config.yaml
- values-vke.yaml
- values-security.yaml
- values-kind.yaml
- network-policy.yaml
- evidence/chart.sha256
- evidence/calico.sha256
- run-kind-fixture.py

The adapter requires the existing vcd2105-netprobe
pod with read-only API key and CA mounts.

Run from the repository root using the isolated
kind-vcd2105 kubeconfig.

Read-only example for an existing seeded collection:

    python3 kubernetes/run-kind-fixture.py \
      --phase baseline \
      --evidence-dir kubernetes/evidence/recheck-local

Setup and seed-existing perform guarded writes.
Degraded requires an independently interrupted peer.

The reusable adapter is syntax-checked.
Its original transport was exercised at runtime.
Independent wire-level peer TLS verification,
degraded writes, physical worker loss, Vultr VKE
and live Vertex AI migration remain unverified.

Cloud expenditure: USD 0.00.
