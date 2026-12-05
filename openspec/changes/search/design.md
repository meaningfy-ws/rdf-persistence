<!-- Parent EPIC: search (proposal.md), backlog B13. Decisions DEC-1 to DEC-13 in proposal.md. -->

# Design: Search by the words in an aggregate's text

## Context

Today (`develop` at `9e2de5aa6`, `inputs/recheck.md`) the only read by text is the lookup:
`Lookups.find` (`api/services/lookup.py:131-158`) builds a `LookupPlan` and `SparqlCatalogue.lookup`
(`persistence/services/sparql_catalogue.py:120-124`) runs `lookup_query`
(`persistence/services/lookup_query.py:72-91`), one `CONTAINS(LCASE(STR(?value)), LCASE($text))`
of the whole text over label and `rp_lookup` slots. A second summary read labels the hits
(`Lookups._labelled`, `:160-181`). Access enters as the plan's `hidden_graphs` and the slots
`AccessRules.readable_slots` allows (`:89-107`).

This PLAN is written against `develop` with B4, B5 and B6 (stages 2 and 3) merged, as the
proposal's *Dependencies and position* states. It uses their names: B4's `SessionScope` and
`GuardedCatalogue` in `persistence/services/session_scope.py` (`split-the-session` D-2, and
`enforcement-in-the-core` task 2.1); B5's `AccessPolicy.visible_graphs(caller, access) ->
Visibility` with `.hidden`, `AccessPolicy.readable_slots(caller, access, cls)` and
`kit.caller_session` (`enforcement-in-the-core` design `:69-78`, `:199`); B6's `KitLookup` in
`api/entrypoints/kit_lookup.py` (`split-the-api-kit` design `:86`). Task 0.3 re-reads each by
symbol before stage 1 (RISK-4).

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
| `model/technical/api/rp_api_entrypoints.yaml` | `SearchPage` (`rp:SearchPage`) | `items` (range `LookupItem`, inlined as list, required), `next_offset` (integer, optional) |

`LookupRow.row_kind` (`LABEL`, `MARKED`) is reused as is: a search row is `LABEL` for a label
slot and `MARKED` for every other search slot. The reused slots keep the aliases they generate on
`LookupPlan` (`rp_persistence_services.yaml:481`, `:495`): `plan.types`, `plan.rows`.

### D-2

**The search slots** (DEC-4). `schema_structure.py` gains, beside `lookup_slots` (`:929`):

```python
def search_slots(view: SchemaView, cls: ClassDefinition) -> list[SlotDefinition]:
    """The slots a search of ``cls`` reads: its lookup slots, then the slots it marks ``rp_search`` (DEC-4)."""
    found = [*lookup_slots(view, cls), *_marked_slots(view, cls, RpAnnotation.RP_SEARCH)]
    return list({str(slot.name): slot for slot in found}.values())
