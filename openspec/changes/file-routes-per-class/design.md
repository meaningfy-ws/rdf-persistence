> Derives from: EPIC `file-routes-per-class` (proposal.md), DEC-1 to DEC-6
> ([proposal.md#key-decisions](proposal.md#key-decisions)); issues #980, #753, #947, #948
> (`inputs/issues/`). The PLAN's own decisions are D-1 to D-15 below.

## Context

Anchors on `develop` 875155c58; paths under `rdf_persistence/` unless named.

| Anchor | Found |
|---|---|
| `api/entrypoints/file_routes.py:add_file_routes` (`:183`) | mounts upload, content, replace, delete per `StoredFile` class unless `FAMILY in declined` (`:200`) |
| `file_routes.py:FileApi._multipart` (`:80`), `kit_files.py:KitFiles._uploads` (`:38`) | the two readers of `file_limit(settings)` |
| `file_routes.py:FileApi.replace` (`:126`) | `_require_stored` (a session), `matched_version(..., _version_of(...))` (`:138`, a session when `If-Match` is `*` or a list), then `kit.upload(replacing=)` |
| `api/entrypoints/aggregate_routes.py:add_aggregate_routes` (`:162-179`) | a file class gets no generic create, replace, delete; no `PATCH` exists in the toolkit |
| `api/entrypoints/route_assembly.py:build_router` (`:154`) | `declined_moves` checked, `ValueError` naming the first unknown (`:173`): D-3's pattern; `_decline_hint` (`:236`); `lift_fixed_routes` uses `routes.index` (`:273`, equality) |
| `api/entrypoints/service.py` | 300 lines, not in `CEILINGS` |
| `api/services/file_upload.py:FileUpload.upload` (`:78`) | parse in a thread, `files.put`, `_write`; `except Exception` deletes the blob, so a `CancelledError` leaves it; a replace opens two sessions here (`_stored_class` `:228`, `_write` `:171`) |
| `api/services/multipart_upload.py:parse_multipart` (`:62`) | stdlib `email` parser over the whole body: about 8.5 times the file (split-the-api-kit DD-26) |
| `tenancy/services/tenant_dump.py:dump` (`:79-145`) | **seed out of date:** archive writes already run in a thread (`robustness-at-run-time` task 1.4). #947's first item keeps only the restore route's copy (`tenant_dump_routes.py:101`) |
| `files/services/files.py:FileStore` (`:12`) | `put(bytes)`, `get() -> bytes`; adapters `files/adapters/s3.py` (`:169`, `:174`), `testkit/fake_ports.py:FakeFileStore` |
| `collaboration/services/aggregate_validators.py:_Reader` (`:303`) | one reader for the three registries (`WriteTransformers.reader` `:539`); no file access (#753) |
| `persistence/services/session.py:Session.load_graph` (`:491`) | the graph is put before the commit with a load marker; `replace_graph(loaded_graphs=[g])` registers it and empties those left out |
| `model/rp_core.yaml` `RpAnnotation` (`:314`); `rdf_persistence_generation/checks/hard.py` `ALLOWED_ANNOTATIONS` (`:116`), `PATTERNED_ANNOTATIONS`, `pattern_of` (`:256`) | `tests/generator/unit/test_hard_check.py:1373` requires every `RpAnnotation` in one of the maps; the UML converter checks values through them (`uml/services/tags.py:82-89`) |
| `tests/fixtures/library/scans.yaml:Scan` | the toy's only `StoredFile` class; a manifest input |

## Goals / Non-Goals

**Goals:** #980's "done when"; #753's acceptance; #947; #948's file and dump items.

**Non-Goals:** the proposal's no-gos; toolkit content checkers; streaming the dump's blobs or quads
(`robustness-at-run-time` open issue); #948's in-process write items (Q-3,
[tasks.md#open-issues](tasks.md#open-issues)).

## Decisions

### D-1

**Which side each artefact sits on** (AGENTS.md principle 2).

| Artefact | Side | Home |
|---|---|---|
| `rp_max_file_bytes`, `rp_media_type_from_extension`, `rp_load_as_graph` | model-derived data (DEC-1), read at start-up | declared in `rp_core.yaml`; values checked in `checks/hard.py` (`rp_max_file_bytes` patterned `^[1-9][0-9]*$`, the two others `BOOLEAN`); read by `files/services/file_classes.py` `FileClasses` (new) |
| "a file tag only on a `StoredFile` class" | generator rule `BoundaryRule.file_class` | `rdf_persistence_generation/checks/file_classes.py` (new), called from `checks/boundary.py:boundary_problems` (`:367`) |
| `FileCommit`, enum `FileChange` | generated contract | `model/technical/api/rp_api_entrypoints.yaml` |
| `declined_file_classes` | deployment configuration (DEC-2) | `install_service` argument |
| `file_validators`, `after_commit` | consumer code (DEC-3) | `install_service` arguments; `api/services/file_hooks.py` `FileHooks` (new), set as `kit.file_hooks` as `kit.bus` is |
| the extension table | toolkit data from `RdfFormat` and the stdlib | `file_classes.py` |

`FileClasses` is outside `READING`; `wire()` builds `kit.file_classes`.

### D-2

**Effective limit** = `min(n, max_file_bytes)`, `n` the nearest `rp_max_file_bytes` up the `is_a`
chain (mixins not counted), else the setting: the setting stays the memory cap (DD-26). The route
bounds the body by `limit + max_body_bytes`, the parser the `file` part by `limit`. `file_limit`
goes; its two readers ask `kit.file_classes.limit_of(cls)`.

### D-3

**Decline per class** (DEC-2). `declined_file_classes`: each name a served root class that
`is_stored_file`, else `ValueError` naming the first unknown, sorted; any name while
`declined_routes` holds `files` is `ValueError`. A declined class gets none of the file routes
(four in stage 1, five once D-4's `PATCH` exists) nor their operations; read, list, referrers and
collections stay. `_decline_hint` on a content path names both keywords.

### D-4

**Document-only change** (DEC-5). `PATCH {member}`, gate `Action.MODIFY`, `application/json`
(else 415), the `document` part's JSON, bounded by `max_body_bytes`, `If-Match` required (428).
`FileUpload` reads the stored graph, 404 unless of the route's class, parses the document against
the stored class, keeps every `SERVICE_SLOTS` value, `file_key` and the loaded graphs, runs the
aggregate validators, writes at the version. No file validator, no graph load. 200, the document,
the new `ETag`. `KitFiles.change_document` and a `ServiceKit` delegate serve consumer routes.

### D-5

**Media type from the extension.** With `rp_media_type_from_extension: true` on the chain, the
stored `media_type` comes from the last suffix, lower-cased, and the part's `Content-Type` is
ignored. Table: each `RdfFormat` media type under the suffixes rdflib's `SUFFIX_FORMAT_MAP` gives
its format, less `json` and `xml` (`ttl`, `nt`, `rdf`, `owl`, `jsonld`, `json-ld`; P-0041); then a
private `mimetypes.MimeTypes()` (built-in table, no host file); else `application/octet-stream`.

### D-6

**File validators** (DEC-3). `FileValidator = Callable[[str | None, str, bytes], Awaitable[None] |
None]` (name, stored media type, bytes). Key: a class that is or derives from `StoredFile` **and**
is or is an ancestor of a served root, else `ValueError`; a non-callable `TypeError`. The chain's
rules run most general first, on upload and bytes replace, before the put. `InvalidBody` and
`RuleRefusal` pass; another exception is `RuntimeError` naming the rule; a non-`None` result
`TypeError` (as `run_aggregate_validators`).

### D-7

**Graph load.** With `rp_load_as_graph: true`, the write session calls `session.load_graph(iri,
content, rdf_format=f)` and passes `loaded_graphs=[loaded]`, so a replace empties the old graph in
the same commit. `f` is the `RdfFormat` of the stored media type, else 415 naming the four, before
the put. `InvalidGraph` is 422; the blob is deleted; the unregistered graph is left to the sweep
(RISK-3).

### D-8

**After commit** (DEC-3). `AfterCommit = Callable[[FileCommit], Awaitable[None] | None]`, keyed as
D-6. `FileCommit`: `tenant`, `aggregate`, `version`, `principal`, `change` (`upload`, `replace`,
`document`). `KitFiles` calls the chain's hooks after `FileUpload` returns and before the answer; an
exception is a `warning` log `step="after-commit-failed"`, the answer unchanged, the next hook run.
At most once; removal calls none. The how-to names the activity relay for durable work.

### D-9

**A validator reads a stored file** (DEC-4). `AggregateReader.file_content(iri) -> bytes | None`:
`None` when no readable aggregate, removed in this transaction, or no `rp:fileKey`; else the bytes,
after its version is relied on. `byte_size` over the class limit: `PayloadTooLarge` naming the IRI,
unread; missing blob: `NotFound`. `_Reader` delegates to `collaboration/services/file_reads.py`
`FileReads(files, limit_of)`. The registry holds it: `AggregateValidators`, `DeleteValidators` and
`WriteTransformers` take a keyword `files: FileReads | None = None`, which `wire()` passes, and
their `reader` (`aggregate_validators.py:161`, `:251`, `:539`) hands it to `_Reader`; no `reader`
signature nor call site (`write_guards.py:205`, `:174`, `aggregates.py:153`) changes
(split-the-themes D-7). All three readers get `file_content`; one from a registry built without
`files` raises `RuntimeError("this reader has no file store")`. `Session.database` (new)
names the bucket. `FakeAggregateReader` and `reader_conformance` gain it.

### D-10

**Streaming** (#947, DEC-6). `FileStore` gains `write_from(bucket, key, source: BinaryIO)` and
`read_into(bucket, key, sink: BinaryIO)` (`put`, `get` kept); S3 uses `upload_fileobj`,
`download_fileobj` in a thread with `put`'s and `get`'s checks. `api/services/multipart_stream.py`
parses the body as it arrives with `python_multipart.MultipartParser` (a direct dependency pinned
to 0.0.34; Q-1): the `file` part into a 1 MiB `SpooledTemporaryFile` with size and SHA-256 counted
on the way, the `document` part bounded by `max_body_bytes`, the body by D-2's bound, the same
refusals as `parse_multipart`. Validators and the graph load read the bytes back once (at most the
class limit). `kit.upload`'s `body` takes `bytes` or `AsyncIterable[bytes]`. Content: `read_into` a
spool (404 before the answer starts), then the dump's `_chunks`.

### D-11

**Clean-up paths and sessions** (#947).

| Item | Change |
|---|---|
| cancelled upload | delete the blob on `BaseException`, shielded (`anyio.CancelScope(shield=True)`), re-raise |
| dump never sent | `StreamingResponse(..., background=BackgroundTask(buffer.close))` |
| restore copy | `anyio.to_thread.run_sync(buffer.write, chunk)` |
| `chosen` dict | `store=store` passed as a keyword with `str \| None` |
| replace and `PATCH` | `FileUpload` reads, checks the class and writes in one session; the route drops `_require_stored` and keeps its `If-Match` lookup (`matched_version`, a read only for `*` or a list); the 404 comes after the body is read |

### D-12

**Shared helpers** (#948). `content_disposition` and `CONTENT_DISPOSITION` in
`api/entrypoints/responses.py` for both routes and both OpenAPI modules; `delete_blob(files, bucket,
tenant, key, log)` in `file_removal.py` for `FileUpload`; `FILES`, `TENANT_DUMP` once in
`route_assembly.py`; `lift_fixed_routes` by identity. Tests: the overtaken dump's 409, a base64
part, `tenant_restorer_roles=[]`.

### D-13

**Module size** (limit 300). New code in new modules. `service.py` first moves `_run_at_startup` to
`api/entrypoints/service_startup.py`. Listed modules grow only by the lines a task names, their
`CEILINGS` entry raised by that count with the comment `file-routes-per-class D-13`: `hard.py` 678
(+4 in 1.1: the pattern constant, the `PATTERNED` row, the `pattern_of` branch; +2 in 2.1),
`boundary.py` 387 (+1 in 1.1), `kit.py` 629 (attribute and delegate), `session.py` 680 (`database`),
`aggregate_validators.py` 694 (the delegate). `kit_wiring.py` (294) gets at most 6 lines.

### D-14

**The toy's second file class.** `CatalogueFile` (`rp_path: catalogue-files`) in
`tests/fixtures/library/scans.yaml`: `rp_max_file_bytes: 65536` in stage 1, the two booleans in
stage 2. The lead runs `make generate` and `make refresh-served-golden` and reads the diff.

### D-15

**Ordering with `split-the-themes`.** No wait; if it merges first, this change rebases and
re-anchors these symbols ([its D-4](../split-the-themes/design.md#d-4),
[D-5](../split-the-themes/design.md#d-5), [D-7](../split-the-themes/design.md#d-7)):

| Old | New |
|---|---|
| `schema/services/schema_structure.py:annotation` (`:72`, task 1.3; a `READING` module, read only) | `schema/services/schema_annotations.py` |
| `schema_structure.py:is_stored_file` (task 1.4) | `schema/services/schema_roots.py` |
| `aggregate_validators.py:AggregateReader` (2.6) | `collaboration/services/rule_types.py` |
| `aggregate_validators.py:_Reader` (2.6) | `collaboration/services/aggregate_reader.py:Reader` |
| `aggregate_validators.py:WriteTransformers` (2.6) | `collaboration/services/write_transformers.py` |
| `AggregateValidators.reader`, `DeleteValidators.reader` (2.6) | `rule_registry.py:RootRuleRegistry.reader` |

If this change merges first, `split-the-themes` moves `file_content` with `_Reader`.
`robustness-at-run-time` task 2.1 edits `aggregates.py` near task 2.6: the second to land rebases.

## Algorithm / approach

Upload or bytes replace of class `C`, in order: bound ([D-2](#d-2)) · stream-parse ([D-10](#d-10))
· media type ([D-5](#d-5)) · RDF format check ([D-7](#d-7)) · file validators ([D-6](#d-6)) · put ·
one session: class check, document, graph load, write ([D-11](#d-11)), the blob deleted on any
failure · old blob deleted · hooks ([D-8](#d-8)) · answer.

Retry: an upload mints an IRI each time; a retried replace or `PATCH` is 409 (`If-Match`).

**Example 1.** `declined_file_classes={"Scan"}`, `max_file_bytes=33554432`. `POST …/scans` is the
consumer's; `POST …/catalogue-files` with
`Content-Length: 70000` is 413 unread (limit 65536).

**Example 2.** `PUT …/catalogue-files/c1/content` with `cat.ttl` as `application/octet-stream`:
stored `text/turtle`, loaded into `…/c1/content/<uuid>`, the earlier graph emptied in the commit.
With `cat.pdf`: 415, nothing put.

**Example 3** (#753). A rule on `Report` reads `await reader.file_content(new.source)` and raises
`InvalidBody("column 'isbn' is not in the header")`: 422, nothing written.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| put, then validate | validate, then put | a refusal leaves a blob |
| class tag above `max_file_bytes` | `min` | the setting is the memory cap |
| `load_graph` after the commit | in the write session | a stale graph |
| `mimetypes.guess_type` | private `MimeTypes()`, `RdfFormat` | reads host files |
| `except Exception` around put-then-write | `BaseException`, shielded delete | a cancel leaks the blob |
| read the stream, then parse | parse into a spool | today's 8.5 times |
| hooks inside the session | after it closes | holds the transaction |

## Error matrix

| Failure | Detected by | Response | Fallback |
|---|---|---|---|
| bad `declined_file_classes` name | `build_router` | `ValueError` naming it | start-up stops |
| body over the class limit | `Content-Length` or the count | 413, nothing stored | none |
| graph class, media type no `RdfFormat` | before the put | 415 naming the four | none |
| a file validator refuses | `InvalidBody`/`RuleRefusal` | 422 or the rule's problem; nothing put | none |
| a file validator crashes | other exception | 500, `RuntimeError` naming it | none |
| RDF does not parse | `InvalidGraph` | 422; blob deleted | sweep (RISK-3) |
| write refused after the put | session exception | blob deleted, re-raised | the sweep |
| request cancelled after the put | `CancelledError` | shielded delete, re-raised | the sweep |
| a hook raises | `except Exception` in `KitFiles` | `warning` log; answer unchanged | the activity relay |
| reader: file over the class limit | `byte_size` | `PayloadTooLarge`; the write is 413 | none |
| reader: blob missing | `NotFound` | the write is 404 | none |
| dump never sent | background task | buffer closed | GC |
| S3 bucket gone in `write_from` | adapter mapping | `TenantGone`, no bucket created | none |

## Risks / Trade-offs

- **RISK-1** A new direct dependency (Q-1); pending the owner.
- **RISK-2** `FileStore` gains two methods: a consumer's adapter stops type-checking. `feat!`
  and an upgrade note.
- **RISK-3** A refused graph load leaves a graph for the sweep. Accepted (split-the-api-kit RISK-7).
- **RISK-4** A hook is lost on a crash after the commit. Accepted by DEC-3.
- **RISK-5** A replace on another class reads the body before its 404. Bounded by the limit.
- **RISK-6** The toy's second class changes the served goldens: the lead reads the diff.
- **RISK-7** Another change lands first: D-15.

## Open Questions

[tasks.md#open-issues](tasks.md#open-issues).
