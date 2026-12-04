#!/usr/bin/env python3
"""Compare saved VKE retrieval against exhaustive cosine on source JSONL.

Offline, standard library only; never contacts Qdrant or Google.
"""
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "datasets/synthetic-v1"
EVIDENCE = ROOT / "kubernetes/evidence/vke-research-20261203/migration-20261202T234612Z"
LIMIT = 10
TOL = 1e-5


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def matches(row, filters):
    # Deliberately limited to the tested single-value allow and year-range schema.
    for key, value in filters.items():
        if key == "year_gte":
            if not any(r["namespace"] == "year" and r["value_int"] >= value
                       for r in row["numeric_restricts"]):
                return False
        elif key in {"category", "visibility"}:
            if not any(r["namespace"] == key and value in r["allow"]
                       and value not in r.get("deny", [])
                       for r in row["restricts"]):
                return False
        else:
            raise ValueError(f"Unsupported fixture filter: {key}")
    return True


def cosine(a, b):
    require(len(a) == len(b) == 8, "Unexpected vector dimension")
    require(all(math.isfinite(x) for x in (*a, *b)), "Nonfinite vector")
    norm = math.sqrt(sum(x*x for x in a) * sum(x*x for x in b))
    require(norm > 0, "Zero vector")
    return sum(x*y for x, y in zip(a, b)) / norm


def main():
    source = (DATA / "vertex-datapoints.jsonl").read_bytes()
    manifest = load(DATA / "manifest.json")
    require(hashlib.sha256(source).hexdigest() == manifest["source_sha256"],
            "Source checksum mismatch")
    rows = [json.loads(line) for line in source.splitlines() if line.strip()]
    require(len(rows) == len({r["id"] for r in rows}) == 12, "Source IDs")
    queries = load(DATA / "queries.json")
    require(len(queries) == len({q["name"] for q in queries}) == 4, "Query cases")
    results = []
    for q in queries:
        ranked = sorted(
            ((row["id"], cosine(q["vector"], row["embedding"]))
             for row in rows if matches(row, q["filters"])),
            key=lambda pair: (-pair[1], pair[0])
        )[:LIMIT]
        # expected_ids is intentionally not consulted by the reference.
        raw = load(EVIDENCE / (q["name"] + ".json"))
        require(raw["status"] == "ok", q["name"] + ": API status")
        hits = raw["result"]["points"]
        ids = [p["payload"]["source_id"] for p in hits]
        scores = dict(ranked)
        require(len(ids) == len(set(ids)) and set(ids) == set(scores),
                q["name"] + ": reference set mismatch")
        for p in hits:
            score = p["score"]
            require(math.isfinite(score) and
                    math.isclose(score, scores[p["payload"]["source_id"]],
                                 rel_tol=0, abs_tol=TOL),
                    q["name"] + ": cosine mismatch")
        require(all(a["score"] + TOL >= b["score"]
                    for a, b in zip(hits, hits[1:])),
                q["name"] + ": score ordering mismatch")
        results.append({"query": q["name"], "reference_count": len(ranked),
                        "returned_count": len(hits),
                        "recall_at_10": 1.0 if ranked else None,
                        "empty_result_pass": not hits if not ranked else None,
                        "status": "PASS"})
    print(json.dumps(results, indent=2))
    print("EXACT_COSINE_REFERENCE_PASS")


if __name__ == "__main__":
    main()
