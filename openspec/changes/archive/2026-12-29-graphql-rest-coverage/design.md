> Derives from: [`proposal.md`](proposal.md) (EPIC `graphql-rest-coverage`), DEC-1 to DEC-12.

# Design: GraphQL covers most of the REST API

Read on `develop` at `5aaa5f159` (2026-12-28). `E/` is `rdf_persistence/api/entrypoints/`, `U/` is
`tests/unit/api/`, `D/` is `docs/modules/ROOT/pages/`. "REST" is the HTTP API. A *family* is one
group of GraphQL fields that serves one REST capability (history, comments, lookup).

## Context

What the code holds today. Each row was read, none was run. Task n.1 of each stage reads its rows
again and runs `impact`: the code index was 1144 commits behind when this was written, so no
`impact` line in `tasks.md` comes from it; the callers named there were found by text search.

| Fact | Where |
|---|---|
| One resolver serves every field; a root field goes to `_RequestScope.root`, a mutation to `_RequestScope.write` | `E/graphql_calls.py:230-245` |
| `_RequestScope` counts aggregates against `graphql.max_aggregates` under one lock; a refused read counts too | `E/graphql_calls.py:75-227` |
| A field with its own `resolve` does not pass the one resolver; `RpChange.aggregate` is the precedent, and reads through `scope.changed` | `E/graphql_subscription.py:38,54-56` |
| A write answers `Written` or the id deleted; `scope.write` renders it and records what was applied | `E/graphql_mutations.py:43`, `E/graphql_calls.py:107-130` |
| `_written_classes` drops every class the service writes, a file class included, before any mutation is built; it takes the nearest served ancestor, where `Documents.served_class` takes the most specific | `E/graphql_mutations.py:89-98` |
| `move_aggregate` already moves a service-written class; it reads the aggregate again after the move is stored | `E/surface_writes.py:184-215` |
| `Collaboration.transition`, `assign`, `take` and `drop` return the new version | `rdf_persistence/collaboration/services/collaboration.py:269-325` |
| `has_fields` guards the aggregate's input only; a part class with nothing to send still gets an input type | `E/graphql_inputs.py:80-82,132,151` |
| REST's `Allowed-Actions` and `Held-Roles` come from `kit.guard(caller, access).held(iri)`; it reads the assignees when a grant names a relation role. GraphQL's dropped value is `kit.policy.allowed_actions` with no relations | `E/document_api.py:94-104`, `rdf_persistence/access/services/guard.py:105-120`, `E/surface_reads.py:60,90` |
| REST deletes a collection with its members by `?cascade=members`, for a collection class only, through `Collaboration.delete_cascade` | `E/reach_queries.py:118-131`, `E/document_api.py:269-299` |
| A file's document is changed by `kit.change_document` and deleted by `kit.remove_with_files`; its bytes are at `…/{rp_path}/{id}/content` | `E/kit_files.py:119,172`, `E/file_routes.py:101-211` |
| Every REST route of stage 2 and 3 states its need as a route dependency; every service call decides again, except `kit.assignable`, whose need (`READ_TENANT`) is in the route only | `E/history_routes.py:65`, `E/workflow_routes.py:51,133`, `E/assignee_routes.py:84,235`, `E/reach_api.py:52-170`, `E/thread_routes.py:219,248`, `E/assignable_routes.py:72` |
| A comment's audience is filtered in the service (`Discussion.thread`, `visible`); a referrer that is a comment is listed only when its thread shows it | `rdf_persistence/discussion/services/discussion.py:175-192`, `rdf_persistence/collaboration/services/referrer_reads.py:103-118` |
| REST's members are whole documents; referrers, collections and hits are summaries; referrers, collections and members carry `hidden_count`; lookup and search count nothing hidden, they leave it out before paging | `E/reach_api.py`, `E/catalogue_routes.py:239-274`, `E/search_routes.py:75-112` |
| `RpActivity` carries `id, kind, at, who, changed`; a REST history item also carries `service_agent`, `started_at_time`, a time per part and the version a removal ended | `E/graphql_subscription.py:27-85` |
| The limits of a request: depth 4, 10 root fields, 200 selected fields, `max_query_bytes`, `max_body_bytes`, `max_aggregates`, page size 200, `limits.max_contains` 50 over the whole query, `graphql.max_result_bytes` 10 MiB; an applied mutation whose answer is too large, or fails, is cut to id, version and type name with `extensions.applied` | `E/graphql_bounds.py:182-236`, `E/graphql_answers.py:46-92` |
| The parity table has 9 scenarios and 137 rows. **7 of the 46 capabilities have a row: 1, 4, 5, 6, 7, 9 (a class a client writes) and 37.** Both runners copy the steps from `tests/parity_world.py` | `tests/feature/graphql_parity.feature`, `tests/feature/test_graphql_parity.py:18-21` |
| The fixture model has one class under a workflow (`Book`, assignable), four collection classes, two file classes and a comment extension; no class the service writes is under a workflow. Tests patch a copy with `library_with` | `tests/fixtures/library/`, `U/test_transition_route.py:223` |
| `E/graphql_calls.py` has 300 lines, `E/graphql_bounds.py` 236, `E/graphql_answers.py` 92, `E/surface_writes.py` 249; a module's ceiling is 300 | `CEILINGS` in `tests/unit/tooling/test_module_size.py`; a new module's row: `tests/unit/layout_table.py` |
| A REST route of stage 2 or 3 answers only for an aggregate of the class it is mounted for: `_require_stored`, or `Gate.target` for a thread | `E/document_api.py:187-195`, `E/auth.py:177-205`, `E/thread_routes.py:234-268` |
| The kit keeps `declined_moves` only. `declined_routes` (families `comments`, `assignees`, `files`, the tenant dump) and `declined_file_classes` reach `build_router` alone, so the schema, and `rp-graphql-schema`, which builds it from a kit, cannot know them. `E/kit.py` (515 lines) and `E/route_assembly.py` (304) are at their ceilings. The kit keeps `context_url`, the base and the mount prefix joined, with the context's file name at its end | `E/kit.py:113,187,203`, `E/route_assembly.py:61,174-213`, `E/graphql_dump.py:43`, `E/kit_parts.py:90-93` |
| The limit on `contains` texts runs the query once with a resolver that reads nothing and answers `None`; a field with its own `resolve` at the root would be called by that run | `E/graphql_bounds.py:201-236` |
| A file's document is replaced as plain JSON; a body that names a slot the service sets (`file_name`, `media_type`, `byte_size`, `sha256`, `uploaded`, `uploaded_by`) is refused; the service keeps those values | `rdf_persistence/api/services/multipart_upload.py:19,47-60`, `E/kit_files.py:119-155` |
| REST's referrers take `with`, `limit` and `offset` only; REST's members page renders each document itself | `E/reach_queries.py:31`, `E/reach_api.py:75-100` |
| REST dumps a comment by its own class, so a comment of an extension keeps its slots | `E/responses.py:86-98` |
| A GraphQL field name is unique within its class only | `E/graphql_names.py:81-97` |
| A message's scope is built with no tenant | `E/graphql_messages.py:58` |

