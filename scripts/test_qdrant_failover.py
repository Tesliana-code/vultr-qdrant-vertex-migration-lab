#!/usr/bin/env python3
"""VCD-2105: portable three-peer Qdrant replication/failover acceptance.

Requires only Python 3 stdlib plus the pinned synthetic-v1 fixtures. Does not
control containers, nodes, load balancers, credentials or cloud resources.

Phases: setup (creates and seeds a new collection), seed-existing (seeds an
independently verified empty collection after a committed CREATE timeout),
baseline, degraded, recovered. All other phases are read-only.
For local Docker, use run_qdrant_failover.sh.
"""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

COLLECTION = "vcd2105_failover_v1"
DEFAULT_ENDPOINTS = (
    "http://127.0.0.1:6343",
    "http://127.0.0.1:6344",
    "http://127.0.0.1:6345",
)
FIXTURE_SHAS = {
    "qdrant-points.json": "59462e7e1d652a7ae2cfdd87c0d8622d794e974ad792c0dcf0e54bbccedabe85",
    "queries.json": "d4ba7dd9612dbad924cf5b2b8ed497a88de7089a5a062eb223c341c4e2536110",
}


class CheckFailed(Exception):
    pass


def require(condition, message):
    if not condition:
        raise CheckFailed(message)


def validate_endpoint(value):
    parsed = urllib.parse.urlsplit(value)
    require(parsed.scheme in {"http", "https"}, f"Invalid endpoint scheme: {value}")
    require(parsed.hostname is not None and parsed.port is not None,
            f"Endpoint must specify a host and port: {value}")
    require(not any((parsed.username, parsed.password, parsed.path,
                     parsed.query, parsed.fragment)), "Endpoint must be a bare origin")
    if parsed.scheme == "http":
        require(parsed.hostname in {"localhost", "127.0.0.1", "::1"},
                "Plain HTTP is allowed only for a local loopback endpoint")
    return value.rstrip("/")


def request(base, path, *, method="GET", body=None, timeout=8):
    headers = {"Accept": "application/json"}
    if os.environ.get("QDRANT_API_KEY"):
        headers["api-key"] = os.environ["QDRANT_API_KEY"]
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        base + path,
        data=None if body is None else json.dumps(body).encode("utf-8"),
        headers=headers,
        method=method,
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw = response.read()
    if path == "/readyz":
        return raw.decode("utf-8")
    return json.loads(raw)


def fixture(path, filename):
    raw = (path / filename).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(digest == FIXTURE_SHAS[filename],
            f"Pinned fixture hash mismatch: {filename} ({digest})")
    return json.loads(raw)


def query_conditions(filters):
    result = []
    for key, value in filters.items():
        if key == "year_gte":
            require(type(value) is int, "year_gte must be integer")
            result.append({"key": "year", "range": {"gte": value}})
        else:
            require(key in {"category", "visibility"}, f"Unexpected filter: {key}")
            require(isinstance(value, str), f"Filter {key} must be string")
            result.append({"key": key, "match": {"value": value}})
    return result


def cluster_info(base):
    result = request(base, "/cluster")["result"]
    require(result["status"] == "enabled", f"Distributed mode disabled on {base}")
    identities = {int(peer) for peer in result["peers"]}
    require(len(identities) == 3, f"Expected three peers on {base}, saw {len(identities)}")
    require(int(result["peer_id"]) in identities, f"Missing local peer on {base}")
    return result


def peers(base):
    return {int(peer) for peer in cluster_info(base)["peers"]}


def replicated(base, *, minimum, live_peer_ids):
    """Require a live, distinct replica on every logical shard, not just shard 0."""
    result = request(base, f"/collections/{COLLECTION}/cluster")["result"]
    require(not result.get("shard_transfers"),
            f"Shard transfers still in progress on {base}: {result['shard_transfers']}")
    active = {shard_id: set() for shard_id in range(3)}
    for shard in result.get("local_shards", []) + result.get("remote_shards", []):
        if shard.get("state") != "Active":
            continue
        shard_id = shard.get("shard_id")
        if shard_id not in active:
            continue
        peer_id = int(shard.get("peer_id", result["peer_id"]))
        if peer_id in live_peer_ids:
            active[shard_id].add(peer_id)
    for shard_id, active_peers in active.items():
        require(len(active_peers) >= minimum,
                f"Only {len(active_peers)} live Active replicas of shard {shard_id} "
                f"on {base}; need {minimum}")
    return active


