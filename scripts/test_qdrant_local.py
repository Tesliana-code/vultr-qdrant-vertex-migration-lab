#!/usr/bin/env python3
"""Read-only VCD-2105 Qdrant local fixture acceptance (Python stdlib only).

Run from a clone: python3 scripts/test_qdrant_local.py
Run without a clone: gh api repos/Tesliana-code/vultr-qdrant-vertex-migration-lab/contents/scripts/test_qdrant_local.py --jq .content | base64 -d | python3 - --github-fixtures
"""

import argparse
import base64
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request


REPO = "Tesliana-code/vultr-qdrant-vertex-migration-lab"
COLLECTION = "vcd2105_synthetic_v1"
EXPECTED_SHA256 = {
    "qdrant-points.json": "59462e7e1d652a7ae2cfdd87c0d8622d794e974ad792c0dcf0e54bbccedabe85",
    "queries.json": "d4ba7dd9612dbad924cf5b2b8ed497a88de7089a5a062eb223c341c4e2536110",
}


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def load_fixture(name, path, use_github):
    if use_github:
        cmd = [
            "gh", "api",
            f"repos/{REPO}/contents/datasets/synthetic-v1/{name}",
            "--jq", ".content",
        ]
        encoded = subprocess.run(cmd, capture_output=True, check=True).stdout
        content = base64.b64decode(encoded, validate=False)
    else:
        content = (path / name).read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    ensure(digest == EXPECTED_SHA256[name], f"{name}: SHA-256 mismatch: {digest}")
    return json.loads(content)


def http_request(base, path, body=None):
    headers = {"Content-Type": "application/json"}
    request = urllib.request.Request(
        base + path,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers=headers,
        method="GET" if body is None else "POST",
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        raw = response.read()
    return raw.decode("utf-8") if body is None and path == "/readyz" else json.loads(raw)


def conditions(filters):
    must = []
    for key, value in filters.items():
        if key == "year_gte":
            ensure(type(value) is int, "year_gte must be an integer")
            must.append({"key": "year", "range": {"gte": value}})
        else:
            ensure(key in ("category", "visibility"), f"Unexpected filter key: {key}")
            ensure(isinstance(value, str), f"{key} must be a string")
            must.append({"key": key, "match": {"value": value}})
    return must


def check(args):
    parsed = urllib.parse.urlsplit(args.endpoint)
    ensure(parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1", "::1"),
           "Only local, non-TLS Qdrant endpoints are permitted for this lab")
    ensure(not (parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment),
           "Endpoint must be just http://127.0.0.1:PORT")
    ensure(re.fullmatch(r"[A-Za-z0-9_-]{1,100}", args.collection) is not None,
           "Invalid collection name")
    base = args.endpoint.rstrip("/")
    prefix = "/collections/" + args.collection

    source = load_fixture("qdrant-points.json", args.fixture_dir, args.github_fixtures)
    queries = load_fixture("queries.json", args.fixture_dir, args.github_fixtures)
    expected_points = source["points"]
    ensure(len(expected_points) == 12 and len(queries) == 4,
           "Canonical fixture must contain 12 points and four queries")
    ensure(all(len(p["vector"]) == 8 for p in expected_points), "Input vector size != 8")
    by_id = {p["id"]: p for p in expected_points}
    ensure(len(by_id) == 12, "Duplicate fixture point IDs")
    ensure(len({p["payload"]["source_id"] for p in expected_points}) == 12,
           "Duplicate fixture source IDs")
    print("PASS fixture SHA-256: points and queries")

    ready = http_request(base, "/readyz")
    ensure("ready" in ready.lower(), f"Qdrant is not ready: {ready!r}")
    print("PASS Qdrant readyz")

    info = http_request(base, prefix)
    result = info["result"]
    vector_params = result["config"]["params"]["vectors"]
    ensure(result["status"] == "green", f"Collection not green: {result['status']}")
    ensure(vector_params == {"size": 8, "distance": "Cosine"},
           f"Wrong collection vector configuration: {vector_params}")
    ensure(result["points_count"] == 12,
           f"Expected 12 stored points, got {result['points_count']}")
    print("PASS collection: green, 8D Cosine, 12 points")

    page = http_request(base, prefix + "/points/scroll", {
        "limit": 32, "with_payload": True, "with_vector": True,
    })["result"]
    actual_points = page["points"]
    ensure(page.get("next_page_offset") is None and len(actual_points) == 12,
           "Unexpected scroll pagination or point count")
    ensure({p["id"] for p in actual_points} == set(by_id), "Stored point IDs differ")
    for point in actual_points:
        original = by_id[point["id"]]
        ensure(point["payload"] == original["payload"],
               f"Payload mismatch for {point['id']}")
        raw = original["vector"]
        norm = math.sqrt(sum(float(v) ** 2 for v in raw))
        ensure(norm > 0, f"Zero vector in fixture: {point['id']}")
        stored = point["vector"]
        ensure(isinstance(stored, list) and len(stored) == 8,
               f"Stored vector shape mismatch for {point['id']}")
        ensure(all(math.isclose(float(got), float(want) / norm,
                                rel_tol=1e-5, abs_tol=1e-5)
                   for got, want in zip(stored, raw)),
               f"Cosine-normalized vector mismatch for {point['id']}")
    print("PASS 12/12 point IDs, payloads and normalized stored vectors")

    for case in queries:
        body = {
            "query": case["vector"],
            "filter": {"must": conditions(case["filters"])},
            "limit": 12,
            "with_payload": True,
        }
        response = http_request(base, prefix + "/points/query", body)
        points = response["result"]["points"]
        actual = sorted(p["payload"]["source_id"] for p in points)
        expected = sorted(case["expected_ids"])
        ensure(actual == expected,
               f"{case['name']}: expected={expected}, actual={actual}")
        print(f"PASS {case['name']}: {actual}")

    print("SUMMARY: 4/4 query PASS; 12/12 stored points PASS; READ-ONLY")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--endpoint", default="http://127.0.0.1:6333")
    parser.add_argument("--collection", default=COLLECTION)
    parser.add_argument("--fixture-dir", type=Path,
                        default=Path(__file__).resolve().parent.parent / "datasets" / "synthetic-v1")
    parser.add_argument("--github-fixtures", action="store_true",
                        help="Read the two pinned fixture files with an authenticated gh CLI")
    args = parser.parse_args()
    try:
        check(args)
    except (OSError, ValueError, KeyError, TypeError, IndexError,
            subprocess.CalledProcessError, json.JSONDecodeError, urllib.error.URLError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