**Premises.** Two faults older than this EPIC are outside its stages. The owner decided on
2026-12-28, "Yes, fix both first" (relayed by the coordinating session): both were handled in
the change `graphql-applied-answer`, on `develop` since PR 1302. The PLAN builds on them, as it
builds on the request limits. Task 1.1 confirms that they still hold.

| Id | Fixed before stage 1 | What the PLAN builds on it |
|---|---|---|
| A-1 | On `develop` since `graphql-applied-answer` (PR 1302). A mutation recorded in the scope's `applied` whose field is then `null` is answered by `written` of `E/graphql_answers.py` through `Mutated.cut`: the object with its `id`, `version` and `__typename`, and an error that says applied with `extensions.applied`. It is the code that cuts an answer too large (`E/graphql_calls.py:124-130`, `E/graphql_answers.py:74-92`) | The move (D-2) and the new mutations (D-13) answer a stored write whose read fails through that code: they record it in `applied`; 1.6 does it first |
| A-2 | Measured in `graphql-applied-answer` (`evidence/slow-query.md` of that change): the cost is rdflib's, on the in-memory store of the tests; Fuseki answers the same query in under 3 s, and GraphQL lets through no more values than REST. Nothing changed in the toolkit | Nothing: no new field takes `where`, `in` or `ids`. Tasks 2.14 and 4.4 attack by repeating the new root fields, and report counts of reads, not times |

## Goals / Non-Goals

Goals: the five stages of the EPIC, each of use alone; every new field answers through the call
REST makes; the parity table reaches 22 capabilities covered and 3 partly: 24 of them with a row
in both lanes, and the third partly covered one run by the rows of capability 1 (D-16). Non-goals: the EPIC's no-gos, unchanged; the two faults above; any test that passes or
fails by a wall-clock limit.

## Decisions

Each decision is the lead's, taken on 2026-12-28 by reading the code, unless it names the owner.

### D-1 The request scope gets its own module (DEC-10, the ceiling)

`E/graphql_calls.py` is at its ceiling of 300 lines and every stage needs the scope. `_RequestScope`
moves, unchanged, to `E/graphql_scope.py` as `RequestScope`; `_resolve`, `Operation` and `execute`
stay. It gains three public methods, each in the task that first needs it:

- `held(found)`: D-5.
- `run(call)`: holds the lock, refuses when the budget is spent, counts 1, awaits `call()`.
- `aggregate_at(iri, class_name)`: the checked read of `_aggregate` for an IRI whose class is not
  known in advance. `class_name` is the class the item names, a name or a class IRI as its model
  carries it. It answers `None`, with nothing read, when the name is none of the model's or no
  served class holds it, as `changed` does today for a name.

`write` forgets what `held` answered, as it forgets what was read: a second mutation of one
request sees the rights the first left.

Because: a new field must count in the one budget and read under the one lock (I-13). So: no new
module keeps a counter or a cache of its own. Not: growing `graphql_calls.py` by more than the
three lines of D-8; the ceiling test refuses more.

**The schema knows what REST mounts.** `E/kit.py` is at its ceiling of 515 lines and does not
change. `build_schema` and `add_graphql_route` gain one keyword, `declined`: the pair of sets
`build_router` has already checked (the declined families, the declined file classes), empty by
default. `build_schema` hands the pair to `Types`, which keeps it as its attribute `declined`;
`mutation_type(kit, types)` and every builder of a field read it there, so no other signature
changes. `build_router` hands it over in the line that calls `add_graphql_route` today, so
`E/route_assembly.py`, at its ceiling too, gains no line. `rp-graphql-schema`, which builds the
schema from a kit alone, takes the two lists as options (`--declined-route`,
`--declined-file-class`, each repeatable, checked by the same two functions), so a consumer that
declines prints the schema it serves. With that, the schema leaves out what the consumer
declined: with `comments` declined no `rpComments` and no `rpComment`; with `assignees` declined
no `rpAssignments`, `rpAssign`, `rpTake`, `rpDrop` and `rpAssignable`; with `files` declined, or
for a declined file class, nothing of D-6. Not: two attributes on the kit; its module may not
grow, and its face is pinned by `U/test_api_faces.py`.

### D-2 Three faults of the write path first (DEC-10)

