# Clarity gate of framing-and-context-fixes

PLAN = `design.md` + `tasks.md`, with the spec deltas and `features/*.feature`. The real gate is run
by the lead with a fresh reviewer; this is the planner's self-check only.

Attack before the self-check: [attack.md](attack.md) (A1 to A13; PLAN fixes from A7, A8, A10).

- run 0 (planner self-check), 2026-12-01, 8.9/10
  Rubric: actionability 9.0, specificity 9.0, consistency 8.5, structure 9.0, disambiguation 8.5,
  reference clarity 9.0.
  Minimums for SMALL met: 4 anti-pattern rows (3), 10 error rows (3), 2 worked examples (1).
  `design.md` 7 551 bytes, within the SMALL budget of 8 192.
  Gaps the reviewer should probe:
  - RISK-2's wait was measured with 0.24 ms probe frames; a real aggregate frames slower, so the
    event loop's worst wait grows with it (bounded by one frame, but not measured on a large
    aggregate).
  - T5's steps (how 40 books are seeded, how JSON-LD creates are written) are left to the builder,
    following `tests/feature/test_representations.py`.
  - 1.6's two docs edits are named by page and topic, not by section anchor.

Accepted gaps (`DEC-` ids): none. DEC-1 to DEC-8 and RISK-1 to RISK-5 are provisional until the
owner's review.

- run 1, 2026-12-01, 8.7/10, fail (independent reviewer; `openspec validate --strict` valid; task
  gate `make lint check-quality` matches AGENTS.md, P-0049)
  Rubric: actionability 9.0, specificity 8.5, consistency 8.5, structure 9.5, disambiguation 8.0,
  reference clarity 8.5.
  Gaps:
  - A. `design.md#d-4`, `proposal.md` (Appetite, What Changes), `tasks.md` 1.5 and Verification:
    the toy services schema `tests/fixtures/library/services/library_problems.yaml` (l.12) imports
    `rp_api_entrypoints`, so `tests/fixtures/library/services/generated/context.jsonld` also gains
    `operation_id` and `result_id`; 1.5's "diff shows only what D-4 lists" and Verification's
    failure signal would fire on a correct change. Fix: list that context in D-4, What Changes,
    T9 and Verification.
  - B. `design.md#d-1` / DEC-3 / RISK-2: `framed_body` runs `_without_ids` on the event loop
    (`documents.py` l.340-352), which calls `expand_iri` once per node with an `id`; the event
    loop then waits up to one frame per node, not once per request, and the probe measured one
    call. Fix: run `_without_ids` in the same `to_thread` call as `frame`, or bound and accept the
    per-node wait in RISK-2; owner decides.
  - C. `design.md` Risks: a consumer's own code that imports pyld in the same process still
    races with the toolkit's locked calls; no risk row and no decision on offering the mirrors
    to consumers. Fix: add RISK-6 and a DEC (document the module as the consumer's path, or
    accept); owner decides.
  - D. `tasks.md` 1.5: "with its steps mapped to T6 to T8 by name" does not say whether a
    pytest-bdd step module (`tests/generator/feature/test_context_identifier_term.py` with
    `scenarios(...)`, as `test_dependent_aggregates_generation.py` does) is written or the
    feature is only mapped in `scenario-map.csv`. Fix: name the file and the binding.
  - E. `design.md#d-3`: `_identifier_terms` and `_slot_term` do not say whether the generator's
    materialised slot_usage slots (`<Class>_<slot>`, `jsonld_context.py` l.133) are in the slot
    set, nor how a materialised copy of an aliased-`id` slot is visited. Fix: name the slot set
    (`self.schema.slots` after merge, usages included or not) and add that case to T6.
  - F. `tasks.md` 1.3, 1.4, 1.6: no `design.md#d-n` anchor (they cite DEC-2, DEC-4/T5, DEC-7).
    Fix: anchor 1.3 to `design.md#d-1` (or a D for the contract), 1.4 to `design.md#tests`, 1.6
    to a D for the docs and CHANGELOG.
  Code claims checked and right: `documents.py` l.24, 557, 794-795, 807; `jsonld.py` l.13, 74,
  76; `jsonld_context.py` l.53-60, 67-80, 97-101, 156-159, 167-176; `.importlinter` l.285-300 and
  `include_external_packages = True`; pyld 3.3.0 cache names (`pyld/jsonld.py` l.162, 164);
  aliases `id` at `rp_api_entrypoints.yaml` l.319, 368, `rp_testkit.yaml` l.422,
  `rp_access_adapters.yaml` l.655 (neither of the last two schemas has an identifier).

