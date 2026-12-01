# Qdrant as a Vertex AI Vector Search alternative — VCD-2105

Private, reproducible technical experiment workspace for the Vultr documentation assignment.

## Scope

- Synthetic fixture input and exact source-to-target mapping
- Local validation of IDs, vectors and filters
- Future Kubernetes security, failover, backup and migration acceptance

The included dataset is synthetic. It does not represent a completed Google Cloud migration, Vertex AI index export, or actual production benchmark. Cloud tests and their observed output will be added only after execution.

Run `python3 scripts/prepare_fixture.py` to regenerate the files in `datasets/synthetic-v1/` once the generator is installed in this repository. No API key or cloud account is needed for generation.

Never commit secrets, account credentials, paid-cloud tokens, or customer data. The Vultr article remains in the separate private writing draft.