| Fault | Fix | Proof |
|---|---|---|
| A class with two unrelated served ancestors is created through one and updated as another | `_written_classes` takes the served class `Documents.served_class` takes: the most specific, and of two unrelated ones the first by schema name (`rdf_persistence/api/services/document_classes.py:73-79`) | a patched model with such a class: `create` and `update` use the same path |
| A stored move is reported as refused when the read after it fails | `move_aggregate` keeps the version `transition` returns; when the read after it fails it raises the new `AppliedUnread(iri, version, cls)` of `E/exceptions.py` (D-44), from the read's error, `cls` being the served class. `scope.write` catches it, records the id, the version and that class under the field's key in `applied`, and raises as it does when a render fails; `written` then answers the object with its id, version and type name, and an error that says applied with `extensions.applied` (A-1's code, no second form). The type name is the served class's, since the stored one is unread. MCP's move tool answers it as a tool error, the only form its server takes beside a result model (`E/mcp_server.py:187-199`): `is_toolkit_error` admits `AppliedUnread`, and `tool_error` answers the problem of the read's error with its detail opened by "the move is stored" and a member `applied` holding the id and the version. Not: MCP's own second read (`E/mcp_writes.py:82`), which keeps today's answer (RISK-15) | a session whose read fails after the move: the answer says applied, and REST shows the new state |
| A part class with nothing a client sends gets an empty input type, which stops the schema | the slot that holds such a part is left out of its owner's input | a patched model with such a part: the schema validates and the owner's input lacks the slot |

### D-3 A service-written class under a workflow gets its move (DEC-9)

`_written_classes` yields every concrete class with a flag "the service writes it". A flagged class
gets `move<T>` when it has a workflow and its move is not declined, and nothing else. A file class
is flagged too, and D-6 adds its own two mutations. Because: REST mounts the move before it
returns for a service-written class (`E/aggregate_routes.py:160-195`), and `move_aggregate` already
serves it. So: the living spec's scenario "a class the service writes itself" changes from "no
mutation" to "its move only".

### D-4 Delete with members (row 8)

`delete<T>` of a collection class takes `cascade: Boolean`, default false. `delete_aggregate` gains
`cascade: bool = False`; when true it calls `Collaboration.delete_cascade(iri, version)` where it
calls `Aggregates.remove` today, after the same `gate.check(…, DELETE)` and class check. The
argument exists only on a collection class, so REST's refusal "only a collection deletes its
members" is the type system's (no-go X6). "Is a collection class" is the predicate
`DocumentApi.remove` uses. Because: the check of each member's delete right is inside
`delete_cascade`. Not: a second mutation; REST has one route with one parameter.

### D-5 `allowed_actions` and `held_roles` answer what the headers answer (X8, I-11)

Both are fields of the interface `RpAggregate` and of every aggregate object: `[String!]`, the
action names and role names in the order REST's headers carry them. Each has its own `resolve`,
which calls `scope.held(found)`: under the lock, once per aggregate and request, it counts 1 in
the budget and calls `kit.guard(caller, access).held(iri)`; both fields share the one call. An
aggregate that selects neither costs nothing more. The three names `allowed_actions`, `held_roles`
and `content_url` join `id` and `version` in `_AGGREGATE_FIELDS` (`E/graphql_names.py:33`): a slot
of a served aggregate class with one of these names stops the start-up of a service with GraphQL
on, with the advice to state `rp_graphql_name`, as a slot named `version` does. A model that has
such a slot started before and does not after: the changelog says so in an upgrade note. The
owner chose these short names on 2026-12-28: "Yes, short names with an upgrade note" (OQ-4). Because: only `held` reads the assignees, so only it agrees with REST where a role comes
from an assignment. Not: the value `read_many_in` drops; it ignores relations.

### D-6 A file's document (rows 22, 24, 25)

A class below the stored-file class gets `update<T>` behind `allow_writes`, `delete<T>` behind
`allow_deletes`, no `create<T>` (bytes stay on REST) and the field `content_url: String!`.

- `update<T>(id, version, set)` calls `change_file_document` in the new `E/surface_files.py`. It
  does what a client of REST does with a `GET` and a `PUT`: `gate.check(…, MODIFY)`, the class
  check, the stored document read for the caller as plain JSON, the six slots the service sets
  dropped from it, each key of `set` put in place of the stored key (a `null` removes it, as in
  any `update<T>`), and the result sent as JSON to `kit.change_document` with the version. The
  patch type of a file class offers none of the six slots.
- `delete<T>(id, version)` calls `remove_file` there: `gate.check(…, DELETE)`, the class check,
  `kit.remove_with_files` with `guard=kit.guard(caller, access)` and the collaboration's
  `readable_referrers` as `readable`, as REST's file route passes them.
- `content_url` is REST's address of the content: the service's root (`kit.context_url` without
  the context's file name, so the base and the mount prefix as `context_url` joins them,
  `E/kit_parts.py:90`), the tenant segment, the tenant's id, the class's path, the id,
  `/content`. It is built from the kit, the scope's tenant and the document's `id`, and holds no
  token (I-12). A message of the subscription builds its scope with
  the tenant too, so the field answers there as in a query.

Because: these are the two kit calls REST's file routes make. A declined file class, or the family
`files` declined, gets none of the three, as REST mounts none (D-1). A slot hidden from the caller
fares as it does when that caller sends REST's `PUT` (RISK-12).

### D-7 One renderer of a stored aggregate (DEC-10), before stage 2

"A stored aggregate as JSON with its class and version" is written three times
(`RequestScope._rendered`, `mcp_writes._answer`, `surface_reads._read_of`). One function in
`E/surface_reads.py` serves the three. It takes the class to name in the answer from its caller:
GraphQL names the stored class, MCP the served one, as each does today, so MCP's answers do not
change. Because: stage 2 types items
that come from four more calls, and each would be a fourth copy.

### D-8 Root fields that take the aggregate's id (DEC-7), named `rp…`

Every new query field is a root field of `Query` with a name that starts with `rp`, built once and
not per class (RISK-5). A served class whose own root field has the same name stops the start-up,
naming both.

| Field | Arguments | Answers | REST call shared | Stage |
|---|---|---|---|---|
| `rpTransitions` | `id!, limit, offset` | `RpTransitionPage` | the page of `GET …/transitions` | 2 |
| `rpAssignments` | `id!, limit, offset` | `RpAssignmentPage` | `GET …/assignments` | 2 |
| `rpHistory` | `id!, limit, offset` | `RpHistoryPage` | `GET …/history` | 2 |
| `rpReferrers` | `id!, with_label, limit, offset` | `RpReferrerPage` | `GET …/referrers` (`with_label: true` is `with=label`) | 2 |
| `rpCollections` | `id!, limit, offset` | `RpCollectionPage` | `GET …/collections` | 2 |
| `rpMembers` | `id!, deep, limit, offset` | `RpMemberPage` | `GET …/members` | 2 |
| `rpComments` | `id!, limit, offset` | `RpThreadPage` | `GET …/comments` | 2 |
| `rpAssignable` | `limit, offset` | `RpAssignablePage` | `GET /{t}/rp-assignable` | 3 |
| `rpLookup` | `text!, types, limit` | `RpLookupPage` | `GET /{t}/rp-lookup` | 4 |
| `rpSearch` | `text!, types, lang, limit, offset` | `RpSearchPage` | `GET /{t}/rp-search` | 4 |

No such field has a `resolve` of its own. Each carries its shared call (D-9) in an extension
`AROUND`, as a mutation carries `WRITE`, and the one resolver `_resolve` hands it to `scope.run`:
three lines in `E/graphql_calls.py`. Because: the run that counts `contains` texts replaces the
one resolver and answers `None` at every root, so it never calls a shared call and never reaches a
nested field; a root field with its own `resolve` would be called by it, with no scope. `limit`
and `offset` go to REST's `page_request` unchanged, so its bounds (1 to 200, default 50) and its
refusals are REST's (DEC-11). `rpReferrers` takes no class or slot to narrow by: REST takes none.
A field exists only when REST mounts its route (D-1): `rpTransitions`, `rpAssignments` and the
mutations of D-13 need a class under a workflow; `rpComments` needs the discussion on and not
declined.

`rpHistory { items { changed { aggregate { id } } } }` is five levels deep, one more than the
default `max_depth`. No limit changes: the page says that a deployment which wants the aggregate
of a change in its history sets `max_depth` to 5, and the tests of that path set it.

### D-9 One shared call per family; REST's handler calls it where the route decides (DEC-6)

For each family, the code that builds REST's page (the service call, the slice, the page model)
lives in one plain function of the entrypoints layer. Reads are in the new
`E/surface_around.py` (`assignable_in` of stage 3 too), writes in the new
`E/surface_collaboration.py`. Each such function:

- takes `(kit, caller, tenant, iri, …, access=None, cls=None)` and returns REST's page model;
- names its need in a constant beside it. With no `access` it checks that need with
  `kit.gate.check`, as `move_aggregate` does; REST's handler passes the access its route
  dependency gave, so REST loads the caller's access once, as today, and the dependency is built
  from the same constant;
- requires the class REST requires, by one helper `stored_for(kit, session, iri, cls, mounted)`
  in `E/surface_around.py`: the two lines of `_require_stored` (the heads, `documents.serves`).
  `DocumentApi._require_stored` itself stays, untouched, for the routes that do not move; a
  handler that calls a shared function no longer calls it. REST passes the class of
  its route. GraphQL passes none, and the stored aggregate must then be of a served class for
  which REST mounts that route (`mounted`: any served class for history, referrers and
  collections; a collection class for members; a class under a workflow for moves made; a class
  with an assignable workflow for assignments, assign, take and drop; a class with a thread for
  comments). Anything else is REST's not-found. So `rpHistory` of a comment's IRI is not found,
  and `rpMembers` of a book is not found, as their REST addresses are.

Then:

- Where REST's handler builds the page inside the route, that code moves to the shared function
  and the handler calls it. The route, its dependency (which also writes the "Needs:" sentence of
  the OpenAPI document), its status and its body stay.
- Where the need lives only in the route (`rp-assignable`: `READ_TENANT`; a comment: `annotate`),
  the shared function states it, and REST's handler calls the shared function.
- Where REST's page holds what GraphQL types otherwise, the shared function returns what both
  build from: `history_of` returns the service's `History`, which REST dumps into `HistoryPage`
  and GraphQL hands to `activity_value`; `members_of` returns the members' heads, the total and
  the hidden count, and only REST's handler renders the documents.

Because: a page sliced twice drifts, and a need stated in a route is skipped by a second surface.
Not: GraphQL calling the service and slicing itself; that is the copy DEC-6 forbids. This is no
change to a REST route (no-go): each task keeps the route's tests untouched and green.

### D-10 Types of what REST answers, built from REST's models

A page or item that is not an aggregate is typed from the generated model REST serialises, by one
function `object_of(model)` in the new `E/graphql_rest_types.py`, with the model's JSON keys as
field names:

| In the model | GraphQL |
|---|---|
| `str`, an enum, a date | `String` |
| `int` | `Int`; `bool` → `Boolean` |
| `list[X]` | `[X!]` |
| a nested model | its object, by the same rule |
| `Any`, or a union of models (`label`, a comment's `fields`, an anchor's selector) | the new scalar `RpJson`, "a JSON value whose shape the model leaves open" |
| required | non-null |

`input_of(model)` gives the input type by the same table (`CommentRequest`). The value of a field
is the model's own JSON, dumped as REST dumps it: by each nested model's own class
(`serialize_as_any=True`, `exclude_none=True`). A comment of an extension class so keeps its own
slots in the JSON, and `RpComment` has one field beside the keys of `Comment` for them:
`fields: RpJson`, the keys the dump holds and `Comment` does not declare, `null` when there are
none. It is the name `CommentRequest` sends them under. Type names are the model's
name with `Rp` in front and are claimed in the name table, so a consumer class of the same name
stops the start-up. Because: a field REST adds reaches GraphQL without a second list, and a parity
row compares like with like. Not: hand-written field lists; seven of them would drift.

### D-11 An item leads to its aggregate by one field (DEC-8, I-8)

`RpReferrer`, `RpCollectionRef` and `RpLookupItem` gain one field beside REST's keys:
`aggregate: RpAggregate`, resolved by `scope.aggregate_at` with the item's IRI and class, only
when selected. `RpMemberPage` has `items: [RpAggregate]`, since REST's members are whole
documents; `members_of` gives the heads (D-9), nothing is rendered for GraphQL, and each item is
read through `aggregate_at`. So a page of members costs 1 and 1 for each item, whatever is
selected on it, and ten pages of 200 stop at the budget. `hidden_count` is the service's own
number. Rules:

- Each such read counts in `max_aggregates`; past the budget the item's field carries the refusal,
  as a followed reference does.
- An item whose class no served class holds, a comment included, answers `aggregate: null` with
  nothing read. So a comment is reachable only through `rpComments` (I-7).
- Lookup and search carry no hidden count, as on REST: what the caller may not read is left out
  before paging. The EPIC's "the same hidden count" holds where REST's page has one.

Because: a summary costs nothing more than on REST, and the typed read is the one checked read.

### D-12 History is `RpActivity`, with what it lacks

`rpHistory` answers `RpHistoryPage {items: [RpActivity!]!, limit, offset, next_offset}`, REST's
page without a total. `RpActivity` gains `started_at` and `service_agent`; `RpChange` gains `at`
(the time of its part) and `ended_version` (the version a removal or a replace ended). All four are
nullable, and the subscription's messages carry them too. `RpChange.aggregate` keeps reading the
aggregate as it is now, counted. `RpTransition` and `RpAssignment` are built by D-10 from their own
models: they carry states and principals an activity has no field for. Because: the EPIC asks for
one form of an activity, and `RpActivity` fits once these four are added. Not carried: a slot of a
consumer's own activity sub-class; REST's history keeps it.

### D-13 Collaboration writes (DEC-5, I-9, I-10)

All four exist only with `allow_writes` on, and only when REST mounts their routes.

| Mutation | Arguments | Answers | Shared call | REST |
|---|---|---|---|---|
| `rpComment` | `id!, input: RpCommentRequest!` | `RpComment` | `comment_on` | `POST …/comments` |
| `rpAssign` | `id!, version!, assigned_to: [ID!]!` | `RpAggregate` | `assign_to` | `PUT …/assignees` |
| `rpTake` | `id!` | `RpAggregate` | `take` | `POST …/assignees/self` |
| `rpDrop` | `id!` | `RpAggregate` | `drop` | `DELETE …/assignees/self` |

- `comment_on` is the body of `ThreadApi.comment` with `gate.check(…, ANNOTATE)` in front; REST's
  handler calls it (D-9). `Write` gains a third answer, a plain item: `scope.write` answers it as
  it is and records its id as applied.
- `assign_to`, `take` and `drop` check `READ`, call the service, read the aggregate again and
  answer `Written`; when that read fails they raise `AppliedUnread` with the version the service
  returned, as the fixed `move_aggregate` does (D-2). `rpAssign` takes a
  version because REST's route does; `rpTake` and `rpDrop` take none (the EPIC's rabbit-hole).
