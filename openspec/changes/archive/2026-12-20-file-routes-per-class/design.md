> Derives from: EPIC `file-routes-per-class`, DEC-1 to DEC-6 ([proposal.md](proposal.md#key-decisions));
> #980, #753, #947, #948 (`inputs/issues/`); its own: D-1 to D-15.

## Context

Anchors on `develop` 875155c58 (Q-2, Q-3 rows: 42ae138eb); paths under `rdf_persistence/` unless named.

| Anchor | Found |
|---|---|
| `api/entrypoints/file_routes.py:add_file_routes` (`:183`) | mounts upload, content, replace, delete per `StoredFile` class unless `FAMILY in declined` (`:200`) |
| `file_routes.py:FileApi._multipart` (`:80`), `kit_files.py:KitFiles._uploads` (`:38`) | the two readers of `file_limit(settings)` |
| `file_routes.py:FileApi.replace` (`:126`) | `_require_stored` (a session), `matched_version` (`:138`; a session for `If-Match` `*` or a list), then `kit.upload(replacing=)` |
| `api/entrypoints/aggregate_routes.py:add_aggregate_routes` (`:162-179`) | a (service-written) file class gets no generic `POST`, `PUT {member}` (`:178`), `DELETE`; `PUT {member}` is free (Q-2) |
| `kit_writes.py:KitWrites.write_all` (`:69`), `transaction_routes.py:TransactionApi.transactions` (`:87`); `tests/unit/api/test_kit_write_all.py:94`, `test_kit_aggregates_with.py:133` | two copies of the `kit.aggregates.write_all` call (#948); TC-5.8c tests `Forbidden` only; TC-5.7a maps to no scenario |
| `api/entrypoints/route_assembly.py:build_router` (`:154`) | `declined_moves` checked, `ValueError` naming the first unknown (`:173`): D-3's pattern; `_decline_hint` (`:236`); `lift_fixed_routes` uses `routes.index` (`:273`, equality) |
| `api/entrypoints/service.py` | 300 lines, not in `CEILINGS`; `build_router` (`:250`), then `_run_at_startup` → `refuse_shadowed(routes, ours)` (`:275`) |
| `api/services/file_upload.py:FileUpload.upload` (`:78`) | parse in a thread, `files.put`, `_write`; `except Exception` deletes the blob (not on `CancelledError`); a replace opens two sessions (`_stored_class` `:228`, `_write` `:171`) |
| `api/services/multipart_upload.py:parse_multipart` (`:62`) | stdlib `email` parser over the whole body: about 8.5 times the file (split-the-api-kit DD-26) |
| `tenancy/services/tenant_dump.py:dump` (`:79-145`) | **seed stale:** the archive is already threaded; of #947's first item only the restore copy is left (`tenant_dump_routes.py:101`) |
| `files/services/files.py:FileStore` (`:12`) | `put(bytes)`, `get() -> bytes`; adapters `files/adapters/s3.py` (`:169`, `:174`), `testkit/fake_ports.py:FakeFileStore` |
| `collaboration/services/aggregate_validators.py:_Reader` (`:303`) | one reader for the three registries (`WriteTransformers.reader` `:539`); no file access (#753) |
| `persistence/services/session.py:Session.load_graph` (`:491`) | the graph is put before the commit with a load marker; `replace_graph(loaded_graphs=[g])` registers it and empties those left out |
| `model/rp_core.yaml` `RpAnnotation` (`:314`); `rdf_persistence_generation/checks/hard.py` `ALLOWED_ANNOTATIONS` (`:116`), `PATTERNED_ANNOTATIONS`, `pattern_of` (`:256`) | `tests/generator/unit/test_hard_check.py:1373` requires every `RpAnnotation` in one of the maps; the UML converter checks values through them (`uml/services/tags.py:82-89`) |
| `tests/fixtures/library/scans.yaml:Scan` | the toy's only `StoredFile` class; a manifest input |

## Goals / Non-Goals

**Goals:** #980's "done when"; #753's acceptance; #947; #948 (Q-3).

**Non-Goals:** the proposal's no-gos; toolkit content checkers; streaming the dump's blobs or quads
(`robustness-at-run-time` open issue).

## Decisions

### D-1

**Which side each artefact sits on** (AGENTS.md principle 2).

| Artefact | Side | Home |
|---|---|---|
| `rp_max_file_bytes`, `rp_media_type_from_extension`, `rp_load_as_graph` | model-derived data (DEC-1), read at start-up | `rp_core.yaml`; checked in `checks/hard.py` (`rp_max_file_bytes` patterned `^[1-9][0-9]*$`, the others `BOOLEAN`); read by `files/services/file_classes.py:FileClasses` (new) |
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
(four before task 1.5, five after: D-4's `PUT {member}`) nor their operations; read, list,
referrers and collections stay. **Hint:** `add_file_routes` returns its `(method, path)` pairs
(none if declined) via `add_aggregate_routes`; `build_router` returns `Assembly(router,
file_routes)`; `install_service` prefixes them, `_run_at_startup` passes them to
`refuse_shadowed(routes, ours, file_routes)`: a pair in the set gets both keywords.

### D-4

**Document-only change** (DEC-5, owner Q-2). `PUT {member}`, gate `Action.MODIFY`, `application/json`
(else 415), the body is the document JSON (as an upload's `document` part), at most `max_body_bytes`, `If-Match` required (428).
`FileWrite` (D-13) reads the stored graph, 404 unless of the route's class, parses the document against
the stored class, keeps every `SERVICE_SLOTS` value, `file_key` and the loaded graphs, runs the
aggregate validators, writes at the version. No file validator, no graph load. 200, the document,
the new `ETag`. `KitFiles.change_document` and a `ServiceKit` delegate serve consumer routes.

### D-5

**Media type from the extension.** With `rp_media_type_from_extension: true` on the chain, the
stored `media_type` comes from the last suffix, lower-cased, and the part's `Content-Type` is
ignored. Table: the `RdfFormat` media types under `ttl`, `nt`, `rdf`, `owl`, `jsonld`, `json-ld`
(rdflib's `SUFFIX_FORMAT_MAP` less `json`, `xml`; P-0041); then a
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
the put. `InvalidGraph`: 422, blob deleted, the graph left to the sweep (RISK-3).

### D-8

**After commit** (DEC-3). `AfterCommit = Callable[[FileCommit], Awaitable[None] | None]`, keyed as
D-6. `FileCommit`: `tenant`, `aggregate`, `version`, `principal`, `change` (`upload`, `replace`,
`document`). `KitFiles` calls the chain's hooks after `FileUpload`, before the answer; an
exception is a `warning` log `step="after-commit-failed"`, the answer unchanged, the next hook run.
At most once; removal calls none; the how-to names the relay for durable work.

### D-9

**A validator reads a stored file** (DEC-4). `AggregateReader.file_content(iri) -> bytes | None`:
`None` for no readable aggregate, one removed in this transaction, or no `rp:fileKey`; else the
bytes, its version relied on. `byte_size` over the class limit: `PayloadTooLarge` naming the IRI,
unread; blob missing: `NotFound`. `_Reader` delegates to
`collaboration/services/file_reads.py:FileReads(files, limit_of)`. `AggregateValidators`,
`DeleteValidators`, `WriteTransformers` take `files: FileReads | None = None` (from `wire()`);
their `reader` (`aggregate_validators.py:161`, `:251`, `:539`) hands it to `_Reader`; no `reader`
signature nor call site (`write_guards.py:205`, `:174`, `aggregates.py:153`) changes
(split-the-themes D-7). Without `files`, `file_content` raises
`RuntimeError("this reader has no file store")`. `Session.database` (new) names the bucket;
`FakeAggregateReader`, `reader_conformance` gain it.

### D-10

**Streaming** (#947, DEC-6). `FileStore` gains `write_from(bucket, key, source: BinaryIO)` and
`read_into(bucket, key, sink: BinaryIO)` (`put`, `get` kept); S3: `upload_fileobj`,
`download_fileobj` in a thread, with `put`'s and `get`'s checks. `api/services/multipart_stream.py`
stream-parses the body with `python_multipart.MultipartParser` (direct, `==0.0.34`; owner, Q-1):
the `file` part into a 1 MiB `SpooledTemporaryFile`, counting size and SHA-256, the `document` part bounded by `max_body_bytes`, the body by D-2's bound, the same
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
| `chosen` dict | `store=store` as a keyword, `str \| None` |
| both replaces | `FileWrite` reads, checks the class, writes in one session; the route drops `_require_stored`, keeps `matched_version`; 404 after the body is read |

### D-12

**Shared helpers** (#948). `content_disposition` and `CONTENT_DISPOSITION` in
`api/entrypoints/responses.py` for both routes and both OpenAPI modules; `delete_blob(files, bucket,
tenant, key, log)` in `file_removal.py` for `FileUpload`; `FILES`, `TENANT_DUMP` once in
`route_checks.py`; `lift_fixed_routes` by identity. Q-3: `kit_writes.py:write_planned(kit,
authorised, caller, planned, *, at)`, the one `collaboration` block and `write_all` call, used by
`KitWrites.write_all` and the transaction route.

### D-13

**Module size** (limit 300). New code in new modules. `service.py` first moves `_run_at_startup` to
`api/entrypoints/service_startup.py`. A listed module grows only by the lines a task names, its
`CEILINGS` entry raised by that count, commented `file-routes-per-class D-13`: `hard.py` 678
(+4 in 1.1: the pattern constant, the `PATTERNED` row, the `pattern_of` branch; +2 in 2.1),
`boundary.py` 387 (+1 in 1.1), `kit.py` 629 (attribute and delegate), `session.py` 680 (`database`),
`aggregate_validators.py` 694 (the delegate). `kit_wiring.py` (294) gets at most 6 lines.
Split first, no ceiling (tasks name what moves): `file_upload.py` (293) gives its write session to
`api/services/file_write.py` (new, task 1.5), `route_assembly.py` (299) its route checks to
`api/entrypoints/route_checks.py` (new, task 1.4).

### D-14

**The toy's second file class.** `CatalogueFile` (`rp_path: catalogue-files`) in
`tests/fixtures/library/scans.yaml`: `rp_max_file_bytes: 65536` in stage 1, the two booleans in
stage 2. The lead runs `make generate`, `make refresh-served-golden`, reads the diff.

### D-15

**Ordering with `split-the-themes`.** No wait; if it merges first, this change rebases and
re-anchors these symbols (its D-4, D-5, D-7, [design.md](../split-the-themes/design.md#d-4)), old →
new in the old module's folder:
- `schema/services/schema_structure.py:annotation` (`:72`, 1.3; `READING`, read only) → `schema_annotations.py`; its `is_stored_file` (1.4) → `schema_roots.py`;
- in `aggregate_validators.py` (2.6): `AggregateReader` → `rule_types.py`; `_Reader` → `aggregate_reader.py:Reader`; `WriteTransformers` → `write_transformers.py`; `AggregateValidators.reader`, `DeleteValidators.reader` → `rule_registry.py:RootRuleRegistry.reader`.

If this change merges first, `split-the-themes` moves `file_content` with `_Reader`.
`robustness-at-run-time` task 2.1 edits `aggregates.py` near task 2.6: the second to land rebases.

## Algorithm / approach

Upload or bytes replace of class `C`, in order: bound (D-2) · stream-parse (D-10) · media type
(D-5) · RDF format check (D-7) · file validators (D-6) · put · one session: class check, document,
graph load, write (D-11), the blob deleted on any failure · old blob deleted · hooks (D-8) · answer.

Retry: an upload mints an IRI each time; a retried `PUT` is 409 (`If-Match`).

**Example 1.** `declined_file_classes={"Scan"}`, `max_file_bytes` 32 MiB. `POST …/scans` is the
consumer's; `POST …/catalogue-files` with `Content-Length: 70000` is 413 unread (limit 65536).

**Example 2.** `PUT …/catalogue-files/c1/content` with `cat.ttl` as `application/octet-stream`:
stored `text/turtle`, loaded into `…/c1/content/<uuid>`, the earlier graph emptied in the commit.

**Example 3** (#753). A rule on `Report` reads `await reader.file_content(new.source)` and raises
`InvalidBody("column 'isbn' is not in the header")`: 422, nothing written.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| put, then validate | validate, then put | a refusal leaves a blob |
| `load_graph` after the commit | in the write session | a stale graph |
| `mimetypes.guess_type` | private `MimeTypes()`, `RdfFormat` | reads host files |
| `except Exception` around put-then-write | `BaseException`, shielded delete | a cancel leaks the blob |
| read the stream, then parse | parse into a spool | today's 8.5 times |

## Error matrix

Fallback: the sweep for a left graph or blob, the relay for a lost hook.

| Failure | Detected by | Response |
|---|---|---|
| bad `declined_file_classes` name | `build_router` | `ValueError` naming it; start-up stops |
| body over the class limit | `Content-Length` or the count | 413, nothing stored |
| graph class, media type no `RdfFormat` | before the put | 415 naming the four |
| a file validator refuses | `InvalidBody`/`RuleRefusal` | 422 or the rule's problem; nothing put |
| a file validator crashes | other exception | 500, `RuntimeError` naming it |
| RDF does not parse | `InvalidGraph` | 422; blob deleted (RISK-3) |
| write refused after the put | session exception | blob deleted, re-raised |
| request cancelled after the put | `CancelledError` | shielded delete, re-raised |
| a hook raises | `except Exception` in `KitFiles` | `warning` log; answer unchanged |
| reader: file over the class limit | `byte_size` | `PayloadTooLarge`; the write is 413 |
| reader: blob missing | `NotFound` | the write is 404 |
| dump never sent | background task | buffer closed |
| S3 bucket gone in `write_from` | adapter mapping | `TenantGone`, no bucket created |

## Risks / Trade-offs

- **RISK-1** A new direct dependency, pinned (owner, Q-1): a bump is its own change.
- **RISK-2** `FileStore` gains two methods: a consumer's adapter fails type checks; `feat!`, an
  upgrade note.
- **RISK-3** A refused graph load leaves a graph for the sweep, and so does a replace refused after
  the load (a stale `If-Match`, a failed reference check): the session has no call that drops a
  loaded graph, and the registered graphs stay the old ones (TC-2.4e). Accepted (split-the-api-kit
  RISK-7); stage 3 widened it from W4.
- **RISK-4** A hook is lost on a crash after the commit. Accepted by DEC-3.
- **RISK-5** A replace on another class reads the body before its 404, at most the limit.
- **RISK-6** The toy's second class changes the served goldens: the lead reads it.
- **RISK-7** Another lands first (D-15).

## Open Questions

None: Q-1 to Q-3 answered ([tasks](tasks.md#open-issues)).
