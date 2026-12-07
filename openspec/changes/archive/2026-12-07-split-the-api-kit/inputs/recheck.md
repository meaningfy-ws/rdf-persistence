<!-- SECONDARY INPUT: preserved, never groomed. -->

# Re-check of B6's findings on develop (532a41fe7, 2026-12-04)

The review was pinned at `1431881bb`. Since then, of the API's hand-written modules only
`api/services/documents.py` changed (304cf4279, 4cb5ff1f1; its ceiling raised by cda28ec2d) and
`api/services/part_types.py` is new (44 lines). `kit.py`, `router.py`, `openapi.py`, `service.py`
and `prefix_routes.py` are unchanged. Read by the planner and two read-only helpers (P-0054).

| Finding | State | Evidence today | Note |
|---|---|---|---|
| F-P5-001 | open | `router.py:1134-1172` `build_router` | no route for comments, threads, assignments, file content, tenant dump or restore |
| F-P1B-006 | open | `kit.py:614` sweep, `:643` dump, `:660` restore, `:702` `remove_with_files`, `:967-1002` application data; `collaboration.py:197-290` | each reachable only as a kit or library call |
| F-P0-002, F-P1B-027 | changed (grew) | `wc -l`: 7,298 hand lines; `router.py` 1,172, `kit.py` 1,002, `openapi.py` 980, `documents.py` 976 | was 7,227; documents.py +27 |
| F-P1B-001 | open | `kit.py:159-1002`; `__init__` `:170-338` sets 32 public attributes; 30 methods | composition root and façade in one class |
| F-P1B-002 | open | `documents.py:102-885`, 57 methods | parse, settle, plain bodies, render, summaries, validate in one class |
| F-P1B-003 | open (count corrected) | `service.py:52-76` 23 keywords; `kit.py:170-192` repeats 21 | every one but `bus` and `declined_moves` |
| F-P1B-008 | changed (slightly) | `persistence.services` 39 imports, `collaboration.services` 20, `schema.services` 19, `access.services` 17 | `schema.services` 17 → 19 |
| F-P1B-009 | open | `prefix_routes.py:31-45` nine private `openapi` names; `:131-132` local import of `router.read_model` | also `module-size-and-layers` tasks.md:202-210 (todo naming this split) |
| F-P1B-011 | open | `router.py:930-939` transactions gate `read` on the tenant; `:961`, `:975` the move gates `read` | the real check is inside |
| F-P1B-012 | open (info) | `core/domain/media.py:15`; `router.py:519` | writes take JSON and JSON-LD only |
| F-P1B-025 | open (info) | `router.py:3-4`; `service.py:239` | routes built once at install |
| F-P1B-026 | open | `router.py:658-660`; `TenantCreate` (`generated/rp_api_entrypoints.py:181-184`) holds `root`, `label` | no store over HTTP |
| F-P7-012 | open | `rdf_persistence/__init__.py:251` `_LAZY_MODULES`, `:346` `__all__`; `tests/unit/package/test_public_api.py:11` `INDEXED_NAMES` | `public-surface.json` predates the review |
| F-P7-016 | open | `.test_durations`: `tests/unit/api` 1,571.7 s of 2,828.7 s (55.6 %); 100 test files, about 80 take `service`/`client`/`scene` (`tests/unit/api/conftest.py:21-47`) | B3 DEC-6 changes that fixture; the port half is Q-B6-7 here |
| F-P2-018 | decided | `problems.py:53`, `:65-67`, `:113` answer 422 | owner kept 422 (`record-rules-and-decisions` DEC-3, answering Q-04): nothing left for B6 |
| F-P4-011 | fixed before the review's pin | `negotiation.py:22-23`, `:139` `etag_of`, `:209` `matched_version`; `router.py:6` (428 without `If-Match`) | ETag and If-Match already served; new writes reuse them |
| F-P4-012 | open (info) | `openapi.py` hand-built over the generated components | no Hydra; OpenAPI stays the contract |
| F-P4-016 | partly met | `documents.py:230-236`, `:812-816` reads framed by generated frames | new routes' bodies use the generated frames |
| F-P1A-027 | open (info) | no `mcp`, `llm`, `graphql` under `rdf_persistence` | B8, B9 own those surfaces |

## Facts that shape the PLAN

- **Routes are built at run time from the schema**, not generated: `build_router` walks
  `kit.documents.aggregates` (`router.py:1134-1171`). `make generate` writes the models, frames,
  `shapes.ttl` and `openapi-components.json`; `install_openapi` (`openapi.py:940-978`) adds the
  generated components to FastAPI's document; `component_roots` (`:794-826`) picks the listed ones.
- **Contracts already generated, unused by any route:** `PostComment`, `PostReply`
  (`model/rp_discussion.yaml:23`, `:48`), `Assignment` (`model/rp_workflow.yaml:109`), their frames
  in `api/entrypoints/generated/`. `Comment` is `rp_writes: toolkit` and the spec forbids it on a
  generic aggregate route (`rp-discussion` "A thread shows only what the caller's roles may see").
- **No upload anywhere:** the `FileStore` port (`files/services/files.py:12`) has `put`, `get`,
  `delete`, `list_blobs`; a class with the `StoredFile` mixin is service-written, so it has no
  create, replace or delete route (`router.py:1102-1103`, `schema_structure.py:336`). No
  `python-multipart` in `pyproject.toml`.
- **Size guard:** `tests/unit/tooling/test_module_size.py:18-26` ceilings for the four modules;
  g3 fails on a stale entry. After this re-check, #740 changed `documents.py`'s rendering (+3
  lines, ceiling 979; reported by the coordinator, not re-read here); `service.py` sits exactly at
  its ceiling, 315.
- **B10:** `generator-boundary` stage 1 lists the library modules the generator may import,
  `api/services/documents.py` among them (the coordinator, from the B10 planner).
- **Public names pinned to their modules:** `ServiceKit` in `kit.py`, `limited_body` in
  `router.py`, `install_service` in `service.py` (`rdf_persistence/__init__.py:290-292`;
  `test_public_surface.py` checks `__module__`).
- **Loggers pinned:** `rdf_persistence.api.entrypoints.kit` by `tests/unit/api/test_receive.py:38`
  and `tests/feature/test_observability.py:38`, `:454`.
- **Tests reaching private members:** `kit.documents._max_nodes`
  (`test_toolkit_wiring_adversarial.py:46`), `kit.documents._iris` (`test_iri_policy_wiring.py:85`),
  `documents._unknown` (`tests/unit/persistence/test_jsonld_threads.py:72`), `documents._check`
  (`test_shacl.py:111`; `tests/unit/package/sparql_threads.py:74` calls `Documents._check` on a
  namespace holding only `shapes`), patches of `Documents._plain_document`, `Documents._triples`
  (`test_router_hardening.py:140-144`), of `"…api.entrypoints.kit.tenant_dump.restore"`
  (`test_toolkit_wiring_adversarial.py:86-87`), of `openapi.served_folders`
  (`tests/unit/package/test_technical_split.py:207`). No test reaches `kit._*`, `DocumentApi._*` or
  `TenantApi._*`; 79 files read the kit's public attributes.
- **Overlaps:** `module-size-and-layers` (its stage 3 edits `kit.py:68`; its todo at tasks.md:202-210
  hands the `prefix_routes` fixes to this split); `class-hierarchy-parts` stage 2 (2.2 edits
  `Documents._settle`); `enforcement-in-the-core` stage 1 (1.5 moves SHACL out of `documents.py`)
  and stage 2 (2.4 rewires `kit.py`, `router.py`, `catalogue_routes.py`, `sse.py`).