- The three are fixed fields that answer the interface, not one per class. An aggregate of a
  class with no assignable workflow is REST's not-found (D-9): REST has no such address.
- `rpComment` answers `RpComment` with its `fields` (D-10); the input's `fields` carries an
  extension's slots, as REST's body does.

Because: three fields per class would triple the mutations of every class under a workflow
(RISK-5), and a client names the class with a fragment.

### D-14 Lookup and search keep REST's bounds (rows 38, 39)

`rpLookup` calls `kit.lookup` and `rpSearch` calls `kit.search`, with REST's arguments. Every bound
REST sets on them (the text's length, the number of words, `limit`, `offset + limit`, the form of
`lang`) refuses with REST's problem, because the kit call itself refuses each of them
(`E/kit_lookup.py:55-60,93-99`); task 4.1 lists them and confirms it, and no REST route is edited.
The hits come in REST's order. No bound is added on `types`: it has none on REST (DEC-11).

### D-15 The JSON-LD context (DEC-12, I-14)

One document, `GET {prefix}/graphql-context.jsonld`, public, served only when GraphQL is on, by
`E/graphql_routes.py`, and outside the OpenAPI document as the endpoint is. Built at start-up by
`E/graphql_context.py` from the context REST serves and the schema's names. A field name is
unique within its class only, so the terms of the fields are scoped by type (a JSON-LD 1.1
type-scoped context, which does not reach a nested object):

