# VCD-2105 — Local Qdrant collection snapshot/restore evidence (2026-12-01)

**Observed result: PASS — verified snapshot downloaded and restored into a separate collection; both source and restored collections passed the pinned read-only acceptance checker.**

**Provenance:** Founder-supplied Ubuntu WSL terminal output, inspected and recorded on 2026-12-01. The assistant did not execute against the Founder's localhost and this is not hosted CI evidence. The preceding [local ingestion and query evidence](2026-12-01-local-qdrant-fixture.md) documents the source collection.

## Environment and source

- Docker Engine: `29.1.3`.
- Qdrant image: `qdrant/qdrant:v1.20.2`, pulled manifest digest `sha256:d277592721d2e3b73f9b797b53cf05e6a5bb2134f6d13fdbda4ca51782afbcac`.
- REST endpoint: `127.0.0.1:6333` (bound to loopback).
- Original collection: `vcd2105_synthetic_v1`.
- Restore target: `vcd2105_restored_v1` (verified absent before restore).
- Both collections: 8 dimensions, Cosine, 12 points, status `green`.
- Canonical fixture: `datasets/synthetic-v1/`.

## Snapshot creation and host-side backup integrity

The Founder first verified that the original collection was `green` and had 12 points. The collection-level snapshot endpoint `POST /collections/vcd2105_synthetic_v1/snapshots?wait=true` then returned:

| Property | Observed value |
| --- | --- |
| Result status | `ok` |
| Snapshot name | `vcd2105_synthetic_v1-5905948876194611-2026-12-01-15-29-53-0.snapshot` |
| Creation time as returned by API | `2026-12-01T15:29:55` |
| Size | `80384` bytes |
| SHA-256 checksum | `b491f96a2a14f344e100c7d4c843b48441884781102f0bf285254a6681ae1300` |

The Founder downloaded this binary via `GET /collections/vcd2105_synthetic_v1/snapshots/{snapshot_name}` to an Ubuntu WSL temporary file, checked the exact file size and `sha256sum -c`, then preserved the verified file at:

`/home/superadmin/vultr-qdrant-snapshots/vcd2105_synthetic_v1-5905948876194611-2026-12-01-15-29-53-0.snapshot`

Observed readback:

```text
PASS: snapshot size 80384 bytes
.../.download-X4DFBb: OK
PASS: verified snapshot saved
```

The saved copy is outside the Qdrant container; it is still local to the same workstation, **not** an offsite backup.

## Restore into an unused target

1. The saved file passed SHA-256 verification again.
2. `GET /collections/vcd2105_restored_v1/exists` reported false.
3. The Founder uploaded the verified file through:
   `POST /collections/vcd2105_restored_v1/snapshots/upload?wait=true&priority=snapshot&checksum=b491f96a2a14f344e100c7d4c843b48441884781102f0bf285254a6681ae1300`.
4. API response was `status=ok` with `result=true`.
5. The restored collection was `green` with `points_count=12`.

Observed readback:

```text
PASS: restore target does not exist
PASS: snapshot recovery completed
PASS: restored collection green, 12 points
```

The original collection was not deleted or overwritten.

## Post-restore verification: original AND restored collection

The Founder ran the **same** pinned read-only script from commit `7ae40d4178cb9c0826b5f8c4dbcccdeee93d6607`, `scripts/test_qdrant_local.py`, with `--github-fixtures` and each collection name. Both runs verified the pinned fixture checksums, readiness, collection configuration, all 12 point IDs/payloads/Cosine-normalized vectors and all four query source-ID sets.

| Check | Original `vcd2105_synthetic_v1` | Restored `vcd2105_restored_v1` |
| --- | --- | --- |
| Fixture SHA-256: points and queries | PASS | PASS |
| Collection `green`, 8D Cosine, 12 points | PASS | PASS |
| All 12 point IDs, payloads, stored vectors | PASS | PASS |
| `all_operations` | PASS | PASS |
| `public_security` | PASS | PASS |
| `recent_public_analytics` | PASS | PASS |
| `empty_filter` | PASS | PASS |
| Final line | `4/4 query PASS; 12/12 stored points PASS` | `4/4 query PASS; 12/12 stored points PASS` |

**Disposition: LOCAL SNAPSHOT/RESTORE/INTEGRITY — PASS.**

## Scope, limitations and preservation

- This proves restoration of the **synthetic 12-point collection** from a verified downloaded snapshot into a second collection on the same running, single-node Qdrant v1.20.2 instance.
- It does **not** prove cross-machine recovery, recovery after daemon crash, power loss or disk loss, retention policies, distributed replication, failover, performance, encryption or production security.
- The local saved snapshot was not uploaded to Vultr or Google, and no cloud resources were purchased for this test.
- It does **not** establish a real Google Vertex AI export, Google↔Qdrant search equivalence, or a completed migration.
- Preserve the original collection, restored collection, named Docker storage volume and verified snapshot for further testing; this procedure executed no deletion or cleanup.

## Official API references

- [Qdrant collection snapshots](https://qdrant.tech/documentation/snapshots/)
- [Download a collection snapshot](https://api.qdrant.tech/api-reference/snapshots/get-snapshot)
- [Recover from an uploaded collection snapshot](https://api.qdrant.tech/api-reference/snapshots/recover-from-uploaded-snapshot)
