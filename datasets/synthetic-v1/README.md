# Synthetic migration comparison fixture — VCD-2105

## Purpose

This small, deterministic fixture checks whether IDs, vectors and two categorical
filters plus one numeric filter survive translation from the **legacy Vertex AI
Vector Search JSONL input schema** into Qdrant points/payload. It is **not** a
Google Cloud export, an ANN recall benchmark or a completed migration test.

From the repository root, run:

```bash
python3 scripts/prepare_fixture.py
git diff --exit-code -- datasets/synthetic-v1/vertex-datapoints.jsonl \
  datasets/synthetic-v1/qdrant-points.json \
  datasets/synthetic-v1/queries.json \
  datasets/synthetic-v1/manifest.json
```

The script writes four files directly into `datasets/synthetic-v1/`, replacing
those existing files. It prints `result: PASS` with `point_count: 12` and
`queries: 4` when its internal checks succeed; `git diff --exit-code` additionally
verifies that regeneration did not change the committed fixture files.
Python 3 standard library only; no cloud account, API key or spending required.

Generated files (all in `datasets/synthetic-v1/`):

- `vertex-datapoints.jsonl`: Google's legacy Vector Search v1 input format.
- `qdrant-points.json`: Qdrant points with deterministic UUIDv5 identifiers;
  the original string IDs are preserved in `payload.source_id`.
- `queries.json`: four filter membership checks, including an empty result.
- `manifest.json`: generation version and source SHA-256.

## Real service acceptance criteria (not yet executed)

1. Pin the actual Google and Qdrant service versions and similarity metric.
2. Import the JSONL into a **new** isolated Vertex index; load the Qdrant
   points into a fresh COSINE collection of dimension 8. For production-like
   evaluation replace the toy vectors with an embedding model's real output.
3. Verify indexed point count = 12 in both services. Export the underlying
   source records from Cloud Storage or the source system; do not suggest the
   index itself necessarily exposes a complete export API.
4. Query both systems with equivalent categorical/numeric filters and compare
   returned **source IDs**. Every returned ID must satisfy the filter; the
   empty-filter query must return no matches.
5. Compare `recall@k` to a locally computed exact cosine-search reference,
   and report differences between approximate indices separately. Avoid
   requiring identical ANN ordering on tied or near-tied scores.
6. Take a Qdrant snapshot, restore into an isolated target, and compare the
   point count, IDs and payloads. For a distributed cluster, snapshot every
   node separately according to the deployed Qdrant version.
7. Record every executed command, version, duration and result. Mark untested
   steps clearly; do not present this fixture as proof of live Vertex export.

## Sources

- Google legacy Vector Search JSONL format:
  https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/vector-search/format-structure
- Qdrant points: https://qdrant.tech/documentation/manage-data/points/
- Qdrant filtering: https://qdrant.tech/documentation/search/filtering/
