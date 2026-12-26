> Derives from: EPIC `graphql-read-write` ([`proposal.md`](proposal.md)), DEC-1 to DEC-14.

## Context

Read on `develop` at `f287e7781`, 2026-12-26; GitNexus index at the same commit. `E/` is
`rdf_persistence/api/entrypoints/`, `S/` is `rdf_persistence/api/services/`. Task n.1 of each stage
reads the rows its stage uses again.

| What | As read | Anchor |
|---|---|---|
| Read schema | `build_schema(kit)`; `_Types` makes one object type per served class and owned part class; field names are the JSON names; an owned part is typed by the slot's range only, so a part of a sub-class loses its own fields | `E/graphql_schema.py` |
| Resolver | one `field_resolver`, `_resolve`; the request's state is `_RequestScope` (reads, cache, `max_aggregates`) | `E/graphql_calls.py` |
| Rendering | GraphQL renders with the **served** class (`class_of_head`); REST renders with the **concrete** class (`documents.rendered_class`), so the fields of a sub-class without a path of its own are missing in GraphQL | `E/surface_reads.py` `_read_of`; `E/responses.py:127` |
| Page | `page_in` (MCP and GraphQL) skips `held_plan` and passes no cursor to `DocumentApi.json_page`, which takes one and answers `next_cursor` | `E/surface_reads.py`, `E/listing_membership.py` |
| Listing request | every surface sends REST's name and value pairs through `http_list_request(pairs, expand_iri)`; limits (50 values, 3 hops, `deep` only with `held_by` or `not_held_by`, no cursor with offset) are refused there and in `Listings.plan` | `persistence/services/list_parameters.py`, `list_request.py`, `listing.py` |
| Writes | `create_aggregate`, `replace_aggregate`, `move_aggregate`, `delete_aggregate` take REST's early check, then the services with the caller's guard; the module imports MCP's catalogue | `E/mcp_writes.py` |
| Replace | `Aggregates.replace` reads the stored graph once, transforms, parses, completes with what the caller may not see, validates, commits under `if_version` | `S/aggregates.py`, `S/written_triples.py` |
| Events | `event_stream(...)` yields an `Activity`, `"reset"` or `"keep-alive"`; it filters by what the caller may read, reads access again after `access_ttl`, and ends without a word when access is lost or after `max_lifetime` | `events/services/event_stream.py`; wiring inside `add_events_route`, `E/sse.py` |
| SDL pattern | `rp-openapi <module>:<attribute> [--out]` | `E/openapi_dump.py` |

`impact` (upstream, 2026-12-26), LOW: `build_schema` 1 direct caller, `_Types` 2, `query_fields`
2, `_RequestScope` 1, `execute` 1, `add_graphql_route` 1, `checked_document` 1, `page_in` 2
(`mcp_calls`, `graphql_calls`), `add_events_route` 1, `replace_triples` 2 (`Aggregates.replace`,
`write_planning`). Not LOW, and so not changed: `Gate` HIGH (17 direct), which gains one method
(D-20), and `Gate.tenant_access` MEDIUM (5 direct). UNKNOWN, resolved by text search: `Aggregates.replace` (`document_api.py:240`,
`mcp_writes.py:122`), `replace_aggregate` (only `WRITE_CALLS`), `_resolve` (only `execute`).

graphql-core 3.3.2, tried on 2026-12-26: `GraphQLInputObjectType(is_one_of=True)` is enforced and
printed as `@oneOf`; `GraphQLInputField(out_name=…)` gives the resolver another key; an explicit
`null` stays apart from an absent field; `execute` runs a subscription operation's selection on one
event as root value; a single value coerces to a list.

## Goals / Non-Goals

**Goals.** Every row of the parity table (D-18) passes; each stage releases alone.

**Non-Goals.** The EPIC's no-gos. Added here: no typed enum values (an enum stays a string, as
today); no mutation that creates more than one aggregate; no filter on a subscription.

## Decisions

### D-1 Names (DEC-11)

