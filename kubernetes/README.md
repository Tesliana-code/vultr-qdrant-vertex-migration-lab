# Kubernetes deployment workspace

The VKE experiments have been completed.

For current results, see the [evidence index](evidence/README.md).
For reproduction, use [values-article.yaml](values-article.yaml)
and [network-policy-article.yaml](network-policy-article.yaml).

The original preparation notes below are retained
as historical documentation.

---

# Vultr Qdrant Kubernetes laboratory

**Prepared, not deployed. No infrastructure costs incurred.** This directory is the starting configuration for assignment VCD-2105. It is **not production-ready** and must not be deployed without the gates below.

## Files

- [values.lab.yaml](values.lab.yaml): 3 Qdrant replicas, PVCs, Secret-backed API keys, PodDisruptionBudget, strict node anti-affinity.
- [networkpolicy.lab.yaml](networkpolicy.lab.yaml): ingress/egress restrictions for peer traffic and explicitly labelled test clients; only effective if the installed CNI enforces NetworkPolicy.
- [Security and failover acceptance](../tests/security-failover-acceptance.md): runtime test and evidence matrix.

## Mandatory gates before first install

1. Obtain authorized Vultr credits and a disposable **three-worker** Kubernetes test cluster. Select a StorageClass and node sizing; a hard pod anti-affinity rule deliberately keeps three replicas on three separate workers. Confirm PVC provisioning and quota.
2. **Pin** a chart version (and preferably chart package digest) and Qdrant image version/digest; inspect their exact defaults. These values have been checked against upstream `main` documentation, not a frozen installed version. Record the chosen versions in test evidence.
3. Create namespace `qdrant-lab` and a Kubernetes Secret named `qdrant-lab-auth` with two distinct strong random keys: `admin-api-key` and `readonly-api-key`. Obtain them from a secure secret store or generate them in a private context; do not commit them, embed them in values.yaml, place them in shell history, or record them in test logs. Check that the exact chart version supports both `valueFrom.secretKeyRef` forms.
4. **TLS boundary is not configured in the candidate values.** The template deliberately leaves Qdrant native HTTP TLS and peer TLS off. Choose and configure a real certificate-bearing client gateway/ingress (or native Qdrant TLS) **before allowing any client API traffic**. No public Qdrant ingress, LoadBalancer or node port may be created. Peer port 6335 remains an unencrypted internal channel in this candidate; document the risk and either provision verified p2p TLS or restrict traffic to trusted private nodes for the isolated lab. Do not describe it as end-to-end TLS.
5. Verify actual pod labels used by the pinned chart and adjust `networkpolicy.lab.yaml` selectors if needed. Confirm the CNI enforces policies, then prove denied and allowed traffic. A port-forward bypasses the exposure and policy check.
6. Confirm chart values and Kubernetes API schema using local **rendering** before applying anything. Verify resulting StatefulSet uses non-root containers, correct secrets, volumes, spread and ClusterIP.
7. Only after preflight and cost limits are confirmed, install into the disposable namespace. Record deployment, failover and cleanup evidence.

## Preflight: read-only/local checks (no cluster creation)

```bash
helm repo add qdrant https://qdrant.github.io/qdrant-helm
helm repo update
helm search repo qdrant/qdrant --versions
# Choose and record an exact version from the result:
export QDRANT_CHART_VERSION='<validated-version>'
helm show chart qdrant/qdrant --version "$QDRANT_CHART_VERSION"
helm show values qdrant/qdrant --version "$QDRANT_CHART_VERSION" > /tmp/qdrant-upstream-values.yaml
helm template qdrant qdrant/qdrant \
  --namespace qdrant-lab \
  --version "$QDRANT_CHART_VERSION" \
  --values kubernetes/values.lab.yaml \
  > /tmp/qdrant-rendered.yaml
kubectl apply --dry-run=client -f kubernetes/networkpolicy.lab.yaml -o yaml
```

**Note:** Helm rendering may require the referenced Secret to exist for `lookup`-dependent chart logic, but it must never auto-create a real secret. Review rendered manifests: no plaintext admin keys, `ClusterIP`, three replicas, PVCs and correct pod selectors. `kubectl --dry-run=client` may still need a configured context/schema; stop if none exists.

## Proposed runtime sequence — not yet executed

1. Create namespace, secure keys, TLS boundary and enforceable NetworkPolicy.
2. Install pinned chart with reviewed values. Wait for three healthy peers, one per worker, and bound PVCs.
3. Create a disposable 8D collection with three shards, two replicas and two-ack write consistency; inspect **actual** replica placement and status.
4. Load the 12-record synthetic fixture from `datasets/synthetic-v1/` and execute the four reproducible queries, including payload filters.
5. Run security tests S1–S9; save only sanitized results.
6. Measure steady-state queries, disrupt one pod in the **disposable lab**, measure recovery, and compare post-recovery queries and shard health.
7. Capture cluster/chart/image versions, logs and timings; test snapshot/restore separately and document any version limitations.
8. Delete only specifically identified disposable resources **after reviewing names, PVCs, and charges**. Do not run deletion from this repository automatically.

## Exit criteria

- **Prepared**: files present and reviewed (current status).
- **Render PASS**: pinned chart renders and values are schema-compatible (pending).
- **Security PASS**: authenticated API, valid TLS boundary, network denial and least-privilege tests actually observed (pending).
- **Failover PASS**: replicas placed and measured behavior/recovery recorded (pending).
- **Article-ready evidence**: exact commands and sanitized reproducible observations, including any failures or limits (pending).

Official sources: [Qdrant Helm chart](https://github.com/qdrant/qdrant-helm/tree/main/charts/qdrant), [Qdrant distributed deployment](https://qdrant.tech/documentation/operations/distributed_deployment/), [Qdrant security](https://qdrant.tech/documentation/operations/security/).

## December 2 validation update

See [current validation results](VALIDATION-20261202.md) for the newer pinned Helm and TLS configuration. The original lab configuration above is historical.
