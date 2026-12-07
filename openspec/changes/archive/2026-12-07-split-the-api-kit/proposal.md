<!-- Parents: backlog EPIC B6 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 5, approved by the owner 2026-12-04); the owner's
     option B (analysis/p6-generate-or-configure.md, § Owner's decision; record-rules-and-decisions
     DEC-1); enforcement-in-the-core DEC-1, DEC-12; split-the-session DEC-2 to DEC-5 (the pattern);
     capabilities rp-service-api, rp-package-boundaries. Seeds: inputs/seed.md, inputs/recheck.md,
     inputs/qa.md. -->

# EPIC: Split the API kit, serve every library feature

**Golden-thread parents:** backlog EPIC **B6** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 5), answering F-P5-001 (critical, with F-P1B-006), F-P0-002 (with F-P1B-001, F-P1B-002,
F-P1B-027, F-P7-016), F-P1B-009, F-P1B-011, F-P1B-026 and settling the rest of the row (DEC-13);
the owner's option B (`analysis/p6-generate-or-configure.md`, § Owner's decision);
`enforcement-in-the-core` DEC-1 and DEC-12 (the decision point every new route uses);
`split-the-session` DEC-2 to DEC-5 (the face-and-parts pattern); capabilities `rp-service-api`,
`rp-package-boundaries`.

**Need served (D-12):** a consumer gets comments, threads, assignees, file content and tenant dump
and restore over REST without writing those routes, each checked on B5's decision point. The first
consumer may replace or keep its own routes for the same features (DEC-12, Q-25); its change names
this change id when it does.

**The answers:** the developer answered Q-B6-1 to Q-B6-8 and Q-25 of [inputs/qa.md](inputs/qa.md)
on 2026-12-04: option (a) for each, Q-B6-4's default of 100 MiB confirmed explicitly. Each decision
cites its question as `(Q-n (a))`.

## Appetite

**LARGE.** Four modules of about 1,000 lines each become a face and its parts, in three stages;
four route families join the generic router, in two. Boundaries move inside the `api` theme; the
REST contract only grows. Five stages, one PR each. At the top of LARGE: the cut, if one is needed,
is stage 5 (DEC-5).

## Why

Half the library's collaboration has no route (F-P5-001, critical): a consumer that wants comments,
assignees, file uploads or a tenant export writes them itself, and each one it writes is a place
where access may be checked wrongly. The API theme is also the second hotspot: 7,298 hand lines,
`router.py` 1,172, `kit.py` 1,002, `openapi.py` 980, `documents.py` 976, each heavily churned and
on the size guard's list. The new routes would land in exactly these modules. Split first, then
add, so each route family lands in a module of its own; and after B5, so every new route sits on
one decision point and no surface is written that B5 would rewrite.

## Solution outline

1. **`Documents`** (stage 1). Parsing, settling part IRIs, plain bodies, rendering and summaries
   become parts over one shared, frozen scope; `Documents` keeps its public members as delegates.
