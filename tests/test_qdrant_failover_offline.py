#!/usr/bin/env python3
"""Offline, mocked contract tests. These do NOT prove a real Docker failover."""
import contextlib
import importlib.util
import io
from pathlib import Path
import unittest
from unittest.mock import patch
import urllib.error

ROOT = Path(__file__).resolve().parent.parent
MODULE_PATH = ROOT / "scripts/test_qdrant_failover.py"
SPEC = importlib.util.spec_from_file_location("qdrant_failover", MODULE_PATH)
failover = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(failover)


class FailoverOfflineTests(unittest.TestCase):
    def setUp(self):
        self.points = failover.fixture(ROOT / "datasets/synthetic-v1", "qdrant-points.json")["points"]
        self.cases = failover.fixture(ROOT / "datasets/synthetic-v1", "queries.json")
        self.ports = failover.DEFAULT_ENDPOINTS
        self.peer_ids = (11, 22, 33)
        self.stopped = None
        self.writes = []
        self.collection_exists = False
        self.initially_empty = False
        self.bad_vectors = False
        self.replica_layout = {0: (11, 22), 1: (22, 33), 2: (33, 11)}
        failover.COLLECTION = "vcd2105_failover_v1"

    def fake_request(self, base, path, *, method="GET", body=None, timeout=8):
        if self.stopped == base:
            raise urllib.error.URLError("peer stopped")
        if method in ("PUT", "POST") and path.endswith("/points?wait=true"):
            self.writes.append((base, path, method))
            return {"status": "ok", "result": {"status": "completed"}}
        if method == "PUT" and path.endswith("/" + failover.COLLECTION):
            self.writes.append((base, path, method, body, timeout))
            return {"status": "ok", "result": True}
        if path == "/readyz":
            return "all shards are ready"
        if path == "/cluster":
            return {"result": {"status": "enabled", "peer_id": self.peer_ids[self.ports.index(base)],
                               "peers": {str(i): {"uri": f"http://n{i}:6335"} for i in self.peer_ids},
                               "raft_info": {"leader": 11, "pending_operations": 0}}}
        if path.endswith("/exists"):
            return {"result": {"exists": self.collection_exists}}
        if path.endswith("/cluster"):
            who = self.peer_ids[self.ports.index(base)]
            return {"result": {"peer_id": who,
                               "local_shards": [{"shard_id": sid, "state": "Active"}
                                                for sid, replicas in self.replica_layout.items()
                                                if who in replicas],
                               "remote_shards": [{"peer_id": i, "shard_id": sid, "state": "Active"}
                                                 for sid, replicas in self.replica_layout.items()
                                                 for i in replicas if i != who],
                               "shard_transfers": []}}
        if path.endswith("/points/scroll"):
            if self.initially_empty and body["limit"] == 1:
                return {"result": {"points": [], "next_page_offset": None}}
            import math
            stored = []
            for p in self.points:
                p = dict(p)
                norm = math.sqrt(sum(x*x for x in p["vector"]))
                p["vector"] = [x/norm for x in p["vector"]]
                stored.append(p)
            return {"result": {"points": stored, "next_page_offset": None}}
        if path.endswith("/points/query"):
            case = next(c for c in self.cases if c["vector"] == body["query"] and
                        failover.query_conditions(c["filters"]) == body["filter"]["must"])
            ids = set(case["expected_ids"])
            return {"result": {"points": [{"payload": p["payload"]}
                                          for p in self.points if p["payload"]["source_id"] in ids]}}
        if path.endswith("/" + failover.COLLECTION):
            has_upsert = any(w[1].endswith("/points?wait=true") for w in self.writes)
            return {"result": {"status": "green",
                               "points_count": 0 if self.initially_empty and not has_upsert else 12,
                               "indexed_vectors_count": 0,
                               "config": {"params": {"vectors": {"size": 16 if self.bad_vectors else 8,
                                                                  "distance": "Cosine"},
                                                     "shard_number": 3,
                                                     "replication_factor": 2,
                                                     "write_consistency_factor": 2}}}}
        raise AssertionError(f"Unexpected request {method} {path}")

    def args(self, phase):
        from argparse import Namespace
        return Namespace(phase=phase, collection="vcd2105_failover_v1",
                         endpoints=",".join(self.ports), failed_endpoint=self.ports[1],
                         fixture_dir=ROOT / "datasets/synthetic-v1", timeout=5)

    def execute(self, phase, *, collection=None):
        args = self.args(phase)
        if collection:
            args.collection = collection
        with (patch.object(failover, "request", side_effect=self.fake_request),
              patch.object(failover.time, "sleep", return_value=None),
              contextlib.redirect_stdout(io.StringIO())):
            failover.run(args)

    def test_pinned_fixtures(self):
        self.assertEqual(len(self.points), 12)
        self.assertEqual(len(self.cases), 4)

    def test_setup_new_collection(self):
        self.execute("setup")
        self.assertEqual(len(self.writes), 2)
        create = self.writes[0]
        self.assertEqual(create[3]["shard_number"], 3)
        self.assertEqual(create[3]["replication_factor"], 2)
        self.assertEqual(create[4], 90)

    def test_no_existing_collection_mutation(self):
        self.collection_exists = True
        with self.assertRaisesRegex(failover.CheckFailed, "already exists"):
            self.execute("setup")
        self.assertEqual(self.writes, [])

    def test_seed_existing_empty_green_committed_collection(self):
        self.initially_empty = True
        self.collection_exists = True
        self.execute("seed-existing", collection="vcd2105_failover_v2")
        self.assertEqual(len(self.writes), 1)
        self.assertTrue(self.writes[0][1].endswith("/points?wait=true"))

    def test_seed_existing_refuses_nonempty_collection(self):
        self.collection_exists = True
        with self.assertRaisesRegex(failover.CheckFailed, "not empty"):
            self.execute("seed-existing", collection="vcd2105_failover_v2")
        self.assertEqual(self.writes, [])

    def test_seed_existing_refuses_absent_collection(self):
        self.initially_empty = True
        with self.assertRaisesRegex(failover.CheckFailed, "absent"):
            self.execute("seed-existing", collection="vcd2105_failover_v2")
        self.assertEqual(self.writes, [])

    def test_seed_existing_refuses_unexpected_vector_config(self):
        self.initially_empty = True
        self.collection_exists = True
        self.bad_vectors = True
        with self.assertRaisesRegex(failover.CheckFailed, "config mismatch"):
            self.execute("seed-existing", collection="vcd2105_failover_v2")
        self.assertEqual(self.writes, [])

    def test_seed_existing_refuses_original_v1(self):
        self.initially_empty = True
        with self.assertRaisesRegex(failover.CheckFailed, "preserved first-attempt"):
            self.execute("seed-existing")
        self.assertEqual(self.writes, [])

    def test_baseline(self):
        self.execute("baseline")
        self.assertEqual(self.writes, [])

    def test_degraded_when_peer_stopped(self):
        self.stopped = self.ports[1]
        self.execute("degraded")
        self.assertEqual(self.writes, [])

    def test_degraded_refuses_false_failure(self):
        with self.assertRaisesRegex(failover.CheckFailed, "remains reachable"):
            self.execute("degraded")

    def test_recovered(self):
        self.execute("recovered")

    def test_replica_shortfall(self):
        original = self.fake_request
        def wrong(base, path, **kwargs):
            r = original(base, path, **kwargs)
            if path.endswith("/collections/vcd2105_failover_v1/cluster"):
                r["result"]["remote_shards"] = [s for s in r["result"]["remote_shards"]
                                                 if s["shard_id"] != 1]
            return r
        with patch.object(failover, "request", side_effect=wrong):
            with self.assertRaisesRegex(failover.CheckFailed, "shard 1"):
                failover.replicated(self.ports[0], minimum=2,
                                    live_peer_ids=set(self.peer_ids))

    def test_degraded_excludes_stale_stopped_replica(self):
        # Qdrant may still describe an offline replica as Active in cluster metadata.
        self.stopped = self.ports[1]
        with (patch.object(failover, "request", side_effect=self.fake_request),
              contextlib.redirect_stdout(io.StringIO())):
            replicas = failover.replicated(self.ports[0], minimum=1,
                                          live_peer_ids={11, 33})
        self.assertEqual(replicas[0], {11})
        self.assertEqual(replicas[1], {33})

    def test_missing_shard_refused(self):
        original = self.fake_request
        def wrong(base, path, **kwargs):
            r = original(base, path, **kwargs)
            if path.endswith("/collections/vcd2105_failover_v1/cluster"):
                r["result"]["local_shards"] = [s for s in r["result"]["local_shards"]
                                               if s["shard_id"] != 2]
                r["result"]["remote_shards"] = [s for s in r["result"]["remote_shards"]
                                                if s["shard_id"] != 2]
            return r
        with patch.object(failover, "request", side_effect=wrong):
            with self.assertRaisesRegex(failover.CheckFailed, "shard 2"):
                failover.replicated(self.ports[0], minimum=1,
                                    live_peer_ids=set(self.peer_ids))

    def test_create_timeout_does_not_retry(self):
        original = self.fake_request
        calls = []
        def fail_create(base, path, **kwargs):
            if kwargs.get("method") == "PUT" and path.endswith("/vcd2105_failover_v1"):
                calls.append((base, path))
                raise TimeoutError("timed out")
            return original(base, path, **kwargs)
        with (patch.object(failover, "request", side_effect=fail_create),
              patch.object(failover.time, "sleep", return_value=None),
              contextlib.redirect_stdout(io.StringIO())):
            with self.assertRaisesRegex(failover.CheckFailed, "outcome is UNKNOWN"):
                failover.run(self.args("setup"))
        self.assertEqual(len(calls), 1)

    def test_wrong_filter_results(self):
        original = self.fake_request
        def wrong(base, path, **kwargs):
            r = original(base, path, **kwargs)
            if path.endswith("/points/query"):
                r["result"]["points"] = []
            return r
        with patch.object(failover, "request", side_effect=wrong):
            with self.assertRaisesRegex(failover.CheckFailed, "mismatch"):
                failover.verify_data(self.ports[0], self.points, self.cases, require_green=True)

    def test_insecure_remote_http_refused(self):
        with self.assertRaisesRegex(failover.CheckFailed, "loopback"):
            failover.validate_endpoint("http://example.com:6333")

    def test_embedded_credentials_refused(self):
        with self.assertRaisesRegex(failover.CheckFailed, "bare origin"):
            failover.validate_endpoint("https://user:pass@example.com:443")


if __name__ == "__main__":
    unittest.main(verbosity=2)
