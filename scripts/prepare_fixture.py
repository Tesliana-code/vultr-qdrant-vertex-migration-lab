#!/usr/bin/env python3
"""Generate a reproducible synthetic Vertex Vector Search -> Qdrant fixture."""
import hashlib
import json
import pathlib
import uuid

OUT = pathlib.Path(__file__).resolve().parent.parent / "datasets" / "synthetic-v1"
DIM = 8
NS = uuid.UUID("85376218-bb8a-4355-958f-b7610d3ab4d5")

# Hand-authored deterministic vectors, not real model-generated embeddings.
POINTS = [
    ("doc-001", [1, 0, 0, 0, 0, 0, 0, 0], "operations", "public", 2024),
    ("doc-002", [0.9, 0.1, 0, 0, 0, 0, 0, 0], "operations", "internal", 2025),
    ("doc-003", [0.8, 0.2, 0, 0, 0, 0, 0, 0], "operations", "public", 2026),
    ("doc-004", [0, 1, 0, 0, 0, 0, 0, 0], "security", "public", 2024),
    ("doc-005", [0, 0.9, 0.1, 0, 0, 0, 0, 0], "security", "internal", 2025),
    ("doc-006", [0, 0.8, 0.2, 0, 0, 0, 0, 0], "security", "public", 2026),
    ("doc-007", [0, 0, 1, 0, 0, 0, 0, 0], "analytics", "public", 2024),
    ("doc-008", [0, 0, 0.9, 0.1, 0, 0, 0, 0], "analytics", "internal", 2025),
    ("doc-009", [0, 0, 0.8, 0.2, 0, 0, 0, 0], "analytics", "public", 2026),
    ("doc-010", [0, 0, 0, 1, 0, 0, 0, 0], "operations", "public", 2026),
    ("doc-011", [0, 0, 0, 0.9, 0.1, 0, 0, 0], "security", "internal", 2026),
    ("doc-012", [0, 0, 0, 0.8, 0.2, 0, 0, 0], "analytics", "public", 2025),
]


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def build():
    vertex = []
    qdrant = []
    for source_id, vector, category, visibility, year in POINTS:
        assert len(vector) == DIM
        vertex.append({
            "id": source_id,
            "embedding": vector,
            "restricts": [
                {"namespace": "category", "allow": [category]},
                {"namespace": "visibility", "allow": [visibility]},
            ],
            "numeric_restricts": [{"namespace": "year", "value_int": year}],
        })
        qdrant.append({
            "id": str(uuid.uuid5(NS, source_id)),
            "vector": vector,
            "payload": {"source_id": source_id, "category": category,
                        "visibility": visibility, "year": year},
        })
    queries = [
        {"name": "all_operations", "vector": [1, 0, 0, 0, 0, 0, 0, 0],
         "filters": {"category": "operations"}, "expected_ids": ["doc-001", "doc-002", "doc-003", "doc-010"]},
        {"name": "public_security", "vector": [0, 1, 0, 0, 0, 0, 0, 0],
         "filters": {"category": "security", "visibility": "public"}, "expected_ids": ["doc-004", "doc-006"]},
        {"name": "recent_public_analytics", "vector": [0, 0, 1, 0, 0, 0, 0, 0],
         "filters": {"category": "analytics", "visibility": "public", "year_gte": 2026},
         "expected_ids": ["doc-009"]},
        {"name": "empty_filter", "vector": [1, 0, 0, 0, 0, 0, 0, 0],
         "filters": {"category": "does-not-exist"}, "expected_ids": []},
    ]
    return vertex, qdrant, queries


def main():
    OUT.mkdir(exist_ok=True)
    vertex, qdrant, queries = build()
    (OUT / "vertex-datapoints.jsonl").write_text(
        "".join(canonical(item) + "\n" for item in vertex), encoding="utf-8")
    (OUT / "qdrant-points.json").write_text(
        json.dumps({"points": qdrant}, indent=2) + "\n", encoding="utf-8")
    (OUT / "queries.json").write_text(json.dumps(queries, indent=2) + "\n", encoding="utf-8")
    manifest = {
        "fixture_version": "1.0", "synthetic": True, "vector_dimensions": DIM,
        "metric": "COSINE", "point_count": len(vertex),
        "source_sha256": hashlib.sha256((OUT / "vertex-datapoints.jsonl").read_bytes()).hexdigest(),
        "notes": "This is an input-equivalence fixture, NOT an export from a live Vertex AI index.",
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    # Verify exactly preserved source IDs, vectors and metadata before comparing services.
    assert len({item["id"] for item in vertex}) == len(vertex)
    assert len({item["id"] for item in qdrant}) == len(qdrant)
    assert {item["payload"]["source_id"] for item in qdrant} == {item["id"] for item in vertex}
    for v, q in zip(vertex, qdrant):
        assert v["embedding"] == q["vector"]
        assert {r["namespace"]: r["allow"][0] for r in v["restricts"]} == {
            k: q["payload"][k] for k in ("category", "visibility")}
        assert v["numeric_restricts"][0]["value_int"] == q["payload"]["year"]
    for query in queries:
        expected = {p["id"] for p in vertex if all(
            (p["numeric_restricts"][0]["value_int"] >= value if key == "year_gte" else
             any(r["namespace"] == key and value in r["allow"] for r in p["restricts"]))
            for key, value in query["filters"].items())}
        assert expected == set(query["expected_ids"]), query["name"]
    print(canonical({"result": "PASS", "point_count": len(vertex),
                     "queries": len(queries), "sha256": manifest["source_sha256"]}))


if __name__ == "__main__":
    main()
