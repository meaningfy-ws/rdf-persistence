> Derives from: EPIC `split-the-api-kit` (proposal.md), backlog B6 of the toolkit critical review.
> Decisions DEC-1 to DEC-15 are the EPIC's ([proposal.md#key-decisions](proposal.md#key-decisions));
> D-1 to D-12 below are the PLAN's. Q-B6-1 to Q-B6-8 and Q-25 ([inputs/qa.md](inputs/qa.md)) are
> answered by the developer, option (a) each (2026-12-04). Clarity gate:
> [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

Re-checked on `develop` at `532a41fe7` ([inputs/recheck.md](inputs/recheck.md)); `documents.py`
re-read at `b98ad1fd3`: #740 added three lines inside `render` (`:763-772`), so its ranges from
`:766` on are three higher than D-1 states (979 lines, ceiling 979). Every other line number below
is from `532a41fe7`; B5 stages 1 to 3, `class-hierarchy-parts` stage 2 and
`module-size-and-layers` stage 3 land first and move some of them, so each stage's task 0 re-reads
them by symbol (RISK-2).

- `api/services/documents.py` 976 lines, `Documents` `:102-885` (57 methods); `api/entrypoints/kit.py`
  1,002, `ServiceKit` `:159-1002` (30 methods, 32 public attributes set in `__init__` `:170-338`);
  `router.py` 1,172; `openapi.py` 980. All four on the size guard's list
  (`tests/unit/tooling/test_module_size.py:20-26`).
- Routes are built at start-up by `build_router` (`router.py:1134-1172`) from the model; bodies,
  frames and OpenAPI components are generated; `install_openapi` (`openapi.py:940-978`) merges them.
- The library capabilities without a route: `Collaboration.comment`, `thread` (`collaboration.py:197`,
  `:222`), `assign`, `assignments` (`:255`, `:272`), `ServiceKit.dump_tenant`, `restore_tenant`,
  `remove_with_files` (`kit.py:643`, `:660`, `:702`), the `FileStore` port
  (`files/services/files.py:12`). The workflow move (`router.py:572-597`, `:942-976`) is the pattern
  a verb route follows.
- After B5 stage 2: `ServiceKit` gains `guard`, `checked_session`, `caller_session`, `caller_of`
  (`enforcement-in-the-core` D-3, D-6); `kit.collaboration(authorised)` opens a checked session;
  `Aggregates.create`, `replace`, `remove`, `write_all`, `remove_with_files` take `guard`.

## Goals / Non-Goals

**Goals:** each of the four modules a face of its public members, its concerns in modules of at
most 300 lines; the toy service's REST contract unchanged through stages 1 to 3; four route
families served on B5's decision point at stages 4 and 5, each declinable; every existing test
green with only D-6's edits.

**Non-Goals:** the EPIC's no-gos; a port for every entrypoint (DEC-11); `install_service`'s
keywords and the root name lists (DEC-10); streaming file content (todo).

## Decisions

### D-1

**The `Documents` map** (stage 1; DEC-2, DEC-3). Modules in `rdf_persistence/api/services/`.
Lines are the planner's estimates from the source ranges; the guard measures.

| Module | Holds (from `documents.py`) | Est. lines |
|---|---|---|
| `document_scope.py` | the constants `:89-99`; `DocumentScope`, a frozen dataclass of what `__init__` `:105-142` sets (`view`, `iris`, `class_of`, `family`, `folder`, `frames`, `internal`, `lang_slots`, `max_nodes`, `parts`, `slots`, `summary_frames`, `terms`, `context`, `shapes`), built by the classmethod `DocumentScope.of(...)` with `__init__`'s parameters and body | 110 |
| `document_classes.py` | `DocumentClasses(scope)`: `tenant_root`, `family`, `serves`, `aggregates`, `served_class`, `stored_class`, `rendered_class`, `_most_specific`, `_frame_of`, `require_frames`, `_part_predicates`, `_iri_of` `:144-259`; `expand_iri` `:876-885` and `_named_class` (both called by the plain bodies and the renderer, `:546`, `:777`); the module functions `_tagged`, `_bound` (called by both, `:369`, `:449`, `:494`) | 175 |
| `plain_bodies.py` | `PlainBodies(scope, classes)`: `body_class` … `_triples` `:352-602` but `_named_class`; `_typed_doubles` | 270 |
| `part_settling.py` | `PartSettler(scope, classes)`: `_part_iri` … `_owned_parts` `:604-691`, `internal_values` `:693-702`, `_root`, `_has_identifier` `:704-728`; `_refuse_bad_iris`, `_inside`, `_local` | 170 |
| `body_parsing.py` | `BodyParser(scope, classes, plain, settler, renderer)`: `parse`, `_parsed`, `framed_body`, `_without_ids` `:263-350` | 120 |
| `document_render.py` | `Renderer(scope, classes)`: `render` (with #740's unskolemising of framed parts and its `unskolemised` import, `b98ad1fd3`), `_without_languages`, `require_form`, `frame` `:749-817`; `summary_predicates`, `summaries`, `_summary_nodes` `:819-874`; `_serialised` | 180 |
| `documents.py` (face) | `Documents`: `__init__` (same signature; builds the scope and the parts), `context` and `shapes` as properties of the scope, every public member as a delegate under its docstring, `validate` as B5 left it (B5 D-7 moves `_check` and `_messages` to `schema/services/shacl.py` as `require_conforms`, so `Documents.validate` calls it); `dataset_of` is not kept: `tests/unit/api/test_documents.py:14` imports it from `persistence.services.jsonld` (D-6) | 350 |

Named fallbacks, decided now: `plain_bodies.py` over 300 → the doubles (`_is_double`,
`_nearest_uri`, `_double_values`, `_double_value`, `_double_parts`, `_typed_doubles`) move to
`double_values.py`; `documents.py` over 400 → the delegates' docstrings become one line pointing to
the part. Any other module over 300 stops its task; the lead records the cut in
`## Delivery decisions`.

`Documents` stays defined in `rdf_persistence.api.services.documents`, so the generator's testkit,
which B10 allows to import that module (`generator-boundary` stage 1 lists the library modules the
generator may import), keeps its import line; if that list is checked against the modules
`documents.py` loads in turn, the stage-1 PR adds the six new modules to it (RISK-10).

### D-2

**The `ServiceKit` map** (stage 2; DEC-2, Q-B6-5 (a)). Modules in
`rdf_persistence/api/entrypoints/`. Each part is a class built in `ServiceKit.__init__` with the
kit itself (`KitEvents(self)`); it reads the kit's **public** attributes at call time, and calls the
kit's public methods through the kit, so a test that sets `kit.view`, `kit.release_assignees` or
`kit.application_session` on an instance (`test_assignee_release.py:231`, `:383`, `:443`, `:501`,
`:594`; `test_receive.py:376`) still reaches every part. A part imports `ServiceKit` only under
`if TYPE_CHECKING:`.

| Module | Holds (from `kit.py`) | Est. lines |
|---|---|---|
| `kit_wiring.py` | `KitParts` (a frozen dataclass of the 32 objects `__init__` builds), `wire(...) -> KitParts` (the body of `__init__` `:235-334`), `_write_transformers` `:340-363` as a function, `toolkit_store` `:128`, `_checked_refusal_problems` `:133`, `_identity_or_none_wired` `:144`, `_workflows_of` `:149` | 260 |
| `kit_events.py` | `KitEvents`: `publish` (was `_publish` `:365`), `receive` `:371`, `incoming` `:401`, `hand_over` `:422-492`; `KIT_LOGGER = "rdf_persistence.api.entrypoints.kit"` | 150 |
| `kit_access.py` | `KitAccess`: `tenant_iri`, `require`, `require_principal`, `require_aggregate`, `authorise` `:494-594`, `readable_by` `:959`, B5's `guard`, `checked_session`, `caller_session`, `caller_of`, B1's `require_tenant_creator` (`safe-defaults-and-green-nightly` D-1), and in stage 5 `require_tenant_restorer` (DEC-15) | 245 |
| `kit_tenants.py` | `KitTenants`: `bucket_of`, `store_of`, `sweep_tenant`, `dump_tenant`, `restore_tenant` `:596-700`; the module import `from rdf_persistence.tenancy.services import tenant_dump` | 130 |
| `kit_files.py` | `KitFiles`: `remove_with_files` `:702-741`; stage 5 adds `upload` and `content` (D-9) | 60 (150 after stage 5) |
| `kit_lookup.py` | `KitLookup`: `lookups`, `lookup`, `aggregates_with` `:743-805` | 85 |
| `kit_collaboration.py` | `KitCollaboration`: `collaboration`, `release_assignees`, `set_grants`, `release_assignees_everywhere`, `_collaboration` `:807-957`; logs on `KIT_LOGGER` | 175 |
| `kit.py` (face) | `ServiceKit`: `__init__` (same 21 keywords and docstring; first `self._events = KitEvents(self)`, which reads nothing at construction; then `parts = wire(..., on_commit=self._events.publish)` in place of today's `on_commit=self._publish` `:317`; then the 32 attributes assigned from `parts`; then the other parts built; `ServiceKit._publish` goes, no code outside `kit.py` calls it), every public method as a delegate under its docstring, `session`, `require_application`, `application_session`, `application_iri` `:963-1002` as they are | 560 |

Every logging part uses `logging.getLogger(KIT_LOGGER)` (`test_receive.py:38`,
`tests/feature/test_observability.py:38`, `:454` pin the name). `ServiceKit` stays defined in
`kit.py` (the public surface pins `__module__`). B5's names stay public on `ServiceKit` with B5's
signatures; only their bodies move. Fallback: `kit.py` over 600 → the delegates' docstrings of
`kit_tenants` and `kit_collaboration` become one line pointing to the part (the part keeps the
full text).

### D-3

**The router and OpenAPI map** (stage 3; DEC-2, F-P1B-009, F-P1B-011). Modules in
`rdf_persistence/api/entrypoints/`.

| Module | Holds | Est. lines |
|---|---|---|
| `router.py` (face) | `limited_body` `:179` (public, stays), `read_model` `:257`, `_media_type_of`, `_last_segment`, `_version_reader` `:269` (used by `DocumentApi` and `TransactionApi`, `router.py:703`), `_operation_marker` `:280` (same, `:747`); `ROUTER_LOGGER` (today's `__name__`); `ServiceKit` imported under `TYPE_CHECKING` only | 120 |
| `route_assembly.py` | `build_router` `:1134-1172`, `add_context_route`, `JsonLdResponse` `:1110-1131`, `CONTEXT_ROUTE` | 90 |
| `reach_queries.py` | `collection_items`, `member_query`, `referrer_query`, `cascade_of` `:138-254`; `CASCADE`, `CASCADE_MEMBERS`, `WITH`, `WITH_LABEL` | 140 |
| `document_api.py` | `DocumentApi` `:292-644`: CRUD, `listing`, the helpers `_response`, `_require_stored`, `_item`, `_body`, `_version_of`, and `members`, `referrers`, `collections`, `transitions`, `transition` as one-line delegates (tests build `DocumentApi(kit, cls, cascades=...)` and call them) | 250 |
| `reach_api.py` | `ReachApi(document_api)`: `members`, `referrers`, `collections` `:359-476`; `REFERRERS_REFUSAL`, `COLLECTIONS_REFUSAL` | 150 |
| `workflow_routes.py` | `WorkflowApi(document_api)`: `transitions`, `transition` `:478-499`, `:572-597`; `add_workflow_routes` `:942-976`; `TRANSITIONS_REFUSAL` | 110 |
| `aggregate_routes.py` | `add_aggregate_routes` `:1008-1107`, `add_collections_route` `:979-1005` | 150 |
| `tenant_routes.py` | `TenantApi` without the transaction group `:647-676`, `:800-865`; `add_tenant_routes` `:868-923` | 160 |
| `transaction_routes.py` | `TransactionApi(kit)`: `transactions`, `_plan`, `_written_class`, `_result` `:678-798`; `add_transactions_route` `:926-939`; `TRANSACTIONS_ROUTE` | 150 |
| `route_docs.py` | `openapi.py:129-395`: `RouteDocs`, the fragment builders and constants, made public by dropping the underscore (`ref`, `media`, `problem`, `success`, `body`, `page_of`, `member_page_of`, `parameter`, `header`, `query`, `with_caller_headers`, `server_sent_event`, `document_media`, `AUTHENTICATED`, `IN_A_TENANT`, `READS`, `WRITES`, `BODY`, `PAGING`, `CASCADE_NOTE`, `OPERATION_PARTS`), `route_options`, `EXPECTED_VERSION`, `DEEP`, `TOOLKIT_BODIES`, `PREFIX_BODIES`, `PATH_FILTER_DESCRIPTION` | 290 |
| `tenant_openapi.py` | `TenantOpenApi` `openapi.py:398-549` | 170 |
| `aggregate_openapi.py` | `_filter`, `_contains`, `AggregateOpenApi` `openapi.py:552-791` | 260 |
| `openapi_components.py` | `component_roots` … `_accepting_refusals` `openapi.py:794-937` | 160 |
| `openapi.py` (face) | `install_openapi` `:940-978`, which keeps reading `served_folders` through its own module (`test_technical_split.py:207` patches `openapi.served_folders`) | 70 |

`TenantApi.transactions` stays as a one-line delegate to `TransactionApi` (the tenant route set
registers it). `prefix_routes.py` imports `read_model` from `router` and the public names from
`route_docs` at the top; its function-local import (`:131-132`) goes. No module imports
`route_assembly` but `service.py`, so `router.py` imports no route module and the old cycle cannot
return. The splits rename only two groups, neither changing output: these private OpenAPI helpers made
public (F-P1B-009), and D-2's `_publish`, `_incoming`, `_hand_over`, which become the public
methods `publish`, `incoming`, `hand_over` of `KitEvents` (no code outside `kit.py` calls them).
Fallback: `route_docs.py` over 300 → its constants move to `route_doc_constants.py`.

**F-P1B-011** (DEC-9): the description of the move and of the transaction operation gains one
sentence each, "The route admits a caller who may read; each change is then checked as its own
route would check it." This changes the OpenAPI text, so it is made in task 3.5, after the
snapshot of D-5 has proven the split, and the snapshot is retaken in the same task.

### D-4

**The contracts** (`.importlinter`; DEC-2, DEC-11). Stage 1 adds a `layers` contract
`document-parts` over the modules of D-1 (order below). Stage 2 adds
`kit-parts`: `kit` | `kit_access`, `kit_collaboration`, `kit_events`, `kit_files`, `kit_lookup`,
`kit_tenants` (independent siblings) | `kit_wiring`, with `ignore_imports` naming exactly the parts'
`TYPE_CHECKING` imports of `kit` (six edges, each checked to sit under `TYPE_CHECKING` by
`test_api_parts.py`, D-5). `document-parts` is a strict chain, so no two parts are siblings that
need each other: `documents` | `body_parsing` | `part_settling` | `document_render` |
`plain_bodies` | `document_classes` | `document_scope` (D-1 put the shared helpers in
`document_classes`). Stage 3 adds two `layers` contracts. `route-parts`, top to bottom: `route_assembly` |
`aggregate_routes` | `tenant_routes` | `document_api`, `transaction_routes` | `reach_api`,
`workflow_routes` | `reach_queries` | `router`, with `ignore_imports` naming exactly
`reach_api -> document_api` and `workflow_routes -> document_api` (the type of the `DocumentApi`
they receive, under `TYPE_CHECKING`); `openapi-parts`: `openapi` | `openapi_components` |
`aggregate_openapi`, `tenant_openapi` | `route_docs`. `test_api_parts.py` (D-5) checks that each
ignored edge sits under `TYPE_CHECKING`. Stage 4 adds `toolkit-route-modules` (DEC-11, Q-B6-7 (a)): a
`forbidden` contract whose sources are `thread_routes`, `assignee_routes`, `file_routes`,
`tenant_dump_routes` and whose forbidden modules are `rdf_persistence.persistence.services`,
`rdf_persistence.collaboration.services`, `rdf_persistence.tenancy.services`,
`rdf_persistence.files`; they reach the library through `ServiceKit` and `api/services` only. A
real edge a contract forbids is fixed by moving the symbol, never by reordering or a new ignore.

### D-5

**The proofs** (DEC-3).

- **The face test** (task 1.1, before any move): `tests/unit/api/test_api_faces.py` holds, as
  literals taken on `develop` at stage 1's start, for every public member of `Documents`,
  `ServiceKit` (B5's members included), `DocumentApi`, and for `build_router`, `install_openapi`,
  `install_service`: name, kind, and parameters as `(name, kind, default)`, compared as
  `split-the-session` D-8 does. Green before and after every stage; changed only by `install_service`'s
  `declined_routes` (task 4.1), `ServiceKit.require_tenant_restorer` (task 5.1) and
  `ServiceKit.upload`, `content` (task 5.2), nothing else.
- **The contract snapshot** (task 1.1): `tests/unit/api/test_openapi_snapshot.py` serialises the
  toy service's OpenAPI document (`tests/toy_service.py`, sorted keys) and compares it with
  `tests/unit/api/data/openapi-toy.json`, taken on `develop` at stage 1's start. Equal at stages 1
  to 3 until task 3.5, which retakes it (D-3's two sentences). From stage 4, each task that adds an
  operation or a body retakes it (`make refresh-openapi-snapshot`, a target task 1.1 adds) and
  reports the diff; the lead reads the stage's whole diff at its close (4.6, 5.6): only added
  operations and components, and `TenantCreate.store`, may appear.
- **The parts test** (task 2.1): `tests/unit/api/test_api_parts.py` parses the modules of
  `kit-parts` with `ast` and fails, naming module and line, on an attribute of the kit read with a
  leading underscore (`kit._x`, `self._kit._x`), and on an import of `kit` outside `if
  TYPE_CHECKING:`; and, for every `ignore_imports` edge of `kit-parts` and `route-parts`, on that
  import outside `if TYPE_CHECKING:`. A planted fixture shows each case red. Its module lists are
  read from `.importlinter`.

### D-6

**Tests touched by the splits** (DEC-3). Allowed: import lines; the rows below; a module path or
list a structure test pins. Nothing else.

| Test | Today | After |
|---|---|---|
| `tests/unit/api/test_toolkit_wiring_adversarial.py:46` | `kit.documents._max_nodes` | `kit.documents._scope.max_nodes` (stage 1) |
| `tests/unit/api/test_iri_policy_wiring.py:85` | `kit.documents._iris` | `kit.documents._scope.iris` (stage 1) |
| `tests/unit/persistence/test_jsonld_threads.py:72` | `documents._unknown(...)` | `documents._plain._unknown(...)` (stage 1) |
| `tests/unit/api/test_router_hardening.py:140-144` | patches `Documents._plain_document`, `Documents._triples` | patches `PlainBodies._plain_document`, `PlainBodies._triples` (stage 1) |
| `tests/unit/api/test_documents.py:14` | imports `dataset_of` from `api.services.documents` | from `rdf_persistence.persistence.services.jsonld`, where it is defined (stage 1) |
| `tests/unit/package/sparql_threads.py:74`, `tests/unit/schema/test_shacl.py` | `Documents._check(...)` today | as B5 task 1.5 leaves them (`require_conforms`); B6 changes neither |
| `tests/unit/api/test_toolkit_wiring_adversarial.py:86-87` | patches `"rdf_persistence.api.entrypoints.kit.tenant_dump.restore"` | `"rdf_persistence.api.entrypoints.kit_tenants.tenant_dump.restore"` (stage 2) |
| `tests/unit/api/test_receive.py:38`, `tests/feature/test_observability.py:38` | logger name | unchanged (`KIT_LOGGER`, D-2) |
| `tests/unit/api/test_service_kit.py:27` | `from …router import build_router` | `from …route_assembly import build_router` (stage 3) |
| `tests/unit/api/test_collections_route.py:27`, `test_collection_holder_class.py:9` | `collection_items` from `router` | from `reach_queries` (stage 3) |
| `tests/unit/api/test_member_query.py:5` | `member_query` from `router` | from `reach_queries` (stage 3) |
| `tests/unit/api/test_cascade_delete_route.py:18`, `collection_members_library.py:19` | `DocumentApi` from `router` | from `document_api` (stage 3) |
| `tests/unit/api/test_openapi.py:15` | `PATH_FILTER_DESCRIPTION`, `AggregateOpenApi` from `openapi` | from `route_docs`, `aggregate_openapi` (stage 3) |
| `tests/unit/tooling/test_module_size.py:20-26` | ceilings 1002, 980, 1172, 979 (`documents.py` after #740) | lowered to the measured face in the stage that splits it (`documents.py` stage 1, `kit.py` stage 2, `router.py`, `openapi.py` stage 3); a face at or under 300 leaves the list |
| `tests/unit/testkit/test_model_guard.py` `HAND_WRITTEN` | names `api/services/aggregates.py:_Planned` | gains `api/services/document_scope.py:DocumentScope` (stage 1) and `api/entrypoints/kit_wiring.py:KitParts` (stage 2): frozen holders of a schema view, ports and callables, not data, as `split-the-session` D-2 argues for `SessionScope` (P-0007 covers data) |

### D-7

**The routes** (stages 4, 5; DEC-6, DEC-7, DEC-9). `{member}` is `/{tenant_segment}/{t}/{rp_path}/{id}`,
`{collection}` `/{tenant_segment}/{t}/{rp_path}`. Every write takes `If-Match` where it changes an
existing aggregate; every answer and refusal goes through `problems.py` as today.

| Family | Route | Mounted where | Gate | Through | Answer |
|---|---|---|---|---|---|
| `comments` | `GET {member}/comments` | every served root class, when the schema imports `rp_discussion` (the view has the class `Comment`, the test `Discussion._require_module` makes, `discussion.py:258`) | `aggregate(READ)` | `kit.collaboration(authorised)` → `thread(iri)` | 200 `ThreadPage`, oldest first, paged (`limit`, `offset`) |
| `comments` | `POST {member}/comments` | same | `aggregate(ANNOTATE)` | in one `kit.collaboration(authorised)` block: `comment(iri, text, audience=, references=, reply_to=)` returns the new comment's IRI (`collaboration.py:206`); `thread(iri)` then gives the `Comment` with that `id` | 201 that `Comment`, `Location` `{member}/comments` |
| `assignees` | `PUT {member}/assignees` | a class whose workflow is assignable (the schema imports `rp_workflow`) | `aggregate(READ)`; the library decides (D-3's sentence) | `collaboration.assign(iri, principals, if_version=)` returns the new version (`collaboration.py:262`); the route then answers as the move does, `DocumentApi._response` after `_require_stored` (`router.py:572-597`) | 200 the aggregate as a read gives it, new `ETag` |
| `assignees` | `GET {member}/assignments` | a class under any workflow | `aggregate(READ)` | `collaboration.assignments(iri)` | 200 `AssignmentPage`, oldest first, paged |
| `files` | `POST {collection}` | a served class with the `StoredFile` mixin | `tenant(MODIFY)` (as the generic create) | `kit.upload(...)` (D-9) | 201, `Location`, `ETag` |
| `files` | `GET {member}/content` | same | `aggregate(READ)` | in `kit.collaboration(checked)`: `DocumentApi._require_stored(session, iri)` (`router.py:501`: 404 when nothing of the route's class is stored there), then `kit.content(...)` | 200 the bytes, `Content-Type` the stored media type, `X-Content-Type-Options: nosniff`, `Content-Disposition: attachment; filename="<ASCII fallback>"; filename*=UTF-8''<percent-encoded name>` (RFC 6266, RFC 8187), `ETag` the aggregate's version |
| `files` | `PUT {member}/content` | same | `aggregate(MODIFY)` | `_require_stored` as above, then `kit.upload(..., replacing=iri, if_version=)` | 200, new `ETag` |
| `files` | `DELETE {member}` | same | `aggregate(DELETE)` | as the generic `remove` (`router.py:599-632`): `matched_version`, then in `kit.collaboration(checked)` `_require_stored(collaboration.session, iri)` and `kit.remove_with_files(tenant, principal, iri, expected, readable=collaboration.readable_referrers, guard=)`; `remove_with_files` checks no class itself (`kit.py:715-718`) | 204 |
| `tenant-dump` | `GET /{tenant_segment}/{t}/dump` | always | `tenant(ADMINISTER)` | `kit.dump_tenant` into a buffer (D-10) | 200 `application/gzip`, `Content-Disposition: attachment; filename="<t>.tar.gz"` |
| `tenant-dump` | `POST /{tenant_segment}/restore` | always | `Gate.tenant_restore()` (new, beside B1's `Gate.tenant_creation()` in `auth.py`): `ServiceKit.require_tenant_restorer(caller)`, which calls B1's `AccessRules.require_tenant_creation(caller, settings.tenant_restorer_roles or ())` (`safe-defaults-and-green-nightly` D-1), before a byte of the body is read (DEC-15) | `kit.restore_tenant(src, caller.principal, store=)` (D-10) | 201 `TenantSummary`, `Location` |

The gate's `ANNOTATE` and `ADMINISTER` refuse before the body is read (B5 DEC-3); the library's own
check stays and decides the rest. `GET {member}/comments` lists only what `thread` returns (the
audience filter is the library's). Each route's OpenAPI operation names its body component, its
refusals and, for `assignees`, the inner check. A file class's generic `GET {member}` (the
metadata document) is unchanged.

### D-8

**The bodies** (DEC-7, DEC-14; generated). In
`rdf_persistence/model/technical/api/rp_api_entrypoints.yaml`:

- `CommentRequest`: `body_value` (required), `comment_audience` (role names, multivalued),
  `comment_references` (IRIs, multivalued), `replies_to` (IRI, optional): the slots `PostComment`
  and `PostReply` carry (`model/rp_discussion.yaml:23`, `:48`).
- `ThreadPage`: `comments` (range `Comment`, multivalued) and the page slots `TransitionPage` uses.
- `AssigneesRequest`: `assigned_to` (principal IRIs, multivalued, may be empty).
- `AssignmentPage`: `assignments` (range `Assignment`) and the page slots.
- `TenantCreate`: gains `store` (optional string).

In `rdf_persistence/model/technical/iris/rp_iris_services.yaml`, `ServiceSettings` gains
`max_file_bytes` (integer, `ifabsent: int(104857600)`, 100 MiB, Q-B6-4 (a); 32 MiB since DD-26) and
`tenant_restorer_roles` (string, multivalued, not required, no `ifabsent`, so `None`: nobody
restores; `*` for anyone verified; shaped as B1's `tenant_creator_roles`, DEC-15, Q-B6-9). `component_roots`
(`openapi.py:808-815`, `openapi_components.py` after stage 3) lists the four new classes. Each edit
runs `make generate` in the builder's own worktree (AGENTS.md, the `rp-manifest.json` guard).

### D-9

**The upload** (stage 5; DEC-8, Q-B6-3 (a)). New `rdf_persistence/api/services/file_upload.py`,
called by `KitFiles.upload`:

1. The route requires `Content-Type: multipart/form-data` (else 415), reads the body with
   `limited_body(request, max_file_bytes + max_body_bytes)` (413 before a byte is read on a larger
   `Content-Length`, or as soon as a chunked body outgrows it), then parses the parts from those
   bytes with the standard library: `email.parser.BytesParser(policy=email.policy.HTTP)` over the
   request's `Content-Type` header line and the body, run in a thread. Verified by the planner on
   a 256-byte binary part and a UTF-8 file name (byte-exact, name decoded). Chosen over
   Starlette's `request.form(...)`, which needs `python-multipart` (not installed) and spools file
   parts to disk unbounded: no new dependency, and the bound is `limited_body`'s. A message or a
   part carrying any parser defect (its `defects` list not empty, for example
   `CloseBoundaryNotFoundDefect` for a body without its closing boundary, verified by the planner)
   is 422. A missing `file` or `document` part, a second one, or a part of another name is 422; a
   `document` part over `max_body_bytes` or a `file` part over `max_file_bytes` is 413. **The file
   name rule** (its one source): the part's filename stripped of any path; a name with a control
   character (U+0000 to U+001F, U+007F) or over 255 bytes in UTF-8 is 422. The name is stored
   only as `file_name`; it never becomes the blob key.
2. The `document` part is parsed by `Documents.parse(data, JSON, cls, iri, creating=True,
   tenant=)` with the IRI minted as `Aggregates._new_iri` does (`kit.iris.mint_aggregate(tenant,
   iri_type_of(cls), rp_path)`, `aggregates.py:419-421`). `parse` already refuses an `internal`
   slot such as `file_key` (`documents.py:306`, `rp_files.yaml:94`); `file_upload` refuses, before
   parsing, a JSON key naming any other `StoredFile` slot (422 naming it: the service writes them).
3. The service computes `byte_size`, `sha256`, `uploaded` (the kit's clock), `uploaded_by` (the
   caller), `media_type` (the part's, else `application/octet-stream`), `file_name` (the part's
   filename, under step 1's file name rule) and a new `file_key` (minted by the service and
   checked by `checked_blob_key`, `files/domain/blob_keys.py:7`).
4. Step 3's values are added to the parsed graph as triples on the root;
   `Documents.validate` (the shapes, so a required `StoredFile` slot is checked) and
   `require_form(triples, JSON)` run as in `Aggregates.create` (`aggregates.py:219-226`); then
   `kit.files.put(bucket, key, bytes)`; then, in `kit.tenancy.tenant_session(tenant, principal,
   guard=guard)` (B5), `session.add_graph(iri, triples)` for a create, or for a replacement the
   steps of `Aggregates.replace` (`aggregates.py:230-280`) with these values in place of
   `internal_values`. The session's write guards, so the aggregate validators, and B5's check
   apply as on any write. Write transformers do not: a file class is service-written and has
   none (`kit.py:345`). `Aggregates` is not changed (its ceiling is 470).
5. If step 4's write fails, the blob is deleted (best effort, logged on `KIT_LOGGER`); a blob left
   is the sweep's (`rp-tenancy` "Orphans inside a live tenant are removed"). On replace, the old
   blob is deleted after the commit, the same way.

`KitFiles.content` reads the aggregate in a checked session, takes its `file_key` and returns
`kit.files.get(bucket, key)` with the media type and name. The route has checked the class first
(D-7, `_require_stored`), so an IRI of another class is 404 before any blob is read.

### D-10

**Dump and restore through a buffer** (stage 5). `dump_tenant` and `restore_tenant` are `async`
and write to or read from a synchronous stream (`kit.py:643`, `:660`); their docstrings offer "give
it a buffer and send that". The dump route awaits `dump_tenant(tenant, buffer)` with `buffer` a
`tempfile.SpooledTemporaryFile(max_size=16 MiB)`, rewinds it and streams it in 64 KiB chunks read
in a thread (`anyio.to_thread.run_sync`), closing it after the response. The restore route does
not use `limited_body` (it would hold up to 1 GiB in memory): it copies `request.stream()` chunk by
chunk into the same kind of buffer, counting, and refuses with `PayloadTooLarge` (413) once the
compressed bytes pass `max_restore_bytes` (a bound the decompressed archive must also meet, so it
refuses nothing `restore_tenant` would take); memory stays at 16 MiB; then it awaits
`restore_tenant(buffer, ...)`, which keeps its own decompressed bound. Writes into either buffer
past 16 MiB go to local disk on the loop (RISK-11).

**The store pre-check** (DEC-14). `StoreNotWired` maps to `INTERNAL_ERROR` (`problems.py:145`) and
the kit's message lists the wired stores (`kit.py:687-689`). So the create and restore routes
check first, before reading the archive or creating anything: `if store not in
kit.tenancy.stores(): raise InvalidBody("not a wired store")`, answered 422 by the existing
mapping (`problems.py`, `InvalidBody`), naming no store. A function `require_wired_store(kit,
store)` in `tenant_routes.py` serves both routes. `StoreNotWired`'s mapping is unchanged. A `store`
query parameter names the wired store (DEC-14); an unknown one is 422 "not a wired store" (no list
of the wired names).

### D-11

**Declining a family** (DEC-7, Q-B6-2 (a)). `install_service(..., declined_routes:
Collection[str] = ())` takes `comments`, `assignees`, `files`, `tenant-dump`; any other name stops
`install_service` with `ValueError` naming it. A declined family has no route and no OpenAPI
operation. `files` declined leaves a file class as today (service-written, no write route). The
existing collision rule (`workflow-route-control` DEC-3) stays: a consumer route repeating a new
toolkit route's method and path stops start-up, naming both.

`service.py` is at its ceiling (315 lines, `test_module_size.py:24`), so it only takes and passes
the keyword: the family names, their check and the shadowed-route check it holds today (the one
raising "… decline it with declined_moves", `service.py:≈250-280`) move to `route_assembly.py` in
task 4.1, and `install_service`'s docstring gains three lines for `declined_routes`. Net, the
module does not grow; if it would, the `declined_moves` and `declined_routes` docstring entries
become one line each pointing to the how-to (D-12).

### D-12

**Docs** (tasks 4.5, 5.5). `docs/modules/ROOT/pages/architecture/api.adoc` names the faces and
parts; a new how-to `howto/serve-collaboration-routes.adoc` answering "Which routes does the
service serve for comments, assignees, files and dumps, and how do I decline one?", added to
`questions.adoc`; the CHANGELOG lists the moved deep paths (D-1 to D-3) and the new routes.

## Algorithm / approach

Each split task moves one group of D-1 to D-3 by symbol (Serena `find_symbol`, the body as it is),
fixes importers, runs its edited test files and `make lint`, then the task gate. Each route task
starts from a failing spec scenario through the toy service.

**Worked example, a kit delegate** (stage 2). Before, `kit.py:643-658` holds `dump_tenant`'s body.
After, `kit_tenants.py`:

```python
class KitTenants:
    """The tenant administration of one kit: buckets, stores, sweep, dump, restore."""
    def __init__(self, kit: ServiceKit) -> None:
        self._kit = kit
    async def dump_tenant(self, tenant: str, out: BinaryIO) -> TenantDump:
        """See ``ServiceKit.dump_tenant``."""
        kit = self._kit
        return await tenant_dump.dump(kit.tenancy, await self.store_of(tenant), kit.files, ...)  # body unchanged
```

and `ServiceKit.dump_tenant` keeps its signature and full docstring, body
`return await self._tenants.dump_tenant(tenant, out)`.

**Worked example, a comment** (stage 4). A caller granted `reviewer` (which permits `annotate`)
posts `{"body_value": "Check the dates", "comment_audience": ["librarian"]}` to
`/tenants/t1/books/b1/comments` → the gate's `aggregate(ANNOTATE)` admits → `read_model(...,
CommentRequest, max_body_bytes)` → `async with kit.collaboration(authorised) as c:
c.comment(iri, "Check the dates", audience=("librarian",))` → 201 with the stored `Comment`. A
caller granted only `reader` gets 403 from the gate, nothing read. A `librarian` then reads
`GET …/b1/comments` and sees it; a `reader` does not (the audience filter).

**Worked example, an upload** (stage 5). The toy schema's file class is `Scan`
(`tests/fixtures/library/scans.yaml:23-29`, `StoredFile` mixin, own slot `scan_of`, path `scans`).
`POST /tenants/t1/scans` with parts `file` (`scan.pdf`, 120 kB, `application/pdf`) and `document`
(`{"scan_of": "<book b1>"}`) → the gate's `tenant(MODIFY)` → `KitFiles.upload` → parse, add
`file_name="scan.pdf"`, `media_type="application/pdf"`, `byte_size=122880`, `sha256=…`,
`uploaded_by=<caller>`, `file_key=key`, validate → `put(bucket, key, bytes)` → `add_graph` in the
checked session → 201. `GET …/scans/{id}/content` answers the 120 kB with
`Content-Type: application/pdf` and `X-Content-Type-Options: nosniff`.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Rewrite a body while moving it | Move it as it is; a todo | DEC-3 |
| Let a kit part read `kit._x` or cache a kit attribute in `__init__` | Read `self._kit.<public>` at call time | D-2: instance patches and B5's names keep working |
| Re-export a moved name from the face | Change the importer | DEC-4 |
| Open `kit.session` or `tenant_session` without `guard` in a new route | `kit.collaboration(authorised)` or `kit.checked_session` | DEC-9, B5 DEC-12 |
| Repeat the library's check in a route | Gate on the operation's action; let the library decide the rest | DEC-9 |
| Import `persistence.services` in a new route module | Call the kit or `api/services` | DEC-11, D-4 |
| Hand-write a request body class | Add it to `rp_api_entrypoints.yaml`, `make generate` | AGENTS.md principle 2 |
| Retake the OpenAPI snapshot to make a split pass | Find what the move changed | D-5 |
| Raise a ceiling | Lower it to the measured size | `module-size-and-layers` DEC-3 |

## Error matrix

| Failure mode | Detected by | Handling |
|---|---|---|
| A moved body changes behaviour | the unchanged suite at the stage's `make check-all`; edited test files per task | restore the body; the stage does not merge red |
| A public member or signature drifts | `test_api_faces.py` (D-5) | fails naming it; restore |
| The REST contract drifts in a split stage | `test_openapi_snapshot.py` (D-5) | fails with the diff; restore |
| A kit part reads a private attribute or imports `kit` at run time | `test_api_parts.py`; `make check-architecture` (`kit-parts`) | fails naming module and line |
| An instance patch of a kit attribute stops reaching a part | `test_assignee_release.py`, `test_receive.py` | D-2: parts read the kit at call time |
| The kit's logger name changes | `test_receive.py:38`, `test_observability.py:454` | `KIT_LOGGER` |
| `limited_body` or `ServiceKit` leaves its module | `test_public_surface.py` | they stay (D-2, D-3) |
| The import cycle `prefix_routes` ↔ `router` returns | `make check-architecture`; collection error | `router.py` imports no route module (D-3) |
| A new module over 300 lines | `test_module_size.py` | D-1 to D-3 fallbacks, else the lead cuts |
| Comment by a caller without `annotate` | the gate | 403, nothing read |
| Comment on an aggregate the caller cannot see | the gate | 404 |
| Comment body not JSON / not `CommentRequest` | `read_model` | 415 / 422 |
| `replies_to` not a comment in this aggregate's thread | `Discussion.comment` (`discussion.py:206-207`, `NotFound`) | 404 |
| Empty comment text | `Discussion._require_valid` (`InvalidBody`) | 422 |
| An audience naming no defined role | `Discussion._require_valid` (`UnknownRole`, `problems.py:117`) | 422 |
| A reference that is no aggregate of the tenant; a comment on a comment or another toolkit-written aggregate | `Discussion` (`InvalidIri`, `problems.py:118`) | 422 |
| A schema without `rp_discussion` or `rp_workflow` | `route_assembly` mounts no such route (D-7) | the path is 404; no `LookupError` at request time |
| Thread read with no right to read | the gate | 404 or 403 by `rp-access`'s refusal order |
| Assignees: stale `If-Match` / none | `matched_version` | 409 / 428 |
| Assignees: not allowed to change the set | `Assignments.assign` | 403 |
| Assignees: workflow not assignable, non-IRI principal, added principal may not read | `Assignments.assign` | 422 |
| Upload: part missing; `StoredFile` slot sent | the route; `file_upload` | 422 naming it |
| Upload: over `max_file_bytes` | `limited_body`, then the part sizes (D-9 step 1) | 413, nothing stored |
| Upload: not `multipart/form-data` | the route | 415 |
| Upload: blob stored, aggregate write refused (validator, guard, conflict) | `file_upload` step 5 | the refusal's status; the blob deleted, else left for the sweep |
| Upload: the object store fails | `FileStore.put` | 503 as `StoreUnavailable` maps today; nothing created |
| Content of an aggregate whose blob is gone | `FileStore.get` | 404 "the file's content is missing", logged |
| Delete of a file: stale version | `remove_with_files` | 409 |
| Dump of a tenant being deleted | `dump_tenant` | 409, nothing sent |
| Dump by a caller without `administer` | the gate | 403 or 404 by the refusal order |
| Restore of an archive too large (compressed), untrusted or of another schema | the route's counted copy (D-10), `restore_tenant` | 413 / 422, no tenant left |
| Restore by a caller whose global roles meet no `tenant_restorer_roles` (or the setting absent) | `Gate.tenant_restore()` (DEC-15) | 403, body not read, no tenant |
| Restore or create naming an unwired store | `require_wired_store` (D-10), before anything | 422 "not a wired store", no store named; `StoreNotWired` never reached |
| A file route on an IRI of another class | `_require_stored` (D-7) | 404, no blob read or deleted |
| An upload's file name with a control character or over 255 bytes | `file_upload` (D-9) | 422 |
| A malformed multipart body | the `email` parser finds not exactly the two parts | 422 |
| A declined family's name misspelt | `install_service` | `ValueError` naming it |
| A consumer route at a new toolkit path | the collision rule | `ValueError` at start-up naming both (DEC-12) |
| A new route module imports a library service | `make check-architecture` (`toolkit-route-modules`) | move the call into the kit or `api/services` |

## Risks / Trade-offs

Asked (R-0002): what outside this work could change, who is hurt and how badly, what we do, what we
accept.

- **RISK-1** The first consumer imports a moved name by deep path (`DocumentApi`, `read_model`,
  `build_router`, the OpenAPI helpers). Likelihood medium (its imports are unverified); impact low:
  one import line at upgrade. Mitigation: the CHANGELOG list (D-12), task 6.1. Accepted (DEC-4).
- **RISK-2** B5, `class-hierarchy-parts` or `module-size-and-layers` merges between stages and
  edits the same files. Likelihood high; impact a rebase and stale line numbers. Mitigation: the
  dependencies of the proposal; each stage's task 0 re-reads by symbol and folds drift into D-1 to
  D-3 before briefing.
- **RISK-3** A move changes behaviour the suite does not cover. Likelihood low (about 100 API test
  files, the OpenAPI snapshot, the face test); impact high (a silent REST change). Mitigation:
  DEC-3, D-5, review of each split stage as a move.
- **RISK-4** The first consumer serves its own routes at a path a family now takes (Q-25).
  Likelihood medium (it has file and review routes, paths unverified); impact: its service stops at
  start-up after upgrade, loudly. Mitigation: task 3.6 lists them before stage 4; `declined_routes`;
  the consumer trace (task 6.1).
- **RISK-5** A file route holds a whole file in memory (the `FileStore` port has no stream).
  Measured at stage 5: about 8.5 times `max_file_bytes` per concurrent upload, and the default is
  32 MiB (DD-26); the estimate below is the PLAN's.
  Likelihood certain; impact memory per concurrent upload of about three times `max_file_bytes`
  (the bounded body, the parsed message's copy, the decoded payload; about 300 MiB at the
  default). Accepted, bounded
  by the setting; a streaming port is a todo.
- **RISK-6** The standard library's `email` parser is lenient with a malformed multipart body
  (D-9). Likelihood low; impact a 422 where a strict parser would also refuse, or a part read
  differently than a client meant. Mitigation: no new dependency; the body is bounded by
  `limited_body` before parsing; exactly two named parts are accepted; a malformed body is 422
  (TC-5.2k); accepted.
- **RISK-7** A blob put before a refused write stays until the sweep. Likelihood low (the delete is
  tried first); impact storage only, no data visible. Accepted: the sweep exists for it.
- **RISK-8** B5's stage 3 or its open issue on `require_principal` changes `kit.py` after B6's
  stage 2 is briefed. Mitigation: stage 2 starts after B5 stage 3 merges (proposal).
- **RISK-9** The work outgrows LARGE (five stages over four 1,000-line modules). Mitigation:
  DEC-5's cut (stage 5 as its own EPIC), decided by the lead after stage 3 with the developer.
- **RISK-10** B10 (`generator-boundary`) stage 1 adds a test listing the library modules the
  generator may import, `api/services/documents.py` among them. Likelihood high that both are in
  flight together; impact a red test in whichever merges second. Mitigation: `Documents` stays in
  `documents.py` (D-1); B6's stage-1 PR adds the six new modules to B10's list if it is checked
  transitively, and B10's PR does the same if it merges after; the lead of each names the other in
  the PR body.
- **RISK-11** A dump, or a restore body, larger than 16 MiB writes its overflow to local disk on
  the event loop (D-10); the restore's memory is bounded at 16 MiB by streaming into the buffer, not
  by `limited_body`, which would hold up to `max_restore_bytes` (1 GiB) in memory. Likelihood
  medium for a large tenant; impact other requests wait for the disk while it is written; disk use
  up to `max_restore_bytes` per concurrent restore. Accepted for now: the trade the kit's docstring
  offers; a todo moves both to a thread once `tenant_dump` takes an async stream.
- **RISK-12** A restore writes state its shapes and workflow rules never checked (`kit.py:671-675`).
  Likelihood certain for a crafted archive; impact a tenant holding invalid aggregates. Mitigation:
  DEC-15, a separate closed-by-default role, so only those a deployment names may restore.

## Delivery decisions

- **DD-1 (stage start, lead; the search change's DD-1, folded in at the owner's request on
  2026-12-06):** search sits beside lookup in `kit.py` and `catalogue_routes.py`. Task 2.3's
  `kit_lookup.py` also takes `ServiceKit.search` and `searches`; stage 3 takes the search route and
  `TenantOpenApi.search`. If search merges before a stage, that stage rebases onto it and its map
  takes the new symbols.
- **DD-2 (stage start, lead; changes D-2's `KIT_LOGGER` and D-9 step 5):** a part that logs takes
  the face's `log` injected as `log: logging.Logger` and calls `self._log.<level>`, the form of
  `split-the-session` DD-9, which `tests/unit/package/test_log_calls.py` holds; no
  `getLogger(<constant>)` in a part. `kit.py` keeps `log = logging.getLogger(__name__)`, so the
  logger name `rdf_persistence.api.entrypoints.kit` is unchanged (TC-2.2a). `Documents` does not
  log: no effect on stage 1.
- **DD-3 (stage 1 start, lead; RISK-2 drift at `31bbfa702`):** `documents.py` is 962 lines
  (ceiling 983); `_local` no longer exists (D-1's `part_settling.py` row loses it); `dataset_of` is
  no longer defined in `documents.py`, only re-imported, and `test_documents.py:14` imports it from
  there. D-6's rows now sit at `test_toolkit_wiring_adversarial.py:52`,
  `test_iri_policy_wiring.py:91`, `test_jsonld_threads.py:76`, `test_router_hardening.py:146-149`.
  RISK-10 does not fire: B10's list (`library_interface.py` `TESTKIT_ONLY`) checks direct imports
  only, and `documents.py` is not a `READING` module, so no stage-1 edit makes a manifest stale and
  no `make generate` is needed.
- **DD-4 (stage 1 start, lead; review set):** per `develop/agents.adoc#challenge` (P-0005), each
  stage gets one review pass of L2 and L3 together, focused on RISK-3 (a move that changes
  behaviour), and the checker; the full review set runs once at the end of the epic. Tester: no,
  stage 1 is pure moves guarded by the face test and the OpenAPI snapshot (no `## Invariants`).
- **DD-5 (stage 1 start, lead; changes D-5's contract snapshot and task 1.1):** the snapshot exists
  already: `tests/unit/api/test_openapi_served.py` compares the toy service's `/openapi.json` byte
  for byte with `tests/fixtures/library/golden/openapi/openapi.json`, and `make
  refresh-served-golden` rewrites it. It is D-5's snapshot; task 1.1 adds no
  `test_openapi_snapshot.py`, `openapi-toy.json` or `refresh-openapi-snapshot`, and every later
  "retake" or "snapshot" in this PLAN means that test and that target. A dropped operation fails
  it as a byte difference (TC-1.1c holds without a planted copy).
- **DD-6 (task 1.2, builder, accepted by the lead; changes D-1's rows):** `context` and `shapes`
  stay public instance attributes set from the scope, not properties (a property shows on the
  class and the face test would see a new member). `class_iri` and `part_predicates` are module
  functions in `document_scope.py`, since `DocumentScope.of` needs them and the scope is the
  bottom of `document-parts`; `DocumentClasses._iri_of` and `_part_predicates` delegate to them.
  The scope also holds `stored` (the `StoredParts`). `make clean-code` (xenon) refused `of` at
  rank C, so its three comprehensions became `_slots_of`, `_lang_slots_of`, `_families_of`, each
  body unchanged. Measured: `document_scope.py` 146, `document_classes.py` 216, `documents.py`
  840.
- **DD-7 (task 1.3, builder, accepted by the lead; extends D-1's fallback):** `plain_bodies.py`
  measured 319, so D-1's fallback ran: `double_values.py` holds `DoubleValues(scope, classes)`
  with the doubles D-1 names and also `_type_of` and `_part_class`, which `_double_parts` calls
  (left in `plain_bodies`, they would be an upward edge; D-4: move the symbol). `PlainBodies`
  builds its `DoubleValues`. `document-parts` is `documents` | `part_settling` | `plain_bodies` |
  `double_values` | `document_classes` | `document_scope` (1.4 adds its two modules above
  `part_settling`). xenon refused `part_settling.py` at rank B: `_settle`'s root-class checks
  became `PartSettler._refuse_wrong_class`, lines unchanged. Measured: `plain_bodies.py` 207,
  `double_values.py` 144, `part_settling.py` 175, `documents.py` 460.
- **DD-8 (stage 1 review, lead; DEC-2's frozen scope stated):** the parts read the scope and call
  each other, so rebinding `Documents.context` or `.shapes`, or overriding `frame`,
  `stored_class` and the like on an instance or subclass, no longer reaches parsing, rendering
  or validation. Nothing in the repository does so; the CHANGELOG says it for consumers.

- **DD-9 (stage 2 start, lead; RISK-2 drift at `a24ee6f5f`, changes D-2's rows):** `kit.py` is
  1,021 lines. B5 already put the caller's sessions in a part, `CallerSessions` (`kit._sessions`),
  so `guard`, `checked_session` and `caller_session` are one-line delegates today: they stay on the
  face as they are, and `KitAccess` does not take them (a part reading `kit._sessions` would break
  D-5's parts test); `KitAccess.readable_by` calls `kit.guard(...)`. `caller_of` is a staticmethod
  and stays one on the face. The `rules` property and its setter (a test swaps the role table)
  stay on the face; the parts read `kit.rules` and `kit.policy` at call time. `gate` (`Gate(kit)`)
  and `_sessions` (`CallerSessions(kit)`) take the kit, so the face builds them, not `wire`;
  `bus` (assignable, `None` at first) is set by the face too; `KitParts` holds what `wire` builds.
  `kit-parts` grows with the stage: `kit` | `kit_wiring` at 2.1, the parts added at 2.2 and 2.3.
  A pin D-6 lacks: `tests/unit/collaboration/test_private_transaction_pieces.py:63` names
  `api/entrypoints/kit.py` as the one caller of `release_unreadable`; task 2.3 changes it to
  `kit_collaboration.py` (D-6: a module path a structure test pins). Each new module gets its row
  in `tests/unit/layout_table.py`. `wire`'s keywords keep PLR0913's debt: `kit_wiring.py` joins
  `kit.py` on `ruff.toml`'s debt list (DEC-3, as stage 1 did). Search has not merged: DD-1's move
  of `search` and `searches` falls to the search change when it rebases.
- **DD-10 (task 2.1, lead; D-2 has no fallback for `kit_wiring.py`):** `kit_wiring.py` measured
  343 lines (D-2's estimate 260; its imports alone about 75). The functions that turn a constructor
  argument into what the kit wires move to `kit_arguments.py`, bodies unchanged: `toolkit_store`,
  `_checked_refusal_problems`, `_identity_or_none_wired`, `_workflows_of`, `_write_transformers`,
  each made public by dropping the underscore (the form of D-3's OpenAPI helpers; no code outside
  the kit calls them). `kit-parts` becomes `kit` | `kit_wiring` | `kit_arguments`; `wire` and
  `kit_wiring` keep `KitParts` and the order of construction. No ceiling is added.
- **DD-11 (stage 2 review W1, re-labelled Critical by the lead: DEC-3, RISK-3):** the face's
  `aggregates_with` re-yields the part's async generator, so a caller that stops early and calls
  `aclose()` closes only the outer generator; the part's, holding the checked session, is closed
  later by the loop's finaliser, and an error on close no longer reaches the caller. Before the
  split the session closed inside `aclose()`. A move may not change that. Fix: the face iterates
  the part's generator inside `contextlib.aclosing(...)`, so `aclose()` closes it in turn (the face
  stays an async generator: the face test records that kind); one unit test stops after the first
  item and asserts the session closed before `aclose()` returned.
- **DD-12 (stage 2 review W2, the restore's part re-labelled Critical by the lead: RISK-12):** D-2's
  docstring fallback dropped from the face, and so from the Python API reference, the restore's
  warning to restore only an archive you trust; RISK-12 rests on users reading it. Fix: the face of
  `restore_tenant` keeps that warning; each of the nine one-line delegates points to its part by
  full dotted path (`rdf_persistence.api.entrypoints.kit_tenants.KitTenants.restore_tenant`), so a
  reader can find the `Raises:` text; the reference regenerated.

- **DD-13 (stage 3 start, lead; RISK-2 drift at `29eeb09c3`, folds in B7, search and B5):**
  `openapi.py` is 987 lines, `router.py` 1,174; D-3's line numbers are a few lines low, the
  symbols are those it names. B7 stage 1 (#911) is on develop: `_page_of` answers
  `allOf: [PagePosition]` plus the items, and `route_docs.page_of` takes that body unchanged; the
  golden OpenAPI document (DD-5) changes only by task 3.5. Search stage 2 is not built (no search
  route, no `TenantOpenApi.search`): per DD-1 it builds them in this stage's modules
  (`tenant_openapi.py` and the catalogue's route module), noted in `handover.md`. B5's rename
  (`policy.decide_tenant_creation`) touches no stage-3 module. A pin D-6 lacks:
  `tests/unit/api/test_most_specific_callers.py:12` imports `collection_items` from `router`, an
  import line D-6 allows; task 3.2 moves it to `reach_queries`. `openapi-parts` is added whole by
  task 3.1; `route-parts` grows by task (3.2 to 3.4), as `kit-parts` did (DD-9). Each new module
  gets its row in `tests/unit/layout_table.py`. GitNexus: the worktree has its own index, queried
  by its path (the name `rdf-persistence` reads the main checkout's, 68 commits behind).
- **DD-14 (task 3.1, builder, accepted by the lead; extends D-3's fallback and D-4's
  `openapi-parts`):** `route_docs.py` measured about 315, so D-3's fallback ran: its constants
  (`PATH_FILTER_DESCRIPTION`, `DEEP`, `BEARER_AUTH` and the rest) are in `route_doc_constants.py`,
  and their importers read them there. `aggregate_openapi.py` measured 313 with no fallback in
  D-3: `_filter` and `_contains` moved to `filter_openapi.py` as `filter_parameter` and
  `contains_parameter`, bodies unchanged. xenon refused `openapi_components.py` at average rank B:
  `_class_names`, `_has_workflow`, `_parameters_of`, `_bring_definitions` extracted and `widen`
  made module-level `_widen`, lines unchanged; the helpers `install_openapi` calls are public
  (`listed_refusals`, `refusal_components`, `inline_property_refs`, `without_item_schemas`,
  `accepting_refusals`), the form of F-P1B-009. `openapi-parts` is `openapi` |
  `openapi_components` | `aggregate_openapi`, `tenant_openapi` | `filter_openapi` | `route_docs` |
  `route_doc_constants`. PLR0913's debt moved from `openapi.py` to `aggregate_openapi.py` and
  `route_docs.py` (DEC-3). Measured: face 74, `route_docs.py` 280, `route_doc_constants.py` 82,
  `tenant_openapi.py` 198, `aggregate_openapi.py` 286, `openapi_components.py` 200,
  `filter_openapi.py` 36. The golden document is byte-equal.
- **DD-15 (task 3.2, builder, accepted by the lead; changes D-3's `reach_api.py` row):**
  `REFERRERS_REFUSAL` sits in `reach_queries.py`, beside `referrer_query`, which raises it (left
  for `reach_api.py`, it would be an upward edge; D-4: move the symbol). xenon refused
  `reach_queries.py` at rank B: `_collection_ref` and `_deep_values` extracted, lines unchanged.
  `route-parts` starts as `route_assembly` | `router` | `reach_queries` and reaches D-4's order
  in 3.3 and 3.4 (DD-13); `router.py` keeps `ServiceKit` at runtime until `DocumentApi` and
  `TenantApi` leave it. Measured: `router.py` 1,015, `route_assembly.py` 88, `reach_queries.py`
  131.
- **DD-16 (task 3.3, builder, accepted by the lead; a step inside stage 3):** `TenantApi` built
  its tenant root's `DocumentApi` itself; while `TenantApi` sits in `router.py`, the bottom of
  `route-parts`, it cannot import `document_api`. For 3.3 only, `TenantApi` takes the root as a
  `RootDocuments` Protocol and `route_assembly` builds it; nothing outside these two modules uses
  `TenantApi` or `add_tenant_routes` (toolkit and first consumer read). Task 3.4 moves
  `TenantApi` to `tenant_routes.py`, above `document_api`, restores `TenantApi(kit)` and drops
  the Protocol. `DocumentApi._label` moved to `ReachApi` (its one user, `referrers`); the parts
  call `DocumentApi`'s `_kit`, `_cls`, `_require_stored`, `_response`, `_version_of` (DEC-3, as
  stage 1's private interfaces; recorded, not renamed). Measured: `router.py` 462,
  `document_api.py` 265, `reach_api.py` 169, `workflow_routes.py` 135, `aggregate_routes.py` 161.
- **DD-17 (task 3.4, builder, accepted by the lead; closes DD-16):** `TenantApi(kit)` builds its
  root's `DocumentApi` again and `RootDocuments` is gone. `add_transactions_route` types its
  handler with a `TransactionHandler` Protocol, which `TransactionApi` and `TenantApi`'s delegate
  both meet. `router.py` defined a logger it never used: dropped, no `ROUTER_LOGGER` (D-3's row
  named one only to keep today's name). `route-parts` is D-4's final order. Measured:
  `router.py` 110, `tenant_routes.py` 208, `transaction_routes.py` 199; every D-3 module is at
  most 300, and `router.py` and `openapi.py` left the ceilings list. The architecture pages name
  the new modules (paths only; `:page-checked:` not moved).
- **DD-18 (task 3.6, the owner, 2026-12-06; DEC-12, Q-25 (a)):** the first consumer **declines
  the `assignees` family** with `declined_routes` (task 4.1), keeping its own
  `PUT /projects/{t}/conceptual-mappings/{cm_id}/assignees` (`inputs/consumer-routes.md`). Why:
  its route answers the assignee set, the family's answers the aggregate, and its frontend reads
  the set; declining needs no frontend change, and it may adopt the family later in its own
  change. Rejected: dropping its route at the upgrade (a frontend change in the same step). The
  toolkit's paths do not move; the consumer's change names this change id (D-12).
- **DD-19 (stage 4 start, the lead, 2026-12-06):** how stage 4 is built.
  - Task 4.2 starts in its own worktree (`make generate`) beside 4.1, and rebases onto 4.1's
    commit before it mounts the route under `declined_routes`.
  - The `toolkit-route-modules` contract (D-4) grows by task, not in 4.1: import-linter refuses a
    `forbidden` contract whose source module does not exist. 4.2 adds it with `thread_routes`,
    4.3 adds `assignee_routes`, stage 5 the other two.
  - TC-4.1c (a consumer `POST …/comments` after `install_service`) needs the comments route, so
    it is built in 4.2.
  - The change's spec has no scenario for a declined `comments` family: TC-4.1b marks the
    requirement "A consumer may decline a family of toolkit routes".
  - Serena is rooted at the main checkout: builders read and edit with absolute worktree paths
    (`develop/agents.adoc#serena-worktree`).
  - The shadowed-route check is `route_assembly.refuse_shadowed` (public, since `service.py`
    imports it). Its `declined_routes` hint keys on a route's last segment; each family's task
    adds its segments (4.3 `assignments`; stage 5 the file routes).
- **DD-20 (task 4.3, the lead, 2026-12-06; D-4):** the route modules page with `page_request`,
  which lives in `persistence.services.list_request` (since #862), a module the
  `toolkit-route-modules` contract forbids. D-4 forbids a new ignore, so the modules of that
  contract import it from `rdf_persistence.api.services.paging`, a re-export (task 4.2 adds it).
  The contract sets `allow_indirect_imports = True`: it holds the route modules' own imports, and
  `kit` reaches the library by design. The stage-3 modules (`workflow_routes`, `reach_api`,
  `tenant_routes`, `reach_queries`) keep their direct import: they are no source of the contract.
  Rejected: moving `page_request` out of `persistence` (its users there would then import
  upward).
- **DD-21 (task 4.2, the lead, 2026-12-06; D-7):** two points D-7 left open.
  - The author of a comment whose audience they are not in cannot see it in `thread`. Their
    `POST` answers 201 with the comment built from the request and the IRI `comment` returned:
    the library stored it, and the author wrote every field. Rejected: a 500 for a stored comment,
    or refusing an audience the author is not in (a library rule, not the route's).
  - Both comment routes check the route's class first (`_require_stored`, 404), as the move and
    the assignees routes do, so `…/books/{id}/comments` on another class's IRI is 404.
- **DD-22 (stage 4 review, the lead, 2026-12-06; D-8, L1 W1):** `AssigneesRequest.assigned_to`
  is required (`slot_usage`). A `PUT …/assignees` with `{}` cleared every assignee; now clearing
  takes an explicit `"assigned_to": []`, which D-8's "may be empty" still allows, and `{}` is 422.

- **DD-23 (stage 5 start, the lead, 2026-12-07; the owner's decision of 2026-12-06, "I agree with
  your recommendations", relayed under P-0061):** three consumer issues join stage 5, each its own
  task (5.7 to 5.9), each a public change the CHANGELOG names.
  - **#888** (task 5.7): the face's `ServiceKit.aggregates_with` is typed `AsyncGenerator[M, None]`
    (the part's already is), and its docstring says a caller who stops early closes it with
    `contextlib.aclosing`, which closes the read session before the `async with` exits (DD-11
    already closes the part's generator inside `aclose()`). Rejected: documenting a plain `break` as
    safe; the loop's finaliser closes it later, in another task.
  - **#759** (task 5.8): `ServiceKit.write_all(checked, writes)`, the public in-process write: the
    generated `PlannedWrite` list the transaction route builds (JSON bodies), applied in one
    transaction through `Aggregates.write_all` with `guard=kit.guard(caller, access)` and the
    collaboration's `readable_referrers`, so the write transformers, validators and B5's check run
    as on the routes. Its body sits in a new part `kit_writes.py` (`KitWrites`; `kit-parts` and
    `layout_table.py` gain it); the face keeps a one-line delegate pointing to it (DD-12). Rejected:
    a `Session` write that runs transformers (the session sits below the kit and knows no
    transformer), and a model-taking `create(obj)` (a second body path beside the routes').
  - **#788** (task 5.9): a consumer route added after `install_service` whose path differs from a
    toolkit route of the same method only where the toolkit's has a path parameter and the
    consumer's a literal segment (`GET /{t}/books/workflow` against `GET /{t}/books/{aggregate_id}`)
    is moved ahead of the toolkit's routes at start-up, in the lifespan, after `refuse_shadowed`
    (`route_assembly.lift_fixed_routes`), so the more specific path wins. Rejected: a new
    `install_service` keyword (23 already, DEC-10; `service.py` is at 293 of 300 lines).
  - The face grows by `write_all` beside D-5's three members, so `test_api_faces.py` gains it; the
    face's ceiling (561) moves to the measured face, at most 600 (D-2's fallback bound).
  - How stage 5 is built: 5.1, 5.7 + 5.8 and 5.9 start at once, each in its own worktree; 5.2 and
    5.3 start after 5.1's commit, each in its own worktree, and 5.3 rebases onto 5.2 before its
    commit. 5.4 is folded into 5.2 and 5.3: each adds its module to `toolkit-route-modules` and
    `route-parts` (DD-19). Tester: no; the TC tables of 5.2 and 5.3 already enumerate the error
    matrix's rows, and the security lens (L1) reads every new route at the epic review.
  - Review: this is the last stage, so the full review set runs once here (DD-4, P-0005): L1, L2
    and L3 single, L4+L5 one pass, then the checker.

- **DD-24 (task 5.3, builder, accepted by the lead, 2026-12-07; D-7, the error matrix):**
  - A dump of a tenant being deleted answers 404, not 409: the `tenant(ADMINISTER)` gate finds a
    tenant that is not active "not visible" (`rp-access`'s refusal order) before `dump_tenant`
    runs. 409 stays reachable only when the deletion starts after the gate; the operation lists
    both. TC-5.3f and the error-matrix row "Dump of a tenant being deleted" read 404 from here.
  - A defect of the library itself, fixed in the task: `tenant_dump.restore` opened the archive
    with `gzip.GzipFile(fileobj=src)`, and a `SpooledTemporaryFile` reports mode `w+b`, so gzip
    opened it for writing and a restore from the route's buffer failed with 500. The mode is now
    `"rb"`; the route tests TC-5.3a and TC-5.3d cover it.
  - `tenant_dump_routes` may not import `tenancy.services` (`toolkit-route-modules`): `store` is
    passed to `restore_tenant` only when given, and the restore's response schema is built in
    `tenant_openapi.py`.
  - 5.4 is folded into 5.2 and 5.3 (DD-23): `test_route_modules_reach.py` picked up
    `tenant_dump_routes` from `.importlinter` with no change; TC-4.4a and TC-4.4b hold on it.

- **DD-25 (task 5.2, builder, accepted by the lead, 2026-12-07; D-2, D-7, D-9):**
  - The face measured 613 lines with `upload` and `content`, so D-2's fallback ran for
    `remove_with_files`: its face docstring is one line pointing to `KitFiles`, which keeps the
    text. Face 595, ceiling 595 (DD-23's bound 600).
  - Two cuts at 300 lines: the operation docs moved from `file_routes.py` to `file_openapi.py`
    (`openapi-parts`, sibling of `aggregate_openapi`), and the multipart parser, the file name
    rule and the slot rule from `file_upload.py` to `multipart_upload.py`.
  - The file routes mount from `aggregate_routes.add_aggregate_routes` beside the assignee routes:
    a `StoredFile` class is service-written and has no generic create, replace or delete, so
    `DELETE {member}` is added, not swapped. It has no segment of its own, so a consumer route
    there gets no `declined_routes` hint (`content` does).
  - `KitFiles` takes the face's `log` (DD-2); `content` answers `(bytes, media type, file name,
    version)`; `upload` refuses `replacing` without `if_version` and the reverse (`ValueError`).
  - The 404 for missing content carries no `detail` (`problems.py` `_EXPLAINED` leaves it out of a
    404), so "the file's content is missing" is in the log (`rp.step` `content-missing`), which
    TC-5.2j asserts.
  - `uploaded` comes from `FileUpload`'s clock (`utc_now` by default): the kit has no public clock.
  - The tests were written after the code, so "upload a scan" was not seen red (405) first.
    Recorded; the full gates run them, and the checker judges.
  - Not done, under the floor unless the review raises it: a part sent with a
    `Content-Transfer-Encoding` (base64, quoted-printable) is decoded and accepted; the bound
    holds on the encoded body (`limited_body`) and the decoded file part.

- **DD-26 (stage 5 fix pass, the owner, 2026-12-07; changes D-8's default and RISK-5; Q-B6-4):**
  F6's fix brought the parser's peak to about 8.5 times the file (measured with `tracemalloc` on a
  10 MiB upload, parsing only; 10.5 before), not RISK-5's three. The owner chose to lower
  `ServiceSettings.max_file_bytes`'s default from 100 MiB to 32 MiB (`ifabsent: int(33554432)`):
  about 270 MiB per concurrent upload at the default; a deployment that needs larger files raises
  it knowingly. RISK-5 reads "about 8.5 times `max_file_bytes` per concurrent upload" from here.
  The streaming `FileStore` port stays the todo. Rejected: keeping 100 MiB (about 850 MiB per
  upload), building the streaming port in this stage (it would delay B7 stage 2b and B11 stage 2).

- **DD-27 (stage 5 check, the owner, 2026-12-07; after the checker's `fail` and the cold
  reader):** both fixed in this stage, nothing else.
  - The checker's unmet item: after F1, the CHANGELOG, `howto/access.adoc` and `howto/serve.adoc`
    still said `write_all` does not check a service-written class. Corrected; with them the cold
    reader's points on the same pages: where a background job's `checked` comes from and what a
    `PlannedWrite` holds, `serve.adoc`'s "the toolkit serves no bytes", the 405 against 404 of a
    declined file route, and whether restore also needs the creator's rights.
  - The checker's disputed item: F6 and F7 had no test. Each gets one that fails if the body is
    joined to its header again or the digest leaves the parsing thread.

**Stage 5 review, the epic's full review set** (`L1: critical=0 warning=4 suggestion=3`; `L2:
critical=0 warning=7`; `L3: critical=0 warning=0 suggestion=3`; `L4+L5: critical=0 warning=5
suggestion=6`; run on `b8596ba58` before the rebase onto develop, while B11 stage 1 was not yet
merged (P-0024); the second full pass runs after the rebase and this fix pass, T3):

- Accepted for the one fix pass, re-labelled Critical:
  - F1 (L1 W1): `ServiceKit.write_all` lets in-process code write a `StoredFile` class's
    `sha256`, `byte_size`, `uploaded_by` with no blob, and delete one without its blob. D-9 says
    the service alone writes them. Fix: `write_all` refuses an operation on a service-written
    class, as the transaction route does (`is_service_written`), naming it; a test.
  - F2 (L2 W2): TC-5.2k and TC-5.2n say "422, nothing stored"; only the parser is tested. Fix: a
    route test over those inputs asserting 422, no blob and no aggregate.
  - F3 (L2 W3): `PUT …/content` and `DELETE {member}` require `If-Match`; no test sends none (428)
    or a stale one (409). A lost update of a file's bytes is data loss. Fix: those cases, with
    the old bytes and the aggregate unchanged.
  - F4 (L2 W5): TC-5.3d's "at most 16 MiB held in memory" is unasserted; replacing the spool by
    `request.body()` would pass. Fix: a test that fails if the restore holds more than the spool.
  - F5 (L2 W6): the ADDED scenario "a consumer keeps its own file routes" has no test (`make
    check-map CHANGE=split-the-api-kit` fails on it). Fix: the declined `files` and `tenant-dump`
    cases of the declined-family test (no route, no operation), marked with the scenario.
  - F6 (L4 W1): memory per upload is about seven times the file, not RISK-5's three (the joined
    body, `head + body`, the parser's string copies): about 700 MiB per upload at the default.
    RISK-5 was accepted on three. Fix: feed the parser the header line and the body without
    concatenating them, and drop the route's body before the write; then RISK-5's figure is
    corrected to what is measured.
  - F7 (L4 W2): `sha256` over up to 100 MiB runs on the event loop (about 0.2 s, every request
    waits). Fix: compute the size and digest in the thread that parses.
- Decided by the lead, no code: L2 W7: `write_all`, the fixed sub-path and `aclosing` stay in the
  CHANGELOG, the docs and their tests; no requirement is added to `specs/` (they serve consumer
  issues, not the change's routes).
- Under the floor, not fixed in this stage (a todo each in tasks.md "Open issues" where work
  remains):
  - L1 W2: the blob is put before the session's guard decides the class write: D-9's order,
    RISK-7 (a refused write's blob is deleted, else swept).
  - L1 W3: concurrent uploads multiply memory: RISK-5 (bounded by the setting; the streaming port
    is the todo).
  - L1 S1, L4 W5: the dump's `Content-Disposition` is hand-written from the path's tenant id, and
    its header constant repeats `file_openapi`'s: one helper in a shared module, a todo.
  - L1 S2: `lift_fixed_routes` finds the toolkit's routes by `==`, `refuse_shadowed` by `is`; no
    equal route exists today; a todo.
  - L1 S3, L3 S2: a lifted consumer route is outside the toolkit's gate (it is the consumer's
    route) and is moved only when the lifespan runs (idempotent); the how-to says the first in
    this fix pass's docs if the fixer touches the page, else a todo.
  - L2 W4: `require_tenant_restorer` also applies the agent ceiling (`modify`), as tenant creation
    does; the docs name the roles only, and `[]` has no case of its own (`None` has); a todo.
  - L2 S1 to S4: the 409 branch of a dump during a deletion, a base64 part, the task's file name for
    TC-5.7a, TC-5.8c's `NotFound` case: untested or misnamed; todos.
  - L3 S1: `kit_writes` repeats the transaction route's call of `Aggregates.write_all`; a todo.
  - L3 S3: `kit.py` is at its ceiling 595; the next delegate cuts first the `aggregates_with`
    docstring to a pointer (D-2's fallback).
  - L4 W3, W4, S2: the blob delete helper written twice, the family names written several times,
    `file_limit` beside `kit_wiring._body_limits`; todos.
  - L4 S1, S3: a cancelled upload after `put` leaves the blob to the sweep (RISK-7); an
    unstarted dump response leaves its buffer to the garbage collector.
  - L4 S4 to S6: a keyword dict to leave out `store`, four sessions for a replacement, the
    `DocumentApi` private members (stage 4's L3 S4 todo).

**Stage 4 review** (`L2+L3: critical=0 warning=2 suggestion=3`; `L1: critical=0 warning=2
suggestion=3`; the first `make check-all` stopped at `check-map` on one marker):

- Accepted for the fix pass, re-labelled Critical:
  - F1 (L2 W2): the spec's 422 for a comment on "a target written by the toolkit"
    (`specs/rp-service-api/spec.md:17`) had no test.
  - F2 (L1 W1): DD-22.
  - F3: the `spec` marker of `test_a_family_name_is_checked_before_anything_is_created` named a
    requirement that does not exist ("A misspelt family" is a scenario).
- No change: L2 W1 (TC-4.2g untested) is proven by
  `test_comment_routes_adversarial.py::test_the_generic_router_has_no_route_for_comments_whatever_the_method`.
- Under the floor, not fixed in this stage:
  - L1 W2: any caller who may read gets `GET …/assignments`, the full history (agents, principals
    added and released), which outlives a delete of the aggregate. D-7 as written; the library's
    `Collaboration.assignments` already gives readers the same. The owner confirmed D-7 as
    written (2026-12-07): no change.
  - L3 S3: `thread_routes` is mounted from `route_assembly` (a second `DocumentApi` per class),
    `assignee_routes` from `aggregate_routes`; one mount site is a todo.
  - L3 S4: the route modules read `DocumentApi`'s private members (`_kit`, `_require_stored`,
    `_version_of`, `_response`, `_cls`) and `router._read`, as `workflow_routes` does (DD-17);
    making them public is a todo.
  - L2 S5: `GET …/comments` has no bad-query test of its own (the assignments route has one; the
    shape is shared); a todo.
  - L1 S1: a consumer route registered before `install_service` still answers instead of the
    toolkit's, unchecked (as before this stage; the how-to says so).
  - L1 S2: `files` and `tenant-dump` are accepted names before stage 5 mounts them; a consumer route
    on a file path then gets no `declined_routes` hint. Stage 5 adds the segments (DD-19).
  - L1 S3: `declined_routes="comments"` (a bare string) fails with `ValueError` naming `c`; a type
    guard is a todo.
  - `component_roots` lists `AssigneesRequest` and `AssignmentPage` for any workflow and keeps the
    components of a declined family, unreferenced.
  - The 4.3 feature and decline tests and the 4.4 test were not seen red before green; 4.4's
    planted cases stand in.
  - `make generate` rewrites `shapes.ttl` in a new blank-node order (graph diff: additions only);
    a todo for the generator's serialisation.

**Stage 3 review** (`L2+L3: critical=0 warning=1 suggestion=4`; no fix pass):

- L2 W1 (CHANGELOG misses `CASCADE`, `MEMBERS`, `FASTAPI_COMPONENTS` and names `_listed`'s
  rename wrongly): confirmed and corrected by the lead in its own task-3.7 entry (text, no code,
  no gate re-run).
- Under the floor, not fixed in this stage:
  - L2 S1: `openapi.py`'s module docstring lists its parts without `filter_openapi` and
    `route_doc_constants`; a todo.
  - L3 S2: `predicate(LABEL)` is computed per `members`/`referrers`/`collections` request (each
    builds a `ReachApi`), no longer once per `DocumentApi`; no state lost, one cached SchemaView
    lookup per request; a todo if it shows in a profile.
  - L3 S3: `workflow_routes.py` and `document_api.py` import the face's private `_read`, which D-3
    and DD-17 do not name beside `_version_reader`, `_operation_marker`, `_media_type_of`,
    `_last_segment`; recorded here (DEC-3).
  - L2 S4: `reference/upgrade-notes.adoc` owes a note for the moved deep paths of this change;
    written at the release that ships it (with stages 1 and 2's moves).

**Stage 2 review, under the floor** (`L2+L3: critical=0 warning=3 suggestion=2`, two re-labelled
Critical above; the rest not fixed in this stage):

- L2 W (rest of W2): the other `Raises:` entries of the tenant and collaboration delegates live
  only on the parts; the full-path pointer (DD-12) is the remedy D-2's fallback allows.
- L3 W: `test_api_parts.py` does not flag a part that caches a kit attribute in `__init__`
  (`self._tenancy = kit.tenancy`) or reads a private member through an alias (`k = self._kit;
  k._x`); no part does either today (the review read them); a todo.
- L3 S: the comment above `kit-parts` in `.importlinter` says two ignored edges; it lists six; a
  todo.
- L3 S: `kit_arguments.py` and `kit_files.py` joined the PLR0913 debt list beside `kit_wiring.py`:
  `write_transformers` takes six parameters and `remove_with_files` keeps its signature (DEC-3);
  recorded here, no change.

**Stage 1 review, under the floor** (no Critical; `L2+L3: critical=0 warning=3 suggestion=4`;
none fixed in this stage):

- L2 W: `architecture/api.adoc:394,405,416` still names private members of `documents.py` that
  moved to the parts; task 4.5 rewrites the page's API section (D-12).
- L2 W: `test_router_hardening.py:158` asserts only `reached == []`, so a patch that misses its
  call site would pass; a positive control (a plain body records `["typed", "expanded"]`) is a
  todo. The lead read the call sites: the patches reach them.
- L2 W: the frozen scope's behaviour change, recorded as DD-8 and in the CHANGELOG.
- L3 S: private names serve as the parts' interfaces (`_document`, `_triples`, `_settle`,
  `_bound`, `_tagged`, `_iri_of`, …) and `_tagged`, `_bound`, `_type_of`, `_part_class` sit in
  modules named for other concerns: the D-1/DD-7 choice under DEC-3; a todo.
- L3 S: `DocumentScope` is frozen but holds the frame caches and gets a default `__hash__` that
  raises on its dict fields: `eq=False` and a docstring line, a todo.
- L2 S: `LimitSettings()` is now built after the context and shapes are read, so a bad limit with
  a missing context file raises `FileNotFoundError` first; accepted (start-up fails either way).
- L2 S: `rdf_persistence_generation/components.py:76`'s comment names
  `services.documents.TYPE_KEYS`; a todo.
- Outside the lens: `DocumentClasses._part_predicates` has no caller; `tests/perf/test_write_costs.py`
  patches `documents.validate_warm`, absent on `develop` too: both todos.

## Open Questions

None open. The developer answered Q-B6-1 to Q-B6-8 and Q-25 ([inputs/qa.md](inputs/qa.md)) on
2026-12-04: option (a) for each, the 100 MiB default of Q-B6-4 confirmed explicitly.
