# Clarity gate: catalogue-port PLAN

run 1, 2026-12-01, 8.4/10, fail

Scored: `design.md` + `tasks.md`, read against `proposal.md` (frozen) and `specs/rp-catalogue`,
`specs/rp-service-api`, `specs/rp-metamodel`. Method: `meaningfy-building:clarity-gate` full gate
(13 items, 6-criterion rubric). Appetite LARGE: minimums 5 anti-pattern rows, 5 error rows, 3 worked
examples; `design.md` budget 16,384 bytes.

Below 8.8, so R-0005 does not apply. Every gap below is a small, local edit. Fixed, the PLAN should
score 9 or more on a re-run.

## Checklist

| # | Item | Result | Note |
|---|---|---|---|
| 1 | Actionable | partial | Each D-n has an implementation consequence. Most tasks do not name their test tier (G-6). |
| 2 | Current | partial | The first line of `tasks.md` cites D-1 to D-17 and Q-1 to Q-16. The design has D-1 to D-19, and the answers run to Q-20 (G-4). |
| 3 | Single source | partial | The perf guard's metric contradicts the spec and DEC-9 (G-1). The `id=` cap and the lookup `text` cap appear only in the design (G-5). |
| 4 | Decision, not wish | pass | Contingencies have a fallback: the h11 limit "to confirm in stage 1", the `Term` label override, and the D-6 framing fallback at 50 ms per 100. |
| 5 | Prompt-ready | partial | The tasks would brief well, but without a tier the builder must guess. 2.7 does not cite D-18 (G-6, G-8). |
| 6 | No future state | pass | Follow-ups are todos (R-0012) and tasks 7.x. |
| 7 | No fluff | pass | |
| 8 | Type identified | pass | The design states "Requirements live in the spec deltas". |
| 9 | Anti-patterns placed | pass | 12 rows, all specific to this change (minimum 5). |
| 10 | Test cases placed | fail | The `@manual` demo acceptance check (task 6.1, DEC-9) is written in no spec scenario. The design says it "is the spec's", but the spec's target scenarios run on the generated fixture (G-3). |
| 11 | Error handling placed | pass | 36 rows (minimum 5). Two rows are missing (G-2, G-7). |
| 12 | Deep links | fail | No task carries a `design.md#d-n` anchor. Tasks 2.6, 2.7, 3.6, 4.3, 4.5, 5.4, 5.6 and 6.x cite no D-n at all. "The API schema YAML" names no file (G-8). |
| 13 | No duplication | pass | The EPIC points to the PLAN. |

Minimums: 12 anti-pattern rows, 36 error rows and 5 worked examples, all above LARGE. **Budget:
`design.md` is 40,407 bytes against 16,384 (2.5×)** (G-9).

## Rubric

| Criterion | Weight | Score | Why |
|---|---|---|---|
| Actionability | 0.25 | 9.0 | Every D-n has a consequence; tasks lack tiers |
| Specificity | 0.20 | 9.0 | Numbers are explicit (50, 20, 1..200, 300 ms, 1 s, PAGE 200, 16 hex). Spec caps are missing; one file is unnamed |
| Consistency | 0.15 | 7.5 | p95 vs median; task 1.4 vs design (g); stage of D-18; stale header; referrers 406; lookup "runs a `ListPlan`" |
| Structure | 0.15 | 8.0 | Tables are used well. The file is 2.5× over budget, D-17 sits between D-14 and D-15, and some D-n are dense prose |
| Disambiguation | 0.15 | 8.5 | The error matrix and the MECE cases are strong. Gaps: walk order in body projection, D-15's unknown-slot row, `@manual` |
| Reference clarity | 0.10 | 7.0 | Tasks cite D-n without anchors, and some cite none |

Score = 2.25 + 1.80 + 1.125 + 1.20 + 1.275 + 0.70 = **8.35 → 8.4**.

## Grounding checked against the code

