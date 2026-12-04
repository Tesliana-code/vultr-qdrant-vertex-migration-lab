# Reproduction guide

This is the companion to VCD-2105. The original experimental configuration and evidence are pinned at `a6a549f07ee52242bb514b1628e8002041c24535`. The original VKE cluster has been decommissioned. These instructions are for a new, authorized disposable cluster, not a production deployment.

## Offline verification (no cloud required)

Run from the root of the article-alignment checkout, which contains the offline verifier. The older deployment pin below predates the verifier.

```bash
python3 scripts/verify_exact_cosine.py
sha256sum -c kubernetes/evidence/article-validation-20261204/SHA256SUMS
```

The reference computes exhaustive cosine similarity directly from the Vertex-format source records, applies the fixture filters, and compares the saved VKE hits and scores. The empty-result case has no recall denominator. This is not an ANN performance benchmark or a live Vertex comparison.

## Prerequisites

Use three VKE workers, each 2 vCPUs and 4 GB RAM, a NetworkPolicy-enforcing CNI and three 40 GiB HDD volumes. Use the dedicated kubeconfig and confirm the current context. Install Bash, Python 3, OpenSSL, curl, kubectl and Helm. Validated chart/Qdrant version: 1.20.2.

```bash
kubectl config current-context
kubectl get nodes
kubectl get storageclass
```

## Install

For the VKE procedure, use the same configuration revision as the article. In your dedicated lab checkout:

```bash
git checkout a6a549f07ee52242bb514b1628e8002041c24535
```

Run all workstation commands from the repository root. Use a new security directory and namespace. Never commit the generated keys or credentials.

```bash
helm repo add qdrant https://qdrant.github.io/qdrant-helm
helm repo update
kubectl create namespace qdrant
bash scripts/prepare_article_tls.sh "$PWD/qdrant-security"
kubectl -n qdrant create secret generic qdrant-credentials \
  --from-file=api-key=qdrant-security/api-key
kubectl -n qdrant create secret generic qdrant-tls \
  --from-file=qdrant-security/tls.crt \
  --from-file=qdrant-security/tls.key \
  --from-file=qdrant-security/ca.crt
kubectl apply -f kubernetes/network-policy-article.yaml
helm pull qdrant/qdrant --version 1.20.2
helm lint ./qdrant-1.20.2.tgz -f kubernetes/values-article.yaml
helm install qdrant ./qdrant-1.20.2.tgz \
  -n qdrant -f kubernetes/values-article.yaml --wait --timeout 6m
kubectl -n qdrant get statefulset,pods,pvc,svc -o wide
```

The combined NetworkPolicy contains two rules exercised separately on VKE. Its consolidated form has not been independently deployed. Port forwarding does not prove NetworkPolicy enforcement.

## Authenticated API session

In one terminal:

```bash
kubectl -n qdrant port-forward pod/qdrant-0 16333:6333
```

In a second Bash terminal, from the repository root:

```bash
HOST=qdrant-0.qdrant-headless
qcurl() {
  local path="$1"; shift
  curl --silent --show-error \
    --cacert qdrant-security/ca.crt \
    --resolve "$HOST:16333:127.0.0.1" --noproxy "$HOST" \
    "$@" "https://$HOST:16333$path"
}
qapi() {
  local key
  key=$(cat qdrant-security/api-key) || return
  [ -n "$key" ] || return 1
  printf 'api-key: %s\n' "$key" | qcurl "$@" --fail -H @-
}
qapi /cluster
qcurl /collections -o /dev/null -w '%{http_code}\n'
qcurl /collections -H 'api-key: invalid-key' \
  -o /dev/null -w '%{http_code}\n'
```

Repeat on each peer, stopping the previous forwarding session and updating HOST. Expect three peers, agreement on the leader, and denial of anonymous/invalid credentials. Resume forwarding to qdrant-0 before creating the collection.

## Collection and ingestion

```bash
HOST=qdrant-0.qdrant-headless
qapi /collections/vertex_migration_v1 -X PUT \
  -H 'Content-Type: application/json' \
  --data '{"vectors":{"size":8,"distance":"Cosine"},"shard_number":6,"replication_factor":2,"write_consistency_factor":2,"on_disk_payload":true}'
qapi /collections/vertex_migration_v1/cluster
qapi '/collections/vertex_migration_v1/points?wait=true' \
  -X PUT -H 'Content-Type: application/json' \
  --data-binary @datasets/synthetic-v1/qdrant-points.json
qapi /collections/vertex_migration_v1/points/count \
  -X POST -H 'Content-Type: application/json' --data '{"exact":true}'
```