| Term | Where | Maps to |
|---|---|---|
| `id` | top | `@id` |
| `__typename` | top | `@type` |
| REST's prefixes, since a value is served as a compact IRI (`review:draft`) | top | REST's definition, unchanged |
| each object type name of a model class | top | its absolute class IRI, with a scoped context of that type's fields |
| a field of that type that is a slot, under its GraphQL name (`page_count`, an `rp_graphql_name`) | its type's scoped context | REST's term definition of the slot's JSON name, the one REST scopes to the class before the flat one, with `@id` replaced by the slot's absolute IRI for that class |

REST's `@vocab` is not copied, and nothing stands in its place: with it, an object without
`__typename` would give a triple for each of its fields. So a name that is no slot (`version`,
`allowed_actions`, `held_roles`, `content_url`) has no term and gives no triple. Corrected in
stage 5 (D-106); the table first copied REST's definitions unchanged, and those have relative ids.

The promise: an object of a model class in an answer that selects `__typename`, and `id` where its
type has one, on itself and on each object in it (parts too, D-109), gives, read with this context, only triples that REST's JSON-LD read holds of the
aggregate the object is or is a part of. So a followed `author { id __typename name }` gives the
reference triple and the author's own triples, which REST's read of the author holds. An object
that leaves out `__typename` gives no triple of its fields, and one that leaves out `id` is a blank
node. Not promised, and said so on the page: the envelope (`data`, a root field's key, a page), a
client's alias, an `Rp…` type; nor a key outside such an object that equals a prefix (a root field
`review` beside the prefix `review:`), which does give a triple; nor an object whose model gives a
field the name of one of its prefixes, where a compact value with that prefix is read as it stands
(D-108), nor any object when a class has such a name (D-110); nor a stored value that its slot does
not allow, whose datatype or language GraphQL leaves out (D-110). An object that selects a renamed
identifier under both its names is refused whole by `pyld`, so it gives no triple (D-110). The test of task 5.4 proves the promise with `pyld` and `rdflib`,
both dependencies already. Because: the EPIC promises the aggregate object (RISK-6); a whole
answer cannot be made JSON-LD by a context, and a flat context would read two classes' fields of
one name as one predicate.

