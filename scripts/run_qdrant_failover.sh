#!/usr/bin/env bash
# VCD-2105 local Docker failover: does not touch the existing :6333 Qdrant.
# Start only a fresh vcd2105-failover Compose project. Never deletes volumes.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
COMPOSE="$ROOT/docker/compose.failover.yaml"
CHECK="$ROOT/scripts/test_qdrant_failover.py"
PROJECT=vcd2105-failover
COMPOSE_CMD=(docker compose -p "$PROJECT" -f "$COMPOSE")
STOPPED_Q2=0
REUSE=0
RESUME_COMMITTED_CREATE=0
COLLECTION=vcd2105_failover_v1

# A failed create can eventually commit even after the client times out.
# The explicit reuse mode starts a DIFFERENT collection on the preserved peers;
# it does not reset/delete the old collection, container or volume.
if [ "$#" -ne 0 ]; then
  if { [ "$#" -ne 3 ] && [ "$#" -ne 4 ]; } || \
     [ "$1" != --reuse-existing ] || [ "$2" != --collection ]; then
    echo 'Usage: run_qdrant_failover.sh [--reuse-existing --collection NEW_COLLECTION [--resume-committed-create]]' >&2
    exit 2
  fi
  if [ "$#" -eq 4 ]; then
    if [ "$4" != --resume-committed-create ]; then
      echo 'STOP: unsupported fourth argument.' >&2
      exit 2
    fi
    RESUME_COMMITTED_CREATE=1
  fi
  REUSE=1
  COLLECTION="$3"
  if ! [[ "$COLLECTION" =~ ^[a-z][a-z0-9_-]{1,60}$ ]] || \
     [ "$COLLECTION" = vcd2105_failover_v1 ]; then
    echo 'STOP: reuse requires a new, valid collection name (not the original v1).' >&2
    exit 2
  fi
fi

on_exit() {
  local code=$?
  trap - EXIT
  if [ "$STOPPED_Q2" = 1 ]; then
    printf '%s\n' 'Restoring q2 after interrupted failover test ...' >&2
    "${COMPOSE_CMD[@]}" start q2 >&2 || \
      printf '%s\n' 'WARNING: q2 restart failed; inspect the isolated project.' >&2
  fi
  if [ "$code" -ne 0 ]; then
    printf '%s\n' 'FAIL: test stopped; isolated project and volumes retained for inspection.' >&2
    printf '%s\n' "Inspect with: docker compose -p $PROJECT -f $COMPOSE ps" >&2
  fi
  exit "$code"
}
trap on_exit EXIT

command -v docker >/dev/null || { echo 'STOP: docker unavailable' >&2; exit 1; }
command -v python3 >/dev/null || { echo 'STOP: python3 unavailable' >&2; exit 1; }
command -v curl >/dev/null || { echo 'STOP: curl unavailable' >&2; exit 1; }
docker info >/dev/null || { echo 'STOP: Docker daemon unavailable' >&2; exit 1; }
docker compose version >/dev/null || { echo 'STOP: Docker Compose v2 unavailable' >&2; exit 1; }
"${COMPOSE_CMD[@]}" config --quiet

if [ "$REUSE" = 1 ]; then
  echo '== 1: verify preserved three-peer project is healthy (read-only) =='
  services="$("${COMPOSE_CMD[@]}" ps --all --services | sort)"
  running="$("${COMPOSE_CMD[@]}" ps --status running --services | sort)"
  expected="$(printf '%s\n' q1 q2 q3)"
  if [ "$services" != "$expected" ] || [ "$running" != "$expected" ]; then
    echo 'STOP: expected exactly three running q1/q2/q3 containers in the preserved project.' >&2
    exit 1
  fi
  for port in 6343 6344 6345; do
    if ! curl -fsS --max-time 5 "http://127.0.0.1:$port/readyz" 2>/dev/null | grep -qi ready; then
      echo "STOP: peer on $port is not ready; no writes or stops performed." >&2
      exit 1
    fi
  done
  echo 'PASS preserved peers ready; existing collection and volumes untouched'
else
  if [ -n "$("${COMPOSE_CMD[@]}" ps --all -q)" ]; then
    echo 'STOP: existing failover project found; use explicit --reuse-existing with a NEW collection.' >&2
    exit 1
  fi

  echo '== 1: start isolated seed node =='
  "${COMPOSE_CMD[@]}" up -d q1
  READY=0
  for _ in $(seq 1 45); do
    if curl -fsS --max-time 2 http://127.0.0.1:6343/readyz 2>/dev/null | grep -qi ready; then
      READY=1
      break
    fi
    sleep 2
  done
  if [ "$READY" -ne 1 ]; then
    echo 'STOP: q1 did not become ready in 90 seconds' >&2
    exit 1
  fi

  echo '== 2: add two peers =='
  "${COMPOSE_CMD[@]}" up -d q2 q3
fi

if [ "$RESUME_COMMITTED_CREATE" = 1 ]; then
  echo '== 2: verify an existing committed-but-empty collection, then seed 12 points =='
  python3 "$CHECK" --phase seed-existing --collection "$COLLECTION"
else
  echo '== 2: create a NEW replicated collection, load 12 points =='
  python3 "$CHECK" --phase setup --collection "$COLLECTION"
fi

echo '== 3: three-node baseline validation =='
python3 "$CHECK" --phase baseline --collection "$COLLECTION"

echo '== 4: stop ONLY q2; verify remaining peer replicas and filtered queries =='
"${COMPOSE_CMD[@]}" stop -t 15 q2
STOPPED_Q2=1
python3 "$CHECK" --phase degraded --collection "$COLLECTION"

echo '== 5: restart q2; verify replica recovery and all data on all three peers =='
"${COMPOSE_CMD[@]}" start q2
STOPPED_Q2=0
python3 "$CHECK" --phase recovered --collection "$COLLECTION"

echo 'SUMMARY: LOCAL THREE-NODE FAILOVER PASS; no cloud resources used.'
echo 'Original vcd2105-qdrant container / 127.0.0.1:6333 not touched.'
echo 'Isolated cluster and volumes remain available for inspection.'
