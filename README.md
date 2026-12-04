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
