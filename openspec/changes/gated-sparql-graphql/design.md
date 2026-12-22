> Derives from: EPIC `gated-sparql-graphql` (proposal.md), backlog B9 of the toolkit critical
> review. Decisions DEC-1 to DEC-13 are the EPIC's; D-1 to D-11 below are the PLAN's. Q-B9-1 to
> Q-B9-8 answered by the developer, option (a) each, 2026-12-05 ([inputs/qa.md](inputs/qa.md)).
> Clarity gate:
> [evidence/clarity-gate.md](evidence/clarity-gate.md).

## Context

Re-checked on `develop` at `9e2de5aa6` ([inputs/recheck.md](inputs/recheck.md)). B5, B6 and B8
are plans, not code; this PLAN uses their names as their designs fix them, and task 0.3 re-reads
them once delivered (RISK-5):

- B5 (`enforcement-in-the-core`): `AccessPolicy.visible_graphs(caller, access) -> Visibility`
  (`tenant_readable: bool`, `hidden: frozenset[str]`), `may`, `readable_slots` (D-1);
  `Gate.tenant_access` on the policy; `kit.checked_session(caller, access)` (D-6); the contract for
  later surfaces (D-11), whose item 5 this PLAN implements.
- B6 (`split-the-api-kit`): the kit keeps public delegates to its parts (DEC-2); route modules
  reach only the kit and `api/services` (DEC-11).
- B8 (`mcp-surface`): `kit.policy` (its Context's name for the kit's `AccessPolicy`);
  `problem_of(error, *, base, locate, refusal_problems)` in `problems.py` (D-8); the read and list
  calls over a checked session in `mcp_calls.py`, with `served_class_of` (D-5), and the generated
  `AggregateRead` and `AggregatePage` (D-3).
- The store: Fuseki is the toolkit's only production store (`persistence/adapters/fuseki.py:28`);
  one database per tenant; every aggregate in its own named graph; the registry, meta and
  provenance graphs beside them; the access records in the system database (recheck, *Facts*).
  That layout is what makes DEC-2 simple: the tenant scope is the database, and access is a set
  of graphs.

## Goals / Non-Goals

**Goals:** a SPARQL endpoint per tenant whose answers come only from the graphs B5's policy lets
the caller read and never show a value REST hides; a GraphQL endpoint per tenant whose schema comes
from the model at start-up and whose every node is read through the caller's checked session;
bounded cost on both; REST's problems as the one error vocabulary; both off by default.

**Non-Goals:** the EPIC's no-gos; query rewriting; per-property SPARQL; GraphQL mutations,
batching, typed filters or an SDL artefact; listing either surface in the OpenAPI document (D-5).

## Decisions

### D-1

**Settings and the request contract** (DEC-6, DEC-9, P-0009, P-0007).
`rdf_persistence/model/technical/api/rp_api_settings.yaml` (a generation input) gains two classes
and `ToolkitSettings` two slots, `sparql` and `graphql`, each a fresh instance with its defaults:

| Class | Slot | Range | Default | Meaning |
|---|---|---|---|---|
| `SparqlSettings` | `enabled` | boolean | false | `build_router` mounts `rp-sparql` (DEC-5) |
| | `timeout_seconds` | integer, 1 to 300 | 10 | the longest a query runs (DEC-6) |
| | `max_result_bytes` | integer, at least 1 | 10485760 | the largest answer passed on |
| | `max_query_bytes` | integer, 1 to 1048576 | 16384 | the largest query text |
| | `max_graphs` | integer, at least 1 | 5000 | the most graphs one dataset names (RISK-3; task 1.1 may lower it) |
| | `max_concurrent` | integer, 1 to 64 | 4 | gated queries running at once in one process |
| `GraphqlSettings` | `enabled` | boolean | false | `build_router` mounts `rp-graphql` |
| | `max_depth` | integer, 1 to 10 | 4 | the deepest field nesting a query may have (DEC-9) |
| | `max_aggregates` | integer, 1 to 1000 | 200 | the most aggregates one request reads |
| | `max_root_fields` | integer, 1 to 50 | 10 | the most root fields (aliases included) one query asks |
| | `max_query_bytes` | integer, 1 to 1048576 | 16384 | the largest request body |

The default figures are the planner's proposal, accepted by the developer (Q-B9-6 (a)), not measured; task 1.1 records
what Fuseki carries.

`rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` (a generation input) gains
`GraphqlRequest`: `query` (string, required), `variables` (`linkml:Any`, optional, a JSON object),
`operation_name` (string, optional) whose JSON key is `operationName` (GraphQL over HTTP); the
builder of 1.2 picks the LinkML form that gives that key (an `alias`) and pins it by TC-1.2-4.

### D-2

**The checked subset** (DEC-4). New module `rdf_persistence/core/domain/client_query.py` (pure;
domain may import rdflib terms and `core.domain.sparql_parsing`). New error in
`core/domain/exceptions.py`: `class QueryRefused(BadQuery)` "a client's SPARQL query is outside
what the service runs, or passed a limit; the message says which"; `kind_of` finds `BAD_QUERY`
through its parent (`problems.py:121`, `:169-175`), whose 400 keeps the detail (`:178-186`), so no
problem kind is added.

```python
class QueryForm(StrEnum): SELECT = "select"; ASK = "ask"; CONSTRUCT = "construct"

EXTENSION_NAMESPACES = ("urn:x-arq:", "java:", "http://jena.apache.org/", "http://jena.hpl.hp.com/",
                        "http://www.opengis.net/", str(RDFS.member))

def check_client_query(text: str, *, served_predicates: frozenset[str]) -> tuple[QueryForm, str]: ...
```