### D-16 The parity world is split before a row is added (DEC-10, RISK-3)

`tests/parity_world.py` (997 lines) becomes four modules with no assertion changed:
`tests/parity_data.py` (callers, policy, library), `tests/parity_acts.py` (the acts),
`tests/parity_runner.py` (`Outcome`, `Parity`, `parity_of`) and `tests/parity_world.py` (the steps,
and `STEP_MODULES`, the list of modules whose steps a runner takes). Both runners take their steps
through one function of `parity_world`, so a stage adds a module (`tests/parity_around.py`, …) and
one name to the list. `parity_of` gains one argument, the library to run on, the fixture by
default: the row of a service-written class under a workflow runs on a patched copy in both
lanes. Each new capability gets its rows in `tests/feature/graphql_parity.feature`,
tagged with its row number of the assessment (`@row-12`), and runs in memory and on the container
by the two runners that exist.

**Counting.** A capability counts when it has a row that passes in both lanes.

| When | Capabilities with a row | Which are added |
|---|---|---|
| today | 7 | 1, 4, 5, 6, 7, 9 (a class a client writes), 37 |
| after stage 1 | 11, and X8 | 8, 22 (as an address), 24, 25; 9 also for a service-written class |
| after stage 2 | 18 | 10 to 15, 19 |
| after stage 3 | 22 | 16, 17, 18, 20 |
| after stage 4 | 24 | 38, 39 |
| after stage 5 | 24, and the row of I-14 | none |

Of the 24, 22 are covered and two are partly covered by decision (6, 22). The third partly covered
one, the summary listing (row 3), gets no row of its own: the selection gives the shape, and the
rows of capability 1 run it. That is the EPIC's target: 22 covered and 3 partly.

### D-17 Building waited, and started on the owner's word (the owner, 2026-12-28)

The PLAN was merged with building on hold: `openspec/roadmap.yaml` listed this EPIC under
`group: deferred-epics`, and the queue of the roadmap lead gives no stage of an EPIC in that group
(`skillery_roadmap/queue.py` `startable`; `lead-precheck.py` `eligible_plan`). The owner on the
closing round of 2026-12-28: "Yes, merge it and keep the hold".

**The hold is lifted.** Later on 2026-12-28, in the coordinating chat, the owner was told that
building could start for one of the two possible clients, or start with no client, with the five
stages in the planned order and the risk of building parts no client ends up using. The owner
answered: "go ahead start the implementation", and then: "do it in parallel workers if possible".
The owner named no client. So: the line `group: deferred-epics` is removed in a PR of its own,
the stages are built in the planned order, 1 to 5, and no stage waits for a client or for a
further word of the owner. What can be built at the same time is in `tasks.md`, *Parallel order*.

### D-18 The spec deltas are the planner's (a deviation)

`epic-planning` gives the spec deltas of a LARGE plan to a subagent. Here the planning session
wrote them. Because: it held the code reading they rest on, and a subagent would have read it
again. So: the gate runner and the plan attacker, who did not write them, read them as part of
the PLAN.

## Algorithm / approach

A read around an aggregate, in order:

1. graphql-core checks the document; `refusals` applies the limits of the request, unchanged.
2. `_resolve` finds the field's `AROUND` call and hands it to `scope.run`: lock, budget, count 1.
3. The shared call checks the need (`gate.check`) and the class (`stored_for`), calls the
   service, builds REST's page.
4. The page's JSON is the field's value; each `aggregate` selected is a counted, checked read.
5. A toolkit exception becomes `extensions.problem` in `_answered`, as for every field today.

Example 1, stage 2:

```graphql
{ rpReferrers(id: "…/books/b1", limit: 2) {
    total hidden_count
    referrers { referrer referrer_slot aggregate { id ... on Shelf { title } } } } }
```

answers REST's `total`, `hidden_count` and two referrers in REST's order; costs 1 for the list and
1 for each referrer whose aggregate is read.

Example 2, stage 3: `mutation { rpComment(id: "…/books/b1", input: {body_value: "see p. 3",
comment_audience: ["reviewer"]}) { id body_value } }` stores what `POST …/comments` stores; an
author who then asks `rpComments` gets a thread without it, as over REST.

### Anti-patterns

- A GraphQL module that reads a grant, a role or a version to decide: the shared call decides.
- A resolver that opens a session or counts outside `scope.run`; a root field with a `resolve`
  of its own.
- A shared call that answers for an aggregate of a class REST mounts no such route for.
- A second type for an activity, or a field list typed by hand beside a REST model.
- A parity row that runs in memory only, an `xfail`, or a test that asserts a duration.

