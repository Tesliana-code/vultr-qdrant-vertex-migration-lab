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