`check_client_query` writes the query again from its tokens ([D-30](#d-30)), runs `prepare_query` on
the written text (`sparql_parsing.py:50`, under the lock; the caller runs it in a worker thread,
D-4), answers that same text with the form, and walks the translated algebra (`Query.algebra`, every
`CompValue`, `dict`, `list`, `tuple` and `rdflib.paths.Path` it reaches) once; a path is entered
through `SequencePath.args`, `AlternativePath.args`, `MulPath.path`, `InvPath.arg` and
`NegatedPath.args` (`rdflib/paths.py`). In rdflib 7.6 `datasetClause` sits on the algebra's root
(`algebra.py:933-939`), `SERVICE` stays a `ServiceGraphPattern` node, inside `EXISTS` too
(`:265-268`, `:371-372`), and a path stays a `Path` in a `BGP`'s predicate (`:212-254`), as the
attack read. It raises `QueryRefused` with the first of these messages that applies, in this
order:

| # | Case | Message |
|---|---|---|
| 1 | `prepare_query` raises anything (a parse error, an update text, `translateQuery`'s own `Exception`), or a prefix is not declared | `only a SPARQL SELECT, ASK or CONSTRUCT query is run` |
| 2 | the algebra's name is `DescribeQuery` | `DESCRIBE is not run; use CONSTRUCT` |
| 3 | `algebra.datasetClause` is not empty | `the service names the dataset; remove FROM and FROM NAMED` |
| 4 | a node named `ServiceGraphPattern` | `SERVICE is not run` |
| 5 | a `BGP` triple whose predicate is a `Variable` | `a predicate must be an IRI, not a variable` |
| 6 | a `NegatedPath` anywhere | `a negated property set is not run` |
| 7 | a predicate IRI (in a triple or inside a path) that is not in `served_predicates` ([D-31](#d-31)); named only when no other row applies | `the predicate <iri> is not served` |
| 8 | any IRI of the query, once written in full, starts with one of `EXTENSION_NAMESPACES` | `the IRI <iri> names a store extension` |
| 9 | a `MulPath` whose `mod` is `?` or `*` (a path that may match zero steps binds every node of a graph, literals included, without naming a predicate) | `a path that may match zero steps is not run; use +` |
| 10 | the query declares a `BASE` (rdflib and Jena resolve a relative IRI under it differently, so a refused predicate could pass row 7) | `BASE is not accepted; write IRIs in full or with PREFIX` |
| 11 | a character starts no listed token (D-30): a name that is not ASCII, a backslash in a name, an unclosed string | `the query cannot be read from character <n> on; write names in ASCII and without a backslash` |
| 12 | the text holds a `\uXXXX` or `\UXXXXXXXX` escape (rdflib expands it before it reads tokens, Jena inside one) | `a \u or \U escape is not accepted; write the character itself` |
| 13 | a function named by an IRI, other than the casts to `xsd:boolean`, `date`, `dateTime`, `decimal`, `double`, `float`, `integer`, `string` and `time` | `the function <iri> is not run; only the casts to an XSD datatype are` |
| 14 | an IRI or a `PREFIX` has no scheme, or a `.` or `..` segment in its path (Jena resolves both, rdflib neither) | `the IRI <iri> is relative or holds a dot segment; write it in full` |
| 15 | an algebra node, path or value on no list (`READ_NODES`), or a predicate the walk cannot read, such as a path rdflib leaves untranslated in an `EXISTS` of a projection, an aggregate, `GROUP BY`, `HAVING` or `ORDER BY` (one plain IRI there is read) | `a part of the query cannot be checked; in an EXISTS outside FILTER and BIND, write each predicate as one IRI` |

Rows 11 and 12 and an undeclared prefix are found while the text is written again, before the parse,
so they come first ([D-30](#d-30)). So does one limit: `the query is too long once its prefixed names
are written in full`, past 1,048,576 characters.

Rows 5, 6, 7 and 9 together mean a query names every predicate it reads, and each is one the model
serves. That keeps a value out only while the store answers those predicates from stored statements:
row 8 refuses the ones a stock Fuseki answers by code. Else it answers the form from the algebra's name
(`SelectQuery`, `AskQuery`, `ConstructQuery`). The parse error's own text is not passed on (row 1
is one message), so no parser internals leak.

The walk does not enter a `CONSTRUCT` template (`ConstructQuery.template`): a template only
writes out values its `WHERE` bound, so a variable predicate there (`CONSTRUCT { ?s ?p ?o } WHERE
{ ?s <ex:title> ?o BIND(<ex:title> AS ?p) }`) is run; the short form `CONSTRUCT WHERE { ?s ?p ?o }`
is still refused, its pattern being the `WHERE`. Its tokens are checked as all others are, so rows 8,
11, 12 and 14 apply to a template too.

`served_predicates` is built once by the kit, as strings ([D-31](#d-31)). Never in it: the keys of
`internal_predicates(kit.view)` (`schema/services/schema_structure.py:271`) and `RELAY_PLUMBING`
(`schema/services/vocabulary.py:162`), the values REST never shows of a thing it does show. In it
(gate fix B-1): `SESSION_FILLED_PREDICATES` (`:135`) holds `prov:wasAssociatedWith`
(`model/rp_provenance.yaml:104-107`) and the activity's times, which S6's audit query needs, and
which appear only in the provenance graph, already kept out of the dataset when anything is
hidden (DEC-3); `BOOKKEEPING_PREDICATES` (`:109-111`) are `dcterms:created`, `modified`, `creator`,
`contributor` (`model/rp_annotations.yaml:55-76`), terms a consumer's own slots may use. The
toolkit writes them about an aggregate's graph IRI, which `Documents.render` leaves out
(`api/services/documents.py:768`) as a matter of representation, not access: they say who changed
a readable aggregate and when, as the event stream already tells its reader (RISK-6). TC-1.7-2
checks on the toy schema that every predicate a stored graph holds beyond REST's rendering is
internal, relay plumbing, or a statement about the graph IRI.

### D-3

**The port** (DEC-12). `Store` (`persistence/services/store.py:21`) gains:

```python
async def query_within(
    self, dataset: str, sparql: str, *, graphs: Sequence[str], accept: str,
    timeout_seconds: int, max_bytes: int,
) -> tuple[bytes, str]:
    """Run a client's read with the dataset ``graphs`` names (its default graph their merge, its
    named graphs those), answering the store's bytes and media type.

    Raises:
        ValueError: ``graphs`` is empty (an empty protocol dataset would mean the whole database).
        DatabaseGone, StoreUnavailable: As ``query``.
        BadQuery: The store refused the text.
        QueryRefused: The query ran past ``timeout_seconds`` or its answer past ``max_bytes``.
    """
```

- `SparqlProtocolStore` (`persistence/adapters/sparql_protocol.py`): `POST {query_path(dataset)}`
  with an `application/x-www-form-urlencoded` body: `query`, one `default-graph-uri` and one
  `named-graph-uri` per graph, `timeout` (the seconds; the form Fuseki reads is fixed by task
  1.1); header `Accept: <accept>`; a per-request httpx timeout of `timeout_seconds + 2`. The body
  is read as a stream, counting bytes; past `max_bytes` the stream is closed and `QueryRefused(f"the
  answer passed {max_bytes} bytes")` raised. `httpx.TimeoutException`, or a 503 after at least
  `timeout_seconds` (Fuseki's own timeout, task 1.1), raise `QueryRefused(f"the query ran past
  {timeout_seconds} s")`; other statuses map through `_raise_for_status` (`:100-124`) as `query`'s
  do. A body that breaks off after the status (`httpx.RemoteProtocolError`, `httpx.ReadError`, or
  fewer bytes than a `Content-Length` said) raises `StoreUnavailable("the store broke off the
  answer")`: a partial answer is never passed on. The stream goes through a new `HttpAdapter.stream_bytes(method, path, *, max_bytes, **kwargs)
  -> tuple[int, Headers, bytes]` in `core/adapters/_http.py`, beside `request`.
- `ToolkitStore.query_within` (`store.py:72`): passes through, `BadQuery` included (the text is the
  client's, so a refusal is the client's 400, not a `SparqlError`).
- `TracedStore.query_within` (`store.py:119`): traced as its `query` is, with the span attribute
  `rp.sparql.graphs` (the count, never the IRIs).
- `FakeStore.query_within` (`testkit/fakes.py:207`): a fresh `rdflib.Dataset`; each listed graph
  of the named dataset copied in as a named graph and into its default graph; the text evaluated
  with `prepare_query` (as its `query` does); SELECT and ASK serialised as
  `application/sparql-results+json`, CONSTRUCT as `text/turtle`; the byte limit applied, the
  timeout not (a fake has no runaway query; documented on the method).

### D-4

**The gated call** (DEC-2, DEC-3, DEC-5, DEC-6). New module
`rdf_persistence/api/services/gated_sparql.py`, class `GatedSparql(tenancy, iris, settings:
SparqlSettings, served_predicates: frozenset[str])`, built by the kit's constructor as
`kit.sparql`.

- `admit(policy, caller, access, classes) -> Visibility`: `visibility =
  policy.visible_graphs(caller, access)`; `tenant_readable` false → `Forbidden("gated SPARQL
  needs read on the whole tenant")`; any `policy.readable_slots(caller, access, cls)` not `None`
  for a served class → `Forbidden("per-property access applies to this caller; gated SPARQL cannot
  honour it")`. It applies the policy's answers and decides nothing of its own (DEC-11).
- `answer(access, visibility, text, accept) -> tuple[bytes, str]` (`tenant` below is
  `access.tenant`):
  1. A process-wide `anyio.Semaphore(max_concurrent)`, taken first and held to the end, so the
     parse (which holds `SPARQL_PARSER_LOCK`) is bounded too: when none is free at once,
     `StoreUnavailable("gated SPARQL is answering its most queries at once; retry")` (503).
  2. `form, written = await anyio.to_thread.run_sync(check_client_query, text, served_predicates)`
     (D-2).
  3. The media type: `SELECT`, `ASK` → `application/sparql-results+json`; `CONSTRUCT` →
     `text/turtle`; an `Accept` that admits neither the type nor `*/*` → `NotAcceptable` (406).
  4. `graphs = await self.dataset(tenant, visibility)`.
  5. `(await tenancy.store_of(tenant)).query_within(access.database_name, written, graphs=graphs,
     accept=<3>, timeout_seconds=…, max_bytes=max_result_bytes)`; `access.database_name` is the
     name REST's file removal uses (`api/services/file_removal.py:58`), so `answer` takes `access`
     (the `CallerAccess` the gate loaded) in place of `tenant` (`access.tenant`).
- `dataset(tenant, visibility) -> list[str]`: one toolkit query on the tenant's store, built with
  `fill` and `term_list` (`core/domain/sparql.py`) as `listing.py` builds `MATCHING` (`:80-84`),
  whose type join it keeps:

  ```sparql
  SELECT DISTINCT ?graph WHERE {
    GRAPH $registry { ?graph $p_kind $aggregate ; $p_owned_by ?root }
    GRAPH ?graph { ?root a ?type . VALUES ?type { $targets } }
    FILTER (?graph NOT IN ($hidden)) }
  ORDER BY ?graph LIMIT $cap
  ```

  with `$registry = iris.registry(tenant)`, `$p_kind = REGISTRY_KIND`, `$p_owned_by =
  REGISTRY_OWNED_BY`, `$aggregate` the value `listing.py` fills it with, `$targets` the class IRIs
  of every served class (`kit.documents.aggregates`) and their descendants, as a listing's plan
  names them, `$hidden = visibility.hidden`, `$cap = max_graphs + 1`. The type join is what keeps
  the toolkit-written roots out: comments and threads are registered aggregates too
  (`collaboration/services/discussion.py:312-314`), which REST shows only to their audience and to
  readers of their target (`discussion.py:93-102`, `collaboration.py:281-289`), and `served_roots`
  leaves them out (`schema/services/schema_structure.py:448-460`). More than
  `max_graphs` rows → `QueryRefused(f"the tenant holds more than {max_graphs} readable aggregates,
  the most gated SPARQL serves")`. Then `iris.provenance(tenant)` is added when `visibility.hidden`
  is empty (DEC-3). An empty list becomes `[EMPTY_GRAPH]`, `EMPTY_GRAPH =
  "urn:rp:gated-sparql:no-graph"`, a graph no store holds, so the dataset is empty, never the whole
  database (D-3's `ValueError` is the second guard).

### D-5

**The SPARQL route** (DEC-11). New module `rdf_persistence/api/entrypoints/sparql_routes.py`,
`add_sparql_route(router, kit)`, called by `build_router` (`router.py:1135`) before the aggregate
routes when `kit.settings.sparql.enabled` (B8 reads `kit.settings` the same way, its D-8).

- `GET /{tenant_segment}/{t}/rp-sparql?query=…` and `POST` with `application/sparql-query` (the
  body is the text) or `application/x-www-form-urlencoded` (field `query`, read with
  `urllib.parse.parse_qs`); another type → 415 as REST answers one. The body is read with
  `limited_body(request, max_query_bytes)` (`router.py:179`, 413); a `GET` text longer than
  `max_query_bytes` bytes gets the same 413. A `default-graph-uri` or `named-graph-uri` in the
  query string or the form → `QueryRefused("the service names the dataset")`.
- The caller comes from the gate as on every route (401 before anything else); then
  `access = await kit.gate.tenant_access(caller, t, Action.READ)`; `visibility =
  kit.sparql.admit(kit.policy, caller, access, kit.documents.aggregates.values())`;
  `kit.sparql.answer(access, visibility, text, request.headers.get("accept"))`.
- The answer: `Response(content, media_type=…)`, header `Cache-Control: no-store`. Refusals go
  through the problem handlers `install_service` installs, so the bodies and statuses are REST's.
- Not listed in the OpenAPI document: SPARQL 1.1 Protocol is the contract; the how-to says so.

### D-6

**The GraphQL dependency and reach** (DEC-7, DEC-11).

- `pyproject.toml` gains the optional extra `graphql = ["graphql-core==3.3.2"]` (the version
  `uv.lock:784` resolves today; task 2.1 takes the release current at delivery and records it).
  The lead runs `uv lock`; a conflict stops the stage (RISK-2 of B8's form).
- `graphql` is imported lazily inside `add_graphql_route`; without the extra and with
  `graphql.enabled`, start-up raises `ImportError(MISSING_GRAPHQL = "the GraphQL surface needs
  graphql-core; install the extra: pip install 'rdf-persistence[graphql]'")`, as B8's
  `MISSING_EXTRA` does. Importing `rdf_persistence` never imports `graphql`.
- `.importlinter` gains `graphql-only-in-graphql-modules` (`graphql` imported only by
  `api.entrypoints.graphql_schema`, `graphql_calls`, `graphql_routes`) and
  `query-surfaces-reach` (`forbidden`): `sparql_routes`, `graphql_*` and `surface_reads` import no
  `rdf_persistence.*.adapters`, no `rdf_persistence.tenancy.services.tenancy` and no
  `rdf_persistence.persistence.services.session`.
- A tooling test (`tests/unit/api/test_query_surfaces_reach.py`) fails when one of those modules
  calls `kit.session(`, `tenant_session(` or `require_principal(` (B8's `test_mcp_reach.py` form).

### D-7

**The GraphQL schema** (DEC-8). New module `rdf_persistence/api/entrypoints/graphql_schema.py`,
`build_schema(kit) -> GraphQLSchema`, run once at start-up by `add_graphql_route`:

- For each served class (`kit.documents.aggregates`, `rp_path → ClassDefinition`): an object type
  named the class's name, with `id: ID!` (the IRI, the JSON's `id`), `version: String!` (the raw
  version REST wraps as `ETag`), and one field per induced slot that is not `internal`
  (`is_internal`, `schema_structure.py:265`), named `json_name(slot)`.
- A slot's type: range class owned (`holds_owned_part`) → a nested object type named by that class
  (built once per class, its own slots the same way); range a served aggregate class → that class's
  type (resolved by IRI, D-8); range another class → `String` (its IRI); range a type whose
  Python base is `int` → `Int`, `float` → `Float`, `Bool` → `Boolean`; every other type and every
  enum → `String` (the JSON REST serves holds a string there). Multivalued → `[T!]`. Every field
  nullable: a hidden reference answers `null`.
- The `Query` type, per served class `C` (first letter lowered for the field, `c`): `c(id: ID!): C`
  and `cPage(filter: [Filter!], limit: Int, offset: Int): CPage!`; `CPage { items: [C!]!, total:
  Int!, limit: Int!, offset: Int! }`; one input `Filter { name: String!, value: String! }`. No
  `Mutation` and no `Subscription` type.
- Start-up refuses with `ValueError` naming the class and slot: a type or field name not matching
  `^[_A-Za-z][_0-9A-Za-z]*$` or starting with `__`; a class name equal to `Query`, `Filter`, a
  built-in scalar, or another class's `…Page`; two query fields with one name.
- A page of `C` shows `C`'s fields for every item, a subclass's too (no interfaces; a todo).

### D-8

**Resolution** (DEC-9). New module `rdf_persistence/api/entrypoints/surface_reads.py` (no `mcp`, no
`graphql` import) receives B8's `served_class_of` and the bodies of its `read_aggregate` and
`list_aggregates` calls as two functions over an open session:

- `read_in(kit, session, caller, access, iri) -> AggregateRead` (B8 D-5's `read_aggregate` row
  after its gate check);
- `page_in(kit, session, caller, access, cls, pairs, limit, offset) -> AggregatePage` (B8 D-5's
  `list_aggregates` row after its gate check, `hidden` as B8 passes it).

B8's two tools call them inside their own `kit.checked_session` (a move: MCP's tests run
unchanged). New module `graphql_calls.py`:

- `RequestScope(kit, caller, access, session, settings)`: the per-request state, holding a cache
  `iri → AggregateRead | PersistenceError` and a count of aggregates read.
- Root `c(id)`: `iri = kit.documents.expand_iri(id)`; `read_in`; a served class that is not `C`
  nor a subclass of it → `NotFound(f"no {C} {iri}")` (REST's `_require_stored`, `router.py:501-509`).
- Root `cPage(filter, limit, offset)`: `pairs = [(f.name, f.value) for f in filter]`; `limit` or
  `offset` inside `filter`, or `limit` over the listing's `PAGE` (`listing.py:65`) →
  `BadQuery`, as B8's `list_aggregates` refuses them; then `page_in` with `limit` lowered to the
  reads the request has left (`max_aggregates` minus those counted); none left →
  `QueryRefused(f"the request reads more than {max_aggregates} aggregates")` before any store
  query. So ten root pages cannot read 10 × `PAGE` aggregates before the count trips.
- A reference field: each value (an IRI in the JSON, compact or full) through `expand_iri`, then
  `read_in` through the cache. Every read (root, page item, reference) counts once; past
  `max_aggregates` → `QueryRefused(f"the request reads more than {max_aggregates} aggregates")`.
- Any other field: the value under its JSON name in the rendered document.
- A depth rule (`graphql.ValidationRule`) counts field nesting from the operation's root,
  following fragment spreads and inline fragments; deeper than `max_depth` → the validation error
  `the query nests deeper than {max_depth}`. A field named `__…` and what it selects count
  against their own cap instead, `INTROSPECTION_DEPTH = 15` (a constant in `graphql_calls.py`,
  deep enough for the standard introspection query, which graphql-core's
  `get_introspection_query()` gives), since `__Type.fields → __Field.type → __Type` nests without
  end; deeper → `the introspection nests deeper than 15`. It keeps the fragments it is inside and does not enter one twice on a
  path, and stops at `max(max_depth, INTROSPECTION_DEPTH) + 1`, so a fragment cycle (which `NoFragmentCyclesRule` reports in
  the same pass) cannot loop it.
- The same rule counts the operation's root fields (aliases each count, through fragments); more
  than `max_root_fields` → the validation error `the query asks more than {max_root_fields} root
  fields`. It bounds the store queries one request makes before any runs: each page field is a
  count and a page query, each `c(id)` one read.
- A page field without `limit` takes the listing's default limit, as REST's listing without
  `limit` does (`http_list_request`).
- Execution: `access = await kit.gate.tenant_access(caller, t, Action.READ)`; `async with
  kit.checked_session(caller, access) as session`: `document = graphql.parse(query)` (a syntax
  error answered as D-9 says); `graphql.validate(schema, document, specified_rules + [DepthRule])`;
  then `await graphql.execute(schema, document, variable_values=…, operation_name=…,
  context_value=RequestScope(…))`. Validating apart pins the depth rule (TC-2.1-2).

### D-9

**The GraphQL route and its errors** (DEC-10, DEC-11). New module `graphql_routes.py`,
`add_graphql_route(router, kit)`, called by `build_router` when `kit.settings.graphql.enabled`:

- `POST /{tenant_segment}/{t}/rp-graphql`, body read by `read_model(request, GraphqlRequest,
  max_query_bytes)` (`router.py:257`): REST's 413, 415 and 422 for a body that is too large, not
  JSON, or not a `GraphqlRequest` (an array of operations included). No `GET` (405).
- The answer is `application/json`, status 200 once execution starts, `{"data": …, "errors": […]}`
  with `Cache-Control: no-store`.
- Each error: a syntax or validation error (the depth rule, an unknown field, a mutation or
  subscription, which the schema has no type for) keeps graphql-core's message and locations, and
  `data` is absent. A resolver's error reaches the route as a `GraphQLError` wrapping it; with
  `kind_of(error.original_error)` not `None` → `message` = the problem's
  `title`, `path`, `extensions.problem` = `problem_of(error.original_error, base=…, locate=…,
  refusal_problems=…).model_dump(mode="json")` (B8 D-8); the field is `null`, the rest of `data`
  stays. Any other `original_error` → logged once with `logger.exception` on
  `rdf_persistence.api.entrypoints.graphql`, `message` = `Internal error`, `extensions.problem` the
  `internal-error` problem; its text never leaves.

### D-10

**Docs** (delivery tasks). New `howto/gated-sparql.adoc` ("How do I let an administrator query my
data in SPARQL?": switching on, who is admitted, the dataset, the subset with one refused example
per row of D-2, the limits, "add no text index or other store extension to a tenant database",
"keep SERVICE off in the store"); new `howto/graphql.adoc` ("How do I read aggregates over
GraphQL?": the schema from the model, one example query, limits, errors); `howto/settings.adoc`
(the two groups); `architecture/access-control.adoc` (the two surfaces on the point);
`architecture/api.adoc` (option C implemented, read-only); `questions.adoc` (both questions).
`CHANGELOG` from the `feat` commits; `Store.query_within` named in the body.

### D-11

**What other changes need** (not edited here; the report names them). `graphql-read-api`:
archived as superseded once the developer agrees (DEC-1; `spec-stewardship`); its
`rp-service-api` delta is not merged. `openspec/changes/README.md`: its row for `graphql-read-api`
points to this change. B5's how-to (`howto/enforce-access-on-a-new-surface.adoc`, its D-10) gains,
when this lands, a pointer to `howto/gated-sparql.adoc` for item 5.

## Algorithm / approach

Worked example 1, SPARQL (toy library, tenant T: books b1, b2, b3, each in its graph `…/b<n>/graph`;
the registry, meta and provenance graphs; a book's stored file holds a `file_key`):

| Caller | Query | Dataset sent | Answer |
|---|---|---|---|
| editor, tenant-level `[read, modify]` | `SELECT ?t WHERE { GRAPH ?g { ?b a ex:Book ; ex:title ?t } }` | b1, b2, b3 graphs; provenance | three titles |
| editor, Prohibition of `read` on b1 | the same | b2, b3 graphs (no provenance: something is hidden) | two titles |
| the same | `SELECT * WHERE { GRAPH <…/b1/graph> { ?s ex:title ?t } }` | b2, b3 graphs | no rows |
| editor | `SELECT ?a ?w WHERE { ?a prov:wasAssociatedWith ?w }` | b1 to b3; provenance | who did each activity (S6) |
| editor | `SELECT * WHERE { ?s ?p ?o }` | none sent | 400 `bad-query`: a predicate must be an IRI |
| editor | `SELECT ?k WHERE { ?f rp:fileKey ?k }` | none sent | 400: the predicate is not served |
| editor | `SELECT * WHERE { SERVICE <http://x> { ?s ?p ?o } }` | none sent | 400: SERVICE is not run |
| editor | `INSERT DATA { … }` | none sent | 400: only SELECT, ASK or CONSTRUCT |
| reader with a grant on b2 only | any | none sent | 403: needs read on the whole tenant |
| outsider | any | none sent | 404 (the gate) |
| agent Z, not named in the policy, for editor | any | none sent | 403 (the gate's `read` check, B5 D-1 step 2) |
| agent A for editor, ceiling `[read]` | the first query | b1 to b3; provenance | three titles (the ceiling allows `read`) |
| editor, 6000 aggregates, `max_graphs` 5000 | any | none sent | 400: more than 5000 readable aggregates |

Worked example 2, GraphQL (the same tenant; books reference an author aggregate `a1`; the editor
holds a Prohibition of `read` on `a1`):

```graphql
{ bookPage(filter: [{name: "title~", value: "rdf"}], limit: 2) {
    total items { id title writtenBy { id name } } } }
```

1. The gate admits the editor to T for `read`; one checked session opens.
2. `page_in` lists books with `title~=rdf` through the listing's plan, hidden graphs left out
   before paging: b2, b3; `total` 2.
3. Each item is rendered as REST's JSON; `writtenBy` holds `a1` for b2: `read_in(a1)` in the
   checked session raises `Forbidden` (the Prohibition), so `writtenBy` is `null` and `errors`
   holds `{"message": "Forbidden", "path": ["bookPage","items",0,"writtenBy"], "extensions":
   {"problem": {… "status": 403 …}}}`; b3's author `a2` is read once and cached.
4. Three aggregates were read (b2, b3, a2), under `max_aggregates`; depth 4, at `max_depth`.

Idempotency and revocation: both surfaces read only. The access is loaded once per request, so a
grant revoked mid-request counts at the next request (as REST).

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Send a client's query with no dataset, or an empty one | `GatedSparql.dataset`, never empty (`EMPTY_GRAPH`) | an empty protocol dataset is the whole database (D-3, D-4) |
| Filter SPARQL answers after the store runs | Restrict the dataset before | a filter after cannot see what a variable bound (DEC-2) |
| Add graph filters to the client's query | Send its meaning unchanged with the protocol dataset | the rewrite is ours to keep correct (DEC-2) |
| Send the store the client's own text | The text `check_client_query` answers | the store would read what was not checked (D-30) |
| Send a client's query through `ToolkitStore.query` | `query_within` | its `BadQuery` becomes a `SparqlError`, a 500 for the client's typo (D-3) |
| Pass rdflib's parse error text on | Row 1's one message | parser internals leak (D-2) |
| List the dataset from the registry by kind alone | Join each graph's root to a served type | comments and threads are registered aggregates REST filters by audience (D-4) |
| Allow `?` or `*` paths | Refuse them (row 9) | a zero-length path binds every node, internal literals included |
| Call `prepare_query` on the event loop | `anyio.to_thread.run_sync` | the parse holds the process-wide lock (RISK-9) |
| Decide access in `sparql_routes` or `graphql_*` | `kit.sparql.admit`, `kit.checked_session` | B5 DEC-1 (DEC-11) |
| Open `kit.session` for a GraphQL request | `kit.checked_session(caller, access)` | `kit.session` is system reach (B5 D-6) |
| Put an exception's text in a GraphQL error | The problem's `title` and body | DEC-10 |
| Write a GraphQL type or SDL by hand | `build_schema` from the model at start-up | option B (DEC-8) |
| Import `graphql` outside the three GraphQL modules | the lazy import in `add_graphql_route` | D-6; the extra is optional |
| Read a reference with its own session | the request's session and cache | one access load, one read per aggregate (D-8) |
| Hand-edit generated settings | `make generate` | AGENTS principle 2 |

## Error matrix

SPARQL (`rp-sparql`); every answer is a REST problem (`problems.py`).

| Case | Where decided | Raised | Answer |
|---|---|---|---|
| `sparql.enabled` false | `build_router` | - | 404 (no route) |
| No or refused token | the gate | `InvalidToken` | 401 |
| Tenant inactive or invisible to the caller | `gate.tenant_access` | `NotFound` | 404 |
| Agent the policy does not name (any ceiling implies `read`, B5 D-1) | `gate.tenant_access` (B5 D-1 step 2) | `Forbidden` | 403 |
| Caller with grants on some aggregates only | `GatedSparql.admit` | `Forbidden` | 403 |
| `readable_slots` restricts a served class | `admit` | `Forbidden` | 403 |
| Body or `GET` text over `max_query_bytes` | `limited_body` / the route | as REST | 413 |
| `POST` of another media type | the route | as REST | 415 |
| `default-graph-uri` or `named-graph-uri` in the request | the route | `QueryRefused` | 400 |
| Not a query; an update; `DESCRIBE`; `FROM`; `SERVICE`; variable predicate; negated set; refused predicate; extension IRI; `BASE`; a function other than an XSD cast; a relative IRI; a token or algebra node on no list; a query too long once written in full | `check_client_query` (D-2 rows 1-15 and its limit) | `QueryRefused` | 400 with the row's message |
| `Accept` admits neither the form's type nor `*/*` | `answer` step 2 | `NotAcceptable` | 406 |
| `max_concurrent` queries running | `answer` step 3 | `StoreUnavailable` | 503 |
| More readable aggregates than `max_graphs` | `dataset` | `QueryRefused` | 400 |
| Nothing readable (empty tenant) | `dataset` | - (`EMPTY_GRAPH`) | 200, empty answer |
| `GRAPH` naming a hidden, registry or meta graph | the store (not in the dataset) | - | 200, no rows |
| A provenance query while something is hidden | the store (provenance not in the dataset) | - | 200, no rows |
| The store refuses the text (Jena's grammar) | `query_within` | `BadQuery` | 400 |
| The query runs past `timeout_seconds` | `query_within` | `QueryRefused` | 400 |
| The answer passes `max_result_bytes` | `query_within` | `QueryRefused` | 400 |
| The store is down or answers 5xx | `query_within` | `StoreUnavailable` | 503 |
| The store breaks off an answer it began | `query_within` | `StoreUnavailable` | 503, never a partial 200 |
| A zero-length path (`?`, `*`) | `check_client_query` row 9 | `QueryRefused` | 400 |
| A comment, thread or other toolkit-written root | `dataset` (the type join) | - (not in the dataset) | 200, no rows |
| A statement about a readable aggregate's graph IRI (who, when) | the store (in the dataset) | - | 200, answered (B-1; RISK-6) |
| The S6 audit query (`prov:wasAssociatedWith`), nothing hidden | the store | - | 200, the users |
| The tenant's database is gone | `query_within` | `DatabaseGone` | as REST maps it |
| `query_within` called with no graphs | the port | `ValueError` | 500 (programming error; D-4 never does) |

GraphQL (`rp-graphql`).

| Case | Where decided | Raised | Answer |
|---|---|---|---|
| `graphql.enabled` false | `build_router` | - | 404 (no route) |
| Enabled without the extra | `add_graphql_route` at start-up | `ImportError(MISSING_GRAPHQL)` | start-up stops |
| A model name GraphQL cannot carry; a name clash | `build_schema` at start-up | `ValueError` naming class and slot | start-up stops |
| No or refused token | the gate | `InvalidToken` | 401 |
| Tenant inactive or invisible | `gate.tenant_access` | `NotFound` | 404 |
| `GET` | Starlette | - | 405 |
| Body too large / not JSON / not a `GraphqlRequest` (an array) | `read_model` | as REST | 413 / 415 or 422 / 422 |
| Syntax error; unknown field | graphql-core | validation error | 200, `errors`, no `data` |
| A mutation or subscription | graphql-core (no such type) | validation error | 200, `errors`, no `data`; nothing written |
| Nesting over `max_depth` | the depth rule | validation error | 200, `errors`, no `data` |
| More root fields than `max_root_fields` (aliases) | the depth rule | validation error | 200, `errors`, no `data`; no store call |
| A fragment cycle | `NoFragmentCyclesRule`; the depth rule stops | validation error | 200, `errors`, no `data` |
| Introspection nested past `INTROSPECTION_DEPTH` | the depth rule | validation error | 200, `errors`, no `data` |
| A page asked once the request's reads are spent | D-8 root `cPage` | `QueryRefused` | field `null`, the 400 problem; no store query |
| Root IRI absent, or of another class | `read_in` / D-8 root | `NotFound` | 200, field `null`, error with the 404 problem |
| Root under a Prohibition of `read` | the checked session (B5) | `Forbidden` | field `null`, the 403 problem |
| Root outside every grant of a caller who sees the tenant | the checked session | `NotFound` | field `null`, the 404 problem |
| A reference hidden from the caller | the checked session | `NotFound` or `Forbidden` | that field `null`, its problem; the rest of `data` stays |
| Past `max_aggregates` | `RequestScope` | `QueryRefused` | field `null`, the 400 problem |
| Page `limit` over `PAGE`; `limit` or `offset` in `filter`; a bad filter | `page_in` / D-8 | `BadQuery` | field `null`, the 400 problem |
| Agent the policy does not name | `gate.tenant_access` (B5 D-1 step 2) | `Forbidden` | 403 |
| A resolver's unexpected error | `graphql_routes` | logged once | `Internal error`, the `internal-error` problem |
| The store is down | the session | `StoreUnavailable` | field `null`, the 503 problem |

## Risks / Trade-offs

Asked: what outside this work could change, who is hurt and how badly, what we do, what we
accept (R-0002).

- **RISK-1** Fuseki does not restrict a query to the protocol dataset as the Protocol says (it
  ignores `named-graph-uri` on a TDB2 database, honours the union-graph names, or the database is
  configured with a union default graph). Likelihood low to medium, impact critical (every hidden
  graph and every other graph readable). Mitigation: task 1.1 proves the restriction against the
  Fuseki container before any other stage-1 task (TC-1.1-1 to -6), including the union-graph
  names; D-2 row 8 refuses `urn:x-arq:` anyway. If any TC fails, the stage stops and goes to the
  developer (Q-B9-2's rewrite variant comes back).
- **RISK-2** rdflib's grammar and Jena's differ, so the subset check reads a text one way and the
  store runs it another. Likelihood low, impact high (a `SERVICE` call from the store, an internal
  value). Mitigation: the dataset restriction does not depend on the parse; the store is sent only
  the query the toolkit writes from listed tokens (D-30); a text rdflib cannot parse is refused; an attack corpus in TC-1.3; the how-to tells deployments to keep `SERVICE` off
  in the store, and task 1.1 records Fuseki's default.
- **RISK-3** Large tenants: the dataset names one graph per readable aggregate, and Jetty bounds a
  form body. Likelihood medium for tenants of thousands of aggregates, impact: SPARQL refused for
  them (400), never a leak. Mitigation: task 1.1 measures the time of a query naming 1000, 5000 and
  10000 graphs and Fuseki's form limit, and sets the `max_graphs` default from them (Delivery
  decisions); a rewrite for large tenants is a todo.
- **RISK-4** A query the client gave up on keeps running in Fuseki. Likelihood medium, impact
  load. Mitigation: Fuseki's `timeout` parameter (task 1.1 confirms it ends the query),
  `max_concurrent`, the switch off by default.
- **RISK-5** B5, B6 or B8 deliver different names (`kit.policy`, `visible_graphs`,
  `problem_of`, `served_class_of`, B8's two read calls). Likelihood medium, impact a task
  re-pointed. Mitigation: task 0.3 maps them before the first brief and folds drift into D-4,
  D-8, D-9.
- **RISK-6** The provenance graph, and the statements about each readable aggregate's graph IRI
  (`dcterms:created`, `modified`, `creator`, `contributor`, D-2), show a reader who changed what. Likelihood
  certain, impact low: the event stream already gives a reader every activity on what it may read
  (`rp-events`, B5 D-8), and DEC-3 drops the graph when anything is hidden. Accepted, on the
  condition TC-1.7-4 checks: the activities SPARQL shows a whole-tenant reader are those the event
  stream would deliver to that reader (a comment's activity included). If the stream drops one
  SPARQL shows, the stage stops and the lead asks the developer, with this fallback: the
  provenance graph leaves the dataset (Q-B9-3 (b)), and `dcterms:creator` and
  `dcterms:contributor` stated about a graph IRI are refused too (row 7 on those two predicates
  when their subject is a graph IRI the dataset names), so no user who changed an aggregate shows.
- **RISK-7** A consumer's model has names GraphQL cannot carry, so `graphql.enabled` stops
  start-up. Likelihood medium, impact that consumer cannot switch GraphQL on. Mitigation: the error
  names the class and slot; a name mapping is a todo.
- **RISK-8** A GraphQL request makes up to `max_aggregates` store reads. Likelihood medium, impact
  latency. Mitigation: the cache, the limit, `max_depth`; batching is a todo.
- **RISK-9** A crafted 16 KiB query holds `SPARQL_PARSER_LOCK` and delays the toolkit's own parses.
  Likelihood low, impact latency. Mitigation: `max_query_bytes`, the parse off the event loop,
  `max_concurrent`; TC-1.3-17 records the parse time of the corpus's worst text.
- **RISK-10** `Store` gains a method; a third-party `Store` no longer type-checks. Likelihood low
  (none known), impact a consumer edit. Mitigation: CHANGELOG; DEC-12.
- **RISK-11** Task 1.2 edits generation inputs and stops every pytest session until
  `make generate` runs. Mitigation: its builder works in its own worktree and runs it there.
- **RISK-12** The developer keeps `graphql-read-api` apart (Q-B9-1 (b)). Impact: stage 2 moves to
  that change, reshaped on D-6 to D-9. Mitigation: stage 2 depends on nothing in stage 1 but D-1.

## Open Questions

None open: Q-B9-1 to Q-B9-8 answered by the developer, option (a) each ([inputs/qa.md](inputs/qa.md)). Carried
as todos in [tasks.md](tasks.md#open-issues): loaded graphs in the dataset, a rewrite for large
tenants, per-property SPARQL, GraphQL interfaces, batching and typed filters, a name mapping.

## Delivery decisions

Numbered on from the PLAN's D-1 to D-11. The same list, with each undo, is in
[evidence/decisions-log.md](evidence/decisions-log.md).

**Sign-off of the scenarios** (task 0.3, stage 1, 2026-12-21). The owner's instruction of
2026-12-21, quoted: "The owner told the session on 2026-12-21 to start this EPIC and, in doing so,
signed off the scenarios of openspec/changes/gated-sparql-graphql/specs/". The scenarios of
`specs/rp-sparql-surface/spec.md` and `specs/rp-graphql-surface/spec.md` are signed off.

### D-12

**Task 0.3: drift of the PLAN's names against `develop` (`db649a3ef`).** Every symbol the task
names exists. What differs, and where the PLAN reads it:

| PLAN says | `develop` has | Folded into |
|---|---|---|
| `kit.settings.sparql`, `kit.settings.graphql` (D-5, D-8, B8's `kit.settings`) | `kit.settings` is `ServiceSettings` (HTTP); the generated `ToolkitSettings` is `kit.toolkit` (`kit.py:189`), where `mcp` and `sse` live (`kit.toolkit.mcp.max_page`, `route_assembly.py:209`). The new groups are read as `kit.toolkit.sparql` and `kit.toolkit.graphql` | D-4, D-5, D-8, D-9 |
| `Visibility.hidden`: `frozenset[str]` | generated `Visibility`: `tenant_readable: bool`, `hidden: list[str] \| None`; callers write `hidden or []` (`mcp_calls.py:136`) | D-4 (`dataset`) |
| `build_router` at `router.py:1135` | `build_router` is in `api/entrypoints/route_assembly.py:172`; `limited_body` and `read_model` are in `router.py:91`, `:96` | D-5, D-9 |
| `served_class_of` in B8's `mcp_calls.py` | in `router.py:45`, imported by `mcp_calls.py` | D-8 |
| `read_aggregate(kit, caller, arguments)`: B8's read row after its gate check | it does its own `kit.gate.check` then `kit.checked_session`, `session.get_graph`, `served_class_of`, `kit.documents.render`, and adds `allowed_actions` | D-8: `read_in` is the part after the gate and inside the session |
| `list_aggregates`: `page_in(kit, session, caller, access, cls, pairs, limit, offset)` | it reads no session: `http_list_request`, `kit.listings.plan(cls, asked, hidden, expand_iri=...)`, then `DocumentApi(kit, cls).json_page(caller, access, plan, None, JSON)`; `PAGE` is in `persistence/services/list_request.py:38`; its limit is `kit.toolkit.mcp.max_page` | D-8: `page_in` takes no `session` unless `json_page` needs one; task 2.2 decides |
| `FakeStore` in `testkit/fakes.py:207` | `testkit/fake_store.py:46` | D-3 (task 1.4's file) |
| `internal_predicates` in `schema/services/schema_structure.py:271`; `RELAY_PLUMBING`, `BOOKKEEPING_PREDICATES`, `SESSION_FILLED_PREDICATES` in `vocabulary.py:162,111,135` | `internal_predicates` in `schema/services/served_structure.py:103`; the vocabulary constants at `vocabulary.py:160`, `:104`, `:132` | D-2 |
| `kit.policy`, `AccessPolicy.visible_graphs(caller, access)`, `readable_slots(caller, access, cls, *, target_iri=None)`, `Gate.tenant_access(caller, t, action)`, `kit.checked_session(caller, access)`, `problem_of(error, *, base, locate, refusal_problems)`, `AggregateRead`, `AggregatePage` | as the PLAN names them | none |

No drift moves a task's scope; stage 2's items (`read_in`, `page_in`) are re-read when stage 2
starts. Undo: none needed, the table is a record.

### D-14

**Stage 1 impact.** GitNexus (index 480 commits behind, no re-index run: the edits are additive)
shows `SparqlProtocolStore` CRITICAL (245 reached, 3 direct) and `HttpAdapter` CRITICAL (384, 8
direct), `build_router` LOW. The reach is the classes' own; stage 1 adds methods and one
exception subclass and changes no existing signature, so no caller breaks. The one breaking
surface, a third-party `Store` lacking `query_within` (task 1.4), is RISK-10 and DEC-12, already
accepted. Not split, not sent to the developer. Undo: none.

### D-15

**Task 1.1 findings (Fuseki, TDB2 database made by `FusekiStore.create_dataset`).**

- TC-1.1-1 to -6 pass: a query reads only the protocol dataset, the registry graph never shows,
  and the empty dataset (`urn:rp:gated-sparql:no-graph`) gives no rows. RISK-1 does not bite.
- **Timeout form:** `timeout` is read in seconds (`timeout=1` ended the query at 1.0 s with 503
  `Query timed out`); Fuseki stops the query itself (RISK-4 answered). The container sets no
  `arq:queryTimeout`, so a cap by it is not measured. `query_within` takes a 503 after at least
  `timeout_seconds` as `QueryRefused`, and the transport timeout (`timeout_seconds + 2`) as the same.
- **TC-1.1-4:** `urn:x-arq:UnionGraph` and `urn:x-arq:DefaultGraph` answer only the listed graphs'
  merge (`v1` for `[g1]`): neither escapes the dataset. Row 8 of D-2 refuses them anyway.
- **TC-1.1-9:** the runaway self-join is refused as `QueryRefused` naming 1 s within 3 s.
- **TC-1.1-12, `max_graphs`:** graph IRIs `urn:uuid:<uuid>/graph`, each sent as `default-graph-uri`
  and `named-graph-uri`: 1000 graphs 0.03 to 0.05 s; 5000 0.14 to 0.47 s; 10000 0.49 to 0.60 s;
  20000 2.2 s; 50000 9.0 s; 100000 27 s (form body about 21 MB); 200000 breaks the connection. No
  form-size limit shows below 100000. The default of 5000 in D-1 stands; TC-1.2-1 expects 5000.
- **TC-1.1-13:** `SERVICE <http://localhost:1/>` sent straight to Fuseki is **attempted** (502 in
  0.3 s). Only the subset check keeps `SERVICE` out; the how-to must tell deployments to turn it
  off in the store (RISK-2).
- `stream_bytes` cuts the body at the first chunk past `max_bytes`, so it may hold more; callers
  compare its length (`query_within` does).

Undo: none, a record.

### D-16

**Tasks 1.2 and 1.3: what the builders found.**

- 1.2: the generated settings slots are prefixed in the model (`sparql_enabled`, `graphql_max_depth`)
  with `alias` set to the short name, as `mcp_*` does; `GraphqlRequest.operation_name` carries
  `alias: operationName`, so the Python attribute is `operationName`. TC-1.2-4 pins both. `make
  generate` also regenerated `tests/fixtures/library/` (manifests, context, shapes, TypeScript);
  `make check-generated` at the stage close proves it is the generator's output.
- 1.3: rdflib 7.6 decodes a `\uXXXX` escape inside an IRI before the walk, so an escaped refused
  IRI is refused as row 7 (TC-1.3-13; since [D-29](#d-29), any escape is row 12). `FILTER EXISTS` and `NOT EXISTS` keep their pattern as a
  `TriplesBlock`, not a `BGP`; the walk treats both as triples, so rows 5 and 7 hold inside them
  too (D-2 names only `BGP`). Compare `str(uri)`, not the `URIRef`, against the refused set.
- 1.3, a limit to state in the how-to: rdflib's parser raises `RecursionError` on a group of about
  100 triple patterns or nested groups from about 100 levels (30 parse); it is caught as row 1
  (`only a SPARQL SELECT, ASK or CONSTRUCT query is run`). Accepted: such a query is out of the
  use cases (S1 to S6), the refusal is safe, and `max_query_bytes` bounds the rest (TC-1.3-17
  records 0.00 s for the 14 KiB nested text). Upstream (external, rdflib): no issue filed, it is
  parser depth, not a defect for us. Undo: none.

### D-17

**Task 1.5: where the built `GatedSparql` differs from D-4.** Accepted, each as the smallest way
to keep the layers:

1. `GatedSparql` takes a `SparqlBounds` Protocol, not the generated `SparqlSettings` (a service
   may not import `api.entrypoints`); `SparqlSettings` satisfies it. Generating the class into a
   services layer (as `LimitSettings`) was the alternative; not done, the Protocol is smaller.
2. A fifth constructor argument, `targets: frozenset[str]` (the served classes' IRIs and their
   descendants), since D-4's four cannot carry them.
3. The database name is `tenancy.database_of(tenant)` (what `migration_runner` and the sessions
   use, `iris.resource_name`), not `access.database_name`: `CallerAccess` has no such field.
4. `Accept` is read with `mimeparse.quality` (`negotiation.py` is an entrypoint module); no header
   is "anything", a malformed one `NotAcceptable`.
5. An empty tenant (no readable aggregate graph) gives `[EMPTY_GRAPH]` without provenance (TC-1.5-3).
6. The wiring is `api/entrypoints/kit_sparql.py` (`kit_wiring.py` is at its size ceiling, raised by
   4); `kit.sparql.refused_predicates` is a public attribute (since [D-31](#d-31)
   `kit.sparql.served_predicates`, its opposite). On the toy schema it holds
   `fileKey`, `databaseName`, `storeName`, `pendingSince`, `relayedAt`, `publicationFailed`.

Undo: none.

### D-18

**Task 1.6: a reader granted one aggregate only is answered 404, not 403.** The gate's
`tenant_access` shows such a caller no tenant, the same check as REST, so `admit`'s whole-tenant
`Forbidden` cannot fire through the route (it stays reachable through the per-property rule,
TC-1.5-6). The sentence of the requirement ("through the same check as the HTTP API") wins over
the example row, which said `forbidden`: the row of `specs/rp-sparql-surface/spec.md` and its
requirement text now say `not found`; TC-1.6-8 and the matrix row "Caller with grants on some
aggregates only" read 404. It leaks nothing REST does not already hide. For the developer to vet
after the merge (the sign-off above covered the earlier row). Undo: restore the row to `forbidden`
and route such a caller to `admit` (a different gate path).

Other 1.6 divergences, accepted: `build_router` calls `add_sparql_route` unconditionally and the
function returns when `kit.toolkit.sparql.enabled` is false (Xenon rank); the order in the route is
caller (401), access (404/403), `admit`, then the text (415, 413, 400), so an unauthorised
malformed request gets 401; `query-surfaces-reach` lists only `sparql_routes` (importlinter fails
on an absent module), stage 2 adds the rest; `route_assembly.py` has a size ceiling of 302.

### D-19

**Stage 1 full gates: eight misses of the narrow checks, fixed in the stage.** The builders ran only
their edited test files, so `make check-all` found: 15 `spec` marks that named a scenario where the
requirement belongs (`check-map`); the served TypeScript golden and the shape snapshot lacking
`GraphqlRequest`; five tests (the `FakeStore` face, a problems-table row for `QueryRefused`
(400, `bad-query`), media types instead of rdflib short names in `FakeStore`, the settings-defaults
table); and the model guard refusing the hand-written `QueryForm(StrEnum)`, now a `Literal` alias
with the same three values (no LinkML enum: `make generate` is the lead's). One UI test
(`test_s4_decide`) timed out under load and passed alone: a flake, not caused by this stage. Undo:
none.

### D-20

**Stage 1 security review, Critical S1: a FILTER nested in `FILTER EXISTS { }` was not walked.**
`_inspect` of `core/domain/client_query.py` read only the items of a node; rdflib's
`translateExists` sets the translated EXISTS pattern (which holds the nested filters) as an
attribute of the node, not as an item (the fixer found this; the review's guess, a pyparsing
`ParseResults`, was wrong), and the walk now also enters a node's attributes. Rows 4, 5,
7 and 8 of D-2 (SERVICE, variable predicate, refused predicate, extension IRI) were bypassed there
(a boolean oracle on a refused predicate; an outbound SERVICE call). Reproduced:
`... FILTER EXISTS {?s <urn:y> ?q FILTER EXISTS {?q ?p ?w}}` was answered. Accepted under the
floor; one fixer, test-first, one test per failing input. Undo: none.

Under the floor (not fixed in this stage, one follow-up note): the wall-clock cap is a per-read
timeout, not a total, so a slow-drip answer holds one of `max_concurrent` slots (fix: a total
deadline around the stream); a relative IRI under an opaque `BASE` is not resolved as Jena would
(fixed in stage 3: `BASE` is refused, [D-28](#d-28)); `max_result_bytes` has no upper bound; the feature tier has no row for the
timeout (the integration test covers it, the fake store ignores it); a stale comment in
`gated_sparql.feature` about the `forbidden` row.

### D-21

**Stage 1 cold read of `howto/gated-sparql.adoc`: seven gaps fixed once, in the stage.** The reader
could turn the endpoint on and set the limits from the page alone, but not send a query without
guessing: a dead pointer ("step 12" of `serve.adoc`), an undefined `<prefix>` in the URL, no
example, no word on where a refusal appears, three refusals missing (one query only, UTF-8 text,
415), a timeout described as the toolkit's when it is Fuseki's (with a 503 after the timeout
reported as the timeout), and settings minimums and environment names missing. The page now says
each; the 503 for `max_concurrent` carries no message to the client (a 5xx has no `detail`), and
the page says so. Because only the hand-over note may change after the gate commit, the full gates
ran again after this edit. Undo: none.

### D-22

**Stage 2 preparation.** The GitNexus index was not rebuilt before the first brief: `build_router`
reads LOW (one caller) and B8's two tools are newer than the index, called only by the MCP
dispatch. The builders worked without Serena, which was rooted in another worktree. TC-2.1-1 was
never red: `graphql-core` was already installed by a development dependency, so TC-2.1-3 is what
proves the behaviour without the extra. The navigator caps a MEDIUM stage at two reviewer runs, so
one run carried the correctness and design lenses and another the security lens. Undo: none.

### D-23

**Stage 2 build: where the code differs from D-7 to D-9.** Accepted:

1. A list of served-class references is `[T]`, so one hidden reference nulls that item only, as the
   spec asks ("that aggregate is null"); `cPage` is nullable, so one refused page does not wipe
   `data`.
2. A language string is a pass-through scalar `LangString`; only `xsd:double` is `Float` (REST
   serves other decimals as text). `Int` stays GraphQL's 32-bit type.
3. `page_in` takes no session and no `limit` or `offset` parameter (they travel in `pairs`).
4. A hidden or missing reference counts towards `max_aggregates` (it costs a store read), and page
   items count each time they are returned. A filter also refuses `fields` and `cursor`, as MCP
   does. A page runs one more `heads` query for the items' versions.
5. The route logs on `rdf_persistence.api.entrypoints.graphql_routes` (the repository's log style),
   not `...graphql` as D-9 says. The body is read before the tenant check, so an outsider with a
   bad body gets 413, 415 or 422, as for an absent tenant.
6. `test_graphql_read.py` runs the generator, so it is the twelfth named tool user of the guard
   that keeps the library's and the generator's tests apart.

Undo: each is one edit in the module it names.

### D-24

**Stage 2 review, two Critical findings, fixed in the stage.** (1) A served class whose name ends
in `Page` had a broken read by IRI, because the resolver told page fields apart by the suffix; one
mapping of query field to class and kind now serves the schema and the resolver. (2) Nothing
bounded the fields a request selects, so aliases and fragments multiplied work and answer size
(15 MB and 8 s from 16 KiB over 100 books); the depth rule now also caps the fields an operation
selects, fragments expanded: 200, and a separate, larger cap for introspection. Constants, as
`INTROSPECTION_DEPTH` is, not settings. Undo: drop the cap.

### D-25

**Stage 2, under the floor** (not fixed, for one follow-up): `held_by`, `not_held_by` and `deep`
filters are accepted and ignored by an MCP page (GraphQL: [D-26](#d-26)); an integer past 32 bits that REST serves
answers `Internal error` and logs a trace; a null variable for a defaulted argument answers
`Internal error`; a book deleted between a page and its `heads` read fails the whole page;
error-matrix rows without their own test (unknown field, bad filter, inactive tenant);
`_NOT_IN_FILTER` repeats MCP's constant; ADR-006 and the ADR index still speak of
`graphql-read-api`; `architecture/api.adoc` and `architecture/index.adoc` keep their
`page-checked` date; the dead "step 12" pointer in `howto/settings.adoc`. The tester's seven tests
that failed first for these were deleted.

### D-26

**Stage 2, after the check.** A GraphQL page accepted `held_by`, `not_held_by` and `deep` and
answered an unfiltered page; it now refuses them as `bad-query`, fail-closed, instead of leaving
them under the floor. The second cold read's one gap (the how-to's `settings` variable collided
with the smallest root's) is fixed too. Undo: take the three names out of `_NOT_IN_FILTER`.

### D-27

**Close, open raised to the owner.** The acceptance report fails DEC-4: a relative address under a
`BASE` of the `urn:` kind reads an internal value over SPARQL. The owner answers `reject` for a fix
stage, or `accept`; release PR #1041 is held until then. Undo: none, a record.

### D-28

**Stage 3.** The owner rejected the acceptance (2026-12-22): `reject gated-sparql-graphql: refuse
BASE in gated SPARQL, with a test`. Fix stage 3: `BASE` is refused as row 10 of D-2. Undo: drop
row 10.

### D-29

Superseded by D-30 for rows 11 to 14.

**Stage 3, review and tester: five Critical ways past the check, fixed in the stage** (decided by the
lead). The check reads the text with rdflib and Fuseki reads it again with Jena; where the two
differ, a refused predicate, a `SERVICE` or a store function passed. Rows 11 to 15 of D-2 refuse
a lone carriage return, a codepoint escape, a backslash in a prefixed name, an IRI that Jena
would resolve, and anything the walk cannot read. The fixer found one more case of the fourth: an
IRI with no scheme (`<//host/path>`) is resolved against Fuseki's own `http://server/unset-base/`,
so it reached an `http:` predicate and Jena's functions; row 14 refuses every relative IRI that
selects data. Under the floor (they reach no value): a relative IRI is still accepted as a literal's
datatype and in a `CONSTRUCT` template, an escaped prefixed name in a template; the differential
test's docstring still says its texts are accepted. The cost
to a client: prefixed names with an escape, and paths in an `EXISTS` outside `FILTER` and `BIND`,
are refused. `tests/integration/store/test_client_query_differential.py` runs each case on Fuseki.
Undo: drop rows 11 to 15.

### D-30

**Stage 4: the store never reads the client's text** (owner, 2026-12-22: hold the close and replace
the list of refused forms with a structural check). Supersedes "the text is sent unchanged" (D-2,
D-4) and the way rows 11 to 14 were done. `check_client_query` answers the form **and the query the
toolkit writes**; only that text reaches the store.

1. **Tokens, allow-list.** The client's text is cut into tokens of these kinds only; any other
   character or form is refused: white space; comment (ends at CR or LF; dropped); IRI in `<>`
   (absolute, no `.` or `..` segment, no backslash); string (the four quotings; escapes
   `\t \b \n \r \f \" \' \\` only); number; variable, blank node label and prefixed name (ASCII);
   language tag; bare word; the SPARQL punctuation.
2. **Written, not copied.** `PREFIX` declarations are dropped and every prefixed name is written as
   its full IRI; a string is written again in one quoting; tokens are joined by one space.
3. **Checked is what is sent.** rdflib parses the written text, and the walk permits only listed
   algebra nodes and paths; an unlisted one is refused. A function IRI is permitted for the XSD
   casts only. Predicates outside `served_predicates` (D-31) and IRIs of a store extension stay refused: they
   are what the access policy hides, not a matter of syntax.

As built (task 4.1): points 1 and 2 are `core/domain/client_query_text.py`, which also holds
`EXTENSION_NAMESPACES`; point 3 stays in `client_query.py`. A path modifier (`+`, `*`, `?`), `^^` and a language tag are written with no
space before them, and a datatype with none after `^^`, because rdflib reads them only so. Two limits
were added against a text that costs too much: the written text has at most 1,048,576 characters
(a long prefix used often grows it as the square of its size), and a prefix at most 100.

What stays unproven: that Jena reads these few token forms and the shared SPARQL 1.1 grammar as
rdflib does. Undo: revert stage 4.

### D-31

**Stage 4: predicates are allow-listed** (owner's side, 2026-12-22, answer `A`). Review ran the
written text on a stock Fuseki: `rdfs:member` and the GeoSPARQL relations are answered by code in
the store and read values of refused predicates, and no list of such predicates is closed. So a
query may name only the predicates the model serves, `rdf:type`, `rdf:first`, `rdf:rest` and the
provenance graph's; every other predicate IRI is refused. This also covers the store's extension
predicates. The endpoint is unreleased and off by default, so no public interface breaks. Undo:
allow any predicate but the refused ones again.

As built: `served_predicates(view, classes)` in `api/services/gated_sparql.py` takes the slots of the
served classes and of `Activity`, with their descendants and owned parts (`stored_predicates`,
`schema/services/served_structure.py`), `BOOKKEEPING_PREDICATES`, `DELEGATION_PREDICATES` (the four
PROV predicates of an agent's delegation, no slots) and the three `rdf:` ones; it leaves out the
internal slots, `RELAY_PLUMBING` and every IRI of `EXTENSION_NAMESPACES`, which now holds GeoSPARQL's
namespace and `rdfs:member`. Row 7 is named last, so a query that breaks another rule too keeps that
rule's message. The cost to a client: a predicate the model does not declare is refused, and so is
any GeoSPARQL IRI, a datatype included. `surface_parity.feature` checks on written data that each
predicate of the graphs a query reaches is served or kept back on purpose. Unproven: that a store
answers no served predicate by code or inference.

### D-13

**Task 0.3: the archive of `graphql-read-api`.** Already done: `openspec/changes/archive/2026-12-05-graphql-read-api`
exists and `openspec/changes/README.md` marks it superseded by this change (2026-12-05). Nothing
to do; tick.