Problem: `-` and other characters are not valid in GraphQL. Decision: the GraphQL name of a class or
slot is its annotation `rp_graphql_name` if it has one, else its JSON name with `-` turned into `_`.
A name that is still invalid, or that two types, or two fields of one type, would share, stops the
start-up with a `ValueError` that names the class and slot and says "set `rp_graphql_name` on it".
The JSON name travels in the field (`GraphQLField.extensions["json"]`, `GraphQLInputField.out_name`),
and the resolver reads that. Because: one place maps, so reads and inputs cannot differ. Types of the
toolkit's own that stages 1 to 3 add start with `Rp`; `LangString` and `BigInt` stay. Names derived
from a class (`BookPage`, `BookWhere`, `BookPathWhere`, `BookOrder`, `BookInterface`, `BookInput`,
`BookPatch`, `FormatOneOf`, a part's `ChapterInput`), the `Rp` types, `Query`, `Mutation` and
`Subscription` are claimed in the same table, so a model class of that name is a clash; two mutation
fields of one name are too.

### D-2 Interfaces (EPIC outline 1, rabbit-hole "a concrete parent class")

Problem: a type is an object or an interface, never both. Decision: a class gets an interface when
both hold: it is served or is the range of an owned part slot; a concrete class is below it. A
concrete class keeps its name for its object and its interface is `<Class>Interface`;
an abstract class gives its name to the interface. Each concrete member of the family is an object
type that implements every interface whose family holds it; an interface implements the interfaces of
the families that hold it. The interface holds the
fields of the parent's object type: its induced slots, `id`, and `version` for an aggregate. A slot whose type in a member
is not a sub-type of the parent's is left out of the interface and stays on the objects. Fields
typed by such a class (single read, page items, references, parts) return the interface. Because:
`{ book(id: …) { title } }` keeps working, and a client adds `... on SpecialIssue { theme }`. An
abstract class or a mixin that is not served gets no query field, and a reference to one stays an
IRI string, as today. `resolve_type` is the concrete class: `rendered_class` for an aggregate, the
`type` of the plain JSON for a part. `validate_schema` runs at start-up; a fault stops it. `_resolve` today finds what to follow by
matching the GraphQL type's name with the class's; interfaces and mapped names break that, so each
field that is a reference carries its class in `extensions["follows"]`, and `_resolve` reads it.

### D-3 One rendering (INV-1)

`read_many_in` and the page's items take the class from `documents.rendered_class`, as REST does.
`read_in`, MCP's, is untouched: no MCP body changes.

### D-4 Typed conditions (DEC-5)

`<C>Page` takes the arguments below, and `filter` goes (DEC-14).

| Argument | Type | REST pair |
|---|---|---|
| `where` | `<C>Where`, one field per name of `family_listable_slots` that a REST query can reach (not `id`, `fields`, `cursor`, `held_by`, `not_held_by`, `deep`, `q`, `q_in`, `limit`, `offset`, `sort`, `absent`); a language string has `{absent: Boolean}` only, as REST takes `absent` on it and no value | below |
| `ids` | `[ID!]` | `id`, one pair each |
| `held_by`, `not_held_by`, `deep` | `ID`, `ID`, `Boolean` | same name |
| `q`, `q_in` | `String`, `[String!]` | same name |
| `orderBy` | `<C>Order`, an enum `name_asc`, `name_desc` from `sort_keys` | `sort=name`, `sort=-name` |
| `limit`, `offset`, `cursor` | `Int`, `Int`, `String` | same name |

A `where` field is `{in: [T!], contains: [String!], absent: Boolean}`: `in` gives one `slot=value`
each, `contains` (text slots only) one `slot~=value` each, `absent: true` gives `absent=slot`;
`absent: false` is refused as a bad query. A reference slot is `{in: [ID!], absent, where:
<Target>PathWhere}` when its range is an aggregate root (abstract allowed), not the tenant root, in
the database of `<C>`: the rule of `Listings._hop` (`persistence/services/listing.py`), else it has
no `where`. `PathWhere` has the target's own `listable_slots` and
no `absent`, and nesting gives the dotted path. `T` is the slot's read scalar. The translation makes
pairs and nothing else; every limit and refusal is REST's, from `http_list_request` and
`Listings.plan`. Because: one parser, so no second meaning: the values of one `in` are alternatives
and every other condition must hold, as in REST. A scalar is written as REST's query string has it
(`true`, `7`). A `null` for an argument, a slot or an operator means "not given". An empty list for
`in`, `contains`, `ids` or `q_in` is refused as a bad query: no pair would be sent, and the client
would get every aggregate where it asked for none.

### D-5 One page call (DEC-6)

`page_in` passes the request's cursor on and returns REST's `Page`; `mcp_calls` builds its
`AggregatePage` from it and goes on refusing what it refuses today, with its own constant. `page_in`
gains `held: bool = False`; with it the plan goes through `held_plan`. GraphQL passes `True`; MCP
passes nothing, so its answers do not change (no-go). MCP takes `held_by` and `not_held_by` today and
ignores them: a fault of its own, named to the owner at the close, not mended here. The page
type gains `next_cursor: String`. `offset` is sent only when the client gives one, so a cursor and
an offset together are refused by REST's own rule; the page answers the offset the service used.
A page is still shortened to the reads the request has left, and answers the `limit` it used: a
cursor's fingerprint does not hold the limit (`persistence/services/cursor.py`), so the walk goes on.

### D-6 A page survives a vanished item (INV-3)

An item with no head at the second read is left out; `total` and `next_cursor` stay as the listing
answered them.

### D-7 Shared write calls (DEC-3)

`E/surface_writes.py` takes over the four bodies of `mcp_writes.py`, with plain arguments and no MCP
import; `mcp_writes.py` keeps the translation of its argument models and its rendering by the served
class. Each call but delete answers `Written`: the IRI, what was stored as the caller may see it, the
served class and the access of its early check (D-32). GraphQL renders what was stored by
`rendered_class` (D-3), so a result has its sub-class's fields and is the state that write made.
After `kit` and `caller`, the arguments are:

| Call | Arguments | Answers |
|---|---|---|
| `create_aggregate` | `tenant, class_name, body: dict`; `class_name` has a path, `body["type"]` may name a class below it | `Written` |
| `replace_aggregate` | `tenant, iri, version, body: dict, expected=None` | `Written` |
| `update_aggregate` | `tenant, iri, version, body: dict, expected=None`; `Aggregates.update` takes this `dict` and answers `Stored` | `Written` |
| `move_aggregate` | `tenant, iri, version, to, comment=None, expected=None` | `Written` |
| `delete_aggregate` | `tenant, iri, version, expected=None` | the IRI |

`expected` is the optional expected class `K`: an aggregate whose stored class
(`rendered_class`) is not `K` or below it is `NotFound`, as on a REST path. The stored class, not the
served one, because `served_class_of` never answers a class without a path. MCP passes none and gets
no update tool (no-go).

### D-8 Update is REST's replace of an edited read (DEC-2)

`Aggregates.update(tenant, principal, cls, iri, body, if_version, *, guard)` in the shared service:

1. read the stored graph once; `replace_class` gives the concrete class `kind`;
2. probe the named slots: a graph with `iri a <kind>` and one placeholder statement per named slot,
   with the slot's own predicate, goes through `session.guard.completed(iri, probe, None)`; a slot hidden from the caller is
   `Forbidden`, whether or not a value is stored, `null` included. With no guard (system reach),
   steps 2 and 3 skip the guard, as `WrittenTriples._completed` does;
3. `S/body_merge.py`: render what the caller may see (`guard.visible`) as JSON-LD of `kind`, type
   the partial body as REST types a plain body, set each named key, drop each key that is `null`;
4. go through the rest of `replace` with that JSON-LD body: transformers, parse, completion, SHACL,
   internal values. The shared method has a parameter `already`, the references not to check again.
   `replace` passes an empty set, so all are checked, as today. `update` passes the references of
   step 3's visible graph. `require_references` gets the body's references less `already`;
5. inside the transaction, compare the version `held` that step 1 read with `if_version`. They
   differ: raise `Conflict(changed_text(iri, held), iris=(iri,))`, as `transitions.py` does, and do
   not call `replace_graph` or check references. They are equal: go on as `replace` does, with
   `replace_graph(iri, …, if_version)`, so a change since step 1 is the commit's `Conflict`.

`replace` and `update` share steps 4 and 5 as one private method; `replace`'s behaviour does not
change. Because: "GET, edit the named keys, PUT back" is by construction what REST would store, and
the hidden values are kept by the code that keeps them today. JSON-LD, not plain JSON, because plain
JSON drops datatypes and some language tags that JSON-LD keeps. The comparison of step 5 closes a
race: read at v1, another writer makes v2, and a caller who sends v2 must not get v1's values back.
Owned parts and lists are replaced whole. Step 4 checks each reference that is new: sent by the
client or added by a transformer. A reference that was there before is not checked again, so an
author who is unreadable or deleted does not stop a change of the title.

### D-9 Mutations (DEC-4, DEC-12, DEC-13)

| Field | Arguments | Setting |
|---|---|---|
| `create<K>` | `input: <K>Input!` | `graphql_allow_writes` |
| `update<K>` | `id: ID!, version: String!, set: <K>Patch!` | `graphql_allow_writes` |
| `move<K>` (class under a workflow, not in `declined_moves`) | `id, version, to: String!, comment: String` | `graphql_allow_writes` |
| `delete<K>` | `id, version` → `RpDeleted { id }` | `graphql_allow_deletes` |

`K` is each concrete class in the family of a served class, unless `is_service_written`. A `K`
without a path is created through its nearest served ancestor, with `type: K` in the body, as REST
takes it. The two settings are independent, as MCP's are; with both off there is no `Mutation` type.
An `id` is expanded by `documents.expand_iri` first, as `book(id:)` does, so a compact IRI that reads
also writes. Create, update and move of `K` return `K`'s interface where it has one, else its object;
each result is nullable. They run in document order and each commits alone. `_RequestScope` counts
one read per mutation before it writes, so a request at its limit refuses before the commit, not
after it. Its cache is emptied after each write, so a later field reads the new state. A service-
written class has no mutation, its move included; that move stays on REST and MCP.

### D-10 Inputs

`<K>Input` and `<K>Patch` have one field per slot of `K` that is `is_client_written`, not the
identifier and not `is_bookkeeping`: the properties of the class's REST write form (`BookWrite` in
the OpenAPI document) that are not `readOnly`, less `type`. They are typed as the read scalar. A reference is `ID`. In `Input` a required slot is non-null, except a derived slot
(`derived_slots`), which a transformer may fill, and the label of an unlabelled class; in `Patch` every field is nullable. An owned part is
`<P>Input` with an optional `id`, which names a stored part, as in a REST body. A part slot with
several concrete members is `<Range>OneOf`, an input object with `@oneOf` and one field per member;
the translation writes the member's `type` into the body. Because: it is typed, standard, and
graphql-core enforces it; the alternative, one input with every member's fields, would accept
mixtures. A value the types refuse is refused by graphql-core before anything runs, with its message
and no problem document; whatever passes the types is judged by REST's checks (DEC-4). A language
string is `LangString`: `{"@value", "@language"}`, sent as a variable, because `@` is not valid in a
literal.