Accepted gaps: none (owner decides).

- run 2, 2026-12-01, 9.1/10, pass (the gaps of run 1 only; independent reviewer;
  `openspec validate framing-and-context-fixes --strict` valid; `design.md` 8 121 bytes, within
  SMALL's 8 192)
  Rubric: actionability 9.5, specificity 9.0, consistency 8.5, structure 9.5, disambiguation 9.0,
  reference clarity 9.0. Weighted: 2.375 + 1.80 + 1.275 + 1.425 + 1.35 + 0.90 = 9.1.
  Run-1 gaps:
  - A closed: D-4, Appetite, What Changes, 1.5's Accept, T9 and Verification name the toy services
    context (`library_problems.yaml` l.12 imports `rp_api_entrypoints`, checked).
  - B closed: DEC-9 (Q-12) and D-5 run `_without_ids` in the framing worker call; RISK-2 rescoped.
    Checked: `documents.py` l.337-340 (frame on a worker, strip on the loop today), l.342-354
    (`expand_iri` per node), `_without_languages` l.756 is sync.
  - C closed: RISK-6, DEC-10 (Q-13, options a to c), D-7's `api.adoc` sentence.
  - D closed: 1.5 names `tests/generator/feature/test_context_identifier_term.py` with
    `scenarios("context_identifier_term.feature")`, as `test_dependent_aggregates_generation.py`
    l.20 does; `render_context` exists (`jsonld_context.py` l.167).
  - E closed: D-3 names `self.schema.slots`, slot_usage copies included, `usage_slot_name`; T6 and
    the spec and feature add the narrowing scenario. Checked: the stock `visit_slot` writes nothing
    for a non-identifier copy (`linkml/generators/jsonldcontextgen.py` l.383, 433) and `"@id"` for
    an identifier copy (l.379-380); `CommitMarker` and `WriteResult` carry the slot_usages
    (`rp_core.yaml` l.96-97, `rp_api_entrypoints.yaml` l.217).
  - F closed: 1.3 cites D-6, 1.4 `design.md#tests` and D-2, 1.6 D-7.
  New gaps:
  - G. `proposal.md` No-gos: "No move of the event-loop pyld calls to worker threads" contradicts
    DEC-9 and D-5, which move `_without_ids`' `expand_iri` (an event-loop call today) to a worker.
    Fix: narrow the No-go to "the listing filter value and refused-key calls (DEC-3)".
  - H. DEC-10 and D-7: the mirrors cover `expand`, `to_rdf`, `from_rdf` and `frame` only; a
    consumer needing another pyld call (`compact`, `normalize`) has no locked path, and naming a
    module under `persistence/services` as the consumer's path makes it a de facto public import.
    Fix: one clause in DEC-10 saying which calls are covered and that the module path is a
    supported import (or that other calls wait for a consumer who asks).
  Unverified: DEC-10's evidence (no pyld import in the consumer's repository) lies outside this
  worktree.

Accepted gaps: none; score accepted by the owner on 2026-12-01 (8.8 passes, R-0005).

