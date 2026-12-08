> Derives from: EPIC `search-in-list-screens` (proposal.md), DEC-1 to DEC-3; issues #992, #880. Decisions: D-1 to D-9 ([design.md#decisions](design.md#decisions)). Open questions: Q-1 (below).

Appetite SMALL: one stage, review set and checker per `epic-delivery` for SMALL.

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Builders never commit, never run by
hand `make test-fast` (it runs only as `make test-changed`'s fallback), `make test`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long
command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout`
around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree; stop a process
by its PID only, never `pkill -f` or any kill by pattern. A task that edits a file listed under
`inputs` of an `rp-manifest.json` (the generator package and the library modules of
`rdf_persistence_generation/library_interface.py` `READING`, here `list_parameters.py` and
`checks/hard.py`) stops every pytest session until `make generate` runs: task 1.2 carries this
guard, works in its own worktree and runs `make generate` there. Commit body
`Refs: search-in-list-screens <task> <D-n>`.

**Tests moved or rewritten.** None. New tests run in their lane: `tests/unit/**` unit,
`tests/generator/**` the generator lane, `tests/integration/**` in `make test-containers`,
`tests/perf/**` in `make test-perf`.

**Scenario map.** Builders list their new test ids with the scenario each marks
(`@pytest.mark.spec("rp-service-api", "A listing matches a text in any of several string slots", "<scenario>")`);
the lead adds the rows to `tests/audit/scenario-map.csv` in 1.7.

## 1. Stage 1: the `q`/`q_in` listing filter

**Stage start (lead).** `listing-queries` stage 2 merged into `develop`, named by its merge commit
in every brief (RISK-2). Branch `feat/search-in-list-screens` from `develop`. Re-read each anchor of
design.md's table on that commit. Drift is an anchor whose claim in the table no longer holds; it
goes back to the planner. Expected, and not drift (additive, from
`git diff HEAD...origin/feat/listing-queries-2`):
`list_parameters._split` returns a dict of reserved names, with `_once`;
`listing.py`'s ceiling is 331;
`listing_query.plan_terms` joins `_membership_parts`;
`cursor.fingerprint` gains `**_membership(plan)`;
`AggregateOpenApi.__init__` gains `collections` and `_query_parameters` gains `*held_parameters()`;
`Listings.plan` passes `held_by`, `not_held_by`, `held_deep`;
`any_of_patterns._nested` is the public `nested_hops`;
`ListRequest` and `ListPlan` carry the `held_*` slots. `make reindex-graph`, then GitNexus impact on `Listings.plan`,
`http_list_request`, `_condition_parts`, `_asked_predicates`, `fingerprint`,
`AggregateOpenApi._query_parameters`; HIGH or CRITICAL goes to the owner.

- [ ] 1.1 **Schema (lead).** Add `match_text`, `match_slots` to `ListRequest` and `plan_match_any`
  (alias `match_any`) to `ListPlan` in `rdf_persistence/model/technical/persistence/rp_persistence_services.yaml`
  ([D-1](design.md#d-1)), then `make generate`.
  - Test first (unit): `tests/unit/persistence/test_listing.py`: `ListRequest(match_text="f",
    match_slots=["label"])` and `ListPlan(..., match_any=[Condition(...contains=True)])` build;
    red with a validation error before.
  - Done: the test green; `make check-generated` green; the TypeScript `ListRequest` and `ListPlan`
    interfaces carry the optional fields.

- [ ] 1.2 **HTTP parameters and the reserved-name warning** (builder, own worktree, the generate
  guard; after 1.1; parallel to 1.3). [D-4](design.md#d-4), [D-8](design.md#d-8).
  - Test first (unit) `tests/unit/persistence/test_list_parameters.py`: `q=f&q_in=label,description`,
    `q_in=label&q_in=description` and `q_in=label,description,label` all give `match_text="f"`,
    `match_slots=["label","description"]`; each of `q=` , `q=a&q=b`, `q=f` alone, `q_in=label`
    alone, `q_in=label,` raises `BadQuery`; neither `q` nor `q_in` reaches `filters`.
  - Test first (generator) `tests/generator/unit/test_listing_marks.py`: a served class with a
    listable slot `q` (and one `q_in`) gets the reserved-parameter warning.
  - Files: `rdf_persistence/persistence/services/list_parameters.py`,
    `rdf_persistence_generation/checks/hard.py`.
  - Done: both test files green; `make generate` run in the worktree; `make lint check-quality`.
  - Return: the lead merges 1.2's worktree into the stage branch after 1.3 is in, then runs
    `make generate` once in the stage worktree before briefing 1.4.
  - Marks: "both forms of q_in", "a q or q_in that cannot be read" (parameter half).

- [ ] 1.3 **Resolve, render, guard, fingerprint** (builder; after 1.1; parallel to 1.2).
  [D-2](design.md#d-2), [D-3](design.md#d-3), [D-5](design.md#d-5), [D-6](design.md#d-6).
  - Test first (unit), new `tests/unit/persistence/test_text_match.py`: the rendered pattern is one
    `FILTER EXISTS` with `VALUES ?root_qp` over the predicates and the text as an escaped literal;
    a text `"x\" } DROP ALL #` renders as one literal.
  - Test first (unit) `tests/unit/persistence/test_listing.py`: `plan` with `match_slots` sets
    `match_any` (one contains condition per slot, same text) and leaves `conditions` alone; it
    raises `BadQuery` naming the slot and `q_in` for an unknown slot, a non-string slot, a
    language-string slot and a dotted path; the existing `~` tests stay green (the moved check).
  - Test first (unit) `tests/unit/persistence/test_listing_query.py`: the query of a plan with
    `match_any` holds the pattern in `MATCHING` (so in the count and the page); a plan without it
    gives the same text as before (the term-models golden is unchanged).
  - Test first (unit) `tests/unit/persistence/test_guarded_catalogue_slots.py`: a `q_in` naming a
    slot the caller may not read is refused as a filter on it is.
  - Test first (unit) `tests/unit/persistence/test_cursor.py`: fingerprints differ for another
    text and for another slot set; equal for the same slots in another order.
  - Files: new `rdf_persistence/persistence/services/text_match.py`; `listing.py`
    (`Listings.plan`, `_contains` moved out), `listing_query.py` (`_condition_parts`),
    `scope_guard.py` (`_asked_predicates`), `cursor.py` (`fingerprint`, `_condition_order` use);
    `tests/unit/tooling/test_module_size.py` (listing.py's ceiling lowered to its new count).
  - Done: the five test files green; listing.py at or under its ceiling, the ceiling lowered;
    `make check-architecture` green; `make lint check-quality`.
  - Marks: "a slot that cannot be searched" (plan half), "a slot the caller may not read",
    "a cursor of another search".

- [ ] 1.4 **Routes and OpenAPI** (builder; after 1.2 and 1.3). [D-4](design.md#d-4), [D-7](design.md#d-7).
  - Test first (unit) `tests/unit/api/test_listing_routes.py`, the toy's books with `label` and
    `description`: book A labelled "x" described "f1" and book B labelled "f-y" described "f2";
    `q=f&q_in=label,description` lists A and B, total 2; `q_in=label` lists B, total 1; a book
    matching in both slots is listed and counted once; with `sort=label&limit=1` the page holds
    B ("f-y" sorts before "x") and total stays 2; `q` with `label~=` combines by AND; each refusal of the matrix answers
    400 `bad-query`, the slot named in the detail where the matrix says so.
  - Test first (unit) `tests/unit/api/test_openapi.py`: the books listing declares `q` and `q_in`,
    `q_in`'s enum equal to the names of its `<slot>~` parameters; a listed class with no text slot
    declares neither.
  - Files: `rdf_persistence/api/entrypoints/aggregate_openapi.py`; the served goldens by
    `make refresh-served-golden` (review the diff: only `q` and `q_in` added).
  - Done: both test files green; `make typecheck-client` green; `make lint check-quality`.
  - Marks: "one box over a name and a file name", "one slot only", "a match in both slots counts
    once", "sorted and paged", "a slot that cannot be searched", "a q or q_in that cannot be read",
    "the OpenAPI document offers the filter".

- [ ] 1.5 **Fuseki and cost** (builder; after 1.4). RISK-1.
  - Test first (integration) `tests/integration/api/test_listing.py`: the 1.4 list, total and sort
    cases against Fuseki; `q` added to the injection test's parameters.
  - Test first (perf) `tests/perf/store/test_catalogue_budgets.py`: on `books`, a page of 100 with
    `q=<text>&q_in=label,description` and with `label~=<text>`, 20 runs after 3 warm-ups each;
    asserts the `q` median at most 2 times the `~` median; records both medians and p95.
  - Done: the integration file green in `make test-containers` (the lead runs it in 1.7); the perf
    test run once by the lead with `make test-perf` and its numbers written in the test's comment,
    as `SEARCH_FIRST_MEDIAN_MS` is. Over the bound: back to the planner.
  - Marks: "one box over a name and a file name" (store half).

- [ ] 1.6 **Docs** (builder; after 1.4). [D-9](design.md#d-9), DEC-3.
  - Files: `docs/modules/ROOT/pages/howto/summaries-lookup-and-streams.adoc` (row in "Choose the
    call", section `[#list-screen]` "Which route serves a list screen", the `q`/`q_in` call and its
    refusals), `docs/modules/ROOT/pages/reference/http-api.adoc` (the two parameters),
    `docs/modules/ROOT/pages/questions.adoc` (the question), `:page-checked:` moved on each.
  - Done: `make check-docs` green (the checker).

- [ ] 1.7 **Close (lead).** CHANGELOG *Unreleased* *Added* (the filter; the `q`/`q_in` reserved
  names, RISK-3). Scenario-map rows, every ADDED scenario named (`make check-map`). `make reindex-graph`,
  GitNexus `detect_changes`; `make check-all`; `make test-containers`; review set and checker;
  PR into `develop`. Answer #992 with the link to `#list-screen` and #880 with the release.

## Todos for the owner (R-0012)

- [ ] Q-1 (DEC-2): the refusal status. DEC-2 says 422; every listing filter refusal answers
  `400 bad-query` today. The PLAN and the spec delta use 400 (recommended). If the owner keeps 422,
  [D-4](design.md#d-4), the spec scenarios and 1.4's test change before 1.2 starts.