def verify_data(base, points, cases, *, require_green):
    require("ready" in request(base, "/readyz").lower(), f"Not ready: {base}")
    path = f"/collections/{COLLECTION}"
    result = request(base, path)["result"]
    if require_green:
        require(result["status"] == "green", f"Not green on {base}: {result['status']}")
    params = result["config"]["params"]
    require(params["vectors"] ==
            {"size": 8, "distance": "Cosine"}, f"Vector config mismatch on {base}")
    require(params["shard_number"] == 3 and params["replication_factor"] == 2,
            f"Unexpected shard/replica layout on {base}")
    require(params["write_consistency_factor"] == 2,
            f"Unexpected write consistency on {base}")
    require(result["points_count"] == 12, f"Point count mismatch on {base}")
    canonical = {p["id"]: p for p in points}
    response = request(base, path + "/points/scroll", method="POST",
                       body={"limit": 32, "with_payload": True, "with_vector": True})["result"]
    found = response["points"]
    require(response.get("next_page_offset") is None and len(found) == 12,
            f"Unexpected scroll response on {base}")
    require({p["id"] for p in found} == set(canonical), f"Point IDs differ on {base}")
    for got in found:
        expected = canonical[got["id"]]
        require(got["payload"] == expected["payload"],
                f"Payload mismatch on {base}: {got['id']}")
        vector = expected["vector"]
        norm = math.sqrt(sum(float(v) ** 2 for v in vector))
        require(norm > 0 and len(got["vector"]) == 8, "Vector shape invalid")
        require(all(math.isclose(float(a), float(b) / norm, abs_tol=1e-5, rel_tol=1e-5)
                    for a, b in zip(got["vector"], vector)),
                f"Vector mismatch on {base}: {got['id']}")
    for case in cases:
        body = {"query": case["vector"],
                "filter": {"must": query_conditions(case["filters"])},
                "limit": 12, "with_payload": True}
        found = request(base, path + "/points/query", method="POST", body=body)
        actual = sorted(p["payload"]["source_id"] for p in found["result"]["points"])
        require(actual == sorted(case["expected_ids"]),
                f"{case['name']} mismatch on {base}: {actual}")
    print(f"PASS {base}: 12/12 points + 4/4 filters")


def wait_for(stage, timeout, predicate):
    deadline = time.monotonic() + timeout
    error = None
    while time.monotonic() < deadline:
        try:
            predicate()
            return
        except (CheckFailed, KeyError, ValueError, urllib.error.URLError,
                TimeoutError, OSError) as exc:
            error = exc
        time.sleep(2)
    raise CheckFailed(f"Timed out waiting for {stage}: {error}")


def wait_stable_peers(bases, timeout):
    stable_checks = 0

    def check():
        nonlocal stable_checks
        try:
            infos = [cluster_info(base) for base in bases]
            members = [{int(peer) for peer in info["peers"]} for info in infos]
            require(all(ids == members[0] for ids in members),
                    "Peers disagree on membership")
            raft = [info["raft_info"] for info in infos]
            leaders = {int(item["leader"]) for item in raft}
            require(len(leaders) == 1 and next(iter(leaders)) in members[0],
                    "Raft leader not consistent across peers")
            require(all(item["pending_operations"] == 0 for item in raft),
                    "Raft still has pending operations")
            for base in bases:
                require("ready" in request(base, "/readyz").lower(),
                        f"Peer not yet ready: {base}")
        except (CheckFailed, KeyError, ValueError, urllib.error.URLError,
                TimeoutError, OSError):
            stable_checks = 0
            raise
        stable_checks += 1
        require(stable_checks >= 3,
                f"Waiting for stable consensus checks ({stable_checks}/3)")

    wait_for("stable three-peer Raft consensus", timeout, check)


def wait_replicas(bases, timeout):
    def check():
        ids = {int(cluster_info(base)["peer_id"]) for base in bases}
        require(len(ids) == 3, "Expected three distinct live peers")
        for base in bases:
            replicated(base, minimum=2, live_peer_ids=ids)

    wait_for("2 active replicas per shard", timeout, check)


def verify_empty_collection(bases):
    """Read-only safety gate before seeding an existing committed collection."""
    for base in bases:
        path = f"/collections/{COLLECTION}"
        info = request(base, path)["result"]
        params = info["config"]["params"]
        require(info["status"] == "green", f"Collection not green on {base}")
        require(params["vectors"] == {"size": 8, "distance": "Cosine"} and
                params["shard_number"] == 3 and
                params["replication_factor"] == 2 and
                params["write_consistency_factor"] == 2,
                f"Existing collection config mismatch on {base}; refusing writes")
        require(info["points_count"] == 0 and info.get("indexed_vectors_count", 0) == 0,
                f"Existing collection not empty on {base}; refusing writes")
        scroll = request(base, path + "/points/scroll", method="POST",
                         body={"limit": 1, "with_payload": False,
                               "with_vector": False})["result"]
        require(scroll["points"] == [] and scroll.get("next_page_offset") is None,
                f"Existing collection contains points on {base}; refusing writes")


def upload_points(base, points):
    try:
        reply = request(base, f"/collections/{COLLECTION}/points?wait=true",
                        method="PUT", body={"points": points}, timeout=60)
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        detail = exc.read().decode("utf-8", "replace")[:500] if isinstance(
            exc, urllib.error.HTTPError) else str(exc)
        raise CheckFailed("Point UPSERT outcome is UNKNOWN; do not retry "
                          f"without verifying collection contents. Detail: {detail}") from exc
    require(reply.get("status") == "ok" and
            reply.get("result", {}).get("status") == "completed",
            "Upsert was not confirmed; inspect collection contents before retry")
    print("PASS 12 fixture points uploaded")


