# Kubernetes deployment workspace

The VKE experiments have been completed and the original cluster is decommissioned.

- [Article-aligned reproduction guide](../REPRODUCTION.md)
- [Validated Helm values](values-article.yaml)
- [Consolidated NetworkPolicy](network-policy-article.yaml)
- [TLS generation script](../scripts/prepare_article_tls.sh)
- [Evidence index](evidence/README.md)
- [Final distributed recovery results](evidence/vke-recovery-final-20261204/FINAL-CONCLUSIONS.md)

Use the article configuration for a new, authorized disposable VKE cluster. The consolidated NetworkPolicy combines two policies exercised separately on VKE; the full revised procedure has not been rerun end-to-end.

## Historical materials

The initial lab proposal and instructions are retained at [the pinned research revision](https://github.com/Tesliana-code/vultr-qdrant-vertex-migration-lab/blob/a6a549f07ee52242bb514b1628e8002041c24535/kubernetes/README.md). They are historical and should not be used for article reproduction.

The older lab and kind configuration files remain available for research provenance. See [December 2 validation](VALIDATION-20261202.md) and the [local Kubernetes acceptance record](evidence/local-acceptance-20261202/ACCEPTANCE.md).

Do not deploy these experimental configurations to production without workload-specific security, capacity, recovery and network-policy validation.