```

`schema_structure.py` is an input of every `rp-manifest.json`, so the task that edits it runs
`make generate` (tasks preamble).

Generation: `_mark_problems` (`rdf_persistence_generation/checks/hard.py:450-461`) adds the pair
`(RpAnnotation.RP_SEARCH, _search_reason(view, slot, listable))`. New `_search_reason` answers
`f"{name!r} is the identifier, which is never a search slot"` for the identifier and otherwise
`_lookup_reason`'s answer (`:436-446`; its identifier wording speaks of lookup). So an `rp_search`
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
- B5's `GuardedCatalogue.search` (in `session_scope.py`): the plan with `hidden_graphs` the sorted
  union of the plan's and `guard.hidden()`, passed to the wrapped catalogue (as its `walk` and
  `construct` do).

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
  with no `LABEL` row writes `BIND (2 AS ?group)`.
- `$lang_filter`, only when `search_language` is set: `FILTER (LANG(?v) = "" || LANGMATCHES(LANG(?v), "<tag>"))`,
  in every word EXISTS and every label EXISTS, so with `lang=en` a German label never ranks a root
  into group 1. The order key (`$key`) reads every label value, whatever the language, as lookup's.
- An empty `$hidden` list writes `NOT IN ()`, as `lookup_query` does today.
- `$limit_plus_one` is `plan.limit + 1` (D-3 reads the extra row as `has_more`).

### D-5

**The service** (DEC-5, DEC-8, DEC-9, DEC-10). New `api/services/search.py`:

- Constants: `MAX_WORDS = 8`, `SEARCH_WINDOW = 1000`; `MAX_TEXT` and `DEFAULT_LIMIT` imported from
  `lookup.py`, `PAGE` from `rdf_persistence/persistence/services/listing.py` (`:65`); `LANG_TAG = re.compile(r"[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*")`.
- `words(text) -> list[str]`: `text.split()`, then distinct by `str.lower` (the fold closest to the
  query's `LCASE`; `casefold` would merge "Straße" and "STRASSE", which `LCASE` keeps apart), first
  spelling kept, in text order.
- `class Searches` takes a `Lookups` (composition) and the `AccessPolicy`. `find(catalogue, caller,
  access, text, types, lang, limit, offset) -> tuple[list[dict[str, Any]], int | None]`:
  1. Refuse with `BadQuery` (one message naming the rule broken): `text` not 1 to `MAX_TEXT`
     characters or only white space; more than `MAX_WORDS` distinct words; `limit` not 1 to
     `PAGE`; `offset` below 0; `offset + limit` over `SEARCH_WINDOW`; `lang` given and not a full
     match of `LANG_TAG`. A `type` no served path: `Lookups.scope` raises it.
  2. Scope and classes: `lookups.scope(types)`, `lookups.classes(scope)`.
  3. Rows: for each class, `policy.readable_slots(caller, access, cls)`; each slot of
     `search_slots` the caller may read (as `Lookups._rows` filters, `lookup.py:97-99`), `LABEL` when
     it is one of `label_slots`, else `MARKED`.
  4. `SearchPlan(search_words=words, types=…, rows=…, search_language=lang,
     hidden_graphs=sorted(policy.visible_graphs(caller, access).hidden), limit=limit,
     offset=offset)`; sorted, because `hidden` is a set and the query text must be deterministic.
  5. `hits = await catalogue.search(plan)`; no hits: `([], None)`; else
     `items = await lookups.labelled(catalogue, caller, access, plan.types, plan.hidden_graphs,
     scope, [URIRef(r) for r in hits.hit_roots])` and `next_offset = offset + limit` when
     `hits.has_more`, else `None`.
- `Lookups` changes, pure refactors (lookup's tests prove them unchanged): `_classes` → `classes`;
  `_labelled(catalogue, caller, access, plan, scope, roots)` → `labelled(catalogue, caller, access,
  types, hidden, scope, roots)`, and `_label_plan` likewise take `types` and `hidden` instead of
  the `LookupPlan`; `find` passes `plan.types, plan.hidden_graphs`.

A hit gone or relabelled between the two reads is left out or shows its new label, as lookup
does (`lookup.py:169-173`); a page may then hold fewer than `limit` items while `next_offset` is
set. Accepted (RISK-3).

### D-6

**The kit and the route** (DEC-9, DEC-11).

- `KitLookup.searches` (a property beside `lookups`, as `kit.py:751-754` builds `Lookups` today):
  `Searches(self.lookups, <the kit's AccessPolicy>)`, so a test that swaps the rules swaps both.
- `KitLookup.search(tenant, caller, text, types=None, lang=None, limit=DEFAULT_LIMIT, offset=0)
  -> SearchPage`, and the kit's public delegate `ServiceKit.search` with the same signature. The
  body takes `KitLookup.lookup`'s shape after B5 (the tenant check with `Action.READ`, then
  `kit.caller_session`), calling `self.searches.find(session.catalogue, …)`, so the session's
  `GuardedCatalogue` applies too. Docstring raises as `lookup`'s plus the window and language rules.
- `add_search_route(router, kit, docs)` beside `add_lookup_route`, `SEARCH_ROUTE = "rp-search"`,
  `GET /{tenant_segment}/{t}/rp-search`, mounted where `add_lookup_route` is mounted in
  `build_router`. Query parameters: `text` (one), `type` (repeatable), `lang` (one), `limit`,
  `offset` (integers; a value that is not one answers `400 bad-query`, as `_lookup_asked` does).
  JSON only through `accepted_among`, as `lookup_page` (`catalogue_routes.py:257`); 406 otherwise.
  Answer: `SearchPage`, `next_offset` omitted when absent. OpenAPI: a new `TenantOpenApi.search()`
  beside `TenantOpenApi.lookup()` (`api/entrypoints/openapi.py:496`), passed to `add_search_route`
  by `build_router` as `lookup()` is (`router.py:1157`), and the parameters and 200 schema (the
  generated `SearchPage` component) in `catalogue_openapi.py` beside lookup's.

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
`a_word_is_only_text` (-11). Run by `tests/unit/persistence/test_search_conformance.py` (the
testkit's `FakeStore`, unit lane; it also checks, for TC-1.2-10, that `len(FakeStore.sent("query"))`
(`testkit/fakes.py:86`) did not change; and TC-1.2-4b, -4c through two more functions,
`accented_case_is_ignored` and `a_word_is_no_pattern`, run on both stores) and `tests/integration/store/test_catalogue_search.py` (Fuseki, integration
lane, every function).