Every line-cited symbol in design "Context", D-13, D-14 and D-15 is where the design says it is:
`listing.py:96` `_LISTING`, `:513` `plan`, `:590` `items_of`; `listing.py` has 608 lines;
`session.py:822` `page`, `:907` `graphs_with`, `:1113` `find`, which walks by `offset` with
`PAGE`; `router.py:268` `listing`, `:286` `members`, `:300` `accepted_listing_type`, `:421`
`_item`, `:718` the tenant listing, `:845` the reserved-prefix D-15; `documents.py:728`
`render`, `:791` `frame`, `:756` `_without_languages`, `:798` `expand_iri`, `:207`
`rendered_class`; `kit.py:491` `require`, `:509` `require_principal`; `sparql.py:335`
`order_by`; `iris.py:598` `Iris.aggregate`; `sse.py:37`; generated `ListPlan` at `:91`;
`AccessRules.hidden_graphs` (`access.py:349`); `served_roots` (`schema_structure.py:412`);
`Session.heads` (`session.py:876`); `rdf_persistence_generation/checks/hard.py`; `jsonld.py`;
`store.py`; `tests/perf/store/conftest.py`. The listing `limit` is bounded 1..200 in
`rp_persistence_services.yaml`, which matches the error matrix. `Page` lives in
`rp_persistence_services.yaml` (D-4 is right). The toy fixture has every slot the scenarios
name (`titles` lang_string, `authors`, `workflow_status` uri, `written_by`, `genre`, `published`
date, `theme`, `lends`, `label` `skos:prefLabel` via `Described`, `description`). `Pamphlet`,
`Shelf` and `Loan` exist.

## Gaps

