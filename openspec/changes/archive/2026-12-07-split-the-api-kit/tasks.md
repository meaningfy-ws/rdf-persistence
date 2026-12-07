> Derives from: EPIC `split-the-api-kit` (proposal.md), backlog B6 of the toolkit critical review. Decisions: DEC-1 to DEC-15 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-12 ([design.md#decisions](design.md#decisions)). Q-B6-1 to Q-B6-8 and Q-25 answered by the developer, option (a) each, 2026-12-04 ([inputs/qa.md](inputs/qa.md)). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit, never run by
hand `make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or
`uv sync` in a shared worktree. Commit body `Refs: split-the-api-kit <task> <D-n>`. Review set for
LARGE per `epic-delivery`; the checker per stage; at stages 4 and 5 the security lens reads every
new route against [D-7](design.md#d-7) and DEC-9.

**Moves** (stages 1 to 3). A move task moves the symbols its row of D-1, D-2 or D-3 names, by
symbol (Serena), bodies unchanged (DEC-3); its "test first" is the edited test files' imports from
the new module, red with `ImportError` before the move, green after. The tasks of a stage run one
after another (each edits the face).

**`rp-manifest.json` inputs.** Tasks 4.2, 4.3 and 5.1 edit
`rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` (and 5.1
`rdf_persistence/model/technical/iris/rp_iris_services.yaml`): each such edit stops every pytest
session until `make generate` runs, so each builder works in its own worktree and runs
`make generate` there after the edit; the regenerated code goes into its commit. They run one after
another. No other task edits an input, and no task adds a dependency (D-9 uses the standard
library). The toy schema is not edited: its file class `Scan`
(`tests/fixtures/library/scans.yaml:23-29`) already exists.

**Tests moved or rewritten.** None moved, renamed, removed or rewritten. Edited only as
[D-6](design.md#d-6) allows; each still runs in its lane as today (`tests/unit/**` unit lane,
`tests/feature/**` feature lane, `tests/integration/**` `make test-containers`) and proves what it
proved. `tests/unit/api/test_comment_routes_adversarial.py:58-62` checks only paths naming
`rp-comments`; the new `…/comments` routes do not, so it stays green unchanged and keeps proving
that a comment has no generic aggregate route.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): each new test gets
its row; each ADDED scenario of `specs/` is named by at least one row. Builders list their new test
ids; the lead adds the rows in the stage's close task.

**Each stage starts** (lead): branch `refactor/split-the-api-kit-<n>` (stages 1 to 3) or
`feat/split-the-api-kit-<n>` (4, 5) from `develop`; confirm the stage's dependencies merged
(proposal, *Dependencies and position*); re-read the line numbers of the stage's map and the rows of
D-6 by symbol and fold drift into the brief (RISK-2); `grep -rn` the moved module's dotted path and
file path in `tests/` for text pins not in D-6 and add them; `make reindex`; GitNexus impact on the
symbols the stage moves; a HIGH or CRITICAL impact goes to the developer before the brief.
**Each stage ends** (lead, its close task): the face's ceiling lowered to its measured lines;
the CHANGELOG *Unreleased* entry extended (moved paths, new routes); scenario-map rows;
`make check-all`; the review set and the checker; GitNexus `detect_changes`; PR into `develop`.

## 0. Before stage 1

- [x] 0.1 EPIC and PLAN written (planner, 2026-12-04). Accept:
  [evidence/clarity-gate.md](evidence/clarity-gate.md) at or above 8.8 (R-0005).
- [x] 0.2 The developer's answers to Q-B6-1 to Q-B6-8 and Q-25 folded in: option (a) each, no
  re-plan needed (planner, 2026-12-04). Open: the developer signs off the scenarios of `specs/`
  before stage 4 (lead).

## 1. Stage 1: `Documents`

- [x] 1.1 The face test and the contract snapshot (the snapshot is the existing
  `test_openapi_served.py`, DD-5) ([D-5](design.md#d-5)). Tier unit. Files:
  `tests/unit/api/test_api_faces.py`, `tests/unit/api/test_openapi_snapshot.py`,
  `tests/unit/api/data/openapi-toy.json` (new), `Makefile` (`refresh-openapi-snapshot`, which
  rewrites the JSON from the toy service). Test first: `face_of(obj)` on a planted class with
  one extra keyword, red naming the member; the snapshot compared with a planted copy missing one
  operation, red with the diff.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1a | `Documents`, `ServiceKit`, `DocumentApi`, `build_router`, `install_openapi`, `install_service` on `develop` | pass; B5's `checked_session`, `caller_session`, `caller_of`, `guard` listed |
  | TC-1.1b | a planted `ServiceKit` copy with `dump_tenant(self, tenant, out, extra=None)` | fails naming `dump_tenant` |
  | TC-1.1c | the toy OpenAPI document with one operation removed | fails showing the operation |

  Accept: green on `develop` before any move.
- [x] 1.2 `document_scope.py`, `document_classes.py` (rows of [D-1](design.md#d-1)), after 1.1.
  Files: the two modules (new), `documents.py`, `.importlinter` (`document-parts`, D-4),
  `tests/unit/testkit/test_model_guard.py` (`DocumentScope` in `HAND_WRITTEN`, D-6),
  `tests/unit/api/test_toolkit_wiring_adversarial.py:46`, `tests/unit/api/test_iri_policy_wiring.py:85`
  (D-6). Test first: the two edited accessors red (`AttributeError`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2a | the two edited tests | green, expected values unchanged |
  | TC-1.2b | `make check-architecture` | `document-parts` green |

- [x] 1.3 `plain_bodies.py`, `part_settling.py` (D-1), after 1.2. Files: the modules (new),
  `documents.py`, `tests/unit/persistence/test_jsonld_threads.py:72`,
  `tests/unit/api/test_router_hardening.py:140-144` (D-6). Test first: both red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3a | the edited tests | green; the patches reach the call sites (the test's own assertion) |
  | TC-1.3b | `test_module_size.py` | each module at most 300 lines, else D-1's doubles fallback |

- [x] 1.4 `body_parsing.py`, `document_render.py` (D-1), after 1.3. Files: the modules (new),
  `documents.py`; the 22 test files importing `Documents` unchanged. Test first: the face test
  with `Documents.parse` removed from the face, red; restored as a delegate, green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4a | `test_api_faces.py`, `test_openapi_snapshot.py` | green |
  | TC-1.4b | `uv run pytest tests/unit/api/test_documents.py` | green unchanged |

- [x] 1.5 Close stage 1 (lead): if B10's allowed-import test is on `develop`, the six new modules
  added to its list (RISK-10); `documents.py`'s ceiling to its measured size (off the list at 300
  or under; [D-6](design.md#d-6)); CHANGELOG ([D-12](design.md#d-12)); `make check-all`; review
  set; checker; PR `refactor: split Documents into parts behind its face`.

## 2. Stage 2: `ServiceKit`

- [x] 2.1 The parts test and `kit_wiring.py` ([D-2](design.md#d-2), [D-5](design.md#d-5)). Files:
  `tests/unit/api/test_api_parts.py` (new), `kit_wiring.py` (new), `kit.py`, `.importlinter`
  (`kit-parts`), `test_model_guard.py` (`KitParts`, D-6). Test first: the parts test on a planted module reading `kit._tenancy`, red naming
  the line.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1a | planted `kit._x` read; planted run-time `import …kit` | each red, naming module and line |
  | TC-2.1b | `ServiceKit(...)` built by `tests/toy_service.py` | the 32 attributes the same objects' types as before (face test green) |

- [x] 2.2 `kit_events.py`, `kit_access.py` (D-2), after 2.1. Files: the modules (new), `kit.py`.
  Test first: `test_receive.py` with `KIT_LOGGER` imported from `kit_events`, red; then green, the
  name unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2a | `tests/unit/api/test_receive.py`, `tests/feature/test_observability.py` | green; records on `rdf_persistence.api.entrypoints.kit` |
  | TC-2.2b | B5's tests of `checked_session`, `caller_session`, `caller_of` | green unchanged |

- [x] 2.3 `kit_tenants.py`, `kit_files.py`, `kit_lookup.py`, `kit_collaboration.py` (D-2), after
  2.2. Files: the modules (new), `kit.py`, `test_toolkit_wiring_adversarial.py:86-87` (D-6). Test
  first: the edited patch target red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.3a | `test_toolkit_wiring_adversarial.py` | green; the patched `restore` is the one called |
  | TC-2.3b | `test_assignee_release.py` (instance patches of `release_assignees`, `view`) | green unchanged |
  | TC-2.3c | `test_api_parts.py`, `test_api_faces.py`, `test_openapi_snapshot.py` | green |

- [x] 2.4 Close stage 2 (lead): `kit.py`'s ceiling (D-2's fallback at 600); CHANGELOG; `make
  check-all`; review set; checker; PR `refactor: split ServiceKit into parts behind its face`.

## 3. Stage 3: the router and its OpenAPI

- [x] 3.1 `route_docs.py`, `tenant_openapi.py`, `aggregate_openapi.py`, `openapi_components.py`
  ([D-3](design.md#d-3)). Files: the modules (new), `openapi.py`, `router.py`, `sse.py`,
  `catalogue_routes.py`, `prefix_routes.py` (top-level imports of the public names),
  `tests/unit/api/test_openapi.py:15` (D-6). Test first: `prefix_routes.py`'s import of
  `route_docs.ref` red before the move.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.1a | `test_openapi_snapshot.py` | equal |
  | TC-3.1b | `tests/unit/package/test_technical_split.py` (patches `openapi.served_folders`) | green unchanged |
  | TC-3.1c | `rg "from rdf_persistence.api.entrypoints.openapi import _" rdf_persistence` | no match |

- [x] 3.2 `router.py` face, `route_assembly.py`, `reach_queries.py` (D-3), after 3.1. Files: the
  modules, `service.py`, `prefix_routes.py` (`read_model` imported at the top, the local import
  `:131-132` gone), D-6's rows for `build_router`, `collection_items`. Test first: the edited
  imports red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.2a | `ast-grep` for an `import` inside a function body in `prefix_routes.py` | none |
  | TC-3.2b | `test_public_surface.py` | green; `limited_body.__module__` is `…entrypoints.router` |

- [x] 3.3 `document_api.py`, `reach_api.py`, `workflow_routes.py`, `aggregate_routes.py` (D-3),
  after 3.2. Files: the modules, `route_assembly.py`, D-6's `DocumentApi` rows. Test first: the
  edited imports red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.3a | `test_cascade_delete_route.py`, `collection_members_library.py` users | green; `DocumentApi(...).members` answers as before |
  | TC-3.3b | `test_openapi_snapshot.py`, `test_api_faces.py` | green |

- [x] 3.4 `tenant_routes.py`, `transaction_routes.py` (D-3), after 3.3. Test first: the face test
  with `TenantApi.transactions` removed, red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.4a | the transaction route tests of `tests/unit/api/` | green unchanged |
  | TC-3.4b | `test_module_size.py` | every module of D-3 at most 300 lines |

- [x] 3.5 F-P1B-011 in the OpenAPI ([D-3](design.md#d-3), DEC-9), after 3.4. Files:
  `workflow_routes.py`'s and `transaction_routes.py`'s docs, `tests/unit/api/test_openapi.py`
  (new case), the snapshot retaken. Test first: the new case asserting the sentence in both
  operations' descriptions, red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.5a | the move and the transaction operation | each description holds D-3's sentence |
  | TC-3.5b | the snapshot's diff, read by the lead | only those two descriptions changed |

- [x] 3.6 The first consumer's routes (lead; DEC-12, Q-25 (a)), before stage 4. Read the
  consumer at its pinned commit; list each route of its own whose method and path a family of
  [D-7](design.md#d-7) would repeat, or whose feature a family would serve. Accept: the list in
  `inputs/consumer-routes.md` of this change; the developer told which families the consumer
  would decline or which routes it would drop; nothing sent outside without consent.
- [x] 3.7 Close stage 3 (lead): ceilings of `router.py`, `openapi.py`; CHANGELOG (the renamed
  helpers listed); `make check-all`; review set; checker; PR `refactor: split the router and its
  OpenAPI by route family`.

## 4. Stage 4: threads, comments, assignees

- [x] 4.1 Declined families and the route contract ([D-4](design.md#d-4), [D-11](design.md#d-11)).
  Done; the contract and TC-4.1c moved to 4.2 and 4.3 (DD-19).
  Layer: entrypoints. Files: `service.py` (`declined_routes` taken and passed; its shadowed-route
  check moved out, D-11, so it stays at or under 315), `route_assembly.py`, `.importlinter`
  (`toolkit-route-modules`), `tests/unit/api/test_declined_routes.py` (new), the face test
  (`install_service` gains `declined_routes`). Test first: TC-4.1b red (no keyword).

  | ID | Input | Expected |
  |---|---|---|
  | TC-4.1a | `declined_routes={"comment"}` | `ValueError` naming `comment` |
  | TC-4.1b | `declined_routes={"comments"}`, then `POST …/b1/comments` | 404 as for any unserved path; no operation in the OpenAPI |
  | TC-4.1c | a consumer route `POST …/{id}/comments` added after `install_service` | `ValueError` at start-up naming both |

- [x] 4.2 Threads and comments ([D-7](design.md#d-7), [D-8](design.md#d-8)), after 4.1. Own
  worktree, `make generate` (`CommentRequest`, `ThreadPage`). Files: `rp_api_entrypoints.yaml`,
  new `thread_routes.py` (routes and docs), `route_assembly.py` (mounts it unless declined), `openapi_components.py` (`component_roots`),
  `tests/unit/api/test_thread_routes.py` (new), `tests/feature/thread_routes.feature` and its steps (new). Test first:
  "a reviewer comments on a book" red (404).

  | ID | Input | Expected |
  |---|---|---|
  | TC-4.2a | `reviewer` (annotate) posts `{"body_value":"Check the dates"}` | 201, the stored comment; it is in `GET …/comments` |
  | TC-4.2b | `reader` posts | 403, nothing stored, body not read |
  | TC-4.2c | caller who sees nothing of b1 posts | 404 |
  | TC-4.2d | comment with audience `librarian`; `reader` reads the thread | not listed; a `librarian` sees it |
  | TC-4.2e | reply with `replies_to` an IRI that is no comment in b1's thread | 404, nothing stored |
  | TC-4.2h | audience `nosuchrole`; empty `body_value` | 422; 422 |
  | TC-4.2i | a toy schema without `rp_discussion` | no `…/comments` route, no operation |
  | TC-4.2f | body `text/plain`; body missing `body_value` | 415; 422 |
  | TC-4.2j | a comment on a target written by the toolkit (`rp_writes: toolkit`; reachable only through a retyped aggregate, as the route's class check answers 404 first) | 422, nothing stored (`Collaboration.comment`; stage 4 review F1) |
  | TC-4.2g | `GET`, `PUT`, `DELETE` on the comment's IRI through the generic routes | refused as today (`rp-discussion`; proven by `test_comment_routes_adversarial.py::test_the_generic_router_has_no_route_for_comments_whatever_the_method`) |

- [x] 4.3 Assignees ([D-7](design.md#d-7), [D-8](design.md#d-8)), after 4.2. Own worktree,
  `make generate` (`AssigneesRequest`, `AssignmentPage`). Files: `rp_api_entrypoints.yaml`, new
  `assignee_routes.py`, `route_assembly.py` (mount), `openapi_components.py`, `tests/unit/api/test_assignee_routes.py` (new),
  `tests/feature/assignee_routes.feature` and steps (new). Test first: "a librarian assigns a
  reviewer" red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-4.3a | `librarian` puts `{"assigned_to":[<reviewer>]}` with the current `ETag` | 200, new `ETag`; `GET …/assignments` lists one `Assignment` |
  | TC-4.3b | stale `If-Match`; none | 409; 428 |
  | TC-4.3c | `reader` puts | 403 |
  | TC-4.3d | a class under a non-assignable workflow | no `PUT …/assignees`; `GET …/assignments` served |
  | TC-4.3e | a class under no workflow | neither route |
  | TC-4.3f | a principal that is not an IRI; an added principal who may not read | 422 |

- [x] 4.4 Through B5's point (DEC-9, [D-4](design.md#d-4), [D-7](design.md#d-7)), after 4.3. Tier unit. Files:
  `tests/unit/api/test_route_modules_reach.py` (new). Test first: a planted route module calling
  `kit.session(` red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-4.4a | `rg "kit\.session\(|tenant_session\(" rdf_persistence/api/entrypoints/{thread,assignee}_routes.py` | no match |
  | TC-4.4b | `make check-architecture` | `toolkit-route-modules` green |

- [x] 4.5 Docs ([D-12](design.md#d-12)), after 4.4: the how-to's comments and assignees sections,
  `questions.adoc`, `architecture/api.adoc`. Accept: `make check-docs` (the checker) green; no
  consumer term.
- [x] 4.6 Close stage 4 (lead): the snapshot's diff against stage 3's read: only added
  operations and components; CHANGELOG; scenario-map rows; `make check-all`; review set with the security lens;
  checker; PR `feat: serve threads, comments and assignees over REST`.

## 5. Stage 5: file content, tenant dump and restore

- [x] 5.1 The settings, the bodies, the store pre-check ([D-8](design.md#d-8),
  [D-10](design.md#d-10), DEC-8, DEC-14, DEC-15). Own worktree, `make generate`. Files:
  `rp_iris_services.yaml` (`max_file_bytes`, `tenant_restorer_roles`), `rp_api_entrypoints.yaml`
  (`TenantCreate.store`), `tenant_routes.py` (`require_wired_store`; `store` passed to
  `tenancy.create`), `kit_access.py` and `kit.py` (`require_tenant_restorer` and its delegate; the
  face test gains it), `auth.py` (`Gate.tenant_restore()`),
  `tests/unit/api/test_tenant_store_route.py`, `tests/unit/access/test_tenant_restorer.py` (new).
  Test first: TC-5.1a red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-5.1a | `POST /tenants` with `"store": "second"` (wired) | 201; the tenant's database on `second` |
  | TC-5.1b | `"store": "nowhere"` | 422 "not a wired store", the body naming neither `default` nor `second`; `Tenancy.create` not called |
  | TC-5.1c | no `store` | `default`, as today |
  | TC-5.1d | `ServiceSettings()` | `max_file_bytes == 104857600` (33554432 since DD-26); `tenant_restorer_roles is None` |
  | TC-5.1e | `require_tenant_restorer` with the setting `None`; `["restorer"]` and a caller holding the global role `restorer`; `["*"]` | `Forbidden`; passes; passes |

- [x] 5.2 The upload service and the file routes ([D-7](design.md#d-7), [D-9](design.md#d-9)),
  after 5.1. Files: new `api/services/file_upload.py`, `kit_files.py` (`upload`, `content`),
  `kit.py` (two delegates; the face test gains them), new `file_routes.py`, `route_assembly.py` (mount),
  `tests/unit/api/test_file_routes.py`, `tests/unit/api/test_file_upload.py` (new),
  `tests/feature/file_routes.feature` and steps (new); the toy's existing file class `Scan`
  (`tests/fixtures/library/scans.yaml:23-29`, not edited). Test first: "upload a scan" red (405).

  | ID | Input | Expected |
  |---|---|---|
  | TC-5.2a | to `…/scans`: `file` (120 kB of random bytes holding lone `\r` and lone `\n` and ending in `\r\n`, `application/pdf`) + `document` `{"scan_of":"<b1>"}` | 201; the aggregate's `byte_size` 122880, `sha256` equal to the SHA-256 of the bytes sent, `uploaded_by` the caller; `GET …/content` the same bytes with `X-Content-Type-Options: nosniff` |
  | TC-5.2k | a body that is not valid multipart; a body without its closing boundary; a third part; a part named `other` | 422 each, nothing stored |
  | TC-5.2l | the IRI of a book (another class) at `GET`, `PUT …/scans/{id}/content` and `DELETE …/scans/{id}` | 404 each; the book unchanged, no blob read or deleted |
  | TC-5.2m | file name `rapport été.pdf` | `Content-Disposition` holds `filename*=UTF-8''rapport%20%C3%A9t%C3%A9.pdf` and an ASCII `filename` fallback |
  | TC-5.2n | file name holding `\r\n` or U+0000; a name of 256 bytes | 422; 422 |
  | TC-5.2o | `DELETE` refused because another aggregate refers to the scan | 409 `in-use`, naming only referrers the caller may read (`readable=`) |
  | TC-5.2b | `document` holding `sha256` | 422 naming `sha256` |
  | TC-5.2c | a file one byte over `max_file_bytes` | 413; no blob in the fake store |
  | TC-5.2d | a validator refuses the document | its status; the blob deleted (fake store empty) |
  | TC-5.2e | the fake file store armed to fail `put` | 503; no aggregate |
  | TC-5.2f | `PUT …/content` with the current `ETag` | 200; new bytes served; the old blob deleted |
  | TC-5.2g | `DELETE …/{id}` with the `ETag` | 204; blob gone |
  | TC-5.2h | a `reader` posts; reads the content | 403; 200 |
  | TC-5.2i | body `application/json` | 415 |
  | TC-5.2j | the blob deleted behind the aggregate, then `GET …/content` | 404 "the file's content is missing" |

- [x] 5.3 Dump and restore routes ([D-7](design.md#d-7), [D-10](design.md#d-10)), after 5.2.
  Files: new `tenant_dump_routes.py`, `route_assembly.py` (mount), `tests/unit/api/test_tenant_dump_routes.py` (new),
  `tests/feature/tenant_dump_routes.feature` and steps (new). Test first: "an administrator
  dumps a tenant" red.

  | ID | Input | Expected |
  |---|---|---|
  | TC-5.3a | with `tenant_restorer_roles=["restorer"]` set in the test's settings: an administrator of t1 holding the global role `restorer` gets `GET /tenants/t1/dump`, then posts the bytes to `POST /tenants/restore` | 200 `application/gzip`; 201, a new tenant with the same aggregates and blobs |
  | TC-5.3b | `GET …/dump` by a caller with `modify` only | 403 |
  | TC-5.3c | restore by a caller who may create tenants but whose global roles meet no `tenant_restorer_roles`; the setting absent | 403, the body not read, no tenant; 403 |
  | TC-5.3d | restore body over `max_restore_bytes` (compressed, counted while copied); not a dump | 413 with at most 16 MiB held in memory; 422; no tenant left |
  | TC-5.3e | restore with `?store=nowhere` | 422, nothing read |
  | TC-5.3f | dump of a tenant being deleted | 409 |

- [x] 5.7 `aggregates_with` closable early (#888, DD-23). Files: `kit.py` (the face's return type
  and docstring), `tests/unit/api/test_aggregates_with_close.py` (new). Test first: TC-5.7a red
  under `make lint check-quality`'s mypy.

  | ID | Input | Expected |
  |---|---|---|
  | TC-5.7a | `async with aclosing(kit.aggregates_with(checked, Book)) as it: async for b in it: break` | type-checks under mypy strict; the checked session closed before the `async with` exits |

- [x] 5.8 The public in-process write (#759, DD-23). Files: new `kit_writes.py`, `kit.py` (one
  delegate; the face test gains it), `.importlinter` (`kit-parts`), `tests/unit/layout_table.py`,
  `tests/unit/api/test_kit_write_all.py` (new). Test first: TC-5.8a red (`AttributeError`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-5.8a | a toy class with a registered write transformer; `kit.write_all(checked, [create])` | the stored aggregate carries the transformed slot, as a `POST` of the same body gives |
  | TC-5.8b | an aggregate validator refuses one of two writes | its refusal raised; nothing stored |
  | TC-5.8c | a caller whose rights do not cover the write | `Forbidden` or `NotFound` as the route answers; nothing stored |

- [x] 5.9 A fixed sub-path ahead of a class's `{id}` route (#788, DD-23). Files:
  `route_assembly.py` (`lift_fixed_routes`), `service.py` (one call in the lifespan),
  `tests/unit/api/test_fixed_sub_paths.py` (new). Test first: TC-5.9a red (404).

  | ID | Input | Expected |
  |---|---|---|
  | TC-5.9a | after `install_service`, the consumer adds `GET /{tenant_segment}/{t}/books/workflow` | its handler answers; `GET …/books/{id}` still reads a book |
  | TC-5.9b | the consumer's route repeats a toolkit route's method and path | start-up still stops (`refuse_shadowed`) |
  | TC-5.9c | a consumer `POST …/books/workflow` (no toolkit `POST` with that shape) or a route of another length | left where it is |

- [x] 5.4 (folded into 5.2 and 5.3, DD-23, DD-24) Through B5's point, after 5.2, 5.3: `test_route_modules_reach.py` extended to
  `file_routes.py`, `tenant_dump_routes.py`; `toolkit-route-modules` gains them. Accept:
  TC-4.4a and TC-4.4b on the four modules.
- [x] 5.5 Docs, after 5.4: the how-to's files and dump sections (`max_file_bytes`,
  `declined_routes`), `user-manual` settings page names `max_file_bytes`. Accept: `make
  check-docs` green.
- [x] 5.6 Close stage 5 (lead): the snapshot's diff against stage 4's read (added operations,
  `TenantCreate.store`, the components only); CHANGELOG; scenario-map rows; `make check-all`; `make test-containers` (the
  S3 file store and the dump over containers); review set with the security lens; checker; PR
  `feat: serve file content and tenant dump and restore over REST`.

## 6. After merge

- [x] 6.1 Consumer trace (lead, through the developer; nothing sent without consent): the moved
  deep paths, the new families and `declined_routes`, the routes of `inputs/consumer-routes.md`
  (task 3.6), this change id to name (D-12 of the repository). Done in the close (2026-12-07):
  nothing sent. The consumer note is drafted (`temp/b6-consumer-note.md`), filed by the
  coordinator on the owner's yes.

## Open issues

Todos for what this change leaves (R-0012); each names what is to be done and why. Each is
handed over: drafted in the close, filed by the coordinator on the owner's yes (P-0057). They are
grouped into five draft issues: d1 the kit and router API debt, d2 memory and streaming of files
and dumps, d3 stage 5's hardening, d4 test and tooling hygiene, d5 features deferred to a story.

- [x] `install_service`'s 23 keywords (F-P1B-003, DEC-10): group the hooks and ports after B10
  decides what is configured. Why: every composition root changes once, not twice. Handed over: draft issue d1.
- [x] The root package's three name lists (F-P7-012, DEC-10): derive `INDEXED_NAMES` and the lazy
  map from one declaration, in the reference EPIC. Why: 228 parametrised cases guard a hand list. Handed over: draft issue d1.
- [x] The entrypoints' deep imports (F-P1B-008, DEC-11): route the existing handlers through
  `api/services` and test the router on that port. Why: B6 only stops new debt. Handed over: draft issue d1.
- [x] The dump off the event loop (RISK-11): `tenant_dump` takes an async stream, then the dump
  route writes in a thread. Why: a large dump spills to disk on the loop. Handed over: draft issue d2.
- [x] A streaming `FileStore` port (RISK-5): `put` and `get` over streams, then the file routes
  stream. Why: memory per upload is bounded only by `max_file_bytes`. Handed over: draft issue d2.
- [x] Anchored comments (`oa:Selector`, F-P5-007): the comment route takes a selector once the
  library does. Why: S3's anchoring stays missing. Handed over: draft issue d5.
- [x] Routes for the sweep and application data, if a story asks (DEC-6). Why: R-0021. Handed over: draft issue d5.
- [x] Fold `tests/unit/persistence/test_session_face.py`'s own copy of the face helper into
  `tests/face_helpers.py` (found in task 1.1). Why: two copies of one comparison drift apart. Handed over: draft issue d4.
- [x] Parameter objects for `Documents.parse` and `BodyParser.parse`, `_parsed` (found in task
  1.4): their six or seven parameters keep `documents.py` and `body_parsing.py` on `ruff.toml`'s
  PLR0913 debt list. Why: a move may not change a signature (DEC-3), so the debt moved with them. Handed over: draft issue d1.
- [x] The parts of `Documents` talk through public names (stage 1 review, L3): make the members
  one part calls on another public, move `_tagged`, `_bound`, `_type_of`, `_part_class` to a
  module named for them, drop the uncalled `DocumentClasses._part_predicates`, give
  `DocumentScope` `eq=False` and a note that its frame caches are mutable. Why: DEC-3 forbade it
  in the move. Handed over: draft issue d1.
- [x] A positive control in `test_router_hardening.py` (stage 1 review, L2): a plain body records
  `["typed", "expanded"]`. Why: a patch that misses its call site passes today. Handed over: draft issue d4.
- [x] Stale pointers (stage 1 review): `rdf_persistence_generation/components.py:76` names
  `services.documents.TYPE_KEYS`; `tests/perf/test_write_costs.py:125,134` patch
  `documents.validate_warm`, which no longer exists. Why: both mislead the next reader. Handed over: draft issue d4.
- [x] The parts test misses a cached kit attribute in a part's `__init__` and a private read
  through an alias of the kit (stage 2 review, L3): flag both, a planted case each. Why: D-2's
  "read the kit at call time" is checked by reading only. Handed over: draft issue d4.
- [x] The comment above `kit-parts` in `.importlinter` says two ignored edges; it lists six (stage
  2 review, L3). Why: it misleads the next reader. Handed over: draft issue d4.
- [x] The router face's shared helpers public (stage 3 review, L3 S3; DD-17): `_read`,
  `_version_reader`, `_operation_marker`, `_media_type_of`, `_last_segment` are imported by
  `document_api`, `workflow_routes`, `transaction_routes`; name `openapi.py`'s two missing parts
  (`filter_openapi`, `route_doc_constants`) in its docstring (L2 S1). Why: the parts' interface
  is private names, and the face's docstring misleads. Handed over: draft issue d1.
- [x] `predicate(LABEL)` once per `DocumentApi` again (stage 3 review, L3 S2), if a profile shows
  it: each reach request builds a `ReachApi` and looks it up. Why: start-up work moved into
  requests. Handed over: draft issue d4.
- [x] An upgrade note for this change's moved deep paths (stage 3 review, L2 S4), in
  `reference/upgrade-notes.adoc` at the release that ships stages 1 to 3. Why: the page requires a
  note whenever the changelog asks for an import change. Done: the upgrade notes of 0.36.0 and
  0.37.0 point to the CHANGELOG's lists.
- [x] The service agent's provenance on a comment or upload (`enforcement-in-the-core` open issue):
  B8 needs it. Why: the activity names the user only. Handed over: draft issue d5.
- [x] Who may read the assignment history (stage 4 review, L1 W2): today `read` on the aggregate
  shows every change, its agent and the principals, and the history outlives a delete. The owner
  confirmed D-7 as written (2026-12-07, "I accept your recommendations"): no change.
- [x] One mount site for the member route modules (stage 4 review, L3 S3, S4): mount
  `thread_routes` from `aggregate_routes` beside `assignee_routes` with the same `DocumentApi`,
  and make the `DocumentApi` members the route modules call public. Why: two mount sites, a
  second `DocumentApi` per class, and private names as the modules' interface. Handed over: draft issue d1.
- [x] Small guards on stage 4's routes (stage 4 review, L2 S5, L1 S3): a bad-query case for
  `GET …/comments`; a type guard so `declined_routes="comments"` names the mistake. Why: the
  shared shape is proven on the assignments route only, and a bare string fails naming `c`. Handed over: draft issue d4.
- [x] `component_roots` per mounted family (stage 4 review): leave out a declined family's
  components, and the assignment bodies for a schema with no assignable workflow. Why: the
  document keeps components no operation references. Handed over: draft issue d1.
- [x] Shared response helpers for the file and dump routes (stage 5 review, L1 S1, L4 W5, L4 W3,
  W4, S2): one `Content-Disposition` helper and header constant, one blob-delete helper taking
  the face's `log`, the family names declared once, `max_file_bytes` from the kit's limits. Why:
  each is written two to four times and already drifts. Handed over: draft issue d3.
- [x] `lift_fixed_routes` finds the toolkit's routes by identity, as `refuse_shadowed` does, and
  the how-to says a lifted route is the consumer's, outside the toolkit's gate, moved at start-up
  only (stage 5 review, L1 S2, S3, L3 S2). Why: an equal route would move the splice point. Handed over: draft issue d3.
- [x] The restorer's agent ceiling in the docs and a `[]` case (stage 5 review, L2 W4). Why: the
  check applies `modify` on the agent too, which no page says. Handed over: draft issue d3.
- [x] Stage 5's untested branches (stage 5 review, L2 S1 to S4): the 409 of a dump that a deletion
  overtakes, a base64 part, TC-5.8c's `NotFound`; TC-5.7a's test lives in
  `test_kit_aggregates_with.py`. Why: each is documented behaviour with no test. Handed over: draft issue d3.
- [x] One call of `Aggregates.write_all` for the transaction route and `KitWrites` (stage 5 review,
  L3 S1). Why: two copies of the guard wiring drift. Handed over: draft issue d3.
- [x] A cancelled upload deletes its blob, and the dump's buffer closes when the response is never
  sent (stage 5 review, L4 S1, S3). Why: both now wait for the sweep or the garbage collector. Handed over: draft issue d2.
- [x] One session for a file replacement (stage 5 review, L4 S5) and no keyword dict for `store`
  (L4 S4). Why: four sessions check the class three times. Handed over: draft issue d2.
- [x] A stable blank-node order in the generated `shapes.ttl` (stage 4): each `make generate`
  rewrites thousands of lines for a few added shapes. Why: the diff hides what changed. Handed over: draft issue d4.

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 1.5 · [x] 2.1 · [x] 2.2 · [x] 2.3 · [x] 2.4 · [x] 3.1 · [x] 3.2 · [x] 3.3 · [x] 3.4 · [x] 3.5 · [x] 3.6 · [x] 3.7 · [x] 4.1 · [x] 4.2 · [x] 4.3 · [x] 4.4 · [x] 4.5 · [x] 4.6 · [x] 5.1 · [x] 5.2 · [x] 5.3 · [x] 5.4 · [x] 5.5 · [x] 5.6 · [x] 5.7 · [x] 5.8 · [x] 5.9 · [x] 6.1

## Verification

Each ADDED scenario of `specs/` maps to a test in `tests/audit/scenario-map.csv`; `make check-all`
green at each stage; the face test and the OpenAPI snapshot green at every split stage with no
retake but 3.5's; `make test-containers` green at stage 5; `openspec validate split-the-api-kit
--strict` green.
