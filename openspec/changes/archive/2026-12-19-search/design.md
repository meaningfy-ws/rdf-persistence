<!-- Parent EPIC: search (proposal.md), backlog B13. Decisions DEC-1 to DEC-13 in proposal.md. -->

# Design: Search by the words in an aggregate's text

## Context

Today (`develop` at `0353cee86`, re-read 2026-12-06, [DD-1](#delivery-decisions)) the only read by
text is the lookup: `Lookups.find` (`api/services/lookup.py:127-154`) builds a `LookupPlan` and
`SparqlCatalogue.lookup` runs `lookup_query` (`persistence/services/lookup_query.py:72`), one
`CONTAINS(LCASE(STR(?value)), LCASE($text))` of the whole text over label and `rp_lookup` slots.
A second summary read labels the hits (`Lookups._labelled`, `:156-177`). Access enters as the
plan's `hidden_graphs` (`AccessPolicy.visible_graphs(...).hidden`, `Lookups.plan`, `:123`) and the
slots `AccessPolicy.readable_slots` allows (`Lookups._rows`, `:85-105`).

This PLAN is written against that `develop`: B4 (`split-the-session`, archived) and B5 stages 1
and 2 (`enforcement-in-the-core`, #883) merged; B6 (`split-the-api-kit`) not started. Names it
uses, each read in the code: `SessionScope` (`persistence/services/session_scope.py:69`);
`GuardedCatalogue` (`persistence/services/scope_guard.py:71`); `AccessPolicy.visible_graphs(caller,
access) -> Visibility` whose `hidden` is a sorted, optional list (`access/services/policy.py:165`),
`AccessPolicy.readable_slots(caller, access, cls) -> frozenset[str] | None`, always `None` until
`fine-grained-access` (`:190-199`); `ServiceKit.lookups` and `ServiceKit.lookup`
(`api/entrypoints/kit.py:777-805`); `ServiceKit.caller_session` (`kit.py:977`), whose body is
`gate.tenant_access` then `checked_session` (`api/entrypoints/caller_sessions.py:54-77`). B5 stage 3
touches none of these. Task 0.3 re-reads them only if B6 or `split-the-themes` stage 2 to 5 merges
first (RISK-4).

## Goals / Non-Goals

**Goals:** a caller finds, in one tenant, the aggregates whose search slots hold every word of a
text, ranked and paged under the policy, through the Catalogue, the kit and REST; the search
slots come from the model; the cost is guarded and measured on a tenant ten times the spike's.

**Non-Goals:** a text or vector index, any new adapter, port or dependency; any change to lookup
or listings; stemming, accents, relevance; search of owned parts or files; an MCP tool
(proposal, *No-gos*).

## Decisions

### D-1

**The model** (DEC-2, DEC-4, DEC-10; generated contracts, option B). Every class below is LinkML,
generated; no hand-written dataclass carries these concepts (P-0007).

| File | Element | Content |
|---|---|---|
| `model/rp_core.yaml` (`RpAnnotation`, after `rp_lookup`) | `rp_search` | meaning `rp:AnnotationSearch`; description: "Slot annotation, `true` on a text or language-string slot, or on its `slot_usage` in a class, that the class's search reads besides its lookup slots. A subclass inherits it." |
| `model/technical/persistence/rp_persistence_services.yaml` | `SearchPlan` (`rp:SearchPlan`) | slots `search_words` (string, multivalued, required; the count of 1 to 8 is the service's check, D-5, not a model constraint), `lookup_types` (reused, Python `types`), `lookup_rows` (reused, range `LookupRow`, Python `rows`), `search_language` (string, optional), `hidden_graphs` (reused), `limit` (reused, required, 1 to 200), `offset` (reused, required, 0 or more) |
| same | `SearchHits` (`rp:SearchHits`) | slots `hit_roots` (uri strings, multivalued, ordered, required, may be empty) and `has_more` (boolean, required) |
| `model/technical/api/rp_api_entrypoints.yaml` | `SearchPage` (`rp:SearchPage`) | `items` (range `LookupItem`, inlined as list, required), `next_offset` (slot_uri `rp:nextOffset`, integer, minimum 1, optional) |

`LookupRow.row_kind` (`LABEL`, `MARKED`) is reused as is: a search row is `LABEL` for a label
slot and `MARKED` for every other search slot. The reused slots keep the aliases they generate on
`LookupPlan` (`rp_persistence_services.yaml:495`, `:509`): `plan.types`, `plan.rows`.

### D-2

**The search slots** (DEC-4). `schema/services/served_structure.py` gains, beside `lookup_slots`
(`:223`) and with its `_marked_slots` (`:209`):

```python
def search_slots(view: SchemaView, cls: ClassDefinition) -> list[SlotDefinition]:
    """The slots a search of ``cls`` reads: its lookup slots, then the slots it marks ``rp_search`` (DEC-4)."""
    found = [*lookup_slots(view, cls), *_marked_slots(view, cls, RpAnnotation.RP_SEARCH)]
    return list({str(slot.name): slot for slot in found}.values())
```

`served_structure.py` is not in `library_interface.READING`, so it is no manifest input; the model
files, `hard.py` and `books.yaml` of task 1.1 are (tasks preamble).

Generation: `_mark_problems` (`rdf_persistence_generation/checks/hard.py:451-462`) adds the pair
`(RpAnnotation.RP_SEARCH, _search_reason(view, slot, listable))`. New `_search_reason` answers
`f"{name!r} is the identifier, which is never a search slot"` for the identifier and otherwise
`_lookup_reason`'s answer (`:437-449`; its identifier wording speaks of lookup). It adds no import
from `rdf_persistence` (`generator-boundary`'s allowed-import test). So an `rp_search`
mark on the identifier, an owned part, a slot the listing does not take or a non-string slot is
refused with the message form `rp_search: slot <reason>`, naming the class.

### D-3

**The port** (DEC-2, DEC-6). `Catalogue` (`catalogue.py:58`) gains:

```python
async def search(self, plan: SearchPlan) -> SearchHits:
    """The roots holding every word of ``plan``, best first: ``plan.limit`` of them after ``plan.offset``,
    and whether another follows (DEC-5, DEC-10). Leaves out every root in ``plan.hidden_graphs``
    before ordering and paging; reflects every commit that returned before the call (DEC-6).

    Raises:
        DatabaseGone: The tenant database does not exist.
        StoreUnavailable: The store does not answer.
    """
```

- `SparqlCatalogue.search`: when `plan.rows` is empty, `SearchHits(hit_roots=[], has_more=False)`
  without a query; else `roots = _unique(await self._rows(search_query(self._registry, plan)))`,
  answered as `hit_roots=[str(r) for r in roots[: plan.limit]]`, `has_more=len(roots) > plan.limit`.
- B5's `GuardedCatalogue.search` (`scope_guard.py`): `return await
  self._inner.search(self._hiding(plan))`, as its `lookup` does; `_hiding`'s type parameter
  becomes `(ListPlan, LookupPlan, SearchPlan)`. A search enumerates the tenant, so outside a
  trusted block `_hiding` calls `guard.require_listing()` (raises `Forbidden`) and sets
  `hidden_graphs` to the sorted union of the plan's and `guard.hidden()` (`None` when empty);
  inside one the plan passes unchanged.

### D-4

**The query** (DEC-3, DEC-5, DEC-7, DEC-8). New `persistence/services/search_query.py`, built with
the helpers `lookup_query.py` uses (`fill`, `fragment`, `term`, `term_list`, `join`, `union`,
`order_by`, `count`); every word and the language go in as `term(Literal(...))`, so no text can
change the query.

```sparql
SELECT ?root WHERE {
  { SELECT ?root (MIN(?group) AS ?best) (MIN(?k) AS ?key) WHERE {
      { SELECT DISTINCT ?root ?graph ?type ?group WHERE {
          GRAPH $registry { ?graph $p_kind $aggregate ; $p_owned_by ?root }
          FILTER (?graph NOT IN ($hidden))
          GRAPH ?graph { ?root a ?type } VALUES ?type { $types }
          # one per word w_i, all required (DEC-5):
          FILTER EXISTS { GRAPH ?graph { ?root ?p ?v } VALUES (?type ?p) { $rows }
                          $lang_filter FILTER (CONTAINS(LCASE(STR(?v)), LCASE("w_i"))) }
          # group 1 when the label rows hold every word (same $lang_filter), else 2:
          BIND (IF(EXISTS { …label rows, w_1… } && … && EXISTS { …label rows, w_n… }, 1, 2) AS ?group)
      } }
      $key            # lookup's _KEY fragment, joined to the matched roots only
    } GROUP BY ?root HAVING (BOUND(?root)) }
  BIND (STR(?root) AS ?root_key)
  BIND (!BOUND(?key) AS ?key_absent)
} ORDER BY ?best ?key_absent ?key ?root_key OFFSET $offset LIMIT $limit_plus_one
```

- The word filters sit in an inner `SELECT DISTINCT`, so they run once per matched root and type,
  not once per label value the `$key` OPTIONAL adds (two per root in a bilingual fixture).
- `$rows` are `(?type ?p)` pairs of every row; the label EXISTS use the `LABEL` rows only. A plan
  with no `LABEL` row writes `BIND (2 AS ?group)`, and `$key` is then empty, as
  `lookup_query._key` writes it (`lookup_query.py:107-110`; rdflib refuses an empty `VALUES`), so
  such hits order by IRI (TC-1.2-15).
- `$lang_filter`, only when `search_language` is set: `FILTER (LANG(?v) = "" || LANGMATCHES(LANG(?v), "<tag>"))`,
  in every word EXISTS and every label EXISTS, so with `lang=en` a German label never ranks a root
  into group 1. The order key (`$key`) reads every label value, whatever the language, as lookup's.
- An empty `$hidden` list writes `NOT IN ()`, as `lookup_query` does today.
- `$limit_plus_one` is `plan.limit + 1` (D-3 reads the extra row as `has_more`).

### D-5

**The service** (DEC-5, DEC-8, DEC-9, DEC-10). New `api/services/search.py`:

- Constants: `MAX_WORDS = 8`, `SEARCH_WINDOW = 1000`; `MAX_TEXT` and `DEFAULT_LIMIT` imported from
  `lookup.py`, `PAGE` from `rdf_persistence/persistence/services/listing.py` (`:67`); `LANG_TAG = re.compile(r"[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*")`.
- `words(text) -> list[str]`: `text.split()`, then distinct by `str.lower` (the fold closest to the
  query's `LCASE`; `casefold` would merge "Straße" and "STRASSE", which `LCASE` keeps apart), first
  spelling kept, in text order.
- `class Searches` takes the `SchemaView`, a `Lookups` (composition) and the `AccessPolicy`
  (`search_slots`, `label_slots` and the IRIs need the view; a class's IRI is
  `str(view.get_uri(cls, expand=True))`, a slot's predicate `str(view.get_uri(slot, expand=True))`,
  as `Lookups._iri` and `Lookups._rows` write them). `find(catalogue, caller,
  access, text, types, lang, limit, offset) -> tuple[list[dict[str, Any]], int | None]`:
  1. Refuse with `BadQuery` (one message naming the rule broken): `text` not 1 to `MAX_TEXT`
     characters or only white space; more than `MAX_WORDS` distinct words; `limit` not 1 to
     `PAGE`; `offset` below 0; `offset + limit` over `SEARCH_WINDOW`; `lang` given and not a full
     match of `LANG_TAG`. A `type` no served path: `Lookups.scope` raises it.
  2. Scope and classes: `lookups.scope(types)`, `lookups.classes(scope)`.
  3. Rows: for each class, `policy.readable_slots(caller, access, cls)`; each slot of
     `search_slots` the caller may read (`readable` is `None`, or holds its `json_name`, as
     `Lookups._rows` filters, `lookup.py:93-94`), `LABEL` when it is one of `label_slots`, else
     `MARKED`.
  4. `SearchPlan(search_words=words, types=…, rows=…, search_language=lang,
     hidden_graphs=policy.visible_graphs(caller, access).hidden or [], limit=limit,
     offset=offset)`, as `Lookups.plan` builds it (`lookup.py:123`); `hidden` is sorted by the
     policy (`policy.py:168`), so the query text is deterministic.
  5. `hits = await catalogue.search(plan)`; no hits: `([], None)`; else
     `items = await lookups.labelled(catalogue, caller, access, plan.types, plan.hidden_graphs,
     scope, [URIRef(r) for r in hits.hit_roots])` and `next_offset = offset + limit` when
     `hits.has_more`, else `None`.
- `Lookups` changes, pure refactors (lookup's tests prove them unchanged): `_classes` → `classes`;
  `_labelled(catalogue, caller, access, plan, scope, roots)` → `labelled(catalogue, caller, access,
  types, hidden, scope, roots)`, and `_label_plan` likewise take `types` and `hidden` instead of
  the `LookupPlan`; `find` passes `plan.types, plan.hidden_graphs`.

A hit gone or relabelled between the two reads is left out or shows its new label, as lookup
does (`lookup.py:167-168`); a page may then hold fewer than `limit` items while `next_offset` is
set. Accepted (RISK-3).

### D-6

**The kit and the route** (DEC-9, DEC-11).

Homes are today's ([DD-1](#delivery-decisions)): B6 has not split the kit or the router, and moves
search with lookup when it does.

- `ServiceKit.searches` in `api/entrypoints/kit.py` (a property beside `lookups`, `:777-779`):
  `Searches(self.view, self.lookups, self.policy)`, so a test that swaps the rules swaps both.
- `ServiceKit.search(tenant, caller, text, types=None, lang=None, limit=DEFAULT_LIMIT, offset=0)
  -> SearchPage`, beside `ServiceKit.lookup` (`:781-805`) and in its shape:
  `access = await self.gate.tenant_access(caller, tenant, Action.READ)`, then
  `async with self.checked_session(caller, access) as session`, calling
  `self.searches.find(session.catalogue, caller, access, …)`, so the session's `GuardedCatalogue`
  applies too. These two calls are `caller_session`'s body (`caller_sessions.py:54-77`); the kit
  makes them itself because `Searches` needs `access` (DEC-9 holds). Docstring raises as
  `lookup`'s plus the window and language rules.
- `add_search_route(router, kit, docs)` in `api/entrypoints/catalogue_routes.py` beside
  `add_lookup_route` (`:238`), `SEARCH_ROUTE = "rp-search"`, `GET /{tenant_segment}/{t}/rp-search`,
  mounted in `build_router` (`router.py:1136`) on the line after `add_lookup_route`'s (`:1158`).
  Query parameters, read by a new `_search_asked(request)` beside `_lookup_asked` (`:218`) and in
  its form: `text` (required, once), `type` (repeatable), `lang`, `limit`, `offset` (each at most
  once; `limit` and `offset` whole numbers). A missing `text`, a parameter given twice or a value
  that is not a whole number answers `400 bad-query`; the ranges are `Searches.find`'s to check. JSON only
  through `accepted_among`, as `lookup_page` (`:254`, `:268`); 406 otherwise. Answer:
  `SearchPage`, `next_offset` omitted when absent. OpenAPI: a new `TenantOpenApi.search()` beside
  `TenantOpenApi.lookup()` (`api/entrypoints/openapi.py:498`), passed to `add_search_route` by
  `build_router` as `lookup()` is, and `search_parameters()` and the 200 schema (the generated
  `SearchPage` component) in `catalogue_openapi.py` beside `lookup_parameters()` (`:166`).

### D-7

**The conformance suite** (DEC-13). New `rdf_persistence/testkit/search_conformance.py`, like
`store_conformance.py`: async functions taking `(catalogue: Catalogue, store: Store, dataset: str,
registry: URIRef)`, each seeding its own aggregates by `INSERT DATA` (registry rows with
`REGISTRY_KIND` aggregate and `REGISTRY_OWNED_BY`, one graph per aggregate, `example.org` IRIs) and
building its `SearchPlan` itself. Functions, one per TC of task 1.2: `every_word_is_required`
(TC-1.2-1), `words_may_sit_in_one_value` (-2), `labels_holding_every_word_come_first` (-3),
`case_is_ignored` (-4), `a_language_narrows_the_values` (-5), `a_language_takes_its_sub_tags`
(-6), `a_hidden_graph_is_left_out` (-7), `a_type_out_of_scope_is_left_out` (-8),
`the_window_pages_and_says_more` (-9), `no_rows_answers_nothing` (-10, the answer only),
`a_word_is_only_text` (-11), `marked_rows_alone_order_by_iri` (-15). Run by `tests/unit/persistence/test_search_conformance.py` (the
testkit's `FakeStore`, `testkit/fake_store.py:46`, unit lane; it also checks, for TC-1.2-10, that
`len(store.sent("query"))` (`Instrumented.sent`, `testkit/fake_instruments.py:35`) did not change; and TC-1.2-4b, -4c through two more functions,
`accented_case_is_ignored` and `a_word_is_no_pattern`, run on both stores) and `tests/integration/store/test_catalogue_search.py` (Fuseki, integration
lane, every function).

### D-8

**Cost** (DEC-12).

- Perf guard: `tests/perf/store/test_catalogue_budgets.py` gains
  `test_a_search_across_every_class_keeps_its_first_median`: `rp-search?text=desert%20planet`
  (two words; task 2.3 makes the fixture's descriptions hold them in a share of the entries) over
  every class on the 1,226 fixture, 3 warm-ups and 20 runs through `timed`, asserting the median at
  most `SEARCH_MEDIAN_MS = 1.5 * SEARCH_FIRST_MEDIAN_MS`, the first measured median written in by
  the lead in task 2.3. The 1.5× form is lookup's guard's (`LOOKUP_MEDIAN_MS`, `:31-32`); the skip
  while the constant is `None` is new to this guard (lookup's constant is set).
- Probe: `openspec/changes/search/evidence/probes/probe_search_timing.py`, run once by the lead on
  the `fuseki` test container, on `catalogue_fixture.entries()` at 1,226 and at ten times each
  class count (12,260). It calls `SparqlCatalogue.lookup` and `SparqlCatalogue.search` directly
  through a `FusekiStore` client, with plans built as the services build them, as the
  catalogue-port spike did (no HTTP, no framing: query time only). Rows, each median and p95 of 20
  runs after 3 warm-ups: lookup `d` and `dun`; search `desert`, `desert planet`, the four words
  `long description catalogue entry` (all in the fixture's `DESCRIBE` text,
  `catalogue_fixture.py:49-50`, so every entry whose description is a search slot matches: the
  books and pamphlets, 1,000 of 1,226 and 10,000 of 12,260, the worst case the fixture's schema
  allows; magazines mark it `rp_summary` only, authors have none), and `desert planet` with
  `lang=en`; every class, labels and marked slots. The fixture writes "desert planet" into the
  English description of a quarter of the entries (every fourth, task 2.3). Run by the lead once, on an idle machine
  (no other test lane or session running), with the `fuseki` test container up:
  `uv run --all-extras python openspec/changes/search/evidence/probes/probe_search_timing.py temp/search-timing.json`.
  Results to `evidence/search-timing.md`. Verdict: any row's median over 1,000 ms at 12,260 opens
  the text-index EPIC (DEC-12); otherwise F-P1A-019 is recorded as measured and within budget.

## Algorithm / approach

### Worked example: words, not a substring

Seeded: book B1 labelled "Dune" with description "The desert planet Arrakis"; book B2 labelled
"Desert Planet" with no description; pamphlet P1 labelled "Planets" with description
"a desert guide". `Book.description` is marked `rp_search`; `Pamphlet.description` is marked
`rp_lookup` (so it is a search slot too).

| Text | Lookup today | Search |
|---|---|---|
| `desert planet` | B2 only (its label contains the whole string; B1's description is no lookup slot) | B2 (group 1: its label holds both words), then B1 (both words in its description) and P1 ("planet" inside its label "Planets", "desert" in its description), group 2, ordered by label: "Dune", "Planets" |
| `dune desert` | nothing | B1 (group 2: "dune" in the label, "desert" in the description) |
| `arrakis` | nothing (description not a lookup slot of Book) | B1 |

### Worked example: language

Term T1 with label `"Wüste"@de`, `"Desert"@en` and definition `"arid land"@en`, `"trockenes Land"@de`.
`text=land` finds T1; `text=land&lang=en` finds T1 ("arid land"); `text=trockenes&lang=en` finds
nothing; `text=trockenes&lang=de` finds T1.

### Worked example: under the policy

Caller C holds `read` on library L1 with a read Prohibition on B1's graph. `text=desert` answers
B2 and P1 only, `next_offset` absent, and nothing says that a hit was left out. With `limit=1`:
B2, `next_offset` 1; with `limit=1&offset=1`: P1, no `next_offset`. This example is TC-1.3-7;
TC-1.2-7 and TC-2.1-6 prove that a hidden hit after the last visible one never sets `has_more`.

### Anti-patterns

- Filtering hits after the query, or answering a count: leaks hidden matches (DEC-9).
- A second matcher in Python for tests: two behaviours to keep equal (DEC-13).
- Building the query by string concatenation of the text: every word goes through `term(Literal())`.
- Calling `tenancy.tenant_session` or `kit.session` for a caller: B5's contract forbids it
  (`enforcement-in-the-core` DEC-12). Instead `gate.tenant_access`, then `checked_session` (D-6).
- Reading search slots from a hand-written list or generated per-class code: they come from the
  schema at start-up (option B).
- Changing `lookup_query.py` or the lookup's order to share code: lookup is a no-go. Instead
  `search_query.py` imports its helpers and `_key` as they are (D-4).

## Error matrix

| Case | Where | Answer (kit) | REST |
|---|---|---|---|
| `text` missing, empty, only white space, or over 200 characters | `Searches.find` | `BadQuery` | 400 `bad-query` |
| more than 8 distinct words | `Searches.find` | `BadQuery` | 400 |
| `limit` not 1 to 200, or not an integer | `Searches.find` / route | `BadQuery` | 400 |
| `offset` below 0 or not an integer, or `offset + limit` over 1,000 | `Searches.find` / route | `BadQuery` | 400 |
| `lang` not a language tag (`en_GB`, `e n`, 9 letters) | `Searches.find` | `BadQuery` | 400 |
| `type` not a served path | `Lookups.scope` | `BadQuery` | 400 |
| `text` missing, or `text`, `lang`, `limit` or `offset` given twice | `_search_asked` | - | 400 `bad-query` |
| the caller may not list the tenant (guard's `require_listing`) | `GuardedCatalogue.search` | `Forbidden` | 403 |
| `Accept` not JSON (JSON-LD included) | route | - | 406 |
| tenant unknown or invisible to the caller | gate | `NotFound` | 404 |
| caller sees the tenant but may not read it | gate | `Forbidden` | 403 |
| no search slot the caller may read in scope | `SparqlCatalogue.search` | empty page, no query | 200, `items: []` |
| a word matches only a hidden aggregate | the query | not answered, no count | 200 without it |
| a word matches only hidden aggregates beyond the page (`limit=1`) | the query | no `has_more`, no `next_offset` (the filter runs before the window) | 200 without `next_offset` |
| a word in one Unicode normal form, the value in the other ("wüste" NFC against NFD) | the query (no normalisation, on either store) | not found; accepted, a no-go of this EPIC | 200 without it |
| a word holding regex or SPARQL characters (`a.c`, `") }`) | the query (`CONTAINS` on a literal) | matched as plain text only | 200 |
| tenant database dropped | store | `DatabaseGone` | 404 `not-found` (`api/entrypoints/problems.py:105`) |
| store down | store | `StoreUnavailable` | 503 `unavailable` (`problems.py:135`) |
| a hit deleted between the hits read and the label read | `Lookups.labelled` | left out, page shorter | 200 |
| `rp_search` on the identifier, an owned part, an unlisted or a non-string slot | generation | refused, naming class and slot | - |

## Risks / Trade-offs

Asked (R-0002): what outside this work could change, who is hurt and how badly, what we do, what
we accept.

- **RISK-1** Search on a large tenant is slow: each word is a scan of the search slots of every
  aggregate in scope (F-P1A-019). Likelihood medium on tenants beyond a few thousand aggregates;
  impact a slow page for authors, no wrong answer. Mitigation: at most 8 words, the perf guard,
  the probe at 12,260 and DEC-12's trigger, which opens the index EPIC with numbers. Accepted:
  until then search costs what lookup costs, times the words.
- **RISK-2** Fuseki and rdflib may fold case differently for letters whose lower case depends on
  context or on the engine's Unicode tables (Java's `toLowerCase` against Python's `str.lower`;
  unverified for any named letter), so the fake and Fuseki may disagree on such text. Likelihood
  low, impact a missed hit for those letters. Mitigation: the conformance suite runs on both stores
  with ASCII (TC-1.2-4) and accented Latin (TC-1.2-4b, `WÜSTE` against "wüste"); a disagreement
  found later is a todo. Accepted for the rest. Unicode normalisation is not done (error matrix).
- **RISK-3** A hit relabelled or deleted between the two reads (D-5) makes a page shorter than its
  limit while `next_offset` is set. Likelihood low, impact one short page. Accepted, as lookup
  accepts it.
- **RISK-4** Another change moves a module this PLAN edits before a stage starts: B6 splits
  `kit.py`, `router.py`, `openapi.py` and moves the lookup route; `split-the-themes` stage 3 splits
  `schema_structure.py` (whose `label_slots` D-2 and D-5 call). B4 and B5's names are read in the
  code (Context, DD-1). Likelihood medium, impact a task re-pointed. Mitigation: task 0.3 re-reads
  the moved symbols and folds the new homes into D-2, D-5 and D-6 before the first brief; when
  search merges first, B6 moves it with lookup (open issue in `tasks.md`).
- **RISK-5** Consumers expect lookup to become search, or search to replace lookup. Likelihood
  low, impact confusion. Mitigation: the how-to says which to use (a picker: lookup; words in text:
  search).
- **RISK-6** Users find the unindexed search too slow before the probe's trigger fires. Likelihood
  low (the developer chose the SPARQL match, Q-B13-1 (a)), impact a slow page on a large tenant.
  Mitigation: DEC-12's probe and guard; a median over 1 s opens the separate text-index EPIC, and
  the port and plan stay valid under any index.

## Open Questions

None. Q-22 and Q-B13-1 to Q-B13-4 answered, option (a) each, 2026-12-05 ([inputs/qa.md](inputs/qa.md)).

## Delivery decisions

- **DD-1 The PLAN re-read against `develop` at `0353cee86`** (planner, 2026-12-06, before the
  re-score). Since the PLAN was written, B4 and B10 were archived, `split-the-themes` stage 1
  (#870), B5 stage 1 with the DD-20 fix (#855) and B5 stage 2 (#883) merged; B6 has started no
  task. Folded in: (1) search no longer waits for B6: D-6 puts `search` on `ServiceKit` in
  `kit.py` and the route in `catalogue_routes.py`, beside lookup's, so stage 1 can start once B5
  is done; the proposal's *Dependencies and position* and DEC-11 say so. (2) `GuardedCatalogue`
  is in `scope_guard.py` and its `_hiding` calls `require_listing()` and leaves a trusted plan
  alone (D-3, TC-1.2-12). (3) `lookup_slots` moved to `served_structure.py`, no manifest input:
  `search_slots` goes beside it (D-2, task 1.1). (4) `Visibility.hidden` is already sorted and
  optional: D-5 copies `Lookups.plan`. (5) `FakeStore` is in `fake_store.py`, `sent` in
  `fake_instruments.py` (D-7). (6) Line anchors re-read. DEC-9's `caller_session` holds: the kit
  makes its two calls itself, as `lookup` does (D-6).
- **DD-2 Task 0.3 at stage 1's start** (lead, 2026-12-06, `develop` at `31bbfa702`). Since
  `0353cee86` only B5 stage 3 touched the listed files: `kit.py` (`tenant_access` callers and the
  job ceiling, `76c02f1f5`, `379e7d13c`) and `router.py` (`DocumentApi`, `67b2bfa62`). No symbol
  named in D-2, D-3 or D-5 changed. D-6's homes hold; its `kit.py` anchors moved: `lookups` `:785`,
  `lookup` `:789`, `caller_session` `:971`; `build_router` `:1136` and `add_lookup_route`'s mount
  `:1158` unchanged. Nothing else to fold in.
- **DD-3 Unset multivalued plan slots are `None`** (lead, task 1.1). The generated `SearchPlan`,
  like `LookupPlan`, defaults an unset multivalued slot to `None`, not `[]`; TC-1.1-3 reads
  "absent" and its test asserts falsy. Consumers already guard it: D-5 builds the plan with
  `... or []`, as `Lookups.plan` does. No model change.
- **DD-4 Task 1.2 as built** (lead). (1) `search_query.py` reuses `lookup_query._key` and
  `_label` as they are; `_key` is typed for a `LookupPlan` and reads only `plan.rows`, so the call
  carries `# type: ignore[arg-type]`. A public `labels_key(rows)` would be cleaner but changes
  `lookup_query.py`, a no-go here; left as is. (2) A plan with rows and no `types` would write an
  empty `VALUES`, which rdflib refuses; no guard, since `Searches.find` always sets both (D-5).
  (3) The conformance suite has one more function than D-7 lists,
  `a_label_in_another_language_does_not_rank_first`, for TC-1.2-14, which D-7 did not name.
  (4) Spec markers re-mapped per scenario after `make check-map CHANGE=search` showed the 1.1 and
  1.2 tests marked by requirement or by one scenario only.
- **DD-5 Repository guards the first full gates caught** (lead, task 1.4; `make check-all` on
  `a0a82fc20`, 4 failed, `make test-containers` green). The builders' narrow checks never ran
  these four repository-wide tests: (1) module size: `hard.py` 677 lines over its ceiling 667, so
  the ceiling is raised to the new count in `test_module_size.py` (the guard allows it in the
  diff); `sparql_catalogue.py` 308 over the limit 300, a new over-limit module, so its
  search-only helper code moves into `search_query.py` (the search concern) rather than a new
  ceiling, and likewise `testkit/search_conformance.py` (307) is split by concern, its seeding and
  plan helpers apart from the scenario functions; (2) the shape snapshot gains `SearchPlan`, `SearchHits`, `SearchPage`
  (`make refresh-snapshot`, diff reviewed); (3) `LAYOUT` rows for `api.services.search` and
  `persistence.services.search_query`; (4) PD-1's test assumed `Book` has no `description`
  `slot_usage`; task 1.1 authors one (D-1), so the test now asserts that slot_usage holds only the
  authored `rp_search` annotation, nothing a default added. Its intent is kept.
  The second full gates (`05d0af7a1`: unit and feature lanes green, `make test-containers` green)
  stopped at the generator lane, 6 failed, again task 1.1's follow-ons: (5) `rp_search` gets the
  `BOOLEAN` allowed-value rule beside `rp_lookup` (`checks/hard.py:131`, a generator input:
  `make generate`; `hard.py`'s ceiling moves to its new count); (6) the asciidoc test of `Book`'s
  slots and (7) the served TypeScript golden take the new mark (`make refresh-served-golden`, diff
  reviewed: `rp_search` only); (8) the lock planted-fault tests merge into `Book`'s existing
  `slot_usage`, as task 1.1's `_plant` does in `test_listing_marks.py`.
- **DD-6 Stage 1 review set** (lead). One grouped L2+L3 pass per stage and the full review once at
  the epic's end, by this repository's rule P-0005 (`develop/agents.adoc#challenge`), which
  overrides `epic-delivery`'s MEDIUM default of two grouped runs; then the checker.
- **DD-7 Stage 1 review findings** (lead; `result: stage=1 role=reviewer lens=L2+L3 findings=6`).
  Accepted, re-labelled Critical: **F-1.2** (reviewer W2, `api/services/search.py:114`) at the
  window's edge `next_offset` pointed to a page the service refuses (`offset=980, limit=20` with a
  1,001st hit answered `next_offset=1000`, whose request is a `BadQuery`). Reason for the re-label:
  a wrong answer, since a client following the answer's own `next_offset` is refused, against
  DEC-10. Decision: no `next_offset` once `offset + limit` reaches `SEARCH_WINDOW`; the window is
  the cap (DEC-10: a search page is read by a person, not walked). Tested in TC-1.3-3's window
  case. Under the floor, one line each:
  - F-1.1 (W1) no gate run on the head: answered by the second full gates on `05d0af7a1`.
  - F-1.3 (S3) three input-rule tests mapped to "paged within the window": todo, stage 2 re-maps
    them to "a window too deep" / "not a language tag" when those scenarios get their tests.
  - F-1.4 (S4) `Searches` never runs over a `GuardedCatalogue` in stage 1: stage 2's TC-2.1-6
    covers the combined path through `kit.search`.
  - F-1.5 (S5) `Searches._iri`, `_rows` repeat `Lookups._iri`, `_rows`: todo, one shared rows
    builder when B6 moves lookup.
  - F-1.6 (S6) private `_key`, `_label` imported from `lookup_query`: DD-4 (1), the same todo.
- **DD-8 D-6's homes after B6 and B7** (lead, stage 2 start, `develop` at `2c28efdee`). B6
  (`split-the-api-kit`) split the kit and the router; B7 (`typed-ts-client`) added
  `PagePosition`. Folded in, superseding D-6's file anchors: (1) `Searches` and `search` live in
  `KitLookup` (`api/entrypoints/kit_lookup.py`, beside `lookups` `:33` and `lookup` `:38`), and
  `ServiceKit` keeps thin delegates `searches` and `search` beside `lookups` `:441` and `lookup`
  `:445` (`kit.py`, 586 lines against its module-size ceiling 595: the delegate's docstring points
  to `KitLookup.search` as `content`'s does, and the ceiling moves only if that is not enough).
  (2) `add_search_route` stays in `catalogue_routes.py` beside `add_lookup_route` (`:229`); it is
  mounted in `route_assembly.build_router` (`:77`) on the line after `add_lookup_route`'s
  (`:107`). (3) `TenantOpenApi` moved to `api/entrypoints/tenant_openapi.py`: `search()` goes
  beside `lookup()` (`:149`); `search_parameters()` and `search_media()` beside
  `lookup_parameters()` (`:165`) and `lookup_media()` (`:200`) in `catalogue_openapi.py`. (4) The
  200 schema is a `$ref` to the generated `SearchPage`, as lookup's is to `LookupPage`; it is no
  `allOf: [PagePosition]` page (DEC-10: no `total`). `ServiceKit.rules` is gone (#941): the kit's
  rules are `kit.policy`. (5) F-1.3 is done in task 2.1: the limit and offset range test maps to
  rp-service-api "a window too deep", the language-tag test to "not a language tag", the text and
  type refusals to the requirement "The router serves a search across types".
- **DD-9 One public name on the kit** (lead, stage 2 start; the owner asked "what is best,
  elegant, robust?" on GitNexus rating `ServiceKit` HIGH, 27 direct users of the class, none of
  whose members change). Chosen: B6's face pattern (`split-the-api-kit` D-2) holds, so search reads
  like lookup; but only `ServiceKit.search` is added. `searches` stays on `KitLookup` (no caller
  outside the kit needs it; a test reaches search through `kit.search`), superseding D-6's
  `ServiceKit.searches`. `lang`, `limit` and `offset` are keyword-only on `KitLookup.search` and
  `ServiceKit.search`, so two integers cannot be swapped by position. Rejected: no delegate
  (search alone outside the face) and a request model (a LinkML change and `make generate` for one
  call). The owner may overrule.
- **DD-10 Tasks 2.1 and 2.3 as built** (lead). (1) The route is in a new
  `api/entrypoints/search_routes.py` (with its `LAYOUT` row), not `catalogue_routes.py`, which it
  would have taken over the 300-line limit; `kit.py`'s ceiling moves 595 to 603 for the delegate;
  `SearchPage` joins `route_doc_constants.TOOLKIT_BODIES` so its `$ref` resolves. (2) The one-off
  measurement's `@manual` scenario is `tests/manual/catalogue_search_timing.feature`, not a
  scenario in `tests/feature/catalogue_search.feature`: `@manual` here tags whole files under
  `tests/manual/`, and the feature module binds every scenario of its file, so a step-less one
  would fail. (3) The probe builds `LookupPlan` and `SearchPlan` as `Lookups.plan` and
  `Searches.find` do (the catalogue-port probe sent hand-written SPARQL, nothing to copy); magazines
  and authors get label rows only, as D-8 says.
- **DD-11 Stage 2 review findings: the epic's full review** (lead; DD-6, P-0005; two grouped runs
  over stage 1's merge `73297bb15` and this branch). `result: stage=2 role=reviewer lens=L1+L2
  findings=6 accepted=0`; `result: stage=2 role=reviewer lens=L3+L4+L5 findings=10 accepted=0`.
  Both confirm D-4 (no text reaches the query but through `term(Literal())`) and DEC-9 (hidden
  graphs and readable slots before paging, no count). No Critical; none re-labelled: no finding
  gives a caller a wrong or leaking answer through the served path. So no fix pass. Under the
  floor, one line each:
  - L1-W1 `_Asked.whole` reads `limit=1_0` or `+5` as a number (Python `int`), where the spec
    says 400; lookup's `_lookup_asked` does the same: todo, one ASCII-digits check for both.
  - L1-S1 no query-layer injection case for `search_language`: the service's `LANG_TAG` and
    `term(Literal())` both hold; todo with the next query change.
  - L2-W1 the guard skips while `SEARCH_FIRST_MEDIAN_MS` is `None` and `evidence/search-timing.md`
    is missing: the lead's measurement in 2.3/2.4, before the PR (not a builder fix).
  - L2-W2, W3 tasks ticks and 2.1's file anchors: the lead ticks them and notes "as built, DD-8
    to DD-10".
  - L2-W4 the `@manual` scenario's map row: settled at 2.4 by `make check-map CHANGE=search`.
  - L2-S1 route cases for `limit=1_0`, empty `type=`: with L1-W1's todo.
  - L3-W1 `Catalogue.search` with empty `search_words` writes a malformed query (label rows) or
    answers every root of the types (marked rows only; hidden graphs still apply, so nothing
    leaks); `Searches` never sends one: todo, `minimum_cardinality: 1` on `SearchPlan.search_words`
    (a generator input, `make generate`) and one line in the port's docstring.
  - L4-W1 the OpenAPI descriptions repeat 8 and 1,000 as text: todo, f-strings from `MAX_WORDS`
    and `SEARCH_WINDOW`.
  - L4-S2 to S4 `find`'s length, the `query = _query` alias, "required, once" wording: style,
    with the next edit of those files.
  - L5-W1 `search_query` builds the registry terms by hand where `registry_terms` exists: todo
    with F-1.5 / F-1.6 (the shared rows builder, `labels_key(rows)`).
  - L5-W2 `LANG_TAG` (2 to 8 letters, D-5) is stricter than `core.domain.lang_string.LANGUAGE_TAG`
    on purpose (the `lang` parameter is a request, not stored data); a one-line comment at the
    next edit says so.
  - L5-S3 each word's label `EXISTS` is evaluated twice: only if the probe shows a cost.
  - L5-S4 the kit face grows per operation: B6's D-2 face holds (DD-9); a question for the
    next kit change, not this EPIC.
  - L5-S5 the probe imports the private `_fuseki_answering`: evidence code, run once; accepted.
- **DD-12 Three todos of DD-11 fixed in stage 2** (lead; the owner, while the stage waited for its
  merge turn: "Yes please"). L1-W1 and L2-S1 for search: `search_routes._Asked.whole` takes ASCII
  digits only (`-?[0-9]+`), so `limit=1_0`, `+5` and ` 5` answer 400; lookup's own check stays a
  todo (lookup is a no-go). L4-W1: `search_parameters`' descriptions come from `MAX_WORDS` and
  `SEARCH_WINDOW` (the served golden unchanged). L1-S1: `test_a_language_stays_inside_its_literal`,
  a guard test (green at once). `result: stage=2 role=fixer findings=3 fixed=3`; the 25-line diff
  read by the lead in place of a reviewer pass (out of proportion for its size).
- **DD-13 The rebase on develop and the measurement** (lead, task 2.4; `develop` at `22de20d9a`,
  after B11 stage 1, listing-queries stage 1 and B8 stage 1). Conflicts were mechanical: both sides
  kept in `catalogue_openapi.py`'s imports, `layout_table.py`, the module-size ceilings
  (`problems.py` is develop's 410) and the CHANGELOG; the served golden refreshed. Search shares
  neither `plan_terms` nor the listing request. `route_assembly.py` came out at 302 lines (develop
  left it at 300), so lookup's and search's registration moved into `catalogue_assembly.py`'s
  `add_catalogue_routes`, leaving `route_assembly.py` at 299 lines. `search_routes.py` was not the home: `catalogue_openapi.py`
  imports it, and it importing `TenantOpenApi` closes a cycle. The perf guard's first median is
  95.0 ms; the probe's worst row is 578 ms at 12,260, so DEC-12's trigger does not fire
  (`evidence/search-timing.md`). `detect_changes`: HIGH, every flagged symbol inside the plan
  (P-0064).