Expect six logical shards, twelve active replicas and twelve stored points. The committed fixture can be regenerated with `python3 scripts/prepare_fixture.py`.

## Four filtered queries

Repeat the following against each selected peer. The converter is specific to the fixture's categorical equality and year lower-bound filters.

```bash
QUERY_FILE=$(mktemp)
python3 - <<'PY' > "$QUERY_FILE"
import json
from pathlib import Path
for q in json.loads(Path("datasets/synthetic-v1/queries.json").read_text()):
    must = []
    for key, value in q["filters"].items():
        if key == "year_gte":
            must.append({"key": "year", "range": {"gte": value}})
        else:
            must.append({"key": key, "match": {"value": value}})
    print(json.dumps({"query": q["vector"], "filter": {"must": must},
                      "limit": 10, "with_payload": True}))
PY
while IFS= read -r body; do
  qapi /collections/vertex_migration_v1/points/query \
    -X POST -H 'Content-Type: application/json' --data "$body" || break
  printf '\n'
done < "$QUERY_FILE"
rm -f "$QUERY_FILE"
```

Expected source ID sets in fixture order: doc-001/002/003/010; doc-004/006; doc-009; empty. Optional payload indexes are not part of the measured workload.

## Read availability and recovery

On the disposable cluster, record pod state and PVC UIDs and volume names. Run the four queries on qdrant-0 and qdrant-1 for a baseline.

```bash
kubectl -n qdrant get pods -o wide
kubectl -n qdrant get pvc -o json
kubectl -n qdrant get statefulset qdrant \
  -o jsonpath='{.spec.persistentVolumeClaimRetentionPolicy}{"\n"}'
```

Confirm the PVC retention policy keeps claims on scale-down (Retain is the Kubernetes default when the policy is absent). Then run:

```bash
kubectl -n qdrant scale statefulset qdrant --replicas=2
kubectl -n qdrant wait --for=delete pod/qdrant-2 --timeout=180s
```

Repeat the four queries on the two remaining peers. Restore capacity and wait for readiness:

```bash
kubectl -n qdrant scale statefulset qdrant --replicas=3
kubectl -n qdrant rollout status statefulset/qdrant --timeout=300s
kubectl -n qdrant get pvc -o json
```

Repeat the queries on all three peers. Compare IDs and confirm every PVC still points to the same volume and has the original UID. See the [recorded experiment](kubernetes/evidence/vke-research-20261203/RESEARCH-RESULTS.md) and [final recovery conclusions](kubernetes/evidence/vke-recovery-final-20261204/FINAL-CONCLUSIONS.md).

For snapshots, suspend writes; create and download a collection snapshot from every originating peer using the authenticated session.

```bash
qapi '/collections/vertex_migration_v1/snapshots?wait=true' -X POST
SNAPSHOT="<snapshot-name>"
mkdir -p snapshots
qapi "/collections/vertex_migration_v1/snapshots/$SNAPSHOT" \
  --output "snapshots/$HOST-$SNAPSHOT"
sha256sum "snapshots/$HOST-$SNAPSHOT"
```

Compare against the API checksum. Preserve snapshots outside the cluster. A green collection or successful upload is not proof of recovery. The first two restore attempts failed acceptance; targeted repair required a fresh shard snapshot from the intact source and left fourteen replicas instead of twelve. No generic successful disaster recovery recipe is claimed.

## Cleanup

Preserve the evidence and snapshots outside the cluster. On the dedicated disposable context, uninstall the release and inspect retained PVCs.

```bash
kubectl config current-context
helm uninstall qdrant -n qdrant
kubectl -n qdrant get pvc
```

Delete the namespace only when its data is disposable and the required backup has been verified.

```bash
kubectl delete namespace qdrant
```

Delete the dedicated VKE cluster in the Vultr Customer Portal and verify that associated block storage and any other billable resources are gone.

## Validation boundaries

The original VKE experiments are recorded in the repository. The consolidated article procedure and newer helper examples have not been rerun end-to-end on VKE. The Python SDK example in the article is illustrative. A synthetic source dataset is not a live Google Cloud export. See [evidence index](kubernetes/evidence/README.md).
