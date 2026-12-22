<!-- SECONDARY INPUT: preserved, never groomed. -->

# Re-check of B9's findings on develop at `9e2de5aa6` (2026-12-05)

The review was pinned at `1431881bb`. Paths are under `rdf_persistence/` unless they start with
`tests/`, `docs/` or `openspec/`. Read by the planner and one read-only survey helper (P-0054),
whose load-bearing claims the planner re-read in the code.

| Finding | Result | Evidence today |
|---|---|---|
| F-P5-002 (SPARQL and GraphQL parts) | still open | `build_router` (`api/entrypoints/router.py:1135-1173`) mounts the context, tenant, prefix, events, lookup and aggregate routes, no query route. No `graphql`, `strawberry` or `ariadne` in `pyproject.toml`; `graphql-core` 3.3.2 is in `uv.lock` (`:784`) only through `hypothesis-graphql` (`:1065`). |
| F-P4-013 | still open | The `Store` port's `query(dataset, sparql)` (`persistence/services/store.py:24`) takes no dataset description, timeout or size limit; `SparqlProtocolStore.query` (`persistence/adapters/sparql_protocol.py:134-144`) posts the text as `application/sparql-query` and never sends `default-graph-uri` or `named-graph-uri`. Nothing parses a whole client query; `core/domain/sparql.py` `checked_group` (`:360`) checks migration patterns only. |

## Facts the PLAN builds on (state on `develop`)

| Need | Today |
|---|---|
| Stores | One production adapter, `FusekiStore` (`persistence/adapters/fuseki.py:28`) on `SparqlProtocolStore` (`sparql_protocol.py:39`); `FakeStore` (`testkit/fakes.py:207`), one rdflib `Dataset` per dataset name. In-repo `Store` implementations: those two, `ToolkitStore` (`store.py:72`), `TracedStore` (`store.py:119`). |
| Timeouts | One client-wide httpx timeout from `HttpSettings` (`core/adapters/_http.py:52-55`); no per-query timeout. |
| Store errors | 400 → `BadQuery` (`sparql_protocol.py:109-121`), mapped to the `bad-query` problem, 400, detail kept (`api/entrypoints/problems.py:59`, `:121`, `:178-186`); `ToolkitStore` turns `BadQuery` into `SparqlError` (`store.py:83-87`), right for toolkit text, wrong for a client's. |
| Tenant scope | One database per tenant, `{prefix}-t-{tenant id}` (`iris/domain/layout.py:120`, `iris/services/iris.py:656`), on the store its record names (`tenancy/services/tenancy.py:393-405`). The access records live in the system database (`access/services/access.py:134-158`). |
| Graphs of a tenant database | Each aggregate's graph, root + `/graph` (`iris/domain/layout.py:28`, `:54`); the registry `{tenant}/registry` (`iris.py:586`), entries `?graph rp:kind ?kind ; rp:owned_by ?root` (`schema/services/vocabulary.py:148-150`) and load markers; the meta graph `{tenant}/meta` (`iris.py:582`); the provenance graph `{tenant}/provenance`, activity records, not registered (`iris.py:590`); loaded graphs `{root}/content/{id}` (`iris.py:729`). The relay's plumbing triples (`pendingSince`, `relayedAt`, `publicationFailed`) sit on activities (`vocabulary.py:158-163`). |
| Hidden graphs | `AccessRules.hidden_graphs` (`access.py:368-380`): aggregate graphs under a Prohibition of `read` naming the caller. Listings apply them before paging: `MATCHING` (`persistence/services/listing.py:80-84`), `FILTER (?graph NOT IN ($hidden))`. |
| Internal slots | `internal_predicates(view)` (`schema/services/schema_structure.py:271-278`); REST never shows them (`api/services/documents.py:137`, `:768`). In the toolkit's own model: `file_key` (`model/rp_files.yaml:88-94`) on stored files. |
| Parsing client SPARQL | Only through `core/domain/sparql_parsing.py` (`parse_query`, `prepare_query`, under `SPARQL_PARSER_LOCK`), held by the import-linter contract `sparql-parser-only-through-the-wrappers`. |
| Reserved route prefix | `rp-events` (`api/entrypoints/sse.py:37`), `rp-lookup` (`catalogue_routes.py:49`), `rp-transactions` (`router.py:124`): `/{tenant_segment}/{t}/rp-…`, which no aggregate can shadow (D-15). |
| REST reads and listings | `DocumentApi.read` (`router.py:321-333`), `DocumentApi.listing` (`:335-357`, `kit.rules.hidden_graphs` then `kit.listings.plan`), `_item` renders by `documents.render(..., JSON)` (`:511-515`). |
| Settings | `ToolkitSettings` groups (`model/technical/api/rp_api_settings.yaml`, generated `api/entrypoints/generated/settings/rp_api_settings.py:59`); `LimitSettings` (`model/technical/persistence/rp_persistence_settings.yaml`). |

## What B9 builds on that is still a plan

| Need | From |
|---|---|
| `AccessPolicy.visible_graphs`, `may`, `readable_slots`; the agent's ceiling | B5 `enforcement-in-the-core` D-1 |
| `kit.caller_session`, `kit.checked_session`, `kit.guard` | B5 D-6 |
| The contract for later surfaces (item 5: gated SPARQL takes `visible_graphs`) | B5 D-11 |
| Kit parts behind public delegates; route modules reach only the kit and `api/services` | B6 `split-the-api-kit` DEC-2, DEC-11 |
| `problem_of`, `refusal_problem` (one error vocabulary for non-HTTP surfaces); the read and list calls over a checked session; `kit.policy` as the name of the kit's policy | B8 `mcp-surface` D-8, D-5, Context |

## Outside facts (unverified until spike 1.1)

| Fact | Source | Risk if false |
|---|---|---|
| The SPARQL 1.1 Protocol lets a request name its dataset with `default-graph-uri` and `named-graph-uri`, which override the query's own `FROM` and `FROM NAMED` | W3C SPARQL 1.1 Protocol § 2.1.4 | none for the design: DEC-4 refuses dataset clauses anyway |
| Fuseki answers a query on a TDB2 dataset with such a protocol dataset as a dynamic dataset: the default graph is the merge of the named `default-graph-uri` graphs, `GRAPH ?g` ranges over the `named-graph-uri` graphs only | Apache Jena Fuseki documentation (dynamic datasets) | RISK-1: the whole SPARQL design; task 1.1 proves it against the container first |
| Fuseki accepts a `timeout` request parameter and answers a timed-out query with a 503 | Fuseki documentation | RISK-4: the client-side timeout still bounds the wait |
| Jetty under Fuseki bounds a form body (`maxFormContentSize`) | Jetty defaults | RISK-3: bounds how many graphs one request can name |
| graphql-core 3.3.2 builds a schema from `GraphQLObjectType` objects in code, validates with custom rules, and runs async resolvers with `graphql()` | graphql-core documentation; `uv.lock:784` | task 2.1 pins the names by import |
