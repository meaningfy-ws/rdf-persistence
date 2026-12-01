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
