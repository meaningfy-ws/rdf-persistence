<!-- Parents: backlog EPIC B9 of openspec/changes/archive/2026-12-04-toolkit-critical-review/
     (analysis/p8-synthesis.md, Backlog row 9, approved by the owner 2026-12-04); the review's DEC-13
     (surfaces in the order REST, MCP, gated SPARQL, GraphQL); the owner's option B
     (analysis/p6-generate-or-configure.md, § Owner's decision; record-rules-and-decisions DEC-1);
     enforcement-in-the-core DEC-1, DEC-12 and D-11 (the decision point and the contract for later
     surfaces); split-the-api-kit DEC-11; mcp-surface DEC-12 and D-5, D-8 (the second surface);
     the intent of graphql-read-api (absorbed, DEC-1); capabilities rp-sparql-surface (new),
     rp-graphql-surface (new). Seeds: inputs/seed.md, inputs/recheck.md, inputs/qa.md. -->

# EPIC: Gated SPARQL, and GraphQL on the same policy

> **Status 2026-12-22:** both stages built: #1182 (gated SPARQL), #1183 (GraphQL). Left: the
> close (acceptance report, docs, archive).

| Stage | PR | Delivered | Differs from this proposal |
|---|---|---|---|
| 1 gated SPARQL | #1182 | DEC-2 to DEC-6, DEC-10 to DEC-12 | D-14 to D-21 in [design.md](design.md) |
| 2 GraphQL | #1183 | DEC-7 to DEC-10 | D-23 to D-26: a cap on selected fields (`graphql_bounds.py`), findings under the floor |

**Golden-thread parents:** backlog EPIC **B9** of the toolkit critical review
(`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 9), answering F-P5-002 (critical; its SPARQL and GraphQL parts, MCP is B8) and F-P4-013
(high); the review's DEC-13 (SPARQL and GraphQL are the third and fourth surfaces);
the owner's option B (`analysis/p6-generate-or-configure.md`, § Owner's decision); `enforcement-in-the-core`
DEC-1, DEC-12 and design D-11 item 5 ("a surface that cannot go through the session (gated SPARQL)
takes `policy.visible_graphs`"); `mcp-surface` D-5 and D-8, whose read calls and error vocabulary
this change reuses; the intent and scenarios of `graphql-read-api` (DEC-1); capabilities
`rp-sparql-surface` and `rp-graphql-surface` (both new).

**Need served (D-12):** a consumer's administrator queries the audit and the data across
documents in SPARQL (story S6, "query the audit across documents"), and a client reads an aggregate
with the aggregates it references in one GraphQL request, each seeing exactly what REST lets the
same caller read, without the consumer writing a query proxy. The first consumer's change names
this change id when it switches either surface on.

**The answers:** the developer answered Q-B9-1 to Q-B9-8 on 2026-12-05, option (a) each
([inputs/qa.md](inputs/qa.md)); each decision below cites its question as `(Q-B9-n (a))`.

## Appetite

**MEDIUM.** Two new read-only surfaces on a decision point that already exists (B5), each the
simplest version that holds: SPARQL as the store's own engine over a dataset the policy names,
GraphQL as one generic schema over the reads REST and MCP already make. One port method, two
settings groups, one optional dependency; no write, no stored data change, no REST change. Two
stages, one PR each. If GraphQL outgrows it, stage 2 becomes its own EPIC and the lead records it
(DEC-13).

## Why

Only REST exists, with MCP next (F-P5-002, critical): an administrator cannot ask a cross-document
question of the data or the audit (story S6), and a client that needs an aggregate with the ones it
references makes one call per aggregate. No standard gates SPARQL: the Protocol leaves
authorisation to the implementation (F-P4-013), and a raw endpoint on the store reads every graph of
every tenant, hidden ones and internal values included. B5 put one decision point below every
surface and named what SPARQL takes from it (`visible_graphs`); B8 wrote the second surface on it.
B9 writes the last two, so every surface DEC-13 names answers from one policy.

## Solution outline

1. **Gated SPARQL** (DEC-2 to DEC-6). A read-only endpoint per tenant runs the caller's query on
   the tenant's own database, with the SPARQL Protocol's own dataset parameters naming exactly the
   graphs the policy lets the caller read: the aggregate graphs that are not hidden, and the
   provenance graph when nothing is hidden. The store's engine does the rest; the toolkit adds no
   graph filter to a query. A checked subset keeps out what a dataset cannot: updates, federation, the query's own
   dataset, store extensions, and any pattern that could reach a value REST never shows.
   Time, answer size, query size, graph count and concurrency are bounded by settings. Off by
   default.
2. **GraphQL** (DEC-7 to DEC-10). A read-only endpoint per tenant whose schema is built at
   start-up from the model, one type per served class with the field names of the JSON REST serves.
   Every request opens one checked session for the caller; a root or a reference is read and
   rendered exactly as REST renders it, so every node passes the same check. Depth and the number
   of aggregates per request are bounded. Off by default; `graphql-core` as an optional extra.
3. **One vocabulary** (DEC-10). A refusal is REST's problem: an HTTP status where the request
   fails, a GraphQL error carrying the problem where one node fails.

## Key decisions

- **DEC-1** (Q-B9-1 (a)) **B9 absorbs `graphql-read-api`.** Its intent (read-only,
  schema from LinkML, field names from the JSON-LD context, the access check on every node, depth
  and cost limits) and its seven test scenarios move into `rp-graphql-surface`; its folder is
  archived as superseded once this PLAN is accepted (a `spec-stewardship` step, not this change's
  edit). Its open questions are answered here: Q-1 by option B (built at start-up, DEC-8), Q-2 by
  DEC-7, Q-3 by DEC-9 ((b): whole aggregates through the session), Q-4 by DEC-9's depth limit, Q-5
  per tenant (DEC-11), Q-6 yes (`version` field), Q-7 on for verified callers. Rejected: reshaping
  it as a second change (two PLANs on one surface, the same B5 contract written twice).
- **DEC-2** (Q-B9-2 (a)) **SPARQL is gated by the Protocol's dataset, not by rewriting.**
  The endpoint sends the caller's query, written again from its checked tokens with its meaning
  unchanged (design D-30), to the tenant's database, with `default-graph-uri`
  and `named-graph-uri` set to the permitted graphs (SPARQL 1.1 Protocol § 2.1.4); the store
  evaluates over that dataset only. Rejected: rewriting the query algebra with graph filters
  (rdflib's algebra-to-text is not a faithful round trip; the rewrite is ours to keep correct for
  every operator); a per-caller view in the store (`jena-fuseki-access` holds static per-user
  graph lists in the store's configuration, not B5's policy); a safe subset alone (it cannot hide
  a graph a pattern reaches by variable).
- **DEC-3** (Q-B9-3 (a)) **What the dataset holds:** the graph of every aggregate of a
  served class (the classes REST serves, so never a comment or thread, which REST shows only to
  their audience) not in `Visibility.hidden`, and the provenance graph only when `hidden` is
  empty; never the registry, the meta graph or loaded graphs. The tenant scope is the database
  itself: one database per tenant, the access records in the system database. Rejected: the
  provenance graph always (an activity names a hidden aggregate and who changed it); aggregate
  graphs only (S6's audit query has nothing to read); loaded graphs now (not hidden by any rule
  today; a todo).
- **DEC-4** (Q-B9-4 (a)) **A checked subset, so SPARQL shows nothing REST hides.** The
  endpoint accepts `SELECT`, `ASK` and `CONSTRUCT`; it refuses, before any store call: updates,
  `DESCRIBE`, a dataset clause (`FROM`, `FROM NAMED`), `SERVICE`, a variable or a negated property
  set in a predicate position, a path that may match zero steps (`?`, `*`), any
  predicate but those the model serves, the provenance graph's and `rdf:type`, `rdf:first`,
  `rdf:rest` (design D-31; an `internal` slot and the relay's plumbing are never among them), any IRI
  in the store's extension namespaces (`urn:x-arq:`, `java:`, Jena's, GeoSPARQL's) and `rdfs:member`,
  a `BASE` declaration, a function other than an XSD cast, a relative IRI or one with a dot segment,
  and any token or algebra node on no list (design D-30). Rejected: everything the store accepts
  (`?s ?p ?o` or `?s <p>* ?o` reads internal values such as a stored file's key, which no REST
  read shows).
- **DEC-5** (Q-B9-5 (a)) **Who may query SPARQL:** the surface is switched off by default
  (`sparql.enabled`); switched on, it admits a caller the gate admits to the tenant for `read` whose
  `Visibility.tenant_readable` is true, an agent within its ceiling (B5 D-1), and refuses (403) while
  `AccessPolicy.readable_slots` restricts any served class for the caller (a dataset cannot drop a
  property). Rejected: a global role on top (the policy already decides; one more setting to keep);
  on by default (a raw-data surface no consumer asked for).
- **DEC-6** (Q-B9-6 (a)) **Cost limits are settings** (`SparqlSettings`, P-0009), each
  refused with the `bad-query` problem naming the limit: `timeout_seconds` 10, `max_result_bytes`
  10485760, `max_query_bytes` 16384, `max_graphs` 5000 (the spike sets the figure Fuseki carries,
  RISK-3), `max_concurrent` 4 per process (over it: `unavailable`, 503). Rejected: unbounded
  queries; a `LIMIT` forced on every query (does not bound a `CONSTRUCT` or the work before the
  limit).
- **DEC-7** (Q-B9-7 (a)) **GraphQL on `graphql-core`**, pinned, as the optional extra
  `rdf-persistence[graphql]`; only the toolkit's GraphQL modules import it. The schema is built in
  code from the model at start-up; a FastAPI route carries HTTP. Rejected: Ariadne (schema-first:
  we would print SDL from the model at start-up to parse it back; its HTTP layer is what FastAPI
  already gives); Strawberry (code-first from Python type hints: a schema read from the model at
  run time fights it, or needs generated Python per class, which option B rules out).
- **DEC-8** **The GraphQL schema is behaviour built from the model** (option B): at start-up, one
  object type per served class, its fields named as the JSON REST serves, an owned part as a
  nested type, a reference to another aggregate as that aggregate's type, `id` and `version`; two
  query fields per class (one aggregate by IRI, one page with REST's listing filters); no mutation
  or subscription type. Only the request body is a generated contract (`GraphqlRequest`).
  Rejected: an SDL file generated by `gen-graphql` (generated behaviour, option B).
- **DEC-9** (Q-B9-8 (a)) **GraphQL resolves through the session REST and MCP read
  through.** One `kit.caller_session` per request; a root, a page and every followed reference are
  read and rendered as B8's read and list calls do (moved to a module both surfaces import); a
  per-request cache reads each aggregate once. Depth (`max_depth` 4), root fields
  (`max_root_fields` 10, aliases included) and aggregates per request (`max_aggregates` 200) are
  bounded. Rejected: compiling queries to SPARQL `CONSTRUCT` per level
  (a second read path with its own access filter, the N+1 batching ours to write; it is
  `graphql-read-api` Q-3 (a)).
- **DEC-10** **One error vocabulary.** A failure before execution (token, tenant, body, switched
  off) is REST's problem with its status; a node that fails is `null` with a GraphQL error whose
  `extensions.problem` is REST's problem for the same refusal (B8's `problem_of`), and a resolver's
  unexpected error is logged once and answered as `internal-error`, never its text. SPARQL's
  refusals are problems with REST's statuses. Rejected: GraphQL errors with free text (a leak, and
  a second vocabulary).
- **DEC-11** **Mounting and reach.** `GET` and `POST /{tenant_segment}/{t}/rp-sparql` and `POST
  /{tenant_segment}/{t}/rp-graphql`, under the reserved prefix, mounted by `build_router` only
  when switched on; the route modules reach only the kit and `api/services` (B6 DEC-11), verify the
  caller with the kit's verifier (B5 D-11 item 1) and decide no access (B5 DEC-1). Rejected: one
  global endpoint taking the tenant as an argument (REST's paths and gate are per tenant); a new
  `install_*` function (a setting is enough; R-0021).
- **DEC-12** **One port method, `Store.query_within`.** The `Store` protocol gains a read with a
  named dataset and limits, answering the store's bytes and media type; `SparqlProtocolStore`,
  `FakeStore`, `ToolkitStore` (passing `BadQuery` through, the text is the client's) and
  `TracedStore` implement it. A third-party `Store` must add it to serve SPARQL (CHANGELOG).
  Rejected: an optional second protocol (a wrapper would claim it whatever its inner store does).
- **DEC-13** **Two stages**: gated SPARQL, then GraphQL. Rejected: one PR (two surfaces, one
  review); GraphQL first (DEC-13 of the review orders SPARQL first, and S6 needs it).

## Rabbit-holes

- **Rewriting SPARQL.** DEC-2 avoids it; a rewrite is a todo only if the dataset proves too slow
  for large tenants (RISK-3).
- **Per-property access in SPARQL.** A dataset cannot drop a property; DEC-5 refuses while
  `readable_slots` restricts. A per-property SPARQL is a todo after `fine-grained-access`.
- **GraphQL batching and query planning.** The per-request cache dedupes; batching references
  into one store read is a todo when a measure asks for it.
- **GraphQL filters as typed inputs.** The page field takes REST's listing parameters as name and
  value pairs (as B8's `list_aggregates`); typed inputs per class are a todo.
- **Federation, persisted queries, subscriptions, GraphQL-LD.** Out (No-gos).
- **Store extensions.** Fuseki's text index or GeoSPARQL could read across graphs; DEC-4 refuses
  their namespaces, and the how-to says a deployment adds none to a tenant database.

## No-gos

- No update, `LOAD`, `SERVICE` or dataset clause over SPARQL; no mutation or subscription over
  GraphQL.
- No access decision in a SPARQL or GraphQL module; no `kit.session` or unguarded
  `tenant_session` for a caller (B5 DEC-2, DEC-12).
- No surface less guarded than REST: no value of an `internal` slot, no hidden aggregate, no
  registry or meta graph, no other tenant.
- No query across tenants; no store other than the tenant's own.
- No change to a REST route, status, header or OpenAPI text, to the access policy or to stored
  data.
- No typed TypeScript client for GraphQL (B7's), no SDL artefact, no GraphQL-LD wire format.
- No edit of the `graphql-read-api` folder here (DEC-1: the lead archives it).
- No consumer terms in package code, tests or pages.

## Dependencies and position

Ninth in the backlog's order, after B8 and B11. Merged on `develop` before each stage:

- **Stage 1:** B5 (`enforcement-in-the-core`) every stage (`AccessPolicy.visible_graphs`,
  `readable_slots`, the agent's ceiling, `Gate.tenant_access` on the policy); B6 (`split-the-api-kit`)
  stage 2 (the kit's parts; route modules' reach contract); B8 (`mcp-surface`) stage 1 (`problem_of`,
  `kit.policy`).
- **Stage 2:** stage 1; B8 stage 2 (its read and list calls, which task 2.2 moves).
- Not needed: B11, B12, B13 (search runs under the same policy, its own EPIC).

---

## What Changes

- `Store` gains `query_within` (DEC-12); `SparqlProtocolStore`, `FakeStore`, `ToolkitStore`,
  `TracedStore` implement it.
- New `rdf_persistence/core/domain/client_query.py` (the checked subset, DEC-4) and the error
  `QueryRefused(BadQuery)` in `core/domain/exceptions.py`.
- New `rdf_persistence/api/services/gated_sparql.py` (the dataset and the call, DEC-3, DEC-5,
  DEC-6); the kit gains `kit.sparql`.
- New route modules `rdf_persistence/api/entrypoints/sparql_routes.py`, `graphql_routes.py`,
  `graphql_schema.py`, `graphql_calls.py`, `graphql_bounds.py`, and `surface_reads.py` (B8's read
  and list calls, moved); `build_router` mounts the two routes when switched on.
- `ToolkitSettings` gains `sparql` (`SparqlSettings`) and `graphql` (`GraphqlSettings`);
  `rp_api_entrypoints.yaml` gains `GraphqlRequest` (generated).
- `pyproject.toml`: the optional extra `graphql` (`graphql-core`, pinned); `uv.lock`.
- `.importlinter`: `graphql` only in the GraphQL modules; both surfaces' modules reach only the
  kit and `api/services`.
- Docs: how-tos answering "How do I let an administrator query my data in SPARQL?" and "How do I
  read aggregates over GraphQL?", `howto/settings.adoc`, `architecture/access-control.adoc` (the
  two surfaces on the point), `architecture/api.adoc` (option C implemented), `questions.adoc`.

## Capabilities

### New Capabilities

- `rp-sparql-surface`: the gated SPARQL endpoint, its dataset, its subset, its limits and errors.
- `rp-graphql-surface`: the read-only GraphQL endpoint, its schema from the model, its limits and
  errors.

### Modified Capabilities

None. `rp-service-api` keeps its requirements; `graphql-read-api`'s delta to it is superseded by
`rp-graphql-surface` (DEC-1).

## Impact

`rdf_persistence/persistence/services/store.py`, `persistence/adapters/sparql_protocol.py`,
`testkit/fakes.py`, `core/domain/` (new `client_query.py`, `exceptions.py`), `api/services/`
(new `gated_sparql.py`), `api/entrypoints/` (six new modules; `router.py`'s `build_router`, the
kit's constructor, B8's `mcp_calls.py` whose two read calls move), `model/technical/api/`
`rp_api_settings.yaml` and `rp_api_entrypoints.yaml` with their generated code; `.importlinter`;
`pyproject.toml`, `uv.lock`; tests in `tests/unit/core/`, `tests/unit/api/`,
`tests/unit/persistence/`, `tests/integration/`, `tests/feature/`; `tests/audit/scenario-map.csv`;
docs as above; `CHANGELOG.md`. The first consumer: nothing changes until it switches a surface on;
a `Store` of its own (none known) must add `query_within`.

---

## As delivered

| Stage | PR | Delivered |
|---|---|---|
| 1 | #1182 | the gated SPARQL endpoint |
| 2 | #1183 | the GraphQL endpoint |
| 3 | #1186 | `BASE` and five further ways past the check refused (D-28, D-29) |
| 4 | #1188 | the check rebuilt on allow-lists, predicates included (D-30, D-31); released in 0.42.1 |

Beyond the lists above: `core/domain/client_query_text.py` (the query written again),
`api/entrypoints/kit_sparql.py`, and `howto/graphql.adoc` with the reference and architecture pages
of the docs stage (#1195). Not as shaped: the subset is narrower (a predicate the model does not
serve is refused), and 0.42.0 shipped the stage 3 check, which did not keep every hidden value out.
The open issues in `tasks.md` are not delivered and not filed.