### D-11 Request size

With a write setting on, the body may be as large as REST's (`kit.max_body_bytes`); the query text
itself stays under `max_query_bytes`. With both off nothing changes. Because: a document that REST
takes must fit in `variables`. The description of `graphql_max_query_bytes`, "The largest request
body.", then becomes "The largest query text; with writes and deletes off, the largest request body."

### D-12 One subscription field (DEC-7)

`Subscription` is in the schema whenever GraphQL is on; it has no setting of its own, since it reads
what `rp-events` shows. One message per activity:

```graphql
type Subscription { activities: RpActivity }
type RpActivity {
  id: ID!               # the activity's IRI
  kind: String!         # the name of its class: Add, Replace, Remove, Transition, ...
  at: String            # ended_at_time, as REST writes a date-time
  who: [ID!]!           # was_associated_with, the service agent included; empty if none
  changed: [RpChange!]!
}
type RpChange {
  id: ID!               # `entity`
  class_name: String    # the name of the model class whose IRI is `entity_class`; null if none
  version: String       # the version the activity made; null for a removal
  aggregate: RpAggregate
}
interface RpAggregate { id: ID! version: String }   # each aggregate's object type implements it
```

`changed` has one entry per distinct `entity`: those of `generations` in their order, with that
`entity_version`; then those that are in `invalidations` only, which are the removals. So a replace,
which has both for one entity, is one change. `aggregate` is `null` with no error, and nothing is
read, for a removal and for an entity with no served class (the tenant root, a prefix entry); it is
`null` with REST's problem for one gone since. Because: one transaction may change several
aggregates, and an activity is what the stream carries. The activity is already decoded and filtered
by `visible_part`.

