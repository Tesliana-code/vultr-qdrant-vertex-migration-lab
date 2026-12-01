# VCD-2105 — three-peer Qdrant failover experiment (LOCAL PASS, VKE PENDING)

This experiment is separate from the already-verified single-node Docker container
`vcd2105-qdrant` (`127.0.0.1:6333`) and the saved snapshot. Its purpose is
to test self-hosted distributed Qdrant membership, replicated reads during a
single **process/container** outage, and recovery of the same persistent peer.
It is not an AZ outage, LB failover, permanent lost-node replacement, disaster
recovery or proof of the later Vultr Kubernetes installation.

## Local WSL prerequisites

- Docker Engine and Docker Compose v2, running in WSL.
- Python 3 standard library and curl.
- No services bound on local loopback ports `6343`, `6344`, `6345`.
- A checkout of the canonical `vultr-qdrant-vertex-migration-lab` repository.
- Docker image `qdrant/qdrant:v1.20.2` (pinned to the digest already verified
  in the original VCD-2105 local experiment).

From the **repository root**:

```bash
python3 -m unittest discover -s tests -p 'test_qdrant_failover_offline.py' -v
bash scripts/run_qdrant_failover.sh
```

The driver:

1. Refuses to run if a `vcd2105-failover` Compose project already exists.
2. Starts three isolated Qdrant v1.20.2 services with three **separate** named
   data volumes. Only REST ports `127.0.0.1:6343..6345` are published; the
   inter-peer `6335` port is **not** published to the host.
3. Waits for three consistent Raft memberships, one leader, zero pending
   operations, all peers ready, and three consecutive stable checks before
   creating anything.
4. Refuses to overwrite an existing `vcd2105_failover_v1` collection. Creates
   that new collection with **three logical shards**, replication factor **2**
   (six physical shard replicas) and write consistency factor 2; uploads the
   canonical 12-point fixture. A collection create request has a 90-second
   client deadline and **is never retried automatically**, because a timeout
   does not prove the server rejected it.
5. Verifies **both replicas on every shard**, all 12 canonical IDs, exact payloads,
   normalized vectors, and all four filtering results from **each peer**.
6. Stops only the q2 container, confirms its endpoint is unreachable, and
   verifies at least one **live** replica per shard (excluding stale metadata
   for the stopped peer), and the exact data from q1 and q3.
7. Restarts q2 using its preserved volume, then verifies two replicas per
   shard and all canonical data and filters across all three peers again.

The script never calls `docker compose down -v`, removes a volume, deletes
an account/cluster, contacts a cloud service, or touches the original Qdrant
container and snapshot. On failure it exits nonzero and tries to restart q2,
leaving the isolated environment and its data for inspection.

**2026-12-01 first local run: FAIL, not a failover result.** The old script
used an 8-second HTTP deadline for collection creation; Qdrant returned HTTP
200 after 23.6 seconds, so the client timed out and did not upload any points.
All three peers subsequently reported the collection existed, but q2/q3 stayed
HTTP 503 on readiness and the logs reported an unexpected replica state.
We preserve this partial result for read-only inspection. The fixed script
also checks all logical shards, not just shard 0, and uses the recommended
three-shard layout. **Do not rerun the driver against the existing Compose
project, delete its collection/volumes, or claim LOCAL PASS.** The later
read-only collection audit found **all three peers green, three Active
replicas, zero points and zero transfers**. Thus the first attempt did not
upload any vectors and there is no reason to destroy its evidence.

**Second local run:** `vcd2105_failover_v2` creation returned HTTP 500 after
Qdrant's internal ten-second consensus deadline. Its response was NOT evidence
that the collection failed to commit. The following read-only audit confirmed
on q1/q2/q3: collection green, exactly three logical shards, exactly two Active
replicas for each shard on distinct peers, zero transfers, zero points, Raft
term 8 / commit 26 / pending operations 0, common leader. **No upsert was
attempted.** The error is a collection-creation response/consensus timeout;
the reason it took longer than the internal deadline is not established.

The reviewed continuation is to keep the existing three containers and both
collections as they were at that checkpoint, and explicitly seed only the independently verified
`vcd2105_failover_v2`. This avoids another CREATE and preserves the evidence:

```bash
git pull --ff-only
python3 -m unittest discover -s tests -p 'test_qdrant_failover_offline.py' -v
bash scripts/run_qdrant_failover.sh --reuse-existing --collection vcd2105_failover_v2 --resume-committed-create
```

