# VCD-2105 — three-peer Qdrant failover experiment (prepared, NOT YET HOST-TESTED)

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
3. Checks all three Raft peers have joined before creating anything.
4. Refuses to overwrite an existing `vcd2105_failover_v1` collection. Creates
   that new collection with one shard, replication factor 3 and write
   consistency factor 2; uploads the canonical 12-point fixture.
5. Verifies three active replicas, all 12 canonical IDs, exact payloads,
   normalized vectors, and all four filtering results from **each peer**.
6. Stops only the q2 container, confirms its endpoint is unreachable, and
   verifies two surviving active replicas and the exact data from q1 and q3.
7. Restarts q2 using its preserved volume, then verifies three replicas and
   all canonical data and filters across all three peers again.

The script never calls `docker compose down -v`, removes a volume, deletes
an account/cluster, contacts a cloud service, or touches the original Qdrant
container and snapshot. On failure it exits nonzero and tries to restart q2,
leaving the isolated environment and its data for inspection.

**This file records preparation only. Do not mark failover PASS based on its
offline unit tests.** Actual evidence requires the full Docker run output.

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

The `setup` phase is the **only mutating phase**. It refuses to create its
collection unless the target name is absent on all three peers. Do not run
`setup` against a production collection. `baseline`, `degraded` and
`recovered` are read-only. For non-loopback endpoints the script requires
HTTPS and can read `QDRANT_API_KEY` from the process environment if an API key
is configured. TLS certificates are verified by Python's default trust store.
The above VKE commands are illustrative; VKE deployment, pod access,
authentication, network policies, failover actions and real run evidence
remain unimplemented/not verified here.

## Acceptance and evidence classification

- **Offline checks:** unit tests and code/Compose validation only.
- **LOCAL PASS:** three real local peers and 3 replicas, data correctness,
  q2 confirmed stopped, q1/q3 still answer, q2 recovers with 12/12 and 4/4.
- **VKE PASS:** separate later run of the same checks against actual Vultr
  Kubernetes peers, including network/security prerequisites. Local PASS
  cannot be relabelled as VKE PASS.

References:

- https://qdrant.tech/documentation/scaling/distributed_deployment/
- https://qdrant.tech/documentation/scaling/resilience/
