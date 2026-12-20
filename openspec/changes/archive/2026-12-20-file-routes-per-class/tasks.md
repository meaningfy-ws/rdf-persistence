> Derives from: EPIC `file-routes-per-class` (proposal.md); issues #980, #753, #947, #948. Decisions: DEC-1 to DEC-6 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-15 ([design.md#decisions](design.md#decisions)). Clarity gate: `evidence/clarity-gate.md` (the lead's).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit, never run by
hand `make test-fast` (it runs only as `make test-changed`'s fallback), `make test`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long
command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout`
around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree; stop a process
by its PID only. **Manifest guard:** a task marked *(manifest input)* edits a file listed under
`inputs` of an `rp-manifest.json` (a `rdf_persistence/model/**.yaml` schema, the generator package,
or the toy schema `tests/fixtures/library/*.yaml`): it stops every pytest session until
`make generate` runs, so its builder works in its own worktree and runs `make generate` there after
each edit, the regenerated code in the task's commit. Each new test carries a `spec` marker naming
the scenario of `specs/` it proves; the builder runs `make scenario-map` in the same task. Commit
body `Refs: file-routes-per-class <task> <D-n>`. Review set for LARGE per `epic-delivery`; the
checker per stage.

**Tests moved or rewritten.** Stage 3 (task 3.2) retires `parse_multipart`: the cases of
`tests/unit/api/test_upload_parsing.py` (malformed body, part count, names, control characters,
413) are rewritten against `multipart_stream.parse_stream`, same tier (`unit`, `make test-unit`),
same refusals proven. Task 1.5 replaces `FileApi.replace`'s `_require_stored` call: the
"file route on an aggregate of another class" cases of `tests/unit/api/test_file_routes.py` stay
and stay green (the 404 now comes from `FileWrite`). `tests/unit/api/test_api_faces.py` pins the
faces of `build_router`, `install_service` and `ServiceKit` (`BUILD_ROUTER_FACE`,
`INSTALL_SERVICE_FACE`, `SERVICE_KIT_ATTRIBUTES`): a task that adds a parameter, changes a return,
or adds a member or public attribute there (1.3, 1.4, 1.5, 2.3, 2.5) records it in that file in
the same task. Nothing else moves.

**Each stage starts** (lead): branch `feat/file-routes-per-class-<n>` from `develop`; re-read D-15
(did `split-the-themes` or `robustness-at-run-time` land?) and re-anchor; `make reindex-graph`;
GitNexus `impact` on the stage's edited public symbols (`install_service`, `build_router`,
`add_file_routes`, `FileUpload.upload`, `ServiceKit.upload`, `FileStore`, `AggregateReader`; stage 3
also `KitWrites.write_all`, `TransactionApi.transactions`). A HIGH
or CRITICAL goes to the owner. **Each stage ends** (lead): CHANGELOG *Unreleased*; `make
reindex-graph` and `detect_changes`; `make check-all` (and `make test-containers` in stage 3);
`make check-map CHANGE=file-routes-per-class` before the last stage's PR; review set; checker; PR into
`develop`.

## 1. Stage 1: adopt per class (#980.1, .2, .6; #948 lift)

- [x] 1.1 The tag `rp_max_file_bytes` ([D-1](design.md#d-1), [D-2](design.md#d-2)) *(manifest
  input)*. Tier generator unit. Files: `rdf_persistence/model/rp_core.yaml` (`RpAnnotation`
  gains `rp_max_file_bytes`, description starting `Class annotation`, a positive integer, on a
  class that is or derives from `StoredFile`); `rdf_persistence_generation/checks/hard.py`
  (`PATTERNED_ANNOTATIONS` gains it, `pattern_of` gives `^[1-9][0-9]*$`; +4 lines, its `CEILINGS`
  entry raised, D-13); `rdf_persistence_generation/model/rp_generation.yaml` (`BoundaryRule` gains
  `file_class`); `rdf_persistence_generation/checks/file_classes.py` (new): the tag only on a
  class that is or derives from `StoredFile`; `checks/boundary.py:boundary_problems` calls it (+1
  line, D-13). Tests: `tests/generator/unit/test_hard_check.py` (value cases; its every-annotation
  test at `:1373` stays green), `tests/generator/unit/test_file_class_checks.py` (new). Test
  first: TC-1.1b red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1a | `rp_max_file_bytes: 65536` on a `StoredFile` class | no problem |
  | TC-1.1b | `rp_max_file_bytes: 0`, `-1`, `64k` (hard check) | an `annotation` problem naming the class and the value |
  | TC-1.1c | `rp_max_file_bytes: 1024` on a class without `StoredFile` | a `file_class` boundary problem naming the class |

  Accept: the table green; `RpAnnotation.RP_MAX_FILE_BYTES` generated. Spec: `rp-metamodel` "The
  metamodel declares the file-class tags", scenario "a limit that is not a positive integer" (the
  other two with task 2.1).
- [x] 1.2 The toy's `CatalogueFile` ([D-14](design.md#d-14)), after 1.1, lead *(manifest input)*.
  Files: `tests/fixtures/library/scans.yaml` (`CatalogueFile` with the mixins of `Scan`, `rp_path:
  catalogue-files`, `rp_max_file_bytes: 65536`); the toy's generated tree;
  `tests/fixtures/library/migrations/schema.lock.json` as the lock check asks (an added class; if it
  asks a version bump, the bump and its migration file go in this task); the served goldens
  (`make refresh-served-golden`, diff read). The toy's web app is not changed. Accept:
  `make check-generated` green; the golden diff adds only `CatalogueFile` and its routes.
- [x] 1.3 `FileClasses.limit_of` ([D-2](design.md#d-2)), after 1.1. Tier unit. Files:
  `rdf_persistence/files/services/file_classes.py` (new; `FileClasses(view, settings)`,
  `limit_of(cls)`); `api/entrypoints/kit_wiring.py:wire` builds it (`parts.file_classes`),
  `kit.py` holds `kit.file_classes` (D-13); `api/services/file_upload.py:file_limit` removed and its
  two readers (`file_routes.py:80` `FileApi._multipart`, `kit_files.py:38` `KitFiles._uploads`)
  ask `limit_of`. Tests:
  `tests/unit/files/test_file_classes.py` (new), `tests/unit/api/test_file_routes.py`,
  `tests/unit/api/test_api_faces.py` (`file_classes` in `SERVICE_KIT_ATTRIBUTES`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3a | class with 65536, setting 32 MiB | 65536 |
  | TC-1.3b | class with 64 MiB, setting 32 MiB | 32 MiB |
  | TC-1.3c | no tag on the class, 1000 on its `is_a` parent | 1000 |
  | TC-1.3d | no tag anywhere | the setting |
  | TC-1.3e | `POST` to `catalogue-files` with `Content-Length: 70000` | 413, the body stream never read, nothing stored |
  | TC-1.3f | the same, chunked, no `Content-Length` | 413 once 65536 plus `max_body_bytes` is passed, nothing stored |
  | TC-1.3g | `POST` to `scans` of 1 MiB (no tag) | 201 as today |

  Spec: `rp-file-store` "A file class sets its own byte limit" (all three scenarios).
- [x] 1.4 `declined_file_classes` ([D-3](design.md#d-3)), after 1.2. Tier unit and feature. Files:
  first the two moves of D-13, each behaviour-neutral, today's tests green after it:
  `api/entrypoints/service.py:_run_at_startup` to `api/entrypoints/service_startup.py` (new), with
  `LIFESPAN_STARTED` (`service.py` imports and re-exports it for `testkit/streams.py`), and
  `route_assembly.py`'s `refuse_shadowed`, `_decline_hint`, `_FAMILY_SEGMENTS`, `_route_keys`
  (renamed `route_keys`) and `_GROUP_NAME` to `api/entrypoints/route_checks.py` (new), which
  imports nothing from `route_assembly.py` (no cycle); `route_assembly.py` imports `route_keys`
  from it for `lift_fixed_routes`; `service.py`'s import moved.
  Then: `route_checks.py:checked_file_classes` (D-3's checks), called from `build_router`, which
  takes `declined_file_classes` from `install_service`;
  `file_routes.py:add_file_routes` (`declined: bool` per class; returns the `(method, path)` pairs it
  mounts, router-relative, none when declined or not a file class);
  `aggregate_routes.py:add_aggregate_routes` (returns them); `build_router` (returns
  `Assembly(router, file_routes)`, a plain class in `route_assembly.py`, since the model guard
  refuses a `NamedTuple` in `entrypoints`);
  `install_service` (argument and docstring; uses `.router`, prefixes the pairs with `prefix`,
  passes them to `_run_at_startup(app, kit, ours, file_routes)`);
  `service_startup.py:_run_at_startup` → `refuse_shadowed(routes, ours, file_routes)` →
  `_decline_hint(method, toolkit_path, file_routes)`: a pair in `file_routes` gets "; decline it
  with declined_file_classes or declined_routes ('files')", checked before the family hints (a
  `…/content` pair would otherwise get only `declined_routes`); other hints as today. Tests:
  `tests/unit/api/test_declined_file_classes.py` (new), `tests/unit/api/test_service_kit.py`
  (its `build_router` calls take `.router`), `tests/unit/api/test_api_faces.py`
  (`BUILD_ROUTER_FACE`, `INSTALL_SERVICE_FACE`),
  `tests/feature/api/declined_file_classes.feature` and its module (new).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4a | `declined_file_classes={"Scan"}` | no route and no OpenAPI operation for `scans` upload, content read, content replace, delete; `catalogue-files` has all four |
  | TC-1.4b | `{"Book"}`, `{"Nope"}` | `ValueError` naming `Book`, then `Nope` |
  | TC-1.4c | `{"Scan"}` with `declined_routes={"files"}` | `ValueError` saying files is declined as a family |
  | TC-1.4d | a consumer `POST /…/scans` added after `install_service`, `Scan` declined | served by the consumer route, no start-up error |
  | TC-1.4e | the same route, `Scan` not declined | start-up `ValueError` naming `declined_file_classes` and `declined_routes` |
  | TC-1.4f | `GET …/scans/{id}` with `Scan` declined | 200 (read stays) |

  Spec: `rp-service-api` "A consumer may decline the file routes of named classes".
- [x] 1.5 `PUT {member}` ([D-4](design.md#d-4), [D-11](design.md#d-11) one session; DEC-5 as the
  owner amended it, Q-2), after 1.4 (it shares `file_routes.py`, `route_assembly.py`). Tier unit
  and feature. Files: first (D-13, behaviour-neutral, today's tests green after it)
  `api/services/file_upload.py`'s write session (`_triples`, `_write`, `_stored_class`,
  `_require_replaceable`, `_service_values`) moved to `api/services/file_write.py:FileWrite` (new),
  built by `FileUpload` from its own collaborators, `FileUpload` delegating; then `file_write.py`
  (`change_document`; the replace's class check and write in one session) and `file_upload.py`
  (`change_document` delegating; `upload` calls the one-session write);
  `api/entrypoints/kit_files.py` (`change_document`); `kit.py` delegate
  (D-13); `file_routes.py` (`FileApi.change`, the route; `replace` drops `_require_stored`);
  `file_openapi.py` (`change()`); served goldens refreshed by the lead. Tests:
  `tests/unit/api/test_file_document_change.py` (new); `tests/unit/api/test_file_upload.py`
  (session count, a spy on `Tenancy.tenant_session` # X2); `tests/unit/api/test_api_faces.py`
  (the `change_document` member of `ServiceKit`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.5a | `PUT {member}` with a scan's document and its `ETag` | 200, new `ETag`; `sha256`, `byte_size`, `file_key`, `media_type`, `file_name`, `uploaded*` unchanged; content the same bytes |
  | TC-1.5b | stale `If-Match`; none | 409; 428 |
  | TC-1.5c | a document naming `sha256` | 422 naming `sha256` |
  | TC-1.5d | `Content-Type: text/plain` | 415 |
  | TC-1.5e | `PUT {member}` on `scans` with a book's id | 404, nothing changed |
  | TC-1.5f | an aggregate validator refusing the new title | 422, nothing changed |
  | TC-1.5g | a bytes replace; a `PUT {member}`; each with one strong tag in `If-Match` | one `tenant_session` each in `FileUpload` (today two); the route's `If-Match` lookup is not counted (it reads only for `*` or a list) |
  | TC-1.5h | `PUT {member}` on a class with a loaded graph | the loaded graph still registered |
  | TC-1.5i | `declined_file_classes={"Scan"}` | a declined class gets no `PUT {member}`: no route nor operation on `scans`; `catalogue-files` has it (D-3's fifth route); `Action.MODIFY` gates it |
  | TC-1.5j | a consumer `PUT …/scans/{id}` added after `install_service`, `Scan` not declined; then declined | start-up `ValueError` naming `declined_file_classes` and `declined_routes`; then served by the consumer route |
  | TC-1.5k | the OpenAPI of `scans` and of `books` | `scans` has one `PUT` on `{member}` (the document change) and one on `{member}/content`; `books` keeps the generic replace |

  Spec: `rp-service-api` "A file's document is changed without its bytes" (all scenarios;
  TC-1.5i is "a declined class has no document change"); `rp-file-store` "A file replacement
  takes one session" (TC-1.5g); `rp-service-api` "A consumer may decline the file routes of named
  classes", scenario "the consumer serves the declined class" (TC-1.5j).
- [x] 1.6 `lift_fixed_routes` by identity ([D-12](design.md#d-12)). Tier unit. Files:
  `route_assembly.py:lift_fixed_routes`; `howto/serve-collaboration-routes.adoc` (a lifted route is
  the consumer's, outside the toolkit's gate, moved at start-up only). Tests:
  `tests/unit/api/test_fixed_sub_paths.py` (where the lift cases live). Test first: TC-1.6a red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.6a | a consumer route equal (`==`) to the toolkit's first route, added before it | the splice point is the toolkit's own route; the consumer route keeps its place |
  | TC-1.6b | today's lift cases | unchanged |

  Spec: `rp-service-api` "The toolkit finds its own routes by identity".
- [x] 1.7 Docs, after 1.3 to 1.6. Files: `howto/serve-collaboration-routes.adoc` § Files (decline
  per class, per-class limit, `PUT {member}`) and § Decline a family; `howto/files.adoc`;
  `reference/http-api.adoc` (the `PUT {member}` row of a file class); `reference/settings.adoc` (`max_file_bytes` is the cap);
  `howto/model.adoc` and `reference/uml-conventions.adoc` (the tag); `:page-checked:` moved.
  Accept: `make check-docs` green.
- [x] 1.8 Close stage 1 (lead): as "Each stage ends"; PR `feat: adopt the file routes class by class`.

## 2. Stage 2: checks and effects (#980.3, .4, .5; #753)

- [x] 2.1 The tags `rp_media_type_from_extension`, `rp_load_as_graph` ([D-1](design.md#d-1))
  *(manifest input)*. Tier generator unit. Files: `rp_core.yaml`; `checks/hard.py`
  (`ALLOWED_ANNOTATIONS` gains both as `BOOLEAN`; +2 lines, ceiling raised, D-13);
  `checks/file_classes.py` (both tags in its `StoredFile`-only rule);
  `tests/fixtures/library/scans.yaml` (`CatalogueFile` gains both, D-14; the lead refreshes the
  goldens). Tests: `test_hard_check.py` (value cases), `test_file_class_checks.py`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1a | both `true` on a `StoredFile` class | no problem |
  | TC-2.1b | `rp_load_as_graph: yes` (hard check) | an `annotation` problem naming the value |
  | TC-2.1c | `rp_media_type_from_extension: true` on `Book` | a `file_class` problem naming `Book` |

  Spec: `rp-metamodel` "The metamodel declares the file-class tags" (all scenarios).
- [x] 2.2 The extension table ([D-5](design.md#d-5)). Tier unit. Files: `file_classes.py`
  (`media_type_of(name)`, `takes_extension(cls)`); `file_upload.py` uses it. Tests:
  `test_file_classes.py`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2a | `a.ttl`, `A.TTL`, `a.nt`, `a.rdf`, `a.owl`, `a.jsonld` | the `RdfFormat` media types |
  | TC-2.2b | `a.csv`, `a.json`, `a.xml` | `text/csv`, `application/json`, `text/xml` |
  | TC-2.2c | `a`, `None`, `a.zzz` | `application/octet-stream` |
  | TC-2.2d | upload `cat.ttl` sent as `application/pdf` to `catalogue-files` | stored `media_type` `text/turtle` |
  | TC-2.2e | the same to `scans` | stored `application/pdf` (no tag) |

  Spec: `rp-file-store` "A file class takes the media type from the extension".
- [x] 2.3 `file_validators` ([D-6](design.md#d-6)). Tier unit and feature. Files:
  `api/services/file_hooks.py` (new: `FileValidator`, `FileHooks`, the key checks); `service.py`
  argument; `file_upload.py` runs them before `put`; `rdf_persistence/__init__.py` lazy map and
  `public-surface.json` (`FileValidator`). Tests: `tests/unit/api/test_file_validators.py` (new);
  the stage's feature file; `tests/unit/api/test_api_faces.py` (`INSTALL_SERVICE_FACE`, and
  `file_hooks` in `SERVICE_KIT_ATTRIBUTES`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.3a | a validator refusing with `InvalidBody` | 422, no blob put (fake store `sent`), no aggregate |
  | TC-2.3b | a validator raising `KeyError` | 500, `RuntimeError` naming it, no blob |
  | TC-2.3c | a validator returning `1` | `TypeError` naming it |
  | TC-2.3d | rules on `StoredFile` and on `CatalogueFile` | both run, the `StoredFile` one first, with `(name, media_type, bytes)` as stored |
  | TC-2.3e | key `Book`; key `Nope`; a non-callable | `ValueError` naming it; `ValueError`; `TypeError` |
  | TC-2.3f | a bytes replace | the validators run; a `PUT {member}` runs none |

  Spec: `rp-file-store` "A file validator sees the bytes before they are stored".
- [x] 2.4 The graph load ([D-7](design.md#d-7)), after 2.1, 2.2. Tier unit and feature. Files:
  `file_write.py` (`_write` loads and registers; D-13). Tests: `tests/unit/api/test_file_graph_load.py`
  (new).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.4a | upload `cat.ttl` to `catalogue-files` | one loaded graph registered, isomorphic to the file |
  | TC-2.4b | replace it with `cat2.ttl` | the new graph registered; the first one empty, in the same commit |
  | TC-2.4c | `cat.pdf` | 415 naming the four media types, no blob put |
  | TC-2.4d | `bad.ttl` | 422 `invalid-body`; blob deleted; no aggregate; the loaded graph unregistered |
  | TC-2.4e | a stale `If-Match` on the replace | 409; the old graph still registered |

  Spec: `rp-file-store` "An RDF file class loads its bytes as the aggregate's graph".
- [x] 2.5 `after_commit` ([D-8](design.md#d-8)) *(manifest input: the model)*. Tier unit. Files:
  `model/technical/api/rp_api_entrypoints.yaml` (`FileCommit`, `FileChange`); `file_hooks.py`
  (`AfterCommit`); `kit_files.py` calls the hooks; `service.py` argument; lazy map,
  `public-surface.json`. Tests: `tests/unit/api/test_after_commit.py` (new);
  `tests/unit/api/test_api_faces.py` (`INSTALL_SERVICE_FACE`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.5a | upload, bytes replace, `PUT {member}` | one call each, `change` `upload`, `replace`, `document`, `version` the answer's `ETag` |
  | TC-2.5b | a refused upload | no call |
  | TC-2.5c | the first hook raises | the answer 201 as without it; a `warning` with `step="after-commit-failed"`; the second hook runs |
  | TC-2.5d | `DELETE` | no call |

  Spec: `rp-file-store` "A callback runs after a file commit".
- [x] 2.6 The reader's `file_content` ([D-9](design.md#d-9)). Tier unit and feature. Files:
  `collaboration/services/file_reads.py` (new); `aggregate_validators.py` (`AggregateReader`,
  `_Reader`, the `files` keyword of the three registries and their `reader`, or their D-15 homes);
  `persistence/services/session.py` (`database`); `kit_wiring.py` (passes `files` to the three
  registries); no change at `write_guards.py:205`, `:174` nor `aggregates.py:153`;
  `testkit/fake_reader.py`, `testkit/reader_conformance.py`. Tests:
  `tests/unit/collaboration/test_file_reads.py` (new); a feature scenario (#753's acceptance).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.6a | a rule reading a CSV whose header lacks the named column | 422, nothing written |
  | TC-2.6b | the column present | the write succeeds |
  | TC-2.6c | an IRI the writer may not read; no aggregate; a book (no file key) | `None` each |
  | TC-2.6d | the file changed by another writer before the commit | the commit is 409 naming it |
  | TC-2.6e | a stored `byte_size` over the class limit | `PayloadTooLarge` naming the IRI, no blob read |
  | TC-2.6f | `file_content` on the reader of `AggregateValidators`, `DeleteValidators` and `WriteTransformers`, each built without `files`; then each built with it | `RuntimeError` for each of the three; then the bytes for each |
  | TC-2.6g | `FakeAggregateReader` through `reader_conformance` | passes the new cases |

  Spec: `rp-file-store` "An aggregate validator reads a stored file".
- [x] 2.7 Docs, after 2.2 to 2.6. Files: `howto/serve-collaboration-routes.adoc` § Files
  (validators, extension, graph load, `after_commit`, at most once); `howto/event-driven.adoc` (the
  relay as the path for durable work after a file commit); `howto/files.adoc`;
  `howto/store-and-read.adoc` (the reader's `file_content`); the tag rows. Accept:
  `make check-docs` green.
- [ ] 2.8 Close stage 2 (lead): as "Each stage ends"; PR `feat: check, load and follow a file per class`.

## 3. Stage 3: bounded and hardened (#947, #948 with its in-process write items, Q-3)

- [x] 3.1 The streaming port ([D-10](design.md#d-10)). Tier unit and integration. Files:
  `files/services/files.py` (`write_from`, `read_into`); `files/adapters/s3.py`;
  `testkit/fake_ports.py:FakeFileStore`. Tests: `tests/unit/testkit/test_fake_file_store.py`;
  `tests/integration/files/test_s3_stream.py` (new, containers lane).

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.1a | a 20 MiB spool written, then read into a sink | the same SHA-256 (Garage) |
  | TC-3.1b | `write_from` into a deleted tenant's bucket | `TenantGone`; no bucket created |
  | TC-3.1c | `read_into` of a missing key | `NotFound` |

  Spec: `rp-file-store` "The file store streams a blob".
- [x] 3.2 The streaming parse ([D-10](design.md#d-10)), after 3.1. Tier unit. First, the lead (only
  the lead runs `uv sync` in a shared worktree), before the builder starts: `pyproject.toml`
  `[project] dependencies` gains `python-multipart==0.0.34` (today only a transitive dependency,
  locked at 0.0.34 in `uv.lock`; owner, Q-1), then `uv lock` (the lock's version unchanged, the
  package now a direct requirement) and `uv sync`, in the task's commit. Then the builder. Files:
  `api/services/multipart_stream.py`
  (new); `file_upload.py`, `kit_files.py`, `file_routes.py` (the route passes `request.stream()`);
  `multipart_upload.py` keeps `checked_file_name`, `refuse_service_slots`, `SERVICE_SLOTS`.
  Tests: `test_upload_parsing.py` rewritten (see the top), `tests/unit/api/test_upload_memory.py`
  (new).

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.2a | a 10 MiB upload to `scans` (no validator) | `tracemalloc` peak of the parse and put under 4 MiB (fake store that counts and drops) |
  | TC-3.2b | the same to a class with a validator | peak under 4 MiB plus the file |
  | TC-3.2c | today's parsing cases (malformed, three parts, no `document`, control character, 256-byte name) | the same refusals |
  | TC-3.2d | a base64 `file` part | decoded bytes stored, digest of the decoded bytes (#948) |
  | TC-3.2e | `kit.upload` with `bytes` | as before |

  Spec: `rp-file-store` "An upload holds a bounded amount of memory".
- [x] 3.3 The content route streams ([D-10](design.md#d-10)), after 3.1. Tier unit. Files: `file_upload.py`
  (`content` reads into a spool), `file_routes.py:FileApi.content`; `_spool`, `_chunks` moved from
  `tenant_dump_routes.py` to `api/entrypoints/responses.py`. Tests: `test_file_routes.py`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.3a | content of a 20 MiB file | the same bytes, headers as today |
  | TC-3.3b | a missing blob | 404 before any body byte |

  Spec: `rp-file-store` "The content of a file is streamed" (new; TC-3.3a, TC-3.3b).

- [x] 3.4 The clean-up paths ([D-11](design.md#d-11)). Tier unit. Files: `file_upload.py`;
  `tenant_dump_routes.py`. Tests: `test_file_upload.py`, `test_tenant_dump_routes.py`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.4a | upload cancelled while the write session awaits (a store that waits on an event) | `CancelledError`; the blob deleted |
  | TC-3.4b | dump whose response is dropped before the first chunk | the buffer closed (a spy sink) |
  | TC-3.4c | restore of 3 chunks | each `write` off the event loop's thread |
  | TC-3.4d | restore with `store=None` and `store="second"` | as today; no keyword dict |
  | TC-3.4e | a dump that a tenant deletion overtakes | 409 (#948) |

  Spec: `rp-file-store` "A cancelled upload leaves no blob"; `rp-service-api` "The dump and
  restore routes release their buffers".
- [x] 3.5 Shared helpers ([D-12](design.md#d-12)). Tier unit. Files: `responses.py`,
  `file_routes.py`, `file_openapi.py`, `tenant_openapi.py`, `tenant_dump_routes.py`,
  `file_removal.py`, `file_upload.py`, `route_checks.py` (`FILES`, `TENANT_DUMP`), `route_assembly.py`. Tests: `test_file_routes.py`,
  `test_tenant_dump_routes.py`, `tests/unit/access/test_tenant_restorer.py`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.5a | `content_disposition("é t.tar.gz")` (unit, the helper alone); the dump of a valid tenant `t1` | `attachment; filename="_ t.tar.gz"; filename*=UTF-8''%C3%A9%20t.tar.gz`; the dump's header equals `content_disposition("t1.tar.gz")` |
  | TC-3.5b | `ast-grep` for `"attachment` and for `files.delete(` outside the two helpers | none |
  | TC-3.5c | `require_tenant_restorer` with `tenant_restorer_roles=[]` | `Forbidden` |

  Spec: `rp-service-api` "The dump names its file as a download does" (TC-3.5a, new); the living
  "The router dumps and restores a tenant", scenario "restore is closed by default" (TC-3.5c, the
  empty list beside the absent setting). TC-3.5b is a structure check: `spec(none="tooling")`.

- [x] 3.6 #948's in-process write items ([D-12](design.md#d-12); owner, Q-3). Tier unit. Files:
  `api/entrypoints/kit_writes.py` (new module function `write_planned(kit, authorised, caller,
  planned, *, at)`: the `kit.collaboration(authorised)` block and the one
  `kit.aggregates.write_all` call, with `kit.guard(caller, authorised.caller_access)` and
  `readable=c.readable_referrers`; `KitWrites.write_all` calls it with `at=lambda _: None`);
  `api/entrypoints/transaction_routes.py:TransactionApi.transactions` (calls it with `at=mark`;
  `.importlinter` unchanged, `make check-architecture` green); `tests/unit/api/test_kit_write_all.py`;
  `tests/unit/api/test_transactions_route.py` (TC-3.6a's route half);
  `tests/unit/api/test_kit_aggregates_with.py` (TC-5.7a's test gains its scenario marker; it stays
  in this file). Test first: TC-3.6b red (two matches today). TC-3.6a covers an untested branch of
  today's code and is expected green before the refactor and after it; if it fails with
  `Forbidden` instead of `NotFound`, the kit's answer differs from the route's: the builder stops
  and reports (the PLAN assumes both go through `kit.guard`, so both raise `NotFound`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.6a | `kit.write_all` with a `PUT` of a book outside the caller's grants (no Prohibition on it: a Prohibition is `Forbidden` on both paths); the same operation on `POST …/rp-transactions` | `NotFound` (`test_kit_write_all.py`); the route 404 (`test_transactions_route.py`); the book unchanged |
  | TC-3.6b | `ast-grep run -p '$K.aggregates.write_all($$$)' --lang python rdf_persistence/api/entrypoints/` | one match, in `write_planned` |
  | TC-3.6c | today's `test_kit_write_all.py` and `test_transactions_route.py` cases | unchanged and green |
  | TC-3.6d | TC-5.7a's test (`aclosing`, break after the first book) | its scenario marker; green |

  Spec: `rp-service-api` "The kit's in-process write is the transaction route's write" (TC-3.6a);
  `rp-catalogue` "Aggregates are read by slot value", scenario "a read stopped early" (TC-3.6d).
  TC-3.6b is a structure check: `spec(none="tooling")`. Accept: the table green, #948's last two
  items closable.
- [x] 3.7 Docs, after 3.1 to 3.6. Files: `howto/files.adoc` (the memory per upload, the port's two
  methods); `howto/dump-restore.adoc` and `howto/access.adoc` (the restorer's agent ceiling,
  #948); `reference/upgrade-notes.adoc` (`FileStore` gains two methods, RISK-2); CHANGELOG
  `feat!`. Accept: `make check-docs` green.
- [x] 3.8 Close stage 3 (lead): as "Each stage ends", `make test-containers`; PR
  `feat!: stream file uploads and harden the file routes`.

## Open issues

All answered by the owner, 2026-12-08.

- [x] **Q-1, the streaming parser.** Answer: `python-multipart` as a direct dependency pinned to
  the locked 0.0.34 (the recommended option). Task 3.2 opens with the lead's dependency step.
- [x] **Q-2, `PATCH` or `PUT {member}`.** Answer: `PUT {member}`; DEC-5 amended in place
  (proposal.md, "was `PATCH`"). Checked on 42ae138eb: no route takes `PUT {member}` on a file
  class (the generic replace skips a service-written class, `aggregate_routes.py:175-178`;
  `file_routes.py:233` puts `{member}/content`), so no collision; task 1.5, TC-1.5j and TC-1.5k
  carry it.
- [x] **Q-3, #948's in-process write items.** Answer: fold into stage 3 (not the follow-up the
  planner recommended). Task 3.6 carries them; stage 3 grows by one unit task in two entrypoint
  modules and two test files, within the LARGE appetite.
- [x] **Re-gate before stage 1's first brief** (2026-12-09). Done: run 3's gaps folded in; run 4
  8.98/10, its gaps A to D folded in on the owner's decision, no third run
  ([evidence](evidence/clarity-gate.md#run-4-2026-12-09-after-the-run-3-fold-in-214d5f311)). The re-score after Q-1 to Q-3 gave
  8.85/10 ([run 3](evidence/clarity-gate.md#run-3-2026-12-09-re-score-after-the-owners-answers)):
  D-13 must say where the new code of `file_upload.py` and `route_assembly.py` goes (both near
  300 lines, not in `CEILINGS`), and D-3 must name how the file routes reach `_decline_hint`
  through `refuse_shadowed`. Revise those two and the four small gaps, then re-score; stage 1
  starts only at 9/10 or above.

## Delivery decisions

Kept here, not in `design.md`, which is at its byte budget.

- **Stage 1, 2026-12-09.** `boundary.py` grew +2 in task 1.1 (the import of `file_class_problems`
  as well as the call), not +1: its ceiling is 389, not 388.
- **Stage 1, 2026-12-09.** `route_assembly.py` is in `CEILINGS` (303, `collaboration-for-clients`
  D-2), not "not in `CEILINGS`" as D-13 says; task 1.6 kept it at 303, and task 1.4's move still
  makes the room D-13 counts on.
- **Stage 1, 2026-12-09.** Builders work in their own worktrees without Serena (a worktree is its
  own Serena project, and only the lead's is activated); they read and edit with Read, Edit and
  ast-grep.
- **Stage 1, 2026-12-09.** Task 1.2's golden refresh also took `Assignable` into
  `served_typescript/rp_service.ts`, which develop's golden still lacked
  (`78e0096fc`, the assignable page).
- **Stage 1, 2026-12-09.** Task 1.4's feature is `tests/feature/declined_file_classes.feature`
  (with `tests/feature/test_declined_file_classes.py`), not under `tests/feature/api/`: the
  repository keeps its feature files flat. `route_assembly.py` fell to 271 lines and left `CEILINGS`;
  `declined_file_classes` follows `declined_routes` in both signatures; `python-api.adoc` was
  regenerated (`make docs-reference`) for the new `install_service` docstring.
- **Stage 1, 2026-12-09.** Task 1.5's one-session bytes replace puts the new blob before the session
  that checks the class and writes: a replace refused there (404, 422) deletes the blob through the
  failure path that already undoes a refused write, so nothing stays changed; an upload keeps its
  order (parse, put, write). The lead chose it over a put inside the open session (a callback), as
  D-11 accepts "404 after the body is read". `kit.py`'s ceiling is 658 (+24, the delegate).
- **Stage 1 review (L2+L3), 2026-12-09.** No Critical. The lead promoted L2-1 and L2-2 (no test of
  a `file` part over the class limit, nor of a file between a class tag and a lower setting) to the
  fix pass: TC-1.3h, TC-1.3i. Under the floor, not fixed: L2-3 (TC-1.3f does not count the chunks
  pulled), L2-4 (the hint with a non-empty `prefix` untested), L3-1 (`KitFiles` passes a limit of 0
  where no bytes are written), L3-3 (`service.py` imports the private `_run_at_startup`), L3-4 (a
  bare string as `declined_file_classes` is iterated by character, as `declined_moves` is), L3-5
  (`lift_fixed_routes` would raise `RuntimeError`, unreachable). L3-2 and the cancelled replace go
  to the todos below.
- **Stage 1 check, 2026-12-09.** Pass on 1.1 to 1.7. The first run found three `spec` markers
  naming a scenario where the requirement goes, fixed in `6337275b2`; the second run confirmed the
  fix, found the CHANGELOG entry missing (W-1, added in 1.8) and noted that TC-1.1c's scenario sits
  under task 2.1 in this file while the test already covers it (harmless). `make check-map
  CHANGE=file-routes-per-class` lists 26 uncovered scenarios, all of stages 2 and 3.

- **Stage 2, 2026-12-20.** One builder took tasks 2.1 to 2.7 one after another in the stage
  worktree (the stage's own, so `make generate` ran there); the lead wrote 2.8 (CHANGELOG). The
  served TypeScript golden was refreshed by the lead (`make refresh-served-golden`, additive).
  The lead's `make check-all` failed twice on tests a builder's narrow checks could not see (the
  session's recorded face, the adversarial mutant reader, `FileUpload` built by hand, the shape
  snapshot for `FileCommit`, the cross-test-import guard); one builder fixed them in two passes;
  the third run is green (13127 passed). The first run hit the wrapper's 1800 s limit on a loaded
  machine, so later runs used `QUIET_GATE_TIMEOUT=6600`. `make test-containers` did not run: only
  generated adapter files changed. Task 2.4's load lives in `file_write.py` `add` and `replace`
  (no `_write` there). `FileCommit` and `FileChange` are model classes; the shape snapshot took them.
- **Stage 2 review (L2+L3) and tester, 2026-12-20.** No Critical from either. Under the floor, not
  fixed, carried to the todos below: W1 (class limit skipped when class or `byte_size` unknown,
  `file_reads.py:46`, also found by the tester), W2 (untested `file_content` branches: removed IRI,
  `collected`, missing blob), W3 (validators run before the format check of D-7,
  `file_upload.py:109`), W4 (the loaded graph stays for the sweep after a stale `If-Match` or a
  failed reference check, `file_write.py:83`), tester T1 (a sync validator runs on the event loop,
  `file_hooks.py:82`), T2 (the `FileCommit` shared by the callbacks is mutable). Info: I5 (two
  `spec` markers in `test_after_commit.py` name the wrong scenarios), I6 (a second `FileClasses`
  in `kit_arguments.py:67`), I7 (module ceilings raised: `aggregate_validators.py` +33, `hard.py`
  +6, `boundary.py` +2, commented), I8 (hooks key on the route class, not a stored subclass).

- **Stage 3, 2026-12-20.** One builder took tasks 3.1 to 3.7 one after another in the stage
  worktree (the stage's own, so `make generate` ran there); the lead made the 3.2 dependency step
  (`python-multipart==0.0.34`, `uv lock`, `uv sync`, and the toy library's lock) and closed 3.8.
  Three fix passes: the `check-map` scenario names (the dump tests and five unmarked scenarios;
  the GIVEN of "a replace of an aggregate the caller cannot see" now says a book id with no graph,
  because a caller who enters the tenant but reads no book cannot be built); the face literal of
  `FakeFileStore`, `UploadParts` on the model guard's allow-list (it holds an open spooled file,
  which LinkML has no type for) and two patch markers (X3, X2); the two Criticals below.
  The lead's `make check-all` and `make test-containers` ran on the head after each fix round;
  the last run is green on `4da8cdfad` (13320 passed; 481 container tests), the fix pass 3 head is
  rerun and recorded in the PR body.
- **Stage 3 deviations accepted, 2026-12-20.** S3 `read_into` uses `get_object` and `iter_chunks`
  (HEAD cannot tell a missing bucket from a missing key); quoted-printable uploads are refused;
  `SpoolResponse` closes the buffer in `finally` (a `BackgroundTask` does not run on a client
  disconnect); `kit.content` takes a sink and `kit.restore_tenant` takes `store: str | None`
  (public-interface changes planned by RISK-2, in the upgrade notes and the `feat!` entry);
  TC-3.5b and TC-3.6b are Python text scans (`spec(none="tooling")`); TC-3.6a uses a `PUT` of an
  aggregate with no graph; W4 is documented in RISK-3 and the graph is not deleted.
- **Stage 3 review (L2+L3, L4+L5) and tester, 2026-12-20.** The lead promoted two findings to
  Critical, with a reason, and had them fixed in one pass (`54bce0d22`): a multipart boundary over
  70 characters or empty gave an unhandled 500 (tester, reproduced; L4 W2), and a cancel after the
  commit deleted a blob the committed aggregate names, losing data (L2 W1, L4 W1; TC-3.4f). Under
  the floor, not fixed, listed in issue #1112: L4 W3 and W4, I1 to I7; the tester's base64 chunking
  warning, `write_planned` and the `is_service_written` check, the drip body; L2+L3's infos (the
  bytes-replace limit, the upgrade note for threaded validators, the BytesIO round trip, D-10 and
  D-11 wording).

### Todos from stage 2

- [x] **Stage 3: the class limit in `file_content`.** Fall back to the global cap, or refuse, when the
  stored class or `byte_size` is unknown (W1 and the tester); fits "bounded and hardened".
- [x] **Stage 3: the loaded graph after a refused replace.** Delete it, or widen RISK-3 (W4), and add
  to TC-2.4e that the old graph stays and no new one is left.
- [x] **Stage 3: the order of the upload checks.** Format check (D-7) before the validators (D-6), or
  record the order in D-7 (W3); run a sync validator off the event loop or document it (T1); give
  each callback its own copy of `FileCommit`, or freeze it (T2).
- [x] **Tests under the floor.** Cases for the removed IRI, the `collected` path and a missing blob in
  `file_content` (W2); correct the two `spec` markers in `test_after_commit.py` (I5).

### Todos from stage 1

- [ ] **Stage 2 or 3: the limit on a bytes replace** (left as is in stage 3; carried to #1112). A replace is bounded by the route class's
  `limit_of`, not by the stored class's: a derived class with a lower `rp_max_file_bytes` is not
  held to it on replace (review L3-2). Decide which applies and test it; the spec is silent.
- [x] **Task 3.x (D-11 cancelled upload): cover `FileWrite.replace` too.** The bytes replace puts
  the blob before its session; a `CancelledError` there passes `except Exception` and leaks the
  blob. D-11's shielded delete must cover the replace path, not only `upload`.

## Roadmap

stage 1: 1.1 · 1.2 · (1.3 ∥ 1.6) · 1.4 · 1.5 · 1.7 · 1.8 —
stage 2: 2.1 · 2.2 · 2.3 · (2.5 ∥ 2.6) · 2.4 · 2.7 · 2.8 —
stage 3: 3.1 · 3.2 · 3.3 · 3.4 · (3.5 ∥ 3.6) · 3.7 · 3.8.

Tasks in parallel (∥) edit disjoint files; every other pair shares a file (`file_upload.py`,
`service.py`, `file_routes.py`, `tenant_dump_routes.py`) and runs in the order given. Task 3.6
touches none of stage 3's other files.