- run 1, 2026-12-01, 8.6/10, fail (re-plan)
  Independent reviewer, the whole amended PLAN, weight on D-8, DEC-11, DEC-12, RISK-7, T3, T10.
  Actionability 8.5, specificity 8.5, consistency 9.0, structure 9.0, disambiguation 8.0,
  reference clarity 9.0. Weighted: 2.125 + 1.70 + 1.35 + 1.35 + 1.20 + 0.90 = 8.6.
  Verified: D-8's two rules restated from pyld 3.3.0 `_expand_iri` (`.venv/lib/python3.13/
  site-packages/pyld/jsonld.py` l.6052-6139) and run as written against pyld's own `expand` on
  the toy domain, core domain and access domain contexts (203, 151, 74 terms; every term,
  `<prefix>:x` per prefix, the edge values): `expand_id` 0 mismatches; `expand_key` 0
  mismatches except where `expand` raises. `NO_BASE` (`documents.py` l.98) sets `base: None`,
  so "anything else as written" holds. Withdrawn DEC-3, DEC-9, D-5, RISK-2 are marked withdrawn
  wherever named; `_plain_framed` appears nowhere; the specs and features name none of them.
  - I (critical). T10 (`design.md` l.146) and A16 name "the committed API and toy services
    contexts": pyld 3.3.0 cannot process either (`invalid scoped context`: the `content_type`
    term's scoped terms `application/json`, `application/ld+json`, API `context.jsonld` l.373-379),
    so `term_map` and the locked `expand` both raise and T10 cannot run. Those folders build no
    `Documents`; the toy kit's is `tests/fixtures/library/domain/generated` (`tests/toy.py` l.62).
    Fix: T10 runs on the contexts a `Documents` is built from (the toy domain context, plus the
    core domain one for a second vocab and prefix set); add an error-matrix row: a context pyld
    cannot process makes `term_map` raise at `Documents` build (today `frame` already fails on
    it per request, `documents.py` l.793), and an open-issue todo for the invalid API context.
  - J. T10's oracle is undefined where `expand` gives no answer: `{"id": 0}`, `{"type": 0}`,
    `{"@id": 0}` raise; `{"@id": "@foo", PROBE}` yields no `@id`. And D-8 says `expand_key` of
    `@` + letters is `None`, while `_expand_iri` returns a real keyword itself. Fix: in D-8,
    "a keyword or keyword-like key → `None` (`_unknown` needs predicates only)"; in T10, "where
    `expand` raises or gives no `@id`, the expected value is `text` for `expand_id` and the
    term's mapping for `expand_key`", or drop those values from the key column.
  - K. T3 (`design.md` l.145): the spy target is unnamed for `term_map` and for the count-0
    case. Fix: name it: `pyld.jsonld.expand`, `to_rdf`, `from_rdf`, `frame` and
    `JsonLdProcessor.process_context` patched on the module; count 0 over all five.
  - L. D-8 (l.60): `process_context`'s options and the initial context are left to the builder.
    Fix: "`p._get_initial_context(LOADER)`, `options = LOADER`" (the remote loader refused).
  - M. `design.md` is 11 146 bytes, over SMALL's 8 192 (`assets/design-budgets.json`). Fix: cut
    D-5 to one line or drop it (the proposal records the withdrawal), drop RISK-2's "Was:"
    text, and shorten the Open Questions history to a pointer to `tasks.md` l.12-15.
  Unverified: whether any consumer's `Documents` context imports the API schema (outside this
  worktree); with D-8 such a service would fail at start instead of at its first frame.

- run 2, 2026-12-01, 9.0/10, pass (re-plan run 2)
  Independent reviewer, the gaps of run 1 only, and the owner's decision of 2026-12-01.
  Actionability 9.5, specificity 9.0, consistency 9.0, structure 8.5, disambiguation 9.0,
  reference clarity 9.0. Weighted: 2.375 + 1.80 + 1.35 + 1.275 + 1.35 + 0.90 = 9.05.
  - I closed: T10 runs on the toy domain and core domain contexts; error-matrix row and RISK-8
    for a context pyld cannot process; open-issue todo for the API and toy services contexts.
  - J closed: D-8 `expand_key` gives a keyword itself and other `@` + letters `None`, `_unknown`
    treats both as no predicate; T10 asserts `@id`, `@type`, `id`, `type`, `@foo` by D-8's rule.
  - K closed: T3 names the spy on `expand`, `to_rdf`, `from_rdf`, `frame` and
    `JsonLdProcessor.process_context`; zero calls across all five for `expand_iri`, `_unknown`.
  - L closed: D-8 names `process_context(_get_initial_context(LOADER), context, LOADER)`; run as
    written (`LOADER` is `{"documentLoader": _refuse_remote}`, `jsonld.py` l.56) on the toy and
    every library domain context: no error (toy 203 mappings, 21 prefixes; core 151, 17).
  - M open: `design.md` is 12 083 bytes, larger than run 1's 11 146, still over SMALL's 8 192.
    D-5, RISK-2 and Open Questions were cut; T1's row, T2's note and the new rows added more.
    Fix: trim to budget (drop the T1 row and the withdrawn D-5 and RISK-2 rows, the proposal
    records them; shorten T3, T10 and D-8's prose), or the owner accepts the overrun.
  Owner's decision applied consistently: T1 and the `framed_body` case are dropped in design.md
  (T1, T2) and tasks.md (1.1); T2 is `Documents.frame` only; T3 is in the new
  `tests/unit/persistence/test_jsonld_threads.py`, created in 1.2; Verification asks T2 red then
  green and T3 to T10 green; no other change artefact names T1.
  New gap (minor): T10 names its contexts by description only; the toy folder holds two
  (`tests/fixtures/library/domain/generated/context.jsonld` and its `values/context.jsonld`).
  Fix: name both paths (the first and `rdf_persistence/core/domain/generated/context.jsonld`).
  Fixed by the lead (design.md T10 names both paths).

Accepted gaps (re-plan): M, `design.md` over SMALL's 8 KB budget (12 KB); accepted by the owner
on 2026-12-01: the extra size is the re-plan's audit trail.