`--reuse-existing` refuses any project without exactly three running
q1/q2/q3 services or where a peer's readiness check fails. Its default path
requires a fresh collection name. `--resume-committed-create` uses the
**separate, explicit `seed-existing` mode**, which refuses the preserved v1
collection, requires v2 to exist on all peers, checks stable Raft consensus,
exact expected collection configuration, green state, all three shards with
two Active replicas each, zero transfers, zero points on all peers, and an
empty scroll read. It rechecks emptiness immediately before performing the
sole upsert of the pinned 12 synthetic points. It refuses to write if any
condition changes. It never calls CREATE, DELETE or a container restart
until after 12/12 data and 4/4 query baseline acceptance. If any check
fails, stop and inspect the output without deleting volumes. Only mark
LOCAL PASS after real baseline, q2-stop, degraded and recovered phases all
pass. The original `:6333` Qdrant and its saved snapshot are independent.

**Final local run, 2026-12-01: PASS.** The founder ran the exact pinned recovery
command on WSL at commit `388556cbc2d23d7222001e387581e9804a7ae850`:

- Offline unit tests: **19/19 PASS**.
- Guarded `seed-existing`: verified the committed v2 collection was green and
  empty with three shards and two Active replicas per shard, then uploaded
  exactly 12 pinned synthetic points. All **three** peer endpoints passed
  **12/12 vectors and 4/4 filtered queries**.
- Three-node baseline: **PASS** on all three endpoints.
- Real q2 container stop: confirmed port `6344` unreachable; surviving q1
  (`6343`) and q3 (`6345`) each passed **12/12 + 4/4** in degraded mode.
- Real q2 container restart with its preserved volume: **PASS**; recovered
  validation on all three endpoints passed **12/12 + 4/4**. The checker
  verified at least two live Active replicas per shard again.
- End marker: `SUMMARY: LOCAL THREE-NODE FAILOVER PASS; no cloud resources used.`

This constitutes **local container/process failure and recovery evidence only**.
It does not validate Vultr/VKE deployment, physical host/AZ failure,
permanent-node replacement, load-balancer routing, latency/SLOs or security
controls for a remotely exposed cluster. See
[`evidence/local-failover-20261201.md`](evidence/local-failover-20261201.md)
for the concise accepted console evidence.

## After the run

To inspect without modifying anything:

```bash
docker compose -p vcd2105-failover -f docker/compose.failover.yaml ps
curl -fsS http://127.0.0.1:6343/cluster | python3 -m json.tool
curl -fsS http://127.0.0.1:6343/collections/vcd2105_failover_v1/cluster | python3 -m json.tool
```

Keep the three data volumes until the evidence has been saved. If the lab
must be stopped, `docker compose -p vcd2105-failover -f
docker/compose.failover.yaml down` removes its containers/network but keeps
the volumes for future inspection. There is intentionally no automatic
data-deleting cleanup command.

## Reusing the checks on Vultr / another environment

`scripts/test_qdrant_failover.py` is standard-library only and does not use
Docker. Supply three **direct** node endpoints (HTTPS unless loopback), a fresh
collection name and the same pinned local fixtures. For example, with three
separate `kubectl port-forward` sessions to three different VKE pods on
localhost ports `6343`, `6344`, `6345`:

```bash
python3 scripts/test_qdrant_failover.py --phase setup
python3 scripts/test_qdrant_failover.py --phase baseline
# Independently stop/isolate the SECOND pod, then check without writing:
python3 scripts/test_qdrant_failover.py --phase degraded
# Restart/recover the SECOND pod, then check without writing:
python3 scripts/test_qdrant_failover.py --phase recovered
```

The `setup` phase creates and seeds an **absent** collection; the optional
`seed-existing` phase performs a guarded, one-time upsert into an independently
verified green, empty collection after a committed CREATE timeout. These are
the **only mutating checker phases**. Do not run either against a production
collection. `baseline`, `degraded` and
`recovered` are read-only. For non-loopback endpoints the script requires
HTTPS and can read `QDRANT_API_KEY` from the process environment if an API key
is configured. TLS certificates are verified by Python's default trust store.
The above VKE commands are illustrative; VKE deployment, pod access,
authentication, network policies, failover actions and real run evidence
remain unimplemented/not verified here.

## Acceptance and evidence classification

- **Offline checks:** unit tests and code/Compose validation only.
- **LOCAL PASS (2026-12-01):** three real local peers and two replicas of each
  of three shards; q2 confirmed stopped, q1/q3 continued answering, q2 recovered
  with 12/12 and 4/4 on all three nodes.
- **VKE PASS:** separate later run of the same checks against actual Vultr
  Kubernetes peers, including network/security prerequisites. Local PASS
  cannot be relabelled as VKE PASS.

References:

- https://qdrant.tech/documentation/scaling/distributed_deployment/
- https://qdrant.tech/documentation/scaling/resilience/
