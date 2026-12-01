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
        failover.COLLECTION = "vcd2105_failover_v1"

    def fake_request(self, base, path, *, method="GET", body=None, timeout=8):
        if self.stopped == base:
            raise urllib.error.URLError("peer stopped")
        if method in ("PUT", "POST") and path.endswith("/points?wait=true"):
            self.writes.append((base, path, method))
            return {"status": "ok", "result": {"status": "completed"}}
        if method == "PUT" and path.endswith("/vcd2105_failover_v1"):
            self.writes.append((base, path, method))
            return {"status": "ok", "result": True}
        if path == "/readyz":
            return "all shards are ready"
        if path == "/cluster":
            return {"result": {"status": "enabled", "peer_id": self.peer_ids[self.ports.index(base)],
                               "peers": {str(i): {"uri": f"http://n{i}:6335"} for i in self.peer_ids}}}
        if path.endswith("/exists"):
            return {"result": {"exists": self.collection_exists}}
        if path.endswith("/cluster"):
            who = self.peer_ids[self.ports.index(base)]
            active = [i for i in self.peer_ids if self.ports[self.peer_ids.index(i)] != self.stopped]
            return {"result": {"peer_id": who,
                               "local_shards": [{"shard_id": 0, "state": "Active"}],
                               "remote_shards": [{"peer_id": i, "shard_id": 0, "state": "Active"}
                                                 for i in active if i != who]}}
        if path.endswith("/points/scroll"):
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
        if path.endswith("/vcd2105_failover_v1"):
            return {"result": {"status": "green", "points_count": 12,
                               "config": {"params": {"vectors": {"size": 8, "distance": "Cosine"}}}}}
        raise AssertionError(f"Unexpected request {method} {path}")

    def args(self, phase):
        from argparse import Namespace
        return Namespace(phase=phase, collection="vcd2105_failover_v1",
                         endpoints=",".join(self.ports), failed_endpoint=self.ports[1],
                         fixture_dir=ROOT / "datasets/synthetic-v1", timeout=5)

    def execute(self, phase):
        with (patch.object(failover, "request", side_effect=self.fake_request),
              contextlib.redirect_stdout(io.StringIO())):
            failover.run(self.args(phase))

    def test_pinned_fixtures(self):
        self.assertEqual(len(self.points), 12)
        self.assertEqual(len(self.cases), 4)

    def test_setup_new_collection(self):
        self.execute("setup")
        self.assertEqual(len(self.writes), 2)

    def test_no_existing_collection_mutation(self):
        self.collection_exists = True
        with self.assertRaisesRegex(failover.CheckFailed, "already exists"):
            self.execute("setup")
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
            if path.endswith("/cluster"):
                r["result"]["remote_shards"] = []
            return r
        with patch.object(failover, "request", side_effect=wrong):
            with self.assertRaisesRegex(failover.CheckFailed, "Only 1 active"):
                failover.replicated(self.ports[0], minimum=3)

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