## Invariants

| Id | Invariant | Kind | Example | Write paths that can break it | Home | Test |
|---|---|---|---|---|---|---|
| INV-1 (I-7) | GraphQL shows a caller no comment that REST hides from that caller | state | holds: a comment for reviewers is absent for an author on both; breaks: `rpReferrers…aggregate` leads to it | create: `rpComment` (its audience); update: none; replace: none; delete: none; bulk or import: none; internal: a move's comment, a role lost between two reads | service (`Discussion.thread`, `visible`) | tester 2.14: the thread by two callers, every item type asked for a hidden comment, and a caller whose role is taken away between two requests; 3.7: a comment written with an audience, and a move's comment |
| INV-2 (I-8) | A hit, referrer, collection or member shows only what a direct read of that aggregate shows the caller | state | holds: a hidden referrer is in `hidden_count` and not listed; breaks: a hit shows a protected slot | create, update, replace, delete, bulk or import: none (reads); internal: `aggregate_at` | service (the checked session) | tester 2.14 and 4.4: a protected slot and a prohibited aggregate through each `aggregate` field |
| INV-3 (I-9) | A comment, an assignment or a cascade delete leaves the same graph and activity as over REST | history | holds: take over each, the same assignment record; breaks: a comment stored with no activity | create: `rpComment`; update: `rpAssign`, `rpTake`, `rpDrop`; replace: none; delete: `delete<T>(cascade:)`; bulk or import: none; internal: none | service | parity rows 1.14 (cascade) and 3.7, compared by stored graph and kinds of activity |
| INV-4 (I-10) | With `allow_writes` off the schema has no `rpComment`, `rpAssign`, `rpTake`, `rpDrop` and no update of a file class; with `allow_deletes` off, no delete | state | holds: the printed schema of a read-only deployment has no `Mutation`; breaks: `rpComment` offered because it changes no document | create, update, replace, delete, bulk or import: none; internal: `mutation_type` at start-up | boundary (`mutation_type`) | 3.3: the schema with each switch off; 1.12 for the file class |
| INV-5 (I-11) | `allowed_actions` and `held_roles` equal REST's two headers for the same caller and aggregate | state | holds: an assignee sees the move on both; breaks: GraphQL offers a move the header leaves out | create, update, replace, delete, bulk or import: none; internal: an assignment or a move between the two reads, also a mutation earlier in the same request (`write` forgets `held`) | service (`CallerGuard.held`) | 1.9: a move and then a second mutation in one request; parity rows 1.14, for a reader, an editor, an assignee and the caller of one book |
| INV-6 (I-12) | `content_url` gives no access by itself | state | holds: the address answers 401 without a token; breaks: the address carries a secret | create, update, replace, delete, bulk or import: none; internal: none | boundary (the content route's own check) | 1.13: the address fetched without a token and by a caller without the right |
| INV-7 (I-13) | No request reads more than `max_aggregates`, or answers more than `max_result_bytes`, whatever families it mixes | state | holds: ten root fields with typed items stop at the budget; breaks: ten `rpMembers` of 200 read 2000 | create, update, replace, delete, bulk or import: none; internal: every new `resolve` | boundary (`RequestScope`) | tester 2.14 and 4.4: mixed requests counted against a low `max_aggregates`; no clock |
| INV-8 (I-14) | An object of a model class in an answer, with `__typename` (and `id` where its type has one) on each object in it, read with the context, gives only triples REST's JSON-LD read holds of its aggregate, within the limits D-15 names (D-108, D-110) | state | holds: the title triple is the same; breaks: a mapped name gives another predicate, or two classes' fields of one name give one predicate | create, update, replace, delete, bulk or import: none; internal: the names at start-up | boundary (`graphql_context`) | 5.2: two classes with a field of one name and two predicates; 5.4, on the model's mapped names, a language string, a followed reference and a part |

## Error matrix

Every row: the field is `null`, `errors[]` holds the path and `extensions.problem`, the rest of the
answer stands, unless the row says otherwise. Detection, every row: the shared call or the service
raises REST's exception and `_answered` turns it into REST's problem. Fallback, every row: none;
the toolkit does not try again.

| Case | Answer |
|---|---|
| `id` of nothing, of another tenant, or of an aggregate the caller may not read, in any `rp…` field | REST's not-found or forbidden of that route |
| `limit` over 200, a negative `offset` | REST's bad-query problem (`page_request`) |
| `rpComments`, `rpComment` with the discussion off; `rpTransitions` with no workflow in the model | no such field: graphql-core refuses the document, nothing runs |
| `rpAssign` with an old version | REST's conflict; nothing stored |
| an `rp…` field or mutation with the `id` of an aggregate whose class REST mounts no such route for: `rpHistory` of a comment's IRI, `rpMembers` of a book, `rpTransitions` of a class under no workflow, `rpAssign`, `rpTake`, `rpDrop` on a class with no assignable workflow | REST's not-found (`stored_for`); nothing read further, nothing stored |
| a family the consumer declined (`comments`, `assignees`, `files`, a file class) | no such field: the document is refused |
| `update<T>` of a file class whose `set` names a slot the service sets | no such key in the patch type: the document is refused |
| `rpReferrers` with a class or a slot to narrow by | no such argument: the document is refused, as REST refuses the parameter |
| `rpHistory … changed { aggregate }` with the default `max_depth` 4 | refused as too deep, before anything runs; the page says to set 5 |
| a second mutation of one request that selects `allowed_actions` after the first changed the rights | the rights after the first: `write` forgets `held` |
| a `contains` text below an `aggregate` field of an `rp…` field | counted in `limits.max_contains`, inline or as a variable, as below any field |
| a model slot named `allowed_actions`, `held_roles` or `content_url` on a served aggregate class | the service does not start with GraphQL on; the message advises `rp_graphql_name` (OQ-4) |
| `rpComment` by a caller without `annotate`, or with an audience the caller may not name | REST's forbidden or invalid-body problem |
| `delete<T>(cascade: true)` without the right to delete one member | REST's problem; nothing deleted |
| `cascade` on a class that is no collection | no such argument: the document is refused |
| `update<T>` of a file class with an old version | REST's conflict |
| `move<T>`, `rpAssign`, `rpTake`, `rpDrop` stored, the read after it fails | the object with its `id`, `version` and `__typename` of the served class; the error says applied, `extensions.applied` holds the id and the version (D-2, A-1) |
| an `aggregate` field past `max_aggregates` | that field carries the refusal of the budget; the list stands |
| an `aggregate` field of a class not served | `null`, no error |
| `rpLookup`, `rpSearch` with a text too long, too many words, a bad `lang`, `offset + limit` over REST's bound | REST's problem of that route |
| an answer over `max_result_bytes` | as today: a query is refused whole; an applied mutation is cut |
| `allow_writes` off and `rpComment` sent | no `Mutation` field of that name: the document is refused |

## Risks

RISK-1 to RISK-6 are those of `inputs/qa.md`.

| Id | Risk | Likelihood, harm | Answer |
|---|---|---|---|
| RISK-1 | A family opens a second way to what REST guards | medium, high | Mitigate: D-9, D-11; INV-1 and INV-2 as attack tasks 2.14, 3.7, 4.4 |
| RISK-2 | The first client needs what is out of scope | medium, medium | Accepted by the lead's recommendation, not by the owner's words: such a client uses REST for those calls, and each is a later change |
| RISK-3 | The parity world grows past review | high, low | Mitigate: D-16, first task of stage 1 |
| RISK-4 | The architecture change holds the stages | gone | `graphql-contract-scope` is archived |
| RISK-5 | The schema passes the introspection limits of a large model | low, medium | Mitigate: fixed fields (D-8, D-13); measured in 1.1 and at each close |
| RISK-6 | The context is promised too widely | medium, low | Mitigate: D-15 promises the aggregate object, and the page says what is not promised |
| RISK-7 | `allowed_actions` on a page of 200 makes 200 calls of `held`, each up to one store read | medium, medium | Accepted by the owner on 2026-12-28, "Yes, accept them" (OQ-2): it is bounded by `max_aggregates`; 1.9 records the count of store reads in `evidence/figures.md`, not a time |
| RISK-8 | A REST handler changed to call a shared function changes REST by accident | low, high | Mitigate: each such task keeps the route's tests untouched and green; the lead's `make check-all` holds the OpenAPI golden |
| RISK-9 | A REST model has a field `object_of` cannot type | medium, low | Mitigate: it falls to `RpJson`; task 2.3 tests every field of every model used |
| RISK-10 | The plan is built with no client named, so parts may be built that no client ends up using | medium, medium | The owner was told of it and said to start (D-17). Each stage is of use alone; if the owner names a client later, its REST calls are compared with the stages not yet built (OQ-3) |
| RISK-11 | The code moved under the plan while it waited | high, medium | Mitigate: task n.1 of each stage re-reads the Context rows and returns a drift to the planner |
| RISK-12 | `update<T>` of a file class by a caller who may not read one of its slots drops that slot's value, if REST's `PUT` by that caller drops it | low, medium | Mitigate: task 1.12 tests it over both surfaces. The same graph on both: the page says so. REST keeps the value and GraphQL does not: a fix inside 1.12. REST drops it: reported to the lead as a fault of the REST route, outside this EPIC |
| RISK-13 | A consumer's model has a slot named as one of the three new fields of an aggregate | low, medium | Accepted by the owner on 2026-12-28, with an upgrade note (OQ-4): the start-up says which slot and how to rename its field |
| RISK-14 | What the plan attack could not verify is wrong: an import cycle between `graphql_collaboration` and `graphql_mutations`; a patch type of a file class that offers a service slot; `class_ancestors` raising on an unknown class name | medium, low | Mitigate: each is a test case of the task that meets it (3.3, 1.12, 2.4) |
| RISK-15 | Over MCP, a move is stored and the tool's own read after it fails: the tool answers the read's problem, as today, without saying the move is stored | low, low | Accept: it is MCP's behaviour today, outside GraphQL, and this EPIC makes it no worse; named to the owner as adjacent work |

The plan attack of 2026-12-28 gave 18 counterexamples; each is in a decision above, a row of the
error matrix or a risk, and `evidence/decisions-log.md` lists where.

## Open Questions

The owner answered the closing round on 2026-12-28, and lifted the hold later that day; the words
quoted are the owner's. No question stays open: no stage waits for the owner.

- **OQ-1 Are the two older faults (A-1, A-2) fixed first?** Answered: "Yes, fix both first". Done
  in `graphql-applied-answer` (*Premises*).
- **OQ-2 Are the extra store reads of `allowed_actions` in a list accepted (RISK-7)?** Answered:
  "Yes, accept them".
- **OQ-4 May a model slot named `allowed_actions`, `held_roles` or `content_url` stop the
  start-up?** Answered: "Yes, short names with an upgrade note". The changelog entry of stage 1
  carries the note (tasks 1.9 and 1.16).
- **The PLAN is merged with building on hold.** Answered: "Yes, merge it and keep the hold".
  The hold was lifted later that day (D-17).
- **OQ-3 Which client is first, and when does building start?** Answered: start now, no client
  named. The owner: "go ahead start the implementation" (D-17). The stages are built in the
  planned order (DEC-2 of the EPIC). If the owner names a client later, its REST calls are
  compared with the stages not yet built; a change of their order is no re-shape, and no stage
  waits for it. RISK-2 (the first client needs what is out of scope) is accepted by the lead's
  recommendation, not by the owner's words.
