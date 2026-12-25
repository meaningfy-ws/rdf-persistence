<!-- Parents: openspec/specs/rp-aggregate-store ("A store exports and imports a whole database as
     N-Quads"); openspec/specs/rp-tenancy (dump and restore); issue #1051. Seeds: inputs/seed.md,
     which points to the inputs of `second-store`. History: evidence/decisions-log.md. -->

# EPIC: A tenant's dump and restore stream their quads

**Parked:** 2026-12-22. Resumes when the owner schedules #1051 (owner, 2026-12-22).

**Golden-thread parent:** capabilities `rp-aggregate-store` and `rp-tenancy`, and issue #1051
(stream the quads of a tenant dump and restore).

**Starts after:** `second-store` archived (it adds an adapter that this EPIC then edits).

**Kind:** development

## Appetite

**MEDIUM** (planner's estimate; set again when the PLAN is re-derived). The port's two
whole-database members, their adapters and the fake, and the dump and the restore of a tenant.

## Why

The `Store` port moves a whole database as one `bytes` value, and a restore parses, checks and
rewrites the tenant as one in-memory rdflib `Dataset` (`tenant_dump.py:110, 233`,
`tenant_restore.py:100-122`). A tenant's dump and restore therefore need memory in proportion to
the tenant (#1051).

## Kind

`development`: it changes the port's whole-database members, their adapters and a tenant's dump and restore so they stream.

## Solution outline

A whole database moves through the port as a stream of N-Quads chunks: a dump spools the store's
export to a temporary file and adds it to the archive from there; a restore of a dump at the
service's running versions reads the archive's quads twice from a temporary file, checks them in
the first pass holding only small graphs, and streams them to the new database in one request in
the second.

```python
async for chunk in store.export_quad_stream(name): ...   # N-Quads, one chunk at a time
await store.import_quad_stream(name, chunks)             # one request
```

**Success measure.** Inputs: the unit tests of the dump and the restore on the testkit's fake, and
the conformance suite on every adapter. Baseline: the dump holds the whole export as `bytes` and
the restore one whole `Dataset`. Target: a dump and a restore at the running versions pass the
tenant's quads through the port in more than one chunk, and the restore never builds the tenant's
whole `Dataset`; every other outcome of a dump and a restore is as today. Not allowed as a way to
reach it: collecting a stream whole in the library outside the older-version path (DEC-3);
changing an expected outcome of a dump or a restore.

**Demo.** The owner reads one unit test in which a restore imports a tenant in several chunks
while the whole-`Dataset` reader is made to fail if called, and runs it.

## Key decisions

Carried from `second-store` as it was gated on 2026-12-22 (its old ids in brackets).

- **DEC-1** Stream end to end (old DEC-12; owner, 2026-12-22, option b). The port exports a
  database as an async iterator of N-Quads chunks and imports one from an async iterable of
  chunks, in one request each; the dump and the restore stream through temporary files. Not: the
  port alone (no memory gain).
- **DEC-2** `export_quad_stream` and `import_quad_stream` replace `export_quads` and
  `import_quads`; `Tenancy.restore` takes only a source of batches (old closing round, OQ-5 (a)).
  Both are breaking.
- **DEC-3** A dump at an older schema version keeps the in-memory path; a dump at the running
  version streams (old closing round, OQ-1 (a)).
- **DEC-4** Every adapter present when this EPIC starts is moved to the streamed members here,
  the Oxigraph adapter of `second-store` included.

## Rabbit-holes

- **Blank nodes in a stream.** A blank node label is scoped to one document. A stream cut into
  chunks or parsed in batches must keep one node one node: one import request per database, and
  one label scope across the batches of a parse.
- **Temporary disk.** A dump and a restore need free space about the size of the tenant's N-Quads;
  where `/tmp` is memory the gain is lost unless `TMPDIR` points at disk.

## No-gos

- A new store product.
- Streaming the blobs of a dump (each is already read and written one at a time).
- Changing the archive's format.
- Any consumer term, model or code.

---

## What Changes

- `rdf_persistence/persistence/services/store.py`: `export_quad_stream` and `import_quad_stream`
  replace `export_quads` and `import_quads`.
- `rdf_persistence/persistence/adapters/`: the streamed requests in every adapter.
- `rdf_persistence/tenancy/services/tenant_dump.py`, `tenant_restore.py`, `tenant_archive.py`,
  `tenant_move.py`: the dump and the restore stream through temporary files.
- `rdf_persistence/testkit/`: the fake streams; the suite checks blank nodes across chunks; read
  and write helpers for tests.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-aggregate-store`: the streamed N-Quads export and import (MODIFIED).
- `rp-tenancy`: dump and restore stream (ADDED requirement; "Dump and restore keep the service
  answering" MODIFIED for the temporary files).

## Impact

- **BREAKING** for a consumer's own `Store` and for a caller of `export_quads` or `import_quads`:
  the two members are replaced.
- **BREAKING** for a caller of `Tenancy.restore` that passes a `Dataset`.
- A dump and a restore need free space in the temporary directory, about the size of the tenant's
  N-Quads.
