> Derives from: EPIC `gated-sparql-graphql` (proposal.md), backlog B9 of the toolkit critical review. Decisions: DEC-1 to DEC-13 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-11 ([design.md#decisions](design.md#decisions)). Q-B9-1 to Q-B9-8 answered by the developer, option (a) each, 2026-12-05 ([inputs/qa.md](inputs/qa.md)). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit, never run by
hand `make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or
`uv sync` in a shared worktree. Commit body `Refs: gated-sparql-graphql <task> <D-n>`. Review set
for MEDIUM per `epic-delivery`; the checker per stage; at every stage the security lens reads the
code against the error matrix ([design.md#error-matrix](design.md#error-matrix)), D-2's nine rows
and [DEC-11](proposal.md#key-decisions).

**`rp-manifest.json` inputs.** Task 1.2 edits `rdf_persistence/model/technical/api/rp_api_settings.yaml`
and `rp_api_entrypoints.yaml`. The edit stops every pytest session until `make generate` runs, so
its builder works in its own worktree and runs `make generate` there; the regenerated code goes
into its commit.

**Dependency.** Task 2.1 adds the optional extra `graphql`; the lead runs `uv lock` and `uv sync`
(builders never do). `make install` runs `uv sync --all-extras` (`Makefile:116-118`), so the unit
and feature lanes run with it; only TC-2.1-3 hides it, to prove the message.

**Tests moved or rewritten.** Task 2.2 moves B8's read and list bodies into `surface_reads.py`;
B8's MCP tests (`tests/unit/api/test_mcp_*.py`, `tests/feature/` MCP features) run unchanged in the
unit and feature lanes and still prove the tools' answers. No other test moves. The containers
lane (`make test-containers`) runs `tests/integration/store/test_query_within_fuseki.py` (1.1).

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): each new test gets
its row; each ADDED scenario of `specs/` is named by at least one row. Builders list their new test
ids; the lead adds the rows in the stage's close task.

**Each stage starts** (lead): branch `feat/gated-sparql-graphql-<n>` from `develop`; confirm the
stage's dependencies merged (proposal, *Dependencies and position*); `make reindex`; GitNexus impact
on the symbols the stage edits (stage 1: `Store`, `ToolkitStore`, `TracedStore`,
`SparqlProtocolStore`, `FakeStore`, `HttpAdapter`, `build_router`, the kit's constructor; stage 2:
B8's `read_aggregate` and `list_aggregates` calls, `build_router`); a HIGH or CRITICAL impact goes
to the developer before the brief. **Each stage ends** (lead, its close task): scenario-map rows;
the CHANGELOG *Unreleased* entry; `make check-all`; `make test-containers` (stage 1: an adapter
changed); the review set and the checker; GitNexus `detect_changes`; PR into `develop`.

## 0. Before stage 1

- [x] 0.1 EPIC and PLAN written (planner, 2026-12-05). Accept:
  [evidence/clarity-gate.md](evidence/clarity-gate.md) at or above 8.8 (R-0005).
- [x] 0.2 The developer's answers to Q-B9-1 to Q-B9-8 folded in: option (a) each, the options the
  PLAN was written on, no re-plan needed (planner, 2026-12-05).
- [x] 0.3 With B5, B6's stage 2 and B8's stages 1 and 2 on `develop` (lead), re-read by symbol and
  record in design `## Delivery decisions` any drift from: `AccessPolicy.visible_graphs` and
  `Visibility`, `readable_slots`, the kit's policy attribute (`kit.policy`), `Gate.tenant_access`,
  `kit.checked_session`, `problem_of`, B8's `served_class_of`, `read_aggregate`, `list_aggregates`,
  `AggregateRead`, `AggregatePage`, `kit.settings`; fold any drift into D-4, D-8, D-9 (RISK-5).
  Open: the developer signs off the scenarios of `specs/` before stage 1 (lead); the lead asks
  `spec-stewardship` to archive `graphql-read-api` as superseded (DEC-1, D-11).

## 1. Stage 1: gated SPARQL

- [x] 1.1 The port on Fuseki, proved first ([D-3](design.md#d-3), RISK-1, RISK-3, RISK-4). Tier
  integration (containers lane). Layer adapters. Files: `persistence/adapters/sparql_protocol.py`
  (`SparqlProtocolStore.query_within`; the `Store` protocol is not edited here, task 1.4 edits it
  with its other implementations, so pyright stays green between tasks), `core/adapters/_http.py`
  (`stream_bytes`), `core/domain/exceptions.py` (`QueryRefused`),
  `tests/integration/store/test_query_within_fuseki.py` (new). Test first: TC-1.1-1, red with
  `AttributeError` (no `query_within`). Data: a database created through the toolkit's own path,
  `FusekiStore.create_dataset` (`persistence/adapters/fuseki.py:71`, `dbType=tdb2`, `:21`), so the
  test meets the TDB2 configuration a tenant gets; graphs g1, g2, g3 put with `put_graph`, each
  holding `<s_n> <p> "v_n"`, and a registry graph.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1-1 | `SELECT ?v WHERE { GRAPH ?g { ?s ?p ?v } }`, graphs [g1, g2] | v1, v2 only |
  | TC-1.1-2 | `SELECT ?v WHERE { ?s ?p ?v }` (default graph), graphs [g1] | v1 only |
  | TC-1.1-3 | `SELECT * WHERE { GRAPH <g3> { ?s ?p ?v } }`, graphs [g1] | no rows |
  | TC-1.1-4 | `GRAPH <urn:x-arq:UnionGraph>` and `GRAPH <urn:x-arq:DefaultGraph>`, graphs [g1] | at most v1; the answer recorded (D-2 row 8 refuses them anyway) |
  | TC-1.1-5 | the registry graph's triple, graphs [g1, g2] | not in any answer |
  | TC-1.1-6 | graphs [`urn:rp:gated-sparql:no-graph`] | no rows (the empty dataset) |
  | TC-1.1-7 | `graphs=[]` | `ValueError` before any request |
  | TC-1.1-8 | a CONSTRUCT whose Turtle passes `max_bytes=100` | `QueryRefused` naming 100 bytes |
  | TC-1.1-9 | a four-way self-join over 2000 triples (about 1.6×10^13 bindings) counted with `COUNT(*)`, `timeout_seconds=1` | `QueryRefused` naming 1 s within 3 s; Fuseki's status for its timeout, whether it caps the parameter by its `arq:queryTimeout`, and whether the query stops, recorded (RISK-4) |
  | TC-1.1-9b | a store double (an httpx mock transport) that sends a 200, half a body, then closes | `StoreUnavailable`; no bytes returned |
  | TC-1.1-10 | malformed text in Jena's grammar | `BadQuery` |
  | TC-1.1-11 | an absent database | `DatabaseGone` |
  | TC-1.1-12 | graphs lists of 1000, 5000 and 10000 IRIs of the form the toolkit mints | pass: a list of the chosen `max_graphs` answers 200 within `timeout_seconds`; the times and the largest form body Fuseki takes (Jetty's `maxFormContentSize`) recorded |
  | TC-1.1-13 | record: `SERVICE <http://localhost:1/>` sent straight to the container | Fuseki's answer (refused or attempted), recorded for the how-to (RISK-2) |

  Accept: TC-1.1-1 to -12 green; if TC-1.1-1 to -6 fail, the stage stops and the lead asks the
  developer (RISK-1). The lead writes in design `## Delivery decisions` the `timeout` form Fuseki
  reads, TC-1.1-9's and -13's findings, and the `max_graphs` default TC-1.1-12 supports (≤ 5000);
  if Fuseki takes fewer than 1000 graphs, the lead asks the developer before 1.2 (RISK-3).

- [x] 1.2 Settings and the request contract ([D-1](design.md#d-1)), after 1.1. Own worktree,
  `make generate`. Layer generated models. Files: `rp_api_settings.yaml` (`SparqlSettings`,
  `GraphqlSettings`, slots `sparql`, `graphql`), `rp_api_entrypoints.yaml` (`GraphqlRequest`), their
  generated code, `tests/unit/api/test_query_surface_models.py` (new). Test first: TC-1.2-1, red
  (no slot).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2-1 | `ToolkitSettings()` | `sparql.enabled is False`, `timeout_seconds == 10`, `max_result_bytes == 10485760`, `max_query_bytes == 16384`, `max_graphs` the 1.1 figure, `max_concurrent == 4`; `graphql.enabled is False`, `max_depth == 4`, `max_aggregates == 200`, `max_root_fields == 10`, `max_query_bytes == 16384` |
  | TC-1.2-2 | `SparqlSettings(timeout_seconds=0)`; `=301`; `max_concurrent=65` | `ValidationError` each |
  | TC-1.2-3 | `GraphqlSettings(max_depth=11)` | `ValidationError` |
  | TC-1.2-4 | `GraphqlRequest.model_validate({"query": "{ x }", "operationName": "Op"})` | operation name `Op` |
  | TC-1.2-5 | `GraphqlRequest.model_validate({})`; `model_validate([{"query": "{ x }"}])` | `ValidationError` naming `query`; `ValidationError` |

- [x] 1.3 The checked subset ([D-2](design.md#d-2)), after 1.1. Tier unit. Layer domain. Files:
  `core/domain/client_query.py` (new), `tests/unit/core/test_client_query.py` (new). Test first:
  TC-1.3-1, red with `ModuleNotFoundError`. `refused` = `{rp:fileKey, rp:pendingSince}` in the
  test.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3-1 | `SELECT ?t WHERE { GRAPH ?g { ?b <ex:title> ?t } }` | `QueryForm.SELECT` |
  | TC-1.3-2 | `ASK { ?s <ex:p> ?o }`; `CONSTRUCT { ?s <ex:p> ?o } WHERE { ?s <ex:p> ?o }` | `ASK`; `CONSTRUCT` |
  | TC-1.3-3 | `INSERT DATA { <a> <b> <c> }`; `LOAD <http://x>`; `not sparql` | row 1's message each |
  | TC-1.3-4 | `DESCRIBE <a>` | row 2 |
  | TC-1.3-5 | `SELECT * FROM <g> WHERE { ?s <ex:p> ?o }`; `… FROM NAMED <g> …` | row 3 each |
  | TC-1.3-6 | `SERVICE <http://x> { … }` at top level; inside `OPTIONAL`; inside a sub-SELECT; inside `FILTER EXISTS` | row 4 each |
  | TC-1.3-7 | `?s ?p ?o`; `CONSTRUCT WHERE { ?s ?p ?o }`; `?p` bound by `VALUES` then used as a predicate | row 5 each |
  | TC-1.3-8 | `?s !<ex:p> ?o`; `?s !(<ex:p>\|^<ex:q>) ?o` | row 6 each |
  | TC-1.3-9 | `?f rp:fileKey ?k` (prefixed and full); `?s <ex:a>/rp:fileKey ?k`; `?s (<ex:a>\|rp:pendingSince) ?k`; `?s rp:fileKey* ?k` | row 7 naming the IRI, each |
  | TC-1.3-10 | `<urn:x-arq:UnionGraph>` as a graph; `<java:x.Y>(?v)` as a function; `?s <http://jena.apache.org/text#query> "x"` | row 8 each |
  | TC-1.3-11 | `BIND(<ex:fileKey> AS ?x)` (an IRI that is not a refused one) | `SELECT` (only predicates and extension IRIs are refused) |
  | TC-1.3-12 | a refused predicate written as `rp:fileKey` with a `PREFIX` that maps `rp:` elsewhere | `SELECT` (the expanded IRI decides) |
  | TC-1.3-13 | a codepoint escape `<` spelling a refused IRI | row 12 (D-29; row 7 before it) |
  | TC-1.3-14 | a parse error's message | exactly row 1's text, no line or token of rdflib's |
  | TC-1.3-15 | two refusals in one text (`DESCRIBE` with `SERVICE`) | the first by the table's order (row 2) |
  | TC-1.3-16 | `SELECT (COUNT(*) AS ?n) WHERE { GRAPH ?g { ?s a ?c } }` | `SELECT` (`a` is `rdf:type`, an IRI) |
  | TC-1.3-17 | the corpus's longest 16 KiB text (nested groups) | answered; parse time recorded (RISK-9) |
  | TC-1.3-18 | `?s <ex:p>? ?o`; `?s <ex:p>* ?o`; `?s (<ex:a>/<ex:b>)* ?o`; inside `GRAPH ?g` | row 9 each |
  | TC-1.3-19 | `?s <ex:p>+ ?o` | `SELECT` (one step at least: a named predicate) |
  | TC-1.3-20 | `prepare_query` patched to raise `Exception("x")` | row 1's text |
  | TC-1.3-21 | `CONSTRUCT { ?s ?p ?o } WHERE { ?s <ex:title> ?o BIND(<ex:title> AS ?p) }` | `CONSTRUCT` (a template is not walked) |
  | TC-1.3-22 | `SELECT ?a ?w WHERE { ?a prov:wasAssociatedWith ?w }`; `SELECT ?c WHERE { ?g dcterms:creator ?c }` with the kit's refused set | `SELECT` each (B-1: not refused) |

- [x] 1.4 The port in the wrappers and the fake ([D-3](design.md#d-3)), after 1.1. Tier unit.
  Layer services, testkit. Files: `persistence/services/store.py` (`Store` gains `query_within`;
  `ToolkitStore`, `TracedStore`), `testkit/fakes.py` (`FakeStore.query_within`),
  `tests/unit/persistence/test_query_within.py` (new). Test first: TC-1.4-1, red (no method on
  `FakeStore`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.4-1 | `FakeStore`, TC-1.1-1's data and query | v1, v2 as `application/sparql-results+json` |
  | TC-1.4-2 | `FakeStore`, TC-1.1-2, -3, -6, -7 | as on Fuseki |
  | TC-1.4-3 | `FakeStore`, a CONSTRUCT | `text/turtle` bytes that parse to the graph |
  | TC-1.4-4 | `FakeStore`, `max_bytes=10` | `QueryRefused` |
  | TC-1.4-5 | `ToolkitStore` over a store raising `BadQuery` | `BadQuery`, not `SparqlError` |
  | TC-1.4-6 | `TracedStore`, graphs of three | one span; `rp.sparql.graphs == 3`; no graph IRI in any attribute |

- [x] 1.5 The gated call ([D-4](design.md#d-4)), after 1.2, 1.3, 1.4. Tier unit. Layer services.
  Files: `api/services/gated_sparql.py` (new), the kit's constructor (`kit.sparql`,
  `refused_predicates`), `tests/unit/api/test_gated_sparql.py` (new). Test first: TC-1.5-1, red
  with `ModuleNotFoundError`. A `FakeStore` holds the toy tenant of the worked example; the policy
  is B5's with the grants of each row.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.5-1 | `dataset(t, Visibility(True, frozenset()))` | the three aggregate graphs and the provenance graph, sorted; no registry or meta graph |
  | TC-1.5-2 | `dataset` with b1's graph hidden | b2, b3 graphs; no provenance |
  | TC-1.5-3 | `dataset` of an empty tenant | `["urn:rp:gated-sparql:no-graph"]` |
  | TC-1.5-4 | `max_graphs=2`, three aggregates | `QueryRefused` naming 2 |
  | TC-1.5-5 | `admit`, `tenant_readable` false | `Forbidden("gated SPARQL needs read on the whole tenant")` |
  | TC-1.5-6 | `admit`, a policy whose `readable_slots` returns a set for one class | `Forbidden` naming per-property access |
  | TC-1.5-7 | `answer`, SELECT, `Accept: text/csv` | `NotAcceptable` |
  | TC-1.5-8 | `answer`, SELECT, no `Accept`; CONSTRUCT, `Accept: */*` | JSON results; Turtle |
  | TC-1.5-9 | `max_concurrent=1`, a second `answer` while the first waits on the store | `StoreUnavailable` at once |
  | TC-1.5-9b | `max_concurrent=1`, a second `answer` while the first is in `check_client_query` (patched to wait) | `StoreUnavailable` at once; the second text never parsed |
  | TC-1.5-10 | `answer` of `?s ?p ?o` | `QueryRefused` (row 5) and no store call (the fake counts calls) |
  | TC-1.5-11 | `kit.sparql`'s `refused_predicates` on the toy schema | exactly `file_key`'s IRI (and any other internal slot's) and the three relay predicates; no `BOOKKEEPING_PREDICATES` or `SESSION_FILLED_PREDICATES` member (B-1) |
  | TC-1.5-12 | `dataset` of a tenant with a comment (with an audience) on b1 and a thread | the three book graphs and provenance; no comment or thread graph |
  | TC-1.5-13 | `dataset`'s query text | holds the type join and `NOT IN`, every value a term (`fill`), no caller text |

- [x] 1.6 The route ([D-5](design.md#d-5)), after 1.5. Tier unit and feature. Layer entrypoints.
  Files: `api/entrypoints/sparql_routes.py` (new), `router.py` (`build_router` calls
  `add_sparql_route` when enabled), `.importlinter` (`query-surfaces-reach`, D-6),
  `tests/unit/api/test_sparql_route.py`, `tests/unit/api/test_query_surfaces_reach.py`,
  `tests/feature/gated_sparql.feature` and `tests/feature/test_gated_sparql.py` (new; the
  `rp-sparql-surface` scenarios). Test first: TC-1.6-1, red (404 while the route does not exist).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.6-1 | `enabled`, an editor, `GET …/rp-sparql?query=<TC-1.3-1>` | 200, `application/sparql-results+json`, `Cache-Control: no-store` |
  | TC-1.6-2 | `POST` as `application/sparql-query`; as a form with `query` | 200 each, the same answer |
  | TC-1.6-3 | `POST` as `application/json` | 415 |
  | TC-1.6-4 | a body of `max_query_bytes + 1`; a `GET` text as long | 413 each |
  | TC-1.6-5 | `named-graph-uri=<g>` in the query string; in the form | 400, detail `the service names the dataset` |
  | TC-1.6-6 | no token | 401 |
  | TC-1.6-7 | `enabled` false | 404 |
  | TC-1.6-8 | outsider; a caller granted one aggregate; an agent the policy does not name | 404; 403; 403 |
  | TC-1.6-9 | each row of the worked example 1 | its answer |
  | TC-1.6-10 | `test_query_surfaces_reach.py`: `kit.session(`, `tenant_session(`, `require_principal(` in the query-surface modules | none (fails if one is added) |
  | TC-1.6-11 | `make check-architecture` with `query-surfaces-reach` | kept |

- [x] 1.7 Parity with REST and the docs ([D-10](design.md#d-10)), after 1.6. Tier feature; docs.
  Files: `tests/feature/surface_parity.feature`, `tests/feature/test_surface_parity.py` (new: for
  each caller of the worked example, the aggregates REST lists equal the aggregates SPARQL finds
  with `SELECT DISTINCT ?b WHERE { GRAPH ?g { ?b a ex:Book } }`), `docs/modules/ROOT/pages/howto/gated-sparql.adoc`,
  `howto/settings.adoc`, `architecture/access-control.adoc`, `questions.adoc`. Test first: the
  parity scenario, red until 1.6.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.7-1 | editor; editor with a Prohibition on b1 | REST's list equals SPARQL's set, each |
  | TC-1.7-2 | a book with a stored file and a comment; for each toy class, the predicates of its stored graph minus those of REST's JSON-LD rendering of it | each predicate left over is in `refused_predicates` or stated only about the aggregate's graph IRI (D-2, B-1); any other is added to D-2 and the lead records it; SPARQL refuses `file_key`; no SPARQL answer holds the comment's text |
  | TC-1.7-3 | `make check-docs` (the checker) | passes |
  | TC-1.7-5 | S6 end to end over HTTP: an editor with nothing hidden sends `SELECT ?a ?w WHERE { GRAPH ?g { ?a prov:wasAssociatedWith ?w } }` after two users changed books; then the same editor with a Prohibition on b1 | 200 naming both users; 200 with no rows (scenarios "the audit while nothing is hidden", "while a book is hidden") |
  | TC-1.7-4 | a whole-tenant reader, after a book's creation and a comment for librarians only; the activities SPARQL lists in the provenance graph and those the event stream replays to the same reader; the users SPARQL finds as `dcterms:creator` and `dcterms:contributor` of each book's graph IRI and the users those activities name | the same sets (RISK-6); a difference stops the stage and the lead takes RISK-6's fallback to the developer |

- [x] 1.8 Close stage 1 (lead): the stage's end steps (above).

## 2. Stage 2: GraphQL

- [x] 2.1 The dependency ([D-6](design.md#d-6)). Tier unit. Files: `pyproject.toml` (extra
  `graphql`), `uv.lock` (lead), `.importlinter` (`graphql-only-in-graphql-modules`),
  `tests/unit/api/test_graphql_names.py` (new). Test first: TC-2.1-1, red with
  `ModuleNotFoundError` before the extra.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1-1 | import `graphql.parse`, `validate`, `execute`, `specified_rules`, `GraphQLSchema`, `GraphQLObjectType`, `GraphQLField`, `GraphQLArgument`, `GraphQLInputObjectType`, `GraphQLList`, `GraphQLNonNull`, `GraphQLID`, `GraphQLString`, `GraphQLInt`, `GraphQLFloat`, `GraphQLBoolean`, `ValidationRule`, `GraphQLError` | each imports |
  | TC-2.1-2 | `inspect.signature` of `graphql.graphql`, `graphql.validate`, `graphql.execute` | `graphql` takes `variable_values`, `operation_name`, `context_value`; `validate` takes `rules`; the builder runs `parse`, `validate(schema, document, specified_rules + [depth rule])`, then `execute`, so the depth rule runs whatever `graphql()` accepts |
  | TC-2.1-3 | `graphql.enabled` with `graphql` hidden from `sys.modules` | `ImportError` whose text is `MISSING_GRAPHQL` |
  | TC-2.1-4 | `import rdf_persistence` | `graphql` not in `sys.modules` |

- [x] 2.2 The shared reads ([D-8](design.md#d-8)), after 2.1. Tier unit. Layer entrypoints, a
  move. Files: `api/entrypoints/surface_reads.py` (new), B8's `mcp_calls.py` (calls them),
  `tests/unit/api/test_surface_reads.py` (new). Test first: TC-2.2-1, red with
  `ModuleNotFoundError`. B8's MCP tests stay unchanged and green (the proof the move changes
  nothing).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.2-1 | `read_in` of b1 in a checked session | the `AggregateRead` B8's `read_aggregate` answers for b1 |
  | TC-2.2-2 | `page_in` of books, `title~=rdf`, limit 2 | the `AggregatePage` B8's `list_aggregates` answers |
  | TC-2.2-3 | `read_in` of the tenant root's IRI | `NotFound` |
  | TC-2.2-4 | `rg "import mcp\|from mcp" rdf_persistence/api/entrypoints/surface_reads.py` | nothing |

- [x] 2.3 The schema ([D-7](design.md#d-7)), after 2.1. Tier unit. Layer entrypoints. Files:
  `api/entrypoints/graphql_schema.py` (new), `tests/unit/api/test_graphql_schema.py` (new). Test
  first: TC-2.3-1, red with `ModuleNotFoundError`. Schema: the toy library's.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.3-1 | `build_schema(kit)` | a `Query` with `book(id: ID!)` and `bookPage(filter, limit, offset)` per served class; no `mutation_type`, no `subscription_type` |
  | TC-2.3-2 | `Book`'s fields | `id: ID!`, `version: String!`, each non-internal slot by its JSON name; no `file_key` field on the stored-file type |
  | TC-2.3-3 | an owned part slot; a reference to a served class; a reference to an unserved class | a nested type; the served class's type; `String` |
  | TC-2.3-4 | an integer slot; a boolean; a decimal; an enum; a multivalued string | `Int`; `Boolean`; `String`; `String`; `[String!]` |
  | TC-2.3-5 | a schema with a slot whose JSON name is `has-dash` | `ValueError` naming the class and the slot |
  | TC-2.3-6 | a class named `Query`; a class `X` beside a class `XPage` | `ValueError` each |
  | TC-2.3-7 | the decimal field's value against REST's JSON for the same aggregate | equal strings (`decimal_numbers.feature`'s data) |

- [x] 2.4 Resolution and limits ([D-8](design.md#d-8)), after 2.2, 2.3. Tier unit. Layer
  entrypoints. Files: `api/entrypoints/graphql_calls.py` (new),
  `tests/unit/api/test_graphql_calls.py` (new). Test first: TC-2.4-1, red with
  `ModuleNotFoundError`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.4-1 | `{ book(id: "<b1>") { id title } }`, editor | b1's id and title, as REST's JSON |
  | TC-2.4-2 | `book(id:)` with a compact IRI | the same as the full IRI |
  | TC-2.4-3 | `book(id:)` of an author's IRI | `null`, the 404 problem |
  | TC-2.4-4 | worked example 2 | its answer: `writtenBy` of b2 `null` with the 403 problem at its path; b3's author present |
  | TC-2.4-5 | two items referencing `a2` | `a2` read once (the fake counts reads) |
  | TC-2.4-6 | `max_aggregates=2`, a page of 2 with one reference each | the third read `null`, the 400 problem naming 2 |
  | TC-2.4-7 | depth 5 with `max_depth=4`; depth 4 | validation error `the query nests deeper than 4`, no `data`; answered |
  | TC-2.4-8 | `get_introspection_query()`, `max_depth=4` | answered (`__` fields count against `INTROSPECTION_DEPTH`, 15) |
  | TC-2.4-8b | `{ __schema { types { fields { type { fields { type { …` nested to exactly 16 levels, one past `INTROSPECTION_DEPTH` | refused: validation error naming 15, no `data` |
  | TC-2.4-6b | `max_aggregates=5`, `max_root_fields=10`, three `bookPage(limit: 4)` aliases over 12 books | the first page 4 items, the second 1 (the reads left), the third `null` with the 400 problem; the fake counts 5 reads and no third page query |
  | TC-2.4-9 | a fragment spread that nests to depth 5 | refused as TC-2.4-7 |
  | TC-2.4-10 | `bookPage(filter: [{name: "limit", value: "5"}])`; `limit: 1000` | `null`, the 400 problem, each |
  | TC-2.4-11 | `bookPage(filter: [{name: "title", value: "x\" } ; DROP"}])` | no error but no match: the value is bound as a term, never concatenated |
  | TC-2.4-12 | `mutation { x }`; `subscription { x }` | validation error, no `data`; no store write (the fake counts updates: 0) |
  | TC-2.4-13 | 11 aliased `bookPage` fields, `max_root_fields=10`; 10 | validation error naming 10, no store call (the fake counts queries: 0); answered |
  | TC-2.4-14 | `fragment A on Book { writtenBy { ...B } } fragment B on Author { ... }` forming a cycle | validation errors, returned within a second, no `data` |
  | TC-2.4-15 | `bookPage` without `limit` | the listing's default page size, as REST's listing without `limit` |

- [x] 2.5 The route and its errors ([D-9](design.md#d-9)), after 2.4. Tier unit and feature. Layer
  entrypoints. Files: `api/entrypoints/graphql_routes.py` (new), `router.py` (`build_router` calls
  `add_graphql_route` when enabled), `tests/unit/api/test_graphql_route.py`,
  `tests/feature/graphql_read.feature`, `tests/feature/test_graphql_read.py` (new; the
  `rp-graphql-surface` scenarios), `tests/feature/surface_parity.feature` (GraphQL rows added). Test
  first: TC-2.5-1, red (404).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.5-1 | `enabled`, `POST …/rp-graphql` with TC-2.4-1 | 200, `application/json`, `Cache-Control: no-store` |
  | TC-2.5-2 | `GET …/rp-graphql` | 405 |
  | TC-2.5-3 | no token; `enabled` false; outsider | 401; 404; 404 |
  | TC-2.5-4 | a body over `max_query_bytes`; `text/plain`; `[{"query": "{ x }"}]` | 413; 415; 422 |
  | TC-2.5-5 | a resolver raising `RuntimeError("secret")` (patched) | `message` `Internal error`, the `internal-error` problem, no `secret` in the body; one log record on `rdf_persistence.api.entrypoints.graphql` |
  | TC-2.5-6 | parity: for each caller of worked example 1, `bookPage` ids equal REST's list | equal |
  | TC-2.5-7 | a nested read: a book, its chapters (owned) and its author (reference) | equal to what the REST reads of the book and the author return |

- [x] 2.6 Docs ([D-10](design.md#d-10)), after 2.5. Files: `howto/graphql.adoc`,
  `howto/settings.adoc`, `architecture/api.adoc`, `architecture/access-control.adoc`,
  `questions.adoc`. Accept: `make check-docs` (the checker) passes; the example query of the how-to
  runs as TC-2.5-7's.
- [x] 2.7 Close stage 2 (lead): the stage's end steps (above).

## 3. Fix stage: refuse `BASE` (D-28)

- [x] 3.1 `check_client_query` refuses a query that declares `BASE`. Tier unit. Layer domain. Files:
  `core/domain/client_query.py`, `tests/unit/core/test_client_query.py`,
  `howto/gated-sparql.adoc`, `specs/rp-sparql-surface/spec.md`, `CHANGELOG.md`. Test first:
  TC-3.1-1, red because the query is answered as `select`. Impact: one caller,
  `api/services/gated_sparql.py`.

  | ID | Input | Expected |
  |---|---|---|
  | TC-3.1-1 | `BASE <urn:acme:vocab> SELECT ?v WHERE { GRAPH ?g { ?s <#secret> ?v } }`, refused `{urn:acme:vocab#secret}` | `QueryRefused`, row 10: `BASE is not accepted; write IRIs in full or with PREFIX` |
  | TC-3.1-2 | `BASE` after a `PREFIX`, in lower case, or with no relative IRI in the query | row 10 each |
  | TC-3.1-3 | a `PREFIX` query with no `BASE`; `"BASE"` as a literal | not refused |

- [x] 3.2 Close stage 3 (lead): `make check-all`; tester, reviewer and checker; PR into `develop`.
  Their Critical findings are fixed in this stage (D-29, rows 11 to 15 of D-2;
  `tests/integration/store/test_client_query_differential.py`).

## 4. Harden stage: the store reads only what the toolkit wrote (D-30)

- [x] 4.1 `check_client_query` tokenises by allow-list, writes the query again, checks that text
  against allowed algebra nodes and answers it with the form; `GatedSparql.answer` sends it. Tier
  unit, feature and integration. Layer domain and service. Files: `core/domain/client_query.py`,
  `api/services/gated_sparql.py`, their tests, `howto/gated-sparql.adoc`, the spec delta,
  `design.md` (D-2), `proposal.md`, `CHANGELOG.md`. Test first:

  | ID | Input | Expected |
  |---|---|---|
  | TC-4.1-1 | every refused case of the corpus and of `test_client_query_differential.py` | refused, or written so that Fuseki shows no hidden value and calls nothing |
  | TC-4.1-2 | every accepted case of the corpus and the how-to's queries | accepted; on Fuseki the written text answers as the client's does |
  | TC-4.1-3 | comments, prefixes, the four quotings | none of the client's comments or prefixes in the written text |
  | TC-4.1-4 | a character or token form outside the list; an algebra node outside the list | refused |

- [x] 4.2 Close stage 4 (lead): `make check-all`; tester and security reviewer; PR into `develop`.
  Their Critical findings added the predicate allow-list to 4.1 (D-31: `kit_sparql.py`,
  `served_structure.py`, `provenance.py`, `test_client_query_attacks.py`).

## Open issues

- [ ] Loaded graphs (`{root}/content/{id}`) in the SPARQL dataset of a readable root: not hidden
  by any rule today; add when a story needs to query them (DEC-3).
- [ ] A SPARQL path for tenants over `max_graphs` (an algebra rewrite, or a store-side view):
  needed only if RISK-3 bites; decide on 1.1's measures.
- [ ] Per-property SPARQL once `fine-grained-access` fills `readable_slots`: today such callers
  are refused (DEC-5).
- [ ] GraphQL interfaces for class hierarchies, so a page shows each item's own fields (D-7).
- [ ] GraphQL batching of references into one store read, if RISK-8's latency is measured.
- [ ] Typed GraphQL filter inputs per class, if clients ask (rabbit-holes).
- [ ] A name mapping for model names GraphQL cannot carry (RISK-7).
- [ ] B5's how-to gains a pointer to `howto/gated-sparql.adoc` (D-11), with B5's owner.
- [x] `openspec/changes/README.md`: the `graphql-read-api` row points to this change, and the
  folder is archived as superseded (DEC-1, D-11): the lead does it at merge, keeping its intent.
- [x] Register this change's SPARQL and GraphQL how-tos in `docs/pages-owed.toml` (one row each:
  path, gap `-`, nav section, `change = "gated-sparql-graphql"`), so `make check-docs` holds the
  archive to them; `docs-client-side` DEC-6 lets only a change on `develop` own a row (moved here
  when `docs-client-side` was archived).
