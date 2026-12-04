# Qdrant Distributed Vector Search

Reproducible engineering experiments for assignment VCD-2105.

## Environment

- Qdrant v1.20.2
- Qdrant Helm chart 1.20.2
- Kubernetes 1.37.2 on Vultr Kubernetes Engine
- Three worker nodes, each with 2 vCPUs and 4 GB RAM
- Three 40 GiB HDD persistent volumes
- Six logical shards, replication factor two
- Write consistency factor two

## Reproduction

Start with the [article-aligned reproduction guide](REPRODUCTION.md). The original experimental configuration and evidence are pinned at `a6a549f07ee52242bb514b1628e8002041c24535`. New offline checks do not require cloud infrastructure.

```bash
python3 scripts/verify_exact_cosine.py
```

| Component | Location |
|---|---|
| Validated Helm configuration | [values-article.yaml](kubernetes/values-article.yaml) |
| NetworkPolicy | [network-policy-article.yaml](kubernetes/network-policy-article.yaml) |
| TLS generation | [prepare_article_tls.sh](scripts/prepare_article_tls.sh) |
| Synthetic dataset | [synthetic-v1](datasets/synthetic-v1/) |
| Dataset generator | [prepare_fixture.py](scripts/prepare_fixture.py) |
| Independent exact cosine reference | [verify_exact_cosine.py](scripts/verify_exact_cosine.py) |
| Local validation | [test_qdrant_local.py](scripts/test_qdrant_local.py) |
| Experimental evidence | [Evidence index](kubernetes/evidence/README.md) |

## Vertex AI migration coverage

| Requirement | Status | Evidence and scope |
| --- | --- | --- |
| Vertex AI Vector Search input format | Verified for the synthetic fixture | The [JSONL fixture](datasets/synthetic-v1/README.md) covers embeddings, single-value categorical allow restrictions and an integer range. |
| Vector and identifier conversion | Verified on VKE | All 12 eight-dimensional records were retrieved with deterministic Qdrant UUIDs, original IDs in `payload.source_id` and cosine-normalized vectors. [VKE evidence](kubernetes/evidence/vke-research-20261203/RESEARCH-RESULTS.md) |
| Metadata filtering | Verified on VKE | Four query scenarios passed, including one expected empty result. [Query reproduction](REPRODUCTION.md#four-filtered-queries) |
| Replace `findNeighbors` | Documented and REST equivalent verified | With the Qdrant Python client, use `query_points` with the same embedding, result limit and equivalent payload filters, then read the source ID from each point's payload. The equivalent REST case returned `doc-009` on VKE. The Python SDK example was illustrative and was not executed on VKE. |
| Payload indexing | Documented as optional | Use `keyword` for `category` and `visibility`, and `integer` for `year`. The measured fixture queries ran without payload indexes. [Query reproduction](REPRODUCTION.md#four-filtered-queries) |
| Recall against an independent exact cosine reference | Verified offline against saved VKE results | Recall@10 was 1.0 for all three nonempty queries. The empty case returned zero hits, and scores matched within an absolute tolerance of 1e-5. [Offline verifier](scripts/verify_exact_cosine.py) |
| Direct Vertex AI versus Qdrant latency | Not tested | No live Vertex AI index was deployed. The recorded wall times cover Qdrant requests only. |

## Experimental results

| Experiment | Result |
|---|---|
| Kubernetes deployment | PASS |
| Peer membership | 3/3 |
| TLS and API authentication | PASS |
| Synthetic data migration | 12/12 records |
| Filtered retrieval | 4/4 scenarios |
| Exhaustive cosine reference | 3/3 nonempty queries: recall@10 = 1.0; empty query: PASS |
| Single-peer read availability | 28/28 requests |
| Persistent volume identity | Preserved |
| Snapshot integrity | 3/3 |
| Initial distributed restore | FAIL |
| Sequential snapshot restore | FAIL |
| Targeted shard recovery | Functional PASS |
| Final restored data fidelity | 12/12 records |
| Expected restored replica topology | NOT MET |

## Limitations

The dataset is synthetic and does not originate
from a live Google Vertex AI index.

Targeted shard recovery required access to the
intact source collection. Independent disaster
recovery and degraded write availability were
not established.

The workload is intended for functional validation,
not production-scale performance benchmarking.

The VKE environment has been decommissioned.
Subsequent article configuration checks were
performed locally.

## Security

Generated credentials and private keys must remain outside version control. Local lab artifacts are excluded by `.gitignore`; this is not a retrospective secret scan. Full-history security and publication review remain required before public release. The deployment is a laboratory
configuration and requires workload-specific
review before production use.
