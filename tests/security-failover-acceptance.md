# Qdrant security and failover acceptance (VCD-2105)

**Status: PREPARED — NOT EXECUTED.** Do not mark this blocker complete until a real Kubernetes deployment has been tested and versions/evidence recorded. This runbook is for an isolated, disposable Vultr test cluster, never production.

## Version and environment record (complete at test time)

| Property | Observed value |
| --- | --- |
| Test date (UTC) | PENDING |
| Vultr Kubernetes / Kubernetes server version | PENDING |
| Helm client version | PENDING |
| Qdrant Helm chart version + chart digest | PENDING |
| Qdrant server image version + immutable digest | PENDING |
| Three worker nodes and their zones | PENDING |
| StorageClass and persistent volume type | PENDING |
| TLS termination (ingress or native Qdrant), cert issuer and hostname | PENDING |
| Relevant security settings / values checksum | PENDING |
| Collection name, vectors, shard_number, replication_factor, write_consistency_factor | PENDING |

Version capture (read-only; replace namespace/release names if different):

```bash
kubectl version
helm version --short
helm list -n qdrant-lab
helm get values qdrant -n qdrant-lab -a
kubectl get nodes -o wide
kubectl get pods -n qdrant-lab -o wide
kubectl get sts,svc,pvc -n qdrant-lab
kubectl get pods -n qdrant-lab -l app.kubernetes.io/instance=qdrant -o jsonpath='{range .items[*]}{.metadata.name} {.status.containerStatuses[*].imageID}{"\n"}{end}'
```

**Do not publish the raw `helm get values` output** if any secret is embedded. Redact locally; publish only non-secret configuration and hashes.

## Before deploying

1. Pin an exact chart version using `helm show chart qdrant/qdrant --version <chart-version>` and the chart's defaults using `helm show values ...`. Pin Qdrant by immutable image digest after confirming the chart supports the intended image reference. Never use `latest`.
2. Use **three replicas** and `config.cluster.enabled: true`. Set `service.type: ClusterIP`; do not expose the Qdrant service publicly. Keep peer traffic on port 6335 internal.
3. Create administrator and read-only keys in **Kubernetes Secrets**, referencing those Secrets through the chart's `apiKey.valueFrom.secretKeyRef` and `readOnlyApiKey.valueFrom.secretKeyRef` options. Do not commit secrets or print them in logs.
4. Implement **validated TLS** for client access (at an authenticated ingress or natively in Qdrant). If native TLS is used, configure certificate/key distribution and `config.service.enable_tls` for the pinned chart/server versions. For intra-cluster p2p TLS, configure and verify `config.cluster.p2p.enable_tls` with appropriate certificate provisioning; never assume ingress TLS encrypts port 6335.
5. Apply Kubernetes **NetworkPolicies** where supported by the installed CNI. Only the designated test client should access the API; only Qdrant pods should access the p2p port. Verify denial from an unauthorized pod; do not infer policy enforcement from the YAML alone.
6. Confirm PVC persistence, sufficient capacity, spread across physical workers, pod disruption settings and replica placement before testing failover.
7. Document current chart defaults; **do not assume** hardening options exist in all chart versions. `readOnlyRootFilesystem`, `runAsNonRoot`, and `allowPrivilegeEscalation: false` should be inspected on deployed pods.

Source references: [official chart](https://github.com/qdrant/qdrant-helm/tree/main/charts/qdrant), [Qdrant security](https://qdrant.tech/documentation/operations/security/), [distributed deployment](https://qdrant.tech/documentation/operations/distributed_deployment/).

## Acceptance: security

Use a temporary `kubectl port-forward` only if testing local API behavior; port-forward bypasses exposure and NetworkPolicy checks. **Do network controls separately from real in-cluster and external clients.** Never use `curl -k`.

| ID | Test | PASS evidence |
| --- | --- | --- |
| S1 | No API key sent to a protected REST endpoint | HTTP 401/403; no private data |
| S2 | Correct admin key | Authorized read and write succeed |
| S3 | Read-only key | Search/read succeeds; collection mutation is rejected |
| S4 | TLS with trusted CA and correct hostname | Valid certificate and HTTPS connection succeeds |
| S5 | TLS with invalid CA / hostname | Connection rejected by client |
| S6 | Public-network exposure | API and p2p ports not directly accessible from public Internet |
| S7 | Internal network isolation | Disallowed test pod denied; allowed test client succeeds |
| S8 | Pod security and secrets | Non-root, non-privileged container; keys absent from repository, logs, and plain-text Helm values |
| S9 | Peer channel | Actual p2p TLS setting and observed peer behavior verified, or documented as unencrypted internal traffic with the remaining risk clearly stated |

For API checks, use the correct base URL and supply secrets via a safe local environment mechanism. Avoid shell tracing (`set -x`) and terminal recordings containing keys. Use response status codes, not response bodies, for denial evidence.

## Acceptance: three-peer cluster and placement

1. Observe three Qdrant pods **Ready** on distinct worker nodes; persistent PVCs bound.
2. Query `GET /cluster` with the admin key, recording peer count and peer IDs.
3. Create a **disposable** collection with `shard_number: 3`, `replication_factor: 2`, `write_consistency_factor: 2`, `vectors: {"size": 8, "distance": "Cosine"}`. Validate the exact field support against the pinned server API. These settings are a **test candidate**, not a claim that every replica is already active.
4. Inspect `GET /collections/<collection>/cluster` and verify actual shard locations and active replicas on different peers; wait until all expected replicas are active.
5. Upsert the deterministic dataset from `datasets/synthetic-v1/qdrant-points.json`, with stable UUID IDs and payload fields. Compare point counts, expected filter sets and search results against `queries.json`; record any ranking differences and their reason.

## Acceptance: failover

**Manual, disruptive test — isolated disposable cluster only, with explicit run-time approval.** Do not automatically execute from this repository.

1. Capture baseline latency, query success/failure counts and collection shard health over a fixed 60-second window. Log every request result with timestamps; avoid claiming "zero downtime" without measurements.
2. Continue the same read workload while deleting **one Qdrant pod only** (do not delete PVCs or the StatefulSet). Record which peer held which shard replicas before deletion.
3. For the next 120 seconds, capture HTTP status, errors, p50/p95 latency, point counts and the cluster's replica states. Record expected reconnect/recovery behavior and any transient failures.
4. Wait for replacement pod readiness and active shard replicas, then rerun the same filters and count comparisons.
5. Report **observed availability**, time to recovery and errors. A Kubernetes Ready status or successful single query is not sufficient to establish failover.
6. If a non-disposable cluster is used, **do not perform this experiment**.

> A replication factor of 2 does not by itself guarantee uninterrupted reads or writes: shard placement, write consistency and the exact failure mode matter. Only publish claims backed by the measured run.

## Evidence to save in this repository

Store under `evidence/<UTC-date>/` after manual redaction:

- `versions.md`: exact versions, chart/image digests, TLS boundary and configuration checksum.
- `security-matrix.md`: S1–S9 PASS/FAIL/BLOCKED and commands used, with secrets removed.
- `placement.json`: sanitized peer and shard placement before/after.
- `failover.csv`: UTC timestamp, request ID, outcome, response time, pod/peer state (no secrets).
- `summary.md`: measured recovery time, request error rate, changed variables and limitations.

No fabricated PASS statuses. This runbook alone is **not** security or failover verification.