| # | Where | Why | Fix |
|---|---|---|---|
| G-1 | design "The perf guard", line 353 (asserts **medians**) vs `specs/rp-catalogue` "The reads meet their targets" (asserts **p95 ≤ 300 ms**, stream ≤ 1 s) and DEC-9 (p95, "checked by a guard") | Contradiction: a guard built from the design fails the spec scenario. The DEC-10 fallback (measured × 1.2) is also absent from the spec, so a DEC-10 outcome breaks the spec. | Developer decides (OQ-1). Then align the spec requirement and its two scenarios with the design, or the reverse, and state the DEC-10 fallback in the spec requirement. |
| G-2 | `specs/rp-service-api` "A listing streams…": "an aggregate's referrers SHALL answer `Accept: application/x-ndjson` with 406" | `router.py:328` `referrers` negotiates no `Accept` today (`model_response`), so this is new behaviour. No D-n, error row or task plans it; D-13 and the error matrix name only the tenant and members routes. | Developer decides (OQ-2). Either drop "an aggregate's referrers" from the spec, or add it to D-13, the error matrix and task 4.6, with a scenario. |
| G-3 | task 6.1 `@manual`; design line 358 "The `@manual` acceptance check … is the spec's" | No spec scenario is tagged or worded as the demo check. Item 10 counts a manual check outside Gherkin as a gap. | Add a scenario to `rp-catalogue` "The reads meet their targets" (or a `@manual` feature named in 6.1): GIVEN the demo with its 1,226 fields on local Fuseki; WHEN a summary page of 100 and the stream are read; THEN p95 ≤ 300 ms and last line ≤ 1 s, recorded in `evidence/acceptance.md`. |
| G-4 | `tasks.md` line 1 | Stale: "D-1 to D-17 … Q-1 to Q-16". It also cites "(D-12)" for the consumer-need rule, which collides with design D-12 (order from the store). | "D-1 to D-19, RISK-1 to RISK-10 (design.md), Q-1 to Q-20 (inputs/qa.md); the consumer-need rule is AGENTS.md D-12". |
| G-5 | `specs/rp-service-api` "A listing takes any of several IRIs" and "The router serves a lookup" | The design's caps (at most 50 `id=` values; `text` over 200 characters, and `fields` given twice → 400) have no SHALL and no scenario, so `check-map` cannot hold them. | Add "at most 50 distinct values; more SHALL answer `400 bad-query`" with a scenario (51 IRIs), and "`text` longer than 200 characters SHALL answer `400 bad-query`" with a scenario. |
| G-6 | tasks 2.3 to 5.4 | The preamble says "in the tier named", but only 2.2 (unit) names one. A builder cannot tell `feature` from `integration` for the parity, cursor-walk or stream-disconnect tests. | Add the tier to each task, for example 2.3 feature (existing scenarios), 2.4 feature, 3.3 feature, 4.3 feature, 4.4 feature plus unit for disconnect, 2.6/3.6/4.5/5.4 feature, and the D-10 date keyset case `integration` (`second-store` conformance, RISK-8). |
| G-7 | design error matrix; D-15 | The spec "Aggregates are read by slot value" refuses an unknown slot, naming slot and class. The error matrix has no row for it, and task 2.5 does not say so. | Add the row: "`aggregates_with` given a name that is not a listable slot → `find`'s check → refused, naming the slot and the class". Name it in 2.5. |
| G-8 | `tasks.md` throughout; task 5.1; design stage table row 4 | Item 12 asks for `design.md#d-n` anchors on every task; the tasks give plain "(D-n)" or none. "The API schema YAML" names no file. | Turn each "(D-n)" into `[D-n](design.md#d-n)`. Give 2.6/3.6/4.5/5.4 `design.md#d-8`-style anchors to the DEC-8 rows (or the error matrix), 2.7 [D-18](design.md#d-18), 4.3 [D-10](design.md#d-10), 5.6 a design "Docs" anchor, and 1.x/5.5 anchors on "The timing spike" and "The perf guard". Name `rdf_persistence/model/technical/api/rp_api_entrypoints.yaml` in 5.1 and the stage table. |
| G-9 | `design.md` size | 40,407 bytes against the LARGE budget of 16,384. The skill sets this budget, and the excess is dense D-n prose that repeats itself (for example D-7 and D-17 both state the label rule; D-8, D-13 and the error matrix restate the same refusals). | Developer decides (OQ-3). Either trim (state the label rule once in D-7 and point to it from D-17; keep refusals only in the error matrix; move the spike's (a)–(g) list to the probe's docstring) or record the overrun as an accepted decision. |
| G-10 | consistency, small | (a) Task 1.4 checks only "(c)+(d)"; the design (line 347) also triggers DEC-10 on (g) missing 1 s. (b) Task 2.7 (D-18 seam) is in stage 1, but the design's stage table puts D-18 in stage 2. (c) The `rp-catalogue` spec says the lookup "SHALL run a `ListPlan`", but D-3 gives lookup a `LookupPlan`. (d) D-15 walks in **body** projection, while D-2 and D-12 leave the body projection on CONSTRUCT plus `items_of`; how a keyset `walk` orders body pages is unstated. (e) The order D-14, D-17, D-15 breaks the numbering. | (a) Add "or (g) misses 1 s" to 1.4. (b) Move D-18 to stage 1 in the stage table (or 2.7 to stage 2). (c) Spec: "runs a `ListPlan`, or for lookup a `LookupPlan`, through the Catalogue". (d) Add a sentence to D-3 or D-15: `walk` in body projection pages by IRI keyset with a SELECT of roots, then the CONSTRUCT of those roots, in the SELECT's order. (e) Move D-17 after D-16. |

## Not gaps (checked and consistent)

- The `id=` cap is 50 in D-9 and the error matrix (the spec has none: G-5).
- The lookup default limit is 20 in D-14, task 5.3 and the spec.
- Empty `fields=` gives the default summary (D-8, the spec, Q-15); `fields=*` is unknown.
- Cursors are on summary listings and the stream only. The stream refuses a client `cursor`, `limit` and `offset` (D-11, D-13, the spec, Q-18).
- JSON-LD is 406 on summaries and lookup (D-8, D-14, the error matrix, the spec, and modified "Plain JSON…").
- The route is `rp-lookup` (D-14, task 5.3, the spec, Q-14).
- Every DEC-1..11, D-1..19 and RISK-1..10 the PLAN cites is defined.
- The first line of `tasks.md` names the EPIC.
- Every spec requirement has a task, except the referrers clause (G-2). "Reserved listing parameters bind HTTP listings only" has no explicit "Spec:" cite, but 2.4 (RISK-7) and 3.2 ("a slot named cursor") carry it; add the cite.
- No consumer name appears in the specs. The generic-only rule binds the package, tests and architecture pages, not the spine.

---

run 2, 2026-12-01, 9.2/10, pass

Run 2 read only G-1 to G-10 and the answers given since: `inputs/qa.md` round 6 (Q-21, Q-22) and the
lead dropping the referrers clause (OQ-2, option a).

## Per-gap verdicts

| # | Verdict | Evidence |
|---|---|---|
| G-1 | closed | `specs/rp-catalogue/spec.md:379-402`: the median is asserted, p95 recorded, and the ×1.2 fallback is a SHALL with a scenario. `design.md:352-358` and `tasks.md:157` agree (Q-21). |
| G-2 | closed | No `referrers` remains in `specs/rp-service-api/spec.md`. `tasks.md:136-137` names only the tenant and members routes. The lead's note is in `inputs/qa.md`, after Q-22. |
| G-3 | closed | `specs/rp-catalogue/spec.md:404-408` adds the `@manual` scenario; `tasks.md:168-170` cites it. |
| G-4 | closed | `tasks.md:1`: D-1 to D-20, RISK-1 to RISK-10, Q-1 to Q-22, "AGENTS.md D-12". |
| G-5 | closed | `specs/rp-service-api/spec.md:61` and `:92-93` (51 `id=` values → 400, 50 → 200); `:212` and `:233` (`text` over 200 → 400); `:45-47` (`fields` given twice). |
| G-6 | closed | `tasks.md:3-4` lists the tiers. Every test-bearing task names its tier (for example `:57`, `:63`, `:82`, `:119`, `:156`), and `tests/generator/unit` and `tests/perf` exist. |
| G-7 | closed | `design.md:416`: the error-matrix row for `kit.aggregates_with` with an unknown slot (`Listings._slot`, `listing.py:385`, verified). `tasks.md:71-72` names it. |
| G-8 | mostly closed | Anchors `[D-n](design.md#d-n)` throughout `tasks.md`, and 5.1 names `rp_api_entrypoints.yaml` (`tasks.md:143`). **Remaining:** 2.6 and 3.6 cite only DEC-8, with no design anchor. 1.1, 5.5 and 5.6 cite design sections ("The timing spike", "The perf guard", Docs) by name, not by anchor. The stage table's row 4 (`design.md:370`) still says "the API schema YAML". |
| G-9 | closed by decision | `design.md:232-235` D-20 (Q-22): the overrun is accepted. The label rule is stated once (`design.md:115` `#label-rule`; D-17 at `:213` points to it). Note: the file is now 41,004 bytes, up from 40,407 in run 1. |
| G-10 | closed | (a) `tasks.md:50` adds "or (g)". (b) D-18 is in stage 1 (`design.md:367`; task 2.7). (c) `specs/rp-catalogue/spec.md:7` reads "run through the Catalogue port", and `design.md:60` and `:78` give lookup its `LookupPlan`. (d) `design.md:79-81` defines the body-projection walk. (e) D-17 now follows D-16 (`design.md:206`, `:213`). |

## Rubric, run 2

| Criterion | Weight | Run 1 | Run 2 | Why |
|---|---|---|---|---|
| Actionability | 0.25 | 9.0 | 9.5 | Tiers per task |
| Specificity | 0.20 | 9.0 | 9.5 | Caps in the spec; the file is named in 5.1 |
| Consistency | 0.15 | 7.5 | 9.0 | p95/median, (g), D-18 stage, header, referrers and LookupPlan aligned |
| Structure | 0.15 | 8.0 | 8.5 | D-n in order; the budget overrun is accepted (D-20), not fixed |
| Disambiguation | 0.15 | 8.5 | 9.5 | `@manual` scenario, D-15 row, body-projection walk |
| Reference clarity | 0.10 | 7.0 | 8.5 | Anchors on most tasks; a few section references remain without anchors |

Score = 2.375 + 1.90 + 1.35 + 1.275 + 1.425 + 0.85 = **9.175 → 9.2, pass** (≥ 9).

## Small gaps to fold in (no re-run needed)

- `tasks.md` 2.6 and 3.6: add a design anchor next to DEC-8 (the error-matrix rows, or [D-18](design.md#d-18) for the slot seam).
- `tasks.md` 1.1, 1.2, 5.5 and 5.6: put anchors on the design sections "The timing spike", "The perf guard" and "Docs", and link them.
- `design.md:370` stage table row 4: replace "the API schema YAML" with `rp_api_entrypoints.yaml`.

## Accepted decisions recorded

- **D-20** (`design.md:232`): the size overrun of `design.md` is accepted, with duplicates removed (Q-22).
- **Q-21** (`inputs/qa.md`, round 6), taken as a decision: the perf guard asserts medians and records p95. p95 is judged against DEC-9 by the spike and by the `@manual` acceptance.

## Scenario sign-off

The developer accepted the PLAN and signed off the scenarios on 2026-12-01 (draft PR #654).