### D-8

**Cost** (DEC-12).

- Perf guard: `tests/perf/store/test_catalogue_budgets.py` gains
  `test_a_search_across_every_class_keeps_its_first_median`: `rp-search?text=desert%20planet`
  (two words; task 2.3 makes the fixture's descriptions hold them in a share of the entries) over
  every class on the 1,226 fixture, 3 warm-ups and 20 runs through `timed`, asserting the median at
  most `SEARCH_MEDIAN_MS = 1.5 * SEARCH_FIRST_MEDIAN_MS`, the first measured median written in by
  the lead in task 2.3 (the guard skips while the constant is `None`), as lookup's guard does
  (`:29-30`, `:145`).
- Probe: `openspec/changes/search/evidence/probes/probe_search_timing.py`, run once by the lead on
  the `fuseki` test container, on `catalogue_fixture.entries()` at 1,226 and at ten times each
  class count (12,260). It calls `SparqlCatalogue.lookup` and `SparqlCatalogue.search` directly
  through a `FusekiStore` client, with plans built as the services build them, as the
  catalogue-port spike did (no HTTP, no framing: query time only). Rows, each median and p95 of 20
  runs after 3 warm-ups: lookup `d` and `dun`; search `desert`, `desert planet`, the four words
  `long description catalogue entry` (all in the fixture's `DESCRIBE` text,
  `catalogue_fixture.py:49-50`, so every entry matches: the worst case), and `desert planet` with
  `lang=en`; every class, labels and marked slots. The fixture writes "desert planet" into the
  English description of every fourth entry (task 2.3). Run by the lead once, on an idle machine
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
- Calling `tenancy.tenant_session` or `kit.session` for a caller: B5's contract forbids it.
- Reading search slots from a hand-written list or generated per-class code: they come from the
  schema at start-up (option B).
- Changing `lookup_query.py` or the lookup's order to share code: lookup is a no-go.

## Error matrix

| Case | Where | Answer (kit) | REST |
|---|---|---|---|
| `text` missing, empty, only white space, or over 200 characters | `Searches.find` | `BadQuery` | 400 `bad-query` |
| more than 8 distinct words | `Searches.find` | `BadQuery` | 400 |
| `limit` not 1 to 200, or not an integer | `Searches.find` / route | `BadQuery` | 400 |
| `offset` below 0 or not an integer, or `offset + limit` over 1,000 | `Searches.find` / route | `BadQuery` | 400 |
| `lang` not a language tag (`en_GB`, `e n`, 9 letters) | `Searches.find` | `BadQuery` | 400 |
| `type` not a served path | `Lookups.scope` | `BadQuery` | 400 |
| `Accept` not JSON (JSON-LD included) | route | - | 406 |
| tenant unknown or invisible to the caller | gate | `NotFound` | 404 |
| caller sees the tenant but may not read it | gate | `Forbidden` | 403 |
| no search slot the caller may read in scope | `SparqlCatalogue.search` | empty page, no query | 200, `items: []` |
| a word matches only a hidden aggregate | the query | not answered, no count | 200 without it |
| a word matches only hidden aggregates beyond the page (`limit=1`) | the query | no `has_more`, no `next_offset` (the filter runs before the window) | 200 without `next_offset` |
| a word in one Unicode normal form, the value in the other ("wüste" NFC against NFD) | the query (no normalisation, on either store) | not found; accepted, a no-go of this EPIC | 200 without it |
| a word holding regex or SPARQL characters (`a.c`, `") }`) | the query (`CONTAINS` on a literal) | matched as plain text only | 200 |
| tenant database dropped | store | `DatabaseGone` | as listings map it |
| store down | store | `StoreUnavailable` | as listings map it |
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
- **RISK-4** B4, B5 or B6 delivers other names than this PLAN uses (`GuardedCatalogue`,
  `visible_graphs`, `readable_slots`, `caller_session`, `KitLookup`). Likelihood medium, impact a
  task re-pointed. Mitigation: task 0.3 re-reads them by symbol and folds the drift into D-3, D-5
  and D-6 before the first brief.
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

None yet.