### D-13 Reading inside a subscription (INV-6)

For each activity the access is read again (`gate.tenant_access`) and the activity goes through
`visible_part` once more with it, because `event_stream` filters by an access up to `access_ttl` old;
nothing left, no message. `Forbidden` or `NotFound` from that access read is lost access: it ends the
subscription (D-14) and is never one message's error. Then a session is opened, and the operation's
selection runs with a new `_RequestScope`, so `max_aggregates` counts per message. What is read is
the state at delivery, which may be newer than the activity; `RpChange.version` is the version the
activity made, so a client can tell. The session closes before the next wait.

### D-14 The SSE answer

`Accept: text/event-stream` chooses the writer, on the same POST route. An operation that is not a
subscription is answered as one `next` and one `complete`; a subscription without that `Accept` is
`NotAcceptable` (406), and a refused document over SSE is one `next` with `errors`, then `complete`.
Before the answer to a subscription starts, `gate.tenant_access` is asked for `read`; its refusal is
the HTTP answer `rp-events` gives (D-20).
Each `next` carries `id:` (the activity's IRI), and `Last-Event-ID` resumes as on `rp-events`; a
stream that cannot resume sends `next` with `data: null` and `extensions: {"reset": true}`, and goes
on. Silence sends the keep-alive comment. At `max_lifetime` the connection closes **without**
`complete`, so that a client reconnects, with a fresh token, and so it does when the hub drops a
subscriber that reads too slowly (`event_hub.py`, `CLOSED`); when access is lost it sends one `next`
with the problem in `errors`, then `complete`. `event_stream` ends the same way for all three, so the
writer asks `gate.tenant_access` once more: refused is lost access, anything else is a plain close.
Lost access found by D-13's read ends it the same way. An error in the selection, after that read,
is that message's `errors`, and the stream goes on. The limits are `SseSettings`, unchanged.

### D-15 One wiring of the stream

The closure in `add_events_route` (`readable_by`, `refresh`, decode, the settings) becomes one
function in `E/activity_feed.py` that `sse.py` and the subscription call. `rp-events` does not change.

### D-16 The schema command (DEC-8)

`rp-graphql-schema <module>:<attribute> [--out <file>]`, in the form of `rp-openapi`. The attribute is
the service kit (`kit = install_service(app, …)`), and the command prints
`print_schema(build_schema(kit))`. Because: the app does not hold the schema, and the kit is what
the route builds it from, so both are one schema. It prints what the kit's settings give, writes
included, whether or not `graphql_enabled` is on. Exit codes as `rp-openapi`: 0, 1, 2.

### D-17 The generated client

The how-to uses GraphQL Code Generator on the printed file and compiles the result with `tsc`. The
tools are the reader's, with versions stated in the page; the toolkit gains no dependency. The
compile is a manual scenario of the acceptance; the automated check is that each query on the page
is valid against the printed schema.

### D-18 The parity table (success measure)

Scenario outlines in `tests/feature/graphql_parity.feature` (new), "GraphQL does what the HTTP API
does", beside `surface_parity.feature`: the EPIC says "extends" that file, but it holds one `Feature`
with a gated-SPARQL background, and a file holds only one. Its existing GraphQL row stays. There is
one row per operation and one per refusal, over a runner in `tests/parity_world.py` that sends
the same act over REST and over GraphQL to two tenants with the same data, and compares: the stored
graph with minted IRIs, versions and times mapped; the answer; the problem document without
`instance`; the number and kind of activities. `tests/integration/api/test_graphql_parity_fuseki.py`
runs the same rows on the container. A stage adds its rows; none is removed or `xfail`.

### D-19 The page and its links

`howto/graphql.adoc` keeps its path and its title "Read aggregates over GraphQL": three architecture
pages and two others link by that title, and this EPIC may not edit `architecture/`. The page's
sections carry the writes and changes.

### D-20 A right on one aggregate is enough to enter

Problem: REST checks each act on its own target, so a caller whose only right is on one aggregate
reads and writes that one. Today every GraphQL request needs `read` on the tenant first, which shuts
that caller out. Decision, all of it in the shared access code and none in a GraphQL module:

1. **Entry.** `Gate.entry(caller, t)` (`E/auth.py`, the gate REST's routes use) loads the caller's
   access with the one query there is. It asks `AccessPolicy.may` for `read` on the tenant, then on
   the root of each graph the loaded grants name (`root_of_graph`). One yes admits the request. With
   none it raises what `decide` raises for the tenant, before the document is looked at, so the
   living spec's hidden tenant stays "not found" for any query. `execute` calls it in place of
   `tenant_access`.
2. **Each act keeps REST's own check.** Entry gives no right to data. Create takes
   `gate.tenant_access` for `modify`; update, move and delete take `gate.check` on their aggregate
   (D-7); a read by IRI and a followed reference pass the session's guard, which asks the same
   `decide`. A page relied on the entry, so `page_in` now asks `policy.decide` for `read` on the
   tenant first, as REST's listing route does; MCP has just asked it, so nothing changes there. A
   subscription takes `gate.tenant_access` for `read` before its answer starts, as `rp-events` does.

So that caller changes its own book, and gets REST's refusal for another book, a page, a create and a
subscription. Because: it needs no new role, permission, Prohibition, store query or model concept;
the existing decision is asked about grants already loaded. An admitted caller can introspect the
schema, which is no secret: MCP's `describe_class` answers it with no access check. Not: reading the
targets out of the document before the entry; a refused document would need an answer for a caller
not yet admitted. One difference is left, in the form of a refusal and never in the right: a caller
who may read nothing in the tenant gets the tenant's refusal for the whole request, where REST may
answer 403 for a book that a Prohibition closes to that caller.

D-1 to D-20 are taken by the planner's recommendation, on the owner's standing word
(`evidence/decisions-log.md`).

## Algorithm / approach

**Example 1, a typed page.** `bookPage(where: {title: {contains: "dune"}, author: {where: {name:
{in: "Frank Herbert"}}}}, orderBy: title_desc, limit: 2)` becomes `title~=dune`,
`author.name=Frank Herbert`, `sort=-title`, `limit=2`; `http_list_request` reads it; the page answers
two items and `next_cursor`; the client sends the same with `cursor`, and no `offset`.

**Example 2, an update.** Stored at v1: title "Dune", isbn "1", author A (hidden from Ada), two
chapters. `updateBook(id, version: "v1", set: {title: "Dune Messiah", isbn: null})`. The visible
JSON-LD has title, isbn, chapters; title is set, isbn dropped. Completion adds A back, SHACL runs on
the whole, the commit makes v2 and one `Replace`. Had Ada named `author`, the answer is `Forbidden`,
also if no author were stored. Sent again with v1: `Conflict`, nothing changed, and no activity.

**Example 3, two mutations.** `a: updateBook(…stale…) b: createBook(…)`: `a` is `null` with the
`conflict` problem at path `["a"]`, `b` is the new book and is stored.

**Idempotency.** Update, move and delete are safe to send again: the second has a stale version.
Create is not, as on REST; the page says so.

### Anti-patterns

| Do not | Because | Instead |
|---|---|---|
| merge on the stored graph in triples | hidden values, blank parts and lists each need a rule of their own | merge on the JSON-LD the caller may read |
| catch a toolkit error in a resolver | `_answered` already makes REST's problem | let it rise |
| read a mutation's result with a second query | another writer may have come between | render what the write answered |

## Invariants

| Id | Invariant | Kind | Example | Write paths that can break it | Home | Test |
|---|---|---|---|---|---|---|
| INV-1 | GraphQL shows a caller only what REST shows that caller, and refuses with REST's problem; a caller who may read nothing in the tenant gets the tenant's refusal for the whole request (D-20) | state | holds: a hidden author is `null` on both; breaks: `... on SpecialIssue { theme }` shows a protected `theme` | create: `createK`'s result; update: `updateK`'s result; replace: none; delete: none; bulk or import: none; internal: `moveK`'s result, `RpChange.aggregate` | service | 1.9b (the entry); tester 1.11 (reads), 2.11 (results), 3.7 (messages) |
| INV-2 | A mutation leaves the graph, version rule and activity that REST's own write leaves | history | holds: one `Replace` after either; breaks: a mutation that publishes no activity | create: `create_aggregate`; update: `Aggregates.update`; replace: `Aggregates.replace`, whose body moves in 2.4; delete: `delete_aggregate`; bulk or import: `write_planning`, not touched; internal: `move_aggregate` | service | parity rows 2.12, per path; `test_aggregates_completed.py` (replace); `test_write_batch.py` (bulk) |
| INV-3 | A page never fails because one of its items vanished | state | holds: 2 of 3 items; breaks: the page `null` | create: none; update: none; replace: none; delete: `Aggregates.remove` between listing and heads; bulk or import: a batch that deletes; internal: tenant sweep | service | 1.9 (a head missing, whichever path removed it) |
| INV-4 | A write on a version that is not the stored one changes nothing and publishes nothing | history | holds: `Conflict`, graph as before; breaks: v1's values written over v2 when the caller sends v2 | create: none; update: `Aggregates.update`, step 5; replace: `Aggregates.replace`; delete: `delete_aggregate`; bulk or import: `Aggregates.write_all`; internal: `move_aggregate` | service | 2.4 (update, both orders); parity rows 2.12 (REST's replace, move, delete); `test_a_stale_version_refuses_all` in `U/test_transactions_route.py` (bulk) |
| INV-5 | An update changes only the slots it names, and what a write transformer changes on a REST replace of the same document (RISK-2); a slot hidden from the caller keeps its value | history | holds: title changes, authors stay; breaks: authors gone, or a hidden note gone | create: none; update: `Aggregates.update`; replace: none; delete: none; bulk or import: none; internal: write transformers | service | tester 2.5, a property over generated bodies |
| INV-6 | A subscriber gets a change only if it may read it when it is delivered | state | holds: a right revoked, the next change is not sent; breaks: sent by an old permission | create, update, replace, delete, bulk or import: each an activity through `event_stream`; internal: a policy change while the stream is open | service | tester 3.7, one case per activity kind and one for the policy change |
| INV-7 | A request stays in the tenant of its path | state | holds: another tenant's id is not found; breaks: its book is updated | create: tenant from the path; update: `gate.check(tenant, iri)`; replace: none; delete: `gate.check(tenant, iri)`; bulk or import: none; internal: `move_aggregate`, the feed's tenant | service | tester 1.11 (reads), 2.11 (create, update, move, delete), 3.7 (feed) |

## Error matrix

Every row: the field is `null`, `errors[]` holds the path and `extensions.problem`, and the rest of
the answer stands, unless the row says otherwise. "Document" is graphql-core's own refusal: no data,
no problem document, nothing ran.

Detection, every row: the shared service raises REST's exception and `_answered` turns it into the
problem and logs it as today; a "document" row is found by graphql-core's validation. Fallback, every
row: none. The toolkit does not try again; the client reads the aggregate anew and sends its request
again.

| Case | Answer | Task |
|---|---|---|
| request body over its limit (D-11); query text over `max_query_bytes` | HTTP 413, payload too large, nothing ran | 2.10 |
| unknown field, argument, enum value; `filter`; two fields of a `@oneOf`; a required input slot missing | document | 1.10, 2.7 |
| `where` value not of the slot's range; path over 3 hops; over 50 ids; `deep` alone; cursor with offset; bad cursor; `absent: false`; `held_by` an IRI that is no collection of it | REST's problem for the same query | 1.8 |
| condition or order on a slot protected from the caller | REST's problem for the same query | 1.11 |
| an empty list in a condition | bad query | 1.8 |
| a page with no read left in the request | bad query, page not read (as today) | 1.6 |
| item vanished under the page | left out | 1.9 |
| tenant inactive, absent or hidden (the caller may read nothing in it) | HTTP answer of the tenant gate, as REST | 1.9b, 1.10 |
| a caller whose only right is on one aggregate: another aggregate, a page, a create | REST's problem for the same act | 1.9b, 2.11 |
| the same caller: a subscription | HTTP answer of the tenant gate, as `rp-events` | 3.4 |
| mutation while its setting is off | document: no such field | 2.6 |
| body breaks a shape | invalid body, with REST's `errors` | 2.8 |
| update names a slot the caller may not read | forbidden | 2.5 |
| update drops, by replacing a list, a part with hidden statements | forbidden, as REST | 2.5 |
| part `id` that is not stored in the aggregate | invalid body, as REST | 2.5 |
| update with an empty `set` | goes through; a new version, as a REST PUT of the same document | 2.4 |
| stale version | conflict; nothing changed | 2.4 |
| wrong class for the id | not found | 2.2 |
| no right to write | forbidden | 2.12 |
| a move with no such edge; a comment missing | REST's problem for the move | 2.9 |
| delete while referred to | in-use, with REST's referrers | 2.9 |
| the read of a nested reference fails after the write | the write stands; the nested field is `null` | 2.8 |
| the store fails during the commit | REST's problem; whether it is stored is as unknown as on REST | 2.8 |
| two mutations, one refused | the other stands | 2.8 |
| request over its reads before a mutation | bad query; that mutation does not run | 2.8 |
| subscription without `Accept: text/event-stream` | 406, not acceptable | 3.4 |
| subscription with two root fields | document (the specification's rule) | 3.4 |
| access lost while streaming, found by the stream or by a message's own access read | one `next` with the problem, `complete` | 3.5 |
| lifetime over; the hub drops a slow subscriber | closed without `complete` | 3.5 |
| a change of an object no class serves | `aggregate: null`, no error | 3.3 |
| a Prohibition added after the activity, before its message | no message for it | 3.7 |
| a stored reference to an unreadable or deleted target, its slot not in `set` | no refusal: the update goes through | 2.4 |
| a new reference to such a target, sent in `set` | invalid body, as REST | 2.4 |
| `id` in an input | document: no such field | 2.7 |
| `Last-Event-ID` unknown or too old | `reset`, then new changes | 3.5 |
| unexpected error | internal error, never its text | 2.8, 3.5 |
| command: no module, no attribute, not a kit; the extra missing; bad names | exit 1, one line | 4.1 |

## Risks

- **RISK-1** The write path drifts from REST as REST grows. Mitigate: D-7, D-8, the parity table.
- **RISK-2** The JSON-LD round trip changes a statement nobody named (a literal's datatype, an order,
  a language tag). Likely enough to prove first: task 2.5's property "an update that names nothing
  leaves the statements as they were" runs right after 2.4. If it fails for a kind of value, the fix
  is in the rendering or the merge, never an exception in GraphQL. A class with a transformer is
  framed to plain JSON, as a REST PUT of JSON-LD is today, and a language tag on a plain text slot is
  lost there: accepted, stated on the page, and pinned by 2.5, which has such a class.
- **RISK-3** An aggregate stored before a model change that REST's PUT would refuse is refused by an
  update of an unrelated slot. Accept: it is REST's rule; the problem names the slot.
- **RISK-4** Typed inputs grow the schema. Introspection limits count the query, not the answer, so
  they hold; the answer's size and the start-up time grow. Mitigate: 1.1 and 1.12 measure both on the
  largest fixture model, 2.13 again. More than 2 s of added start-up, or an answer over 5 MB, goes to
  the lead before the stage closes.
- **RISK-5** A subscription costs one or two access reads, one session and its reads per message and
  client: the event stream reads access again when its last read is older than `access_ttl_seconds`.
  Accept: bounded by `max_aggregates` and the lifetime; the page states it.
- **RISK-6** A browser holds six connections per domain over HTTP/1.1. Accept: the page says to use
  HTTP/2 or one subscription per tab.
- **RISK-7** An abstract class whose members have slots of one name and different types leaves that
  slot out of the interface, which a reader may not expect. Accept: the slot is on the objects.
- **RISK-8** The architecture page lists the `api` modules by name and this EPIC may not edit it, so
  it lags by the new modules until an architecture change. Accept: no gate compares them; the close
  of stage 4 names the modules for the owner.

## Open Questions

- **Q-7** of `inputs/qa.md`, the owner's own further facts: open, blocks nothing.
