> Derives from: EPIC `search` (proposal.md), backlog B13 of the toolkit critical review. Decisions: DEC-1 to DEC-13 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-8 ([design.md#decisions](design.md#decisions)). Q-22 and Q-B13-1 to Q-B13-4 answered by the developer, option (a) each, 2026-12-05 ([inputs/qa.md](inputs/qa.md)). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit, never run by
hand `make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or
`uv sync` in a shared worktree. Commit body `Refs: search <task> <D-n>`. Review set for MEDIUM
per `epic-delivery`; the checker per stage; at each stage the security lens reads the query
against [D-4](design.md#d-4) (no text reaches the query but through `term(Literal())`) and the
service against [DEC-9](proposal.md#key-decisions) (hidden graphs and readable slots before
paging, no count).

**`rp-manifest.json` inputs.** Task 1.1 edits `rdf_persistence/model/rp_core.yaml`,
`model/technical/persistence/rp_persistence_services.yaml`,
`model/technical/api/rp_api_entrypoints.yaml`, `rdf_persistence_generation/checks/hard.py`
and `tests/fixtures/library/books.yaml` (an input of `tests/fixtures/library/domain/generated`);
its `schema/services/served_structure.py` is no input ([DD-1](design.md#delivery-decisions)).
Each such edit stops every pytest session until `make generate` runs, so the builder of 1.1 works
in its own worktree and runs `make generate` there after the edit; the regenerated code goes into
its commit. No other task edits a generator input; 1.2 starts after 1.1 is merged into the stage
branch.

**Tests moved or rewritten.** None. Lookup's tests (`tests/unit/api/test_kit_lookup.py`,
`tests/feature/test_catalogue_lookup.py`, `tests/integration/store/test_catalogue_lookup.py`,
`tests/integration/api/test_kit_lookup.py`, the lookup perf guard) run unchanged in their lanes
and still prove lookup after task 1.3's refactor of `Lookups`. Every new test is in
`tests/unit/**` (unit lane), `tests/generator/unit/**` (generator lane), `tests/feature/**`
(feature lane), `tests/integration/**` (integration lane, Fuseki container) or `tests/perf/**`
(perf lane).

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): each new test gets
its row; each ADDED scenario of `specs/` is named by at least one row. Builders list their new
test ids; the lead adds the rows in the stage's close task.

**Each stage starts** (lead): branch `feat/search-<n>` from `develop`; confirm the stage's
dependencies merged (proposal, *Dependencies and position*); `make reindex`; GitNexus impact on
the symbols the stage edits (stage 1: `Catalogue`, `SparqlCatalogue`, `GuardedCatalogue`,
`Lookups`, `_mark_problems`, `lookup_slots`; stage 2: `build_router`, `ServiceKit`,
`add_lookup_route`, `TenantOpenApi`);
a HIGH or CRITICAL impact goes to the developer before the brief. **Each stage ends** (lead, its
close task): scenario-map rows; the CHANGELOG *Unreleased* entry; `make check-all`;
`make test-containers` (stage 1 adds an integration test on Fuseki); at stage 2 also
`make test-perf` (task 2.3, not part of `check-all`); the
review set and the checker; GitNexus `detect_changes`; PR into `develop`.

## 0. Before stage 1

- [x] 0.1 EPIC and PLAN written (planner, 2026-12-05); re-read against `develop` and re-scored
  2026-12-06, 8.83, accepted by the owner (R-0005). Accept:
  [evidence/clarity-gate.md](evidence/clarity-gate.md) at or above 8.8 (R-0005).
- [x] 0.2 The developer's answers to Q-22 and Q-B13-1 to Q-B13-4 in `inputs/qa.md`: option (a)
  each, 2026-12-05; folded in by the planner, no re-plan needed.
- [x] 0.3 With B5 done (`enforcement-in-the-core` archived or its stage 3 merged), at stage 1's
  start (lead): `git log` since `0353cee86` on `kit.py`, `router.py`, `openapi.py`,
  `catalogue_routes.py`, `catalogue_openapi.py`, `scope_guard.py`, `lookup.py`,
  `served_structure.py`, `schema_structure.py`, `policy.py`. Each one changed: re-read its symbols
  named in [D-2](design.md#d-2), [D-3](design.md#d-3), [D-5](design.md#d-5),
  [D-6](design.md#d-6) and fold the new homes in as a DD (RISK-4); none changed: nothing to do.
  B4 and B5's names were read on 2026-12-06 ([DD-1](design.md#delivery-decisions)). The scenarios
  of `specs/` signed off by the developer, 2026-12-06 ([evidence/clarity-gate.md](evidence/clarity-gate.md)).

## 1. Stage 1: the read on the Catalogue

Wave A: 1.1. Wave B: 1.2. Wave C: 1.3. Wave D: 1.4.

- [x] 1.1 The model, the mark and the search slots ([D-1](design.md#d-1), [D-2](design.md#d-2),
  DEC-4). Layer: model, generator checks, schema services. Own worktree, `make generate` (every
  file below but the tests is a generator input, preamble). Files: `rp_core.yaml` (`rp_search`),
  `rp_persistence_services.yaml` (`SearchPlan`, `SearchHits`, slots `search_words`,
  `search_language`, `hit_roots`, `has_more`), `rp_api_entrypoints.yaml` (`SearchPage`,
  `next_offset`), their generated code; `rdf_persistence_generation/checks/hard.py`
  (`_search_reason`, `_mark_problems`); `schema/services/served_structure.py` (`search_slots`, no
  generator input);
  `tests/fixtures/library/books.yaml` (`Book` `slot_usage`: `description` with `rp_search: true`)
  and its generated code; `tests/generator/unit/test_listing_marks.py` (cases added to its
  parametrised table); `tests/unit/schema/test_summary_slots.py` (cases added);
  `tests/unit/persistence/test_search_models.py` (new). Test first: TC-1.1-1 red
  (`AttributeError`: no `RP_SEARCH`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.1-1 | `RpAnnotation.RP_SEARCH.value` | `"rp_search"` |
  | TC-1.1-2 | `SearchPlan(limit=20, offset=0)` without `search_words` | `ValidationError` naming `search_words` |
  | TC-1.1-3 | `SearchPlan(search_words=["a"], limit=20, offset=0)` | valid; `search_language is None`, `hidden_graphs`, `types` and `rows` absent (`None` or empty, [DD-3](design.md#delivery-decisions)) |
  | TC-1.1-4 | `SearchPage(items=[])` dumped by alias, unset fields excluded | `{"items": []}`, no `next_offset` key |
  | TC-1.1-5 | `rp_search: true` on `Book.id`; on `chapters`; on `published` (date) | generation refuses, naming `Book` and the slot, `rp_search:` in the message; for `id` the reason "is the identifier, which is never a search slot" |
  | TC-1.1-6 | `rp_search: true` on `Book.description` | no problem |
  | TC-1.1-7 | `search_slots(view, Book)`; `lookup_slots(view, Book)` | the label slot(s), then `description`; the label slot(s) only |
  | TC-1.1-8 | `search_slots(view, Pamphlet)` (marks `description` `rp_lookup`) | label, `description` once |
  | TC-1.1-9 | `search_slots(view, Author)` (no mark) | equals `lookup_slots(view, Author)` |
  | TC-1.1-10 | a subclass of `Book` with no mark of its own, built in the test | includes `description` |

- [x] 1.2 The port, the query and the conformance suite ([D-3](design.md#d-3),
  [D-4](design.md#d-4), [D-7](design.md#d-7); DEC-2, DEC-3, DEC-5 to DEC-8, DEC-13), after 1.1.
  Layer: persistence services, testkit. Files: `persistence/services/catalogue.py`
  (`Catalogue.search`), `persistence/services/search_query.py` (new, `search_query`),
  `persistence/services/sparql_catalogue.py` (`search`), `persistence/services/scope_guard.py`
  (`GuardedCatalogue.search`, `_hiding`'s type parameter), `rdf_persistence/testkit/search_conformance.py` (new),
  `tests/unit/persistence/test_search_query.py` (new: the text of the query, the same for the
  same plan), `tests/unit/persistence/test_search_conformance.py` (new, `FakeStore`),
  `tests/integration/store/test_catalogue_search.py` (new, Fuseki),
  `tests/unit/persistence/test_scope_guard.py` (B5's file; one case added). Test first: TC-1.2-1
  red on the fake (no `search`).

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.2-1 | B1 label "Dune", description "The desert planet"; B2 label "Desert"; words `dune`, `desert` | B1 only (every word required) |
  | TC-1.2-2 | the same; words `desert`, `planet` | B1 (both in one value) |
  | TC-1.2-3 | B3 label "Desert Planet"; B1 as above; words `desert`, `planet` | B3 then B1 (labels holding every word first) |
  | TC-1.2-4 | words `DESERT`; value "desert" | found (case ignored) |
  | TC-1.2-4b | words `WÜSTE`; value "wüste" (both NFC) | found on both stores (accented Latin case ignored, RISK-2) |
  | TC-1.2-4c | words `a.c`; values "abc" and "a.c" in two aggregates | only the "a.c" aggregate (a word is text, never a pattern) |
  | TC-1.2-5 | T1 definition `"arid land"@en`, `"trockenes Land"@de`, an untagged slot value "dry"; words `trockenes` with language `en`; with `de`; words `dry` with `en` | none; T1; T1 (untagged values always searched) |
  | TC-1.2-6 | language `en`, value `"arid"@en-GB` | found (`LANGMATCHES`) |
  | TC-1.2-7 | B1 and B2 both match, B2 ordered after B1; B2's graph in `hidden_graphs`; `limit=1` | B1 only; `has_more` false (a hidden hit never shows as "more") |
  | TC-1.2-8 | a matching aggregate whose type is not in the plan's types | not answered |
  | TC-1.2-9 | 5 matches, `limit=2`, offsets 0, 2, 4 | 2 roots `has_more` true; 2 roots true; 1 root false; order stable across the three |
  | TC-1.2-10 | a plan with no rows | empty, `has_more` false; on the fake, no query sent (`len(store.sent("query"))` unchanged, `Instrumented.sent`, `testkit/fake_instruments.py:35`) |
  | TC-1.2-11 | a word `x") } DROP ALL #` | treated as text: no match, no error, the query parses |
  | TC-1.2-12 | `GuardedCatalogue.search` with a guard hiding B2, plan hiding nothing; the same inside the guard's `trusted` block; a guard whose `require_listing` raises `Forbidden` | the wrapped catalogue receives B2's graph in `hidden_graphs`; receives the plan unchanged; `Forbidden`, the wrapped catalogue not called |
  | TC-1.2-13 | every function of D-7 on Fuseki (integration) | the same answers as on the fake |
  | TC-1.2-15 | a plan whose rows are all `MARKED` (no label slot readable); two matches | both answered, ordered by IRI; the query parses on both stores (no empty `VALUES`) |
  | TC-1.2-14 | T2 labels `"Desert"@en`, `"Wüste"@de`, definition `"Wüste, desert"@de`; T3 label `"Desert Fox"@de`; word `desert` with language `de`; without a language | T3 (group 1), then T2 (group 2: under `de` its English label is not read); T2 and T3 both group 1, by label: "Desert", "Desert Fox" |

- [x] 1.3 The service ([D-5](design.md#d-5); DEC-4, DEC-5, DEC-6, DEC-8 to DEC-10), after 1.2.
  Layer: api services. Files: `api/services/search.py` (new, `words`, `Searches(view, lookups,
  policy)`),
  `api/services/lookup.py` (`classes`, `labelled`, `_label_plan` per D-5, pure refactor),
  `tests/unit/api/test_searches.py` (new, on the toy kit's schema and a `FakeStore`). Test first:
  TC-1.3-1 red (`ImportError`). Lookup's unit and feature tests pass unchanged.

  | ID | Input | Expected |
  |---|---|---|
  | TC-1.3-1 | `words("Dune  dune DESERT\tplanet")` | `["Dune", "DESERT", "planet"]` |
  | TC-1.3-2 | text `""`; `"   "`; 201 characters; 9 distinct words | `BadQuery` each; 200 characters and 8 words accepted |
  | TC-1.3-3 | `limit` 0, 201; `offset` -1; `offset=990, limit=20` | `BadQuery` each; `offset=980, limit=20` accepted |
  | TC-1.3-4 | `lang` `en_GB`; `"e n"`; `e`; `abcdefghi` | `BadQuery` each; `en`, `en-GB`, `de` accepted |
  | TC-1.3-5 | `types=["nosuch"]` | `BadQuery` (from `Lookups.scope`) |
  | TC-1.3-6 | a stub `AccessPolicy` whose `readable_slots` for `Book` leaves out `description` (B5's answers `None` until `fine-grained-access`); text in a book's description only | no item (a slot the caller may not read is never searched) |
  | TC-1.3-7 | design's worked example "under the policy": a read Prohibition on B1's graph; `text=desert`; then `limit=1`; then `limit=1, offset=1` | plan's `hidden_graphs` holds it, sorted; B2 and P1, `next_offset` `None`; B2, `next_offset` 1; P1, `next_offset` `None` |
  | TC-1.3-8 | 3 matches, `limit=2` | 2 items, `next_offset == 2`; then `offset=2`: 1 item, `None` |
  | TC-1.3-9 | an item | keys `iri`, `type`, `rp_path`, `id`, `label`, as lookup's |
  | TC-1.3-10 | a book's description replaced by "The desert planet" through a session, the commit returned; then `find(text="desert planet")` | the book is answered (DEC-6) |

- [x] 1.4 Close stage 1 ([D-1](design.md#d-1) to [D-5](design.md#d-5), [D-7](design.md#d-7))
  (lead): the rows, the CHANGELOG entry, the gates and the review set of the
  preamble; PR `feat: add search by words to the catalogue`.

## 2. Stage 2: served and measured

Wave A: 2.1. Wave B: 2.2 ∥ 2.3. Wave C: 2.4.

- [x] 2.1 The kit and the route ([D-6](design.md#d-6); DEC-9, DEC-11). Layer: entrypoints.
  Files: `api/entrypoints/kit.py` (`ServiceKit.search`, `ServiceKit.searches`),
  `api/entrypoints/catalogue_routes.py` (`add_search_route`, `SEARCH_ROUTE`, `_search_asked`, the
  page handler),
  `api/entrypoints/router.py` (`build_router` mounts it), `api/entrypoints/openapi.py`
  (`TenantOpenApi.search`), `api/entrypoints/catalogue_openapi.py` (`search_parameters`, the
  200 schema), `tests/feature/catalogue_search.feature`
  (new, the scenarios of `specs/rp-catalogue` and `specs/rp-service-api` that name search, word
  for word), `tests/feature/test_catalogue_search.py` (new, its steps on the toy service),
  `tests/unit/api/test_kit_search.py` (new), `tests/unit/api/test_openapi.py` (one case). Test
  first: TC-2.1-1 red (404, no route).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1-1 | a reader, `GET …/rp-search?text=desert%20planet` | 200 JSON `SearchPage`, items as design's worked example |
  | TC-2.1-2 | `Accept: application/ld+json` | 406 |
  | TC-2.1-3 | `text=` ; no `text`; `text=a&text=b`; `limit=abc`; `limit=1&limit=2`; `offset=-1`; `lang=en_GB`; `type=nosuch` | 400 `bad-query` each |
  | TC-2.1-11 | the tenant's database dropped; then the store down (`FakeStore.on("query", …)`) | 404 `not-found`; 503 `unavailable` |
  | TC-2.1-4 | a caller with no grant in the tenant | 404 |
  | TC-2.1-5 | a caller who sees the tenant but may not read it | 403 |
  | TC-2.1-6 | books "Desert" and "Desert Song", a read Prohibition on "Desert Song"; `rp-search?text=desert`; then `&limit=1` | "Desert" only, no `total`, no `hidden_count`, no `next_offset`, in both answers |
  | TC-2.1-7 | `kit.search(tenant, caller, "desert")` | the same items as the route |
  | TC-2.1-8 | the OpenAPI document | path `/{tenant_segment}/{t}/rp-search` `get`, parameters `text`, `type`, `lang`, `limit`, `offset`, 200 schema `SearchPage` |
  | TC-2.1-9 | the same words in another tenant only | nothing answered |
  | TC-2.1-10 | a book's description replaced over REST by "The desert planet", the `PUT` answered; at once `rp-search?text=desert%20planet` | the book is answered (spec "a search right after a write") |

  As built: the route in `search_routes.py`, mounted in `route_assembly.py`, `TenantOpenApi`
  in `tenant_openapi.py`, no `ServiceKit.searches` ([DD-8](design.md#delivery-decisions) to DD-10).
- [x] 2.2 The docs ([D-2](design.md#d-2), [D-5](design.md#d-5), [D-6](design.md#d-6); DEC-4,
  DEC-8, DEC-11), after 2.1, beside 2.3. Files:
  `docs/modules/ROOT/pages/howto/summaries-lookup-and-streams.adoc` (a section "Search by words",
  when to use lookup and when search, the `rp_search` mark, `lang`, paging, cost; RISK-5),
  `reference/http-api.adoc` (the route row), `architecture/generation.adoc` (the `rp_search` row
  beside `rp_lookup`, `:67`), `questions.adoc` ("How do I let users search by words in text?").
  Check: `make check-docs` by the checker.
- [x] 2.3 The perf guard and the probe ([D-8](design.md#d-8), DEC-12), after 2.1, beside 2.2.
  Files: `tests/perf/store/catalogue_fixture.py` (every fourth entry's description holds "desert
  planet"; `entries()` takes a scale factor, default 1), `tests/perf/store/test_catalogue_budgets.py`
  (`test_a_search_across_every_class_keeps_its_first_median`, `SEARCH_FIRST_MEDIAN_MS`),
  `tests/perf/store/test_catalogue_fixture.py` (new; it asks no store fixture, so it runs without
  a container), `openspec/changes/search/evidence/probes/probe_search_timing.py` (new), and in
  `tests/feature/catalogue_search.feature` one `@manual` scenario for the spec's one-off
  measurement ("the probe's rows and verdict are recorded in `evidence/search-timing.md`"), its
  scenario-map row added by the lead in 2.4. Test
  first: TC-2.3-2 red (`entries()` takes no `scale`), by `uv run pytest
  tests/perf/store/test_catalogue_fixture.py`. The builder writes the guard with
  `SEARCH_FIRST_MEDIAN_MS = None` and the guard skipping while it is `None`; the builder runs no
  perf lane and no probe (builder guards). The lead, once, on an idle machine (no other lane
  running), runs `make test-perf`, writes the measured median into the constant, then runs the
  probe as [D-8](design.md#d-8) gives it and writes `evidence/search-timing.md` (the rows of D-8,
  the verdict).

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.3-1 | the perf guard on the 1,226 fixture (lead, `make test-perf`) | median ≤ 1.5 × the first median; the 95th percentile recorded; each answer non-empty |
  | TC-2.3-2 | `entries(scale=10)` | 12,260 entries, IRIs distinct |
  | TC-2.3-3 | the lookup guard after the fixture change | unchanged median within its bound |

- [ ] 2.4 Close stage 2 ([D-6](design.md#d-6), [D-8](design.md#d-8)) (lead): the rows, the CHANGELOG entry, the gates and the review set; the
  probe's verdict to the developer (DEC-12): any row's median over 1,000 ms at 12,260, the todo
  "text index EPIC" below is opened with the numbers; PR `feat: serve search by words over REST and the kit`.

## 3. After merge

- [ ] 3.1 ([D-1](design.md#d-1) to [D-8](design.md#d-8)) `openspec validate search --strict`; the change archived by `spec-stewardship` (lead).

## Open issues

- [x] Q-22 and Q-B13-1 to Q-B13-4: answered by the developer, option (a) each, 2026-12-05
  (`inputs/qa.md`).
- [ ] A text index EPIC (DEC-3, DEC-12): open it when the probe or the guard crosses the trigger;
  it chooses among jena-text with configured databases, a store with its own index and an external
  engine, and must keep DEC-6 (no lag) or re-open it with the developer.
- [ ] Vector search (DEC-1, F-P4-022): a further Catalogue operation with its own plan, when a
  story needs semantic search; needs an embedding model choice.
- [x] An MCP `search` tool on B8's read group (DEC-11): recorded once, in `mcp-surface`'s
  `tasks.md` § Open issues (economy pass, 2026-12-19); not built.
- [ ] Search of owned parts' text (DEC-4): when a story needs words inside parts.
- [ ] B6 (`split-the-api-kit`) moves search with lookup: if search merges first, B6's task 2.3
  (`kit_lookup.py`) takes `ServiceKit.search` and `searches`, and its stage 3 the search route
  and `TenantOpenApi.search`. Why: [DD-1](design.md#delivery-decisions) put them in today's
  homes; tell B6's lead before its stage 2 brief.
- [ ] Case folding beyond ASCII and accented Latin on Fuseki against rdflib (RISK-2): if a
  disagreement is reported.
- [x] Re-map the three input-rule tests of `tests/unit/api/test_searches.py` (text and word
  count, the type refusal, the limit and offset ranges) from "paged within the window" to the
  rp-service-api scenarios "a window too deep" and "not a language tag", in task 2.1. Why: the map
  should say paging is proven by paging tests (DD-7 F-1.3).
- [ ] One rows builder shared by `Lookups` and `Searches`, and a public `labels_key(rows)` in
  `lookup_query.py` in place of the private `_key` and `_label` imports, when B6 moves lookup (lookup
  is a no-go here). Why: `Searches._iri` and `_rows` repeat lookup's, and `search_query.py` reaches
  into lookup's private helpers (DD-4 (1), DD-7 F-1.5, F-1.6). With it, `search_query` takes the
  registry terms from `registry_terms` (DD-11 L5-W1).
- [ ] The ASCII-digits check for `limit` in `catalogue_routes._lookup_asked`, as search's
  `search_routes._DIGITS` does (search's done in stage 2, DD-12), with route cases `limit=1_0`,
  `limit=+5`. Why: Python's `int` reads them as numbers where 400 is meant; lookup is a no-go of
  this EPIC, so it waits for the next change to lookup (DD-11 L1-W1, L2-S1).
- [ ] `minimum_cardinality: 1` on `SearchPlan.search_words` (`make generate`) and one line in
  `Catalogue.search`'s docstring. Why: an empty word list sent to the port writes a malformed query
  or answers every root of the types; only `Searches` refuses it today (DD-11 L3-W1).
- [x] The OpenAPI descriptions of `search_parameters` from `MAX_WORDS` and `SEARCH_WINDOW`, not
  literal 8 and 1,000. Why: they drift when a limit changes (DD-11 L4-W1).
- [x] A `search_query` case with a hostile `search_language` (`en") } #`), with the next query
  change. Why: only the service's `LANG_TAG` is tested against it; the query layer should hold on
  its own (DD-11 L1-S1).

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 0.3 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 · [x] 2.1 · [x] 2.2 ∥ [x] 2.3 · [ ] 2.4 · [ ] 3.1

## Verification

Each spec scenario of `specs/` maps to a test in `tests/audit/scenario-map.csv`; `make check-all`
and `make test-containers` green at each stage with every existing test unchanged; the probe's
numbers in `evidence/search-timing.md`; `openspec validate search --strict` green.