2. **`ServiceKit`** (stage 2). Its wiring, incoming events, access helpers (B5's included), tenant
   administration, files, lookup and collaboration become parts; `ServiceKit` keeps every public
   method and attribute (Q-B6-5 (a)).
3. **The router and its OpenAPI** (stage 3). Each route family moves with its handlers, its
   registration and its documentation to one module; `build_router` and `install_openapi` stay the
   faces. `prefix_routes` imports public helpers at the top (F-P1B-009); routes whose real check is
   inside say so in the OpenAPI (F-P1B-011).
4. **Threads, comments and assignees** (stage 4). Generic routes on every served aggregate (threads
   and comments) and on every class under an assignable workflow (assignees and their history).
5. **File content and tenant dump and restore** (stage 5). Upload, download, replacement and removal
   with the blobs for every file class; dump and restore of a tenant; a tenant created over HTTP
   may name a wired store (F-P1B-026).
6. **Proof** at every split stage: the toy service's OpenAPI document is unchanged byte for byte,
   the faces' public members are unchanged, every existing test passes with only the edits D-6
   lists; at the route stages, the spec scenarios through REST.

The design, the module maps and the routes: [`design.md`](design.md). The tasks:
[`tasks.md`](tasks.md).

## Key decisions

- **DEC-1 Scope: split the four modules, serve the four families.** B6 splits `documents.py`,
  `kit.py`, `router.py` and `openapi.py`, and serves threads and comments, assignees, file content,
  tenant dump and restore. The row's other findings: DEC-10, DEC-11, DEC-13. Rejected: the split
  alone (the critical finding waits); the routes alone (they would land in the hotspots).
- **DEC-2 A face and its parts** (Q-B6-5 (a)). `Documents`, `ServiceKit`, `install_openapi`,
  `install_service` and `limited_body` stay in their modules, with every public member, signature
  and docstring; `DocumentApi` and `build_router` keep their members and signatures and move to
  their own modules (design D-3); bodies move to parts, one concern per module of at most 300 lines. A kit part
  receives the kit and reads only its public attributes at call time (so a test or consumer that
  sets an attribute on the kit still reaches every part); a `Documents` part receives one frozen
  scope. Rejected: per-concern façades with deprecated kit methods (every consumer call site
  changes, no new behaviour); mixins (no boundary).
- **DEC-3 Pure moves.** As `split-the-session` DEC-4: code moves with its docstrings and citations;
  no logic, message, status code, header, logger name or OpenAPI text changes. A test may change
  only what design D-6 lists (imports, a patch target, a private accessor, a pinned module path),
  never an expected value. One named exception, outside the moves: task 3.5 adds two
  sentences to the OpenAPI (F-P1B-011). `test_comment_routes_adversarial.py:58-62` checks only
  paths naming `rp-comments`, which the new `…/comments` routes do not, so it stays as it is. Rejected: fixing what the move reveals in the same PR (each is a todo).
- **DEC-4 No shim for moved deep paths.** As `split-the-session` DEC-5: importers in this
  repository move with the name; the CHANGELOG lists old and new paths. `ServiceKit` stays defined
  in `kit.py`, `limited_body` in `router.py`, `install_service` in `service.py` (the public surface
  pins their modules). Rejected: re-exports with a deprecation (`rp-package-boundaries` D-26).
- **DEC-5 Five stages, splits first**: `documents.py`, `kit.py`, router and OpenAPI, threads and
  assignees, files and dump. Each stage is one PR into `develop`, green on its own. If the work
  outgrows LARGE, stage 5 becomes its own EPIC and the critical finding is half closed; the lead
  records it. Rejected: routes first (they land in the hotspots); one PR per module pair (no review
  can follow 4,000 moved lines).
- **DEC-6 The four families** (Q-B6-1 (a)): threads and comments, assignees and their history,
  file content (upload, download, replacement, removal with blobs), tenant dump and restore. The
  sweep and application data stay kit calls. Rejected: also the sweep and application data (no
  story needs them); without files and dump (S2 and S6 stay broken).
- **DEC-7 Configured routes, generated contracts** (Q-B6-2 (a); option B). The generic router
  mounts each family at start-up where the model declares it; the bodies are LinkML classes in
  `rp_api_entrypoints.yaml` and the settings model, generated by `make generate`, listed in the
  OpenAPI as components. `install_service` gains `declined_routes`, a set of family names; a
  consumer route repeating a toolkit route still stops start-up. Rejected: generated route code
  (routes are behaviour, option B); families off by default (a new consumer gets half again).
- **DEC-8 One multipart upload, a size setting** (Q-B6-3 (a), Q-B6-4 (a)). An upload is one
  `multipart/form-data` request with a `file` part and a `document` part; the service fills the
  `StoredFile` slots, puts the blob, then creates the aggregate through the generic create's steps
  (parse, shapes, form, a checked session's write). The body is bounded by `limited_body` and
  parsed by the standard library's `email` parser (design D-9; verified on binary content): no new
  dependency. `max_file_bytes` (default 104857600, 100 MiB, the developer's figure) joins
  `ServiceSettings`. Downloads carry `X-Content-Type-Options: nosniff` and an RFC 6266 file name.
  Rejected: raw bytes (refuses most file classes); two steps (the client could forge the digest);
  `python-multipart` through Starlette's form parser (a new dependency that spools file parts to
  disk unbounded).
- **DEC-9 Every new route on B5's point.** A new route verifies the caller through the gate, opens
  its session with `kit.collaboration(authorised)` (the verbs) or `kit.checked_session(caller,
  access)` (reads and writes), and maps refusals through `problems.py`, as
  `enforcement-in-the-core` DEC-12 prescribes; no new route opens `kit.session` or
  `tenancy.tenant_session` without a guard. The gate asks the operation's own action where one
  exists (`annotate` to comment, `administer` to dump); where the library decides (assignees, as
  the move), the gate asks `read` and the OpenAPI operation says what is checked inside
  (F-P1B-011). Rejected: a check per route (the finding of B5).
- **DEC-10 Not here: `install_service`'s keywords and the public name lists** (Q-B6-6, Q-B6-8,
  (a)). Both become todos (tasks.md); B6 adds one keyword. Rejected: a `KitWiring` bundle
  (breaks every composition root; B10 may move it); the root package's lists (not the API kit).
- **DEC-11 New route modules reach only the kit and `api/services`** (Q-B6-7 (a)), held by an
  import-linter contract; the entrypoints' existing deep imports are a todo. Rejected: every
  entrypoint through one port (a redesign of every route, two more stages).
- **DEC-12 The consumer's own routes** (Q-25 (a)). Before stage 4, the lead reads the first
  consumer at its pin and lists its routes a family would repeat or replace; the toolkit's paths do
  not move for it; the consumer declines a family or drops its route. Rejected: leaving it
  unverified.
- **DEC-13 Settled without code.** F-P2-018: the 422 is kept (`record-rules-and-decisions` DEC-3).
  F-P4-011: ETag and `If-Match` are already served; new writes reuse them. F-P4-016: new bodies are
  framed by generated frames. Accepted as they are, stated in no new requirement: F-P1B-012 (writes
  in JSON and JSON-LD), F-P1B-025 (routes fixed at start-up), F-P4-012 (OpenAPI stays the contract,
  no Hydra), F-P1B-007 and F-P1A-027 (other surfaces are B8 and B9). Rejected: acting on
  informational findings.
- **DEC-14 A tenant created over HTTP may name a wired store** (F-P1B-026): `TenantCreate` gains
  an optional `store`, and the restore route takes the same. Both routes check the name against
  the wired stores before anything else and refuse an unknown one with 422 naming no store
  (`StoreNotWired` would be a 500 listing them, `problems.py:145`, `kit.py:687-689`). Rejected:
  leaving it to consumer code.
- **DEC-15 Restore over HTTP needs its own role** (Q-B6-9, the developer, 2026-12-04). A new
  setting `tenant_restorer_roles`, closed by default like B1's `tenant_creator_roles`: absent,
  nobody restores; `*`, any verified caller. The restore route admits only a caller whose global
  roles meet it, before reading the body, because a restore writes state no shape or workflow rule
  checked (`kit.py:671-675`). Rejected: the tenant-create rule (creating an empty tenant is not
  writing unvalidated content). Accepted: a restorer who is not a tenant creator still creates the
  tenant it restores, since a restore always makes a new tenant.

## Rabbit-holes

- **Improving what moves.** Long methods, duplicated helpers, odd names: todos, never edits in a
  move (DEC-3).
- **A full application-service port.** Tempting while the router is open; it is Q-B6-7 (b), a
  redesign (DEC-11).
- **Anchored comments** (`oa:Selector`, F-P5-007). The comment route carries what
  `Collaboration.comment` takes today; a selector is a later change.
- **Streaming large files.** The `FileStore` port reads and writes whole byte strings; a streaming
  port is a todo, bounded meanwhile by `max_file_bytes`.
- **Parallel edits.** B5 stage 3, `class-hierarchy-parts` stage 2 and `module-size-and-layers`
  stage 3 touch the same files; each stage starts from `develop` and moves by symbol (RISK-2).
- **Moving `Assignments.assign`'s checks into the gate.** The library decides who may assign; the
  route does not repeat it (DEC-9).

## No-gos

- No change to an existing route's path, method, body, status code, header or OpenAPI text, but
  DEC-14's optional `store`, the new operations and DEC-3's two OpenAPI sentences.
- No root name moves; `public-surface.json` and `NAMES` in `test_public_surface.py` do not change.
- No shim or re-export at an old deep path (DEC-4).
- No test loses an assertion or changes an expected value (DEC-3).
- No route for the sweep or application data (DEC-6); no route for a comment through the generic
  aggregate routes (`rp-discussion`).
- No access decision in a route: the gate and the library decide, on B5's policy (DEC-9).
- No change to `install_service`'s existing keywords or to the root package's name lists (DEC-10).
- No change to `Collaboration`, `Assignments`, `tenant_dump`, `FileStore` or the access rules, but
  a new file-upload service in `api/services`.
- No consumer term in package code, tests or pages.

## Dependencies and position

Sixth in the backlog's order, beside B10 (another package). Merged on `develop` before each stage:

- **Stage 1:** B1 (`safe-defaults-and-green-nightly`: `tenant_creator_roles`, the rule the
  restore route reuses); B3 (`faster-tests-and-ci-lanes`: the shared API fixture its new tests use); B5's
  stage 2 (`enforcement-in-the-core`: SHACL moved out of `documents.py`, the kit's checked
  sessions); `class-hierarchy-parts` stage 2 (it edits `Documents._settle`).
- **Stage 2:** B5's stage 3 (its open issue may touch `require_principal` in `kit.py`);
  `module-size-and-layers` stage 3 (it edits `kit.py:68`).
- **Stages 3 to 5:** the stage before.

B7 (typed TypeScript client) needs B6: every route in the OpenAPI.

---

## What Changes

- `rdf_persistence/api/services/documents.py` keeps `Documents`; its bodies move to seven modules
  beside it (design D-1, DD-7).
- `rdf_persistence/api/entrypoints/kit.py` keeps `ServiceKit`; its bodies move to nine `kit_*`
  modules (design D-2; `kit_arguments` DD-10, `kit_writes` DD-23).
- `router.py` keeps `limited_body`, `openapi.py` keeps `install_openapi`; `build_router` moves to
  `route_assembly.py` (design D-3); the route families and their docs move to fourteen modules
  (D-3, DD-14); `prefix_routes.py` imports public names at the top.
- New modules for the new routes: `thread_routes.py`, `assignee_routes.py`, `file_routes.py`,
  `file_openapi.py`, `tenant_dump_routes.py`; in `api/services`, `file_upload.py`,
  `multipart_upload.py` and `paging.py` (a re-export of `page_request`, DD-20).
- New routes: `GET`, `POST …/{id}/comments`; `PUT …/{id}/assignees`, `GET …/{id}/assignments`;
  `POST` on a file class's collection, `GET`, `PUT …/{id}/content`, `DELETE …/{id}` for a file
  class; `GET /{tenant_segment}/{t}/dump`, `POST /{tenant_segment}/restore` (design D-7).
- `install_service` gains `declined_routes`; `ServiceSettings` gains `max_file_bytes` (default
  32 MiB, DD-26); `TenantCreate` gains `store`; new generated bodies `CommentRequest`,
  `ThreadPage`, `AssigneesRequest`, `AssignmentPage`.
- `ServiceSettings` gains `tenant_restorer_roles` (DEC-15); `ServiceKit` gains
  `require_tenant_restorer`, `upload`, `content`, and `Gate` gains `tenant_restore()`.
- From the consumer's issues (DD-23): `ServiceKit.write_all` (#759), a consumer's fixed sub-path
  lifted ahead of a class's `{id}` route (`route_assembly.lift_fixed_routes`, #788),
  `aggregates_with` typed for `contextlib.aclosing` (#888). `tenant_dump.restore` opens its archive
  for reading whatever mode the stream reports (DD-24).
- `.importlinter`: `document-parts`, `kit-parts`, `route-parts`, `openapi-parts` (D-4) and
  `toolkit-route-modules` for the new route modules (DEC-11).
- `tests/unit/tooling/test_module_size.py`: the ceilings of `documents.py` (310) and `kit.py`
  (595) lowered to the faces' sizes; `router.py` and `openapi.py` left the list (DD-17).
- Docs: the architecture page of the API names the parts; the how-to
  `howto/serve-collaboration-routes.adoc` answers "which routes does the service serve for
  comments, assignees, files and dumps, and how do I decline one?"; the settings reference names
  `max_file_bytes`; the upgrade notes of 0.36.0 and 0.37.0 point to the moved names.
- Promised but not delivered: memory per upload at three times the file (RISK-5); it is about 8.5
  times, so the default limit was lowered and the streaming `FileStore` port stays a todo (DD-26).
  The 409 for a dump of a tenant being deleted is reachable only when the deletion starts after
  the gate; before, the gate answers 404 (DD-24).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-service-api`: ADDED "The router serves an aggregate's thread", "The router serves the
  assignees of an aggregate under an assignable workflow", "The router serves a file's content",
  "The router dumps and restores a tenant", "A tenant created over HTTP may name a wired store",
  "A consumer may decline a family of toolkit routes".
- `rp-package-boundaries`: ADDED "The API kit's concerns live in their own modules behind their
  faces".
- Not in `specs/`, by the lead's decision (stage 5 review, L2 W7): `write_all`, the fixed sub-path
  and `aclosing` serve consumer issues, not the change's routes; the CHANGELOG, the docs and their
  tests carry them.

## Impact

`rdf_persistence/api/` (four modules split; five route modules, one kit part and three
`api/services` modules added); `rdf_persistence/tenancy/services/tenant_dump.py` (one mode,
DD-24); `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` and
`rdf_persistence/model/technical/iris/rp_iris_services.yaml` with their generated code;
`.importlinter`; the import lines of about 33 test files (the plan's count, not recounted at the
close); `tests/unit/tooling/test_module_size.py`, `tests/unit/layout_table.py`;
`tests/audit/scenario-map.csv`; `docs/modules/ROOT/pages/architecture/api.adoc`, the how-to
`serve-collaboration-routes.adoc`, `howto/serve.adoc`, `howto/access.adoc`,
`reference/settings.adoc`, `reference/upgrade-notes.adoc`, `questions.adoc`; `CHANGELOG.md`.
The first consumer: unchanged at the root and on every kit method; a deep import of a moved name
changes one line (RISK-1); a route of its own at a new toolkit path stops start-up until it declines
the family or drops the route (DEC-12, RISK-4); it declines `assignees` (DD-18).

## Reconciliation

Rolling, one row per stage (P-0060); final at the last merge (P-0004).

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 `Documents` | #902 | `documents.py` a face over seven parts; the OpenAPI snapshot is the existing served golden (DD-5) | `double_values.py` added by D-1's fallback (DD-7); the parts read a frozen scope, so an instance override of a public method no longer reaches them (DD-8) |
| 2 `ServiceKit` | #906 | `kit.py` a face over eight parts (561 lines); the parts test (D-5); the 32 attributes pinned | `kit_arguments.py` added (DD-10); B5's `CallerSessions` stays on the face (DD-9); D-2's docstring fallback with full-path pointers and the restore's trust warning kept (DD-12); the overrides still reach the parts |
| 3 router and OpenAPI | #916 (the consumer's decision, task 3.6: #918) | `router.py` a face of 110 lines and `openapi.py` of 74 over fourteen modules; `prefix_routes.py` imports public names at the top; F-P1B-011's sentence on the move and transaction operations (task 3.5), the golden document otherwise byte-equal; the first consumer declines `assignees` (DD-18) | `route_doc_constants.py` and `filter_openapi.py` added by D-3's fallback and a cut D-3 lacked (DD-14); `REFERRERS_REFUSAL` in `reach_queries` (DD-15); a `RootDocuments` Protocol for one task, gone in 3.4 (DD-16, DD-17); no `ROUTER_LOGGER`, the face's logger was unused (DD-17); search's route not built here, search stage 2 builds it in these modules (DD-13); both faces left the ceilings list |
| 4 threads and assignees | #936 | `thread_routes.py`, `assignee_routes.py`; `declined_routes`; the `toolkit-route-modules` contract; `CommentRequest`, `ThreadPage`, `AssigneesRequest`, `AssignmentPage`; the how-to `serve-collaboration-routes.adoc` | the contract grows by task and TC-4.1c is built in 4.2 (DD-19); route modules page through the `api.services.paging` re-export, the contract allows indirect imports (DD-20); an author outside a comment's audience gets 201 with the comment as sent (DD-21); `assigned_to` required, `{}` is 422 (DD-22); two mount sites and the declined families' components left as todos (stage 4 review) |
| 5 files and dump | #943 | `file_routes.py`, `file_openapi.py`, `tenant_dump_routes.py`, `api/services/file_upload.py`, `multipart_upload.py`; `max_file_bytes`, `tenant_restorer_roles`, `TenantCreate.store`, `Gate.tenant_restore()`, `ServiceKit.upload` and `content`; folded in #759 (`ServiceKit.write_all`, `kit_writes.py`), #788 (`lift_fixed_routes`), #888 (`aggregates_with` typed for `aclosing`) (DD-23) | `max_file_bytes` 32 MiB, not 100, since an upload holds about 8.5 times the file, not RISK-5's three (DD-26); a dump of a tenant being deleted is 404, 409 only if the deletion starts after the gate (DD-24); `tenant_dump.restore`'s gzip mode fixed in the library (DD-24); the file routes mount from `aggregate_routes`, `DELETE {member}` has no `declined_routes` hint, `remove_with_files`' face docstring a pointer (DD-25); `write_all` refuses a service-written class (review F1); no requirement in `specs/` for #759, #788, #888 (review L2 W7); the CHANGELOG, `access.adoc` and `serve.adoc` corrected after the check (DD-27) |