def run(args):
    require(re.fullmatch(r"[a-z][a-z0-9_-]{1,60}", args.collection) is not None,
            "Invalid collection name")
    global COLLECTION
    COLLECTION = args.collection
    bases = [validate_endpoint(value) for value in args.endpoints.split(",")]
    require(len(bases) == 3 and len(set(bases)) == 3, "Exactly three distinct endpoints required")
    points = fixture(args.fixture_dir, "qdrant-points.json")["points"]
    cases = fixture(args.fixture_dir, "queries.json")
    require(len(points) == 12 and len(cases) == 4 and
            len({p["id"] for p in points}) == 12 and
            all(len(p["vector"]) == 8 for p in points), "Invalid canonical fixture")
    print("PASS pinned synthetic fixture SHA-256")
    active_bases = bases if args.phase != "degraded" else [b for b in bases if b != args.failed_endpoint]
    if args.phase == "degraded":
        require(args.failed_endpoint in bases, "Failed endpoint is not in --endpoints")
        try:
            request(args.failed_endpoint, "/readyz", timeout=2)
        except (urllib.error.URLError, OSError, TimeoutError):
            print(f"PASS failed endpoint unreachable: {args.failed_endpoint}")
        else:
            raise CheckFailed("Failed endpoint remains reachable; no failure was observed")

    if args.phase in ("setup", "seed-existing"):
        wait_stable_peers(bases, args.timeout)

    if args.phase == "setup":
        for base in bases:
            exists = request(base, f"/collections/{COLLECTION}/exists")["result"]["exists"]
            require(exists is False, "Collection already exists; refusing to change existing data")
        settings = {"vectors": {"size": 8, "distance": "Cosine"},
                    "shard_number": 3, "replication_factor": 2,
                    "write_consistency_factor": 2}
        try:
            reply = request(bases[0], f"/collections/{COLLECTION}",
                            method="PUT", body=settings, timeout=90)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            detail = exc.read().decode("utf-8", "replace")[:500] if isinstance(
                exc, urllib.error.HTTPError) else str(exc)
            raise CheckFailed("Collection CREATE outcome is UNKNOWN; Qdrant may commit "
                              "after a client timeout. Inspect all three peers; do not "
                              f"retry or delete automatically. Detail: {detail}") from exc
        require(reply.get("status") == "ok" and reply.get("result") is True,
                "Collection creation was not confirmed")
        print("PASS isolated replicated collection created (3 shards, 2 replicas each)")
        wait_replicas(bases, args.timeout)
        upload_points(bases[0], points)

    if args.phase == "seed-existing":
        require(COLLECTION != "vcd2105_failover_v1",
                "Refusing to seed the preserved first-attempt collection")
        for base in bases:
            exists = request(base, f"/collections/{COLLECTION}/exists")["result"]["exists"]
            require(exists is True,
                    f"Committed collection absent on {base}; refusing recovery write")
        verify_empty_collection(bases)
        wait_replicas(bases, args.timeout)
        # Check emptiness AGAIN immediately before the sole write.
        verify_empty_collection(bases)
        print("PASS committed-create recovery: green, empty, 3 shards x 2 Active replicas")
        upload_points(bases[0], points)

    def verify():
        infos = [cluster_info(base) for base in active_bases]
        all_ids = [{int(peer) for peer in info["peers"]} for info in infos]
        require(all(x == all_ids[0] for x in all_ids),
                "Peers disagree on membership")
        live_ids = {int(info["peer_id"]) for info in infos}
        require(len(live_ids) == len(active_bases), "Expected distinct live peer IDs")
        for base in active_bases:
            replicated(base, minimum=1 if args.phase == "degraded" else 2,
                       live_peer_ids=live_ids)
            verify_data(base, points, cases, require_green=args.phase != "degraded")

    wait_for(args.phase + " correctness", args.timeout, verify)
    print(f"SUMMARY: {args.phase.upper()} PASS; verified {len(active_bases)} endpoints; "
          "12/12 vectors + 4/4 filters on each")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True,
                        choices=("setup", "seed-existing", "baseline", "degraded", "recovered"))
    parser.add_argument("--endpoints", default=",".join(DEFAULT_ENDPOINTS))
    parser.add_argument("--failed-endpoint", default=DEFAULT_ENDPOINTS[1])
    parser.add_argument("--collection", default=COLLECTION)
    parser.add_argument("--fixture-dir", type=Path,
                        default=Path(__file__).resolve().parent.parent / "datasets/synthetic-v1")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    try:
        require(5 <= args.timeout <= 600, "Timeout must be 5..600 seconds")
        run(args)
    except (CheckFailed, KeyError, IndexError, TypeError, OSError,
            ValueError, urllib.error.URLError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
