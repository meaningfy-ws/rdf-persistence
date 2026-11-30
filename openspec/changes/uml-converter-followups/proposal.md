<!-- Parents: issue #590, the findings under the floor of uml-converter-restructure (#343; PRs #580,
     #585, #589; design D-7, D-10, D-11). Code read on origin/develop at f3f2819b3. -->

# EPIC: settle the UML converter's follow-ups under the floor

## Appetite

**SMALL.** Behaviour-preserving edits in `rdf_persistence_generation/uml/` and its tests: no new
module, no new concept, no output change. Two stages, one PR each (DEC-5).

## Why

`uml-converter-restructure` fixed every Critical its reviews found and listed the rest in #590 so
they would not be lost. Most are still in the code: one index rebuilt in a loop, constants with two
homes, state nothing reads, a `Context` that repeats `Classified` with comments that already
differ, and scenario-map rows that claim a requirement no spec holds. Each makes the next change to
the converter cost a little more. Nothing else open touches the converter now, so the follow-ups
are cheap to settle in one small change.

## Solution outline

1. **Structure first** (stage 1): the constants get one home each, dead state goes, `Context`
   holds one `Classified`, `_write_module` and `convert()` shrink, the docstrings cite the right
   change, and the tests and map rows #590 named are fixed.
2. **Efficiency second** (stage 2): `lay_out` builds one index of usages by name and one label
   index and passes them down; `split_toolkit` partitions in one pass.
3. **Proof**: every characterisation golden and `test_uml_golden.py` unchanged, the generator
   tests green, and `make check-generated` changing only the manifests' input hashes.

Each #590 item, its state in the code and why some are dropped:
[`inputs/qa.md#triage`](inputs/qa.md#triage). What is built and how it is checked:
[`design.md`](design.md) (decisions, anti-patterns, error matrix, tests) and
[`tasks.md`](tasks.md).

## Key decisions

Proposed by the planner on 2026-12-01; the PLAN is defaulted to each recommendation until the owner
answers ([`inputs/qa.md`](inputs/qa.md#round-1-2026-12-01-answered-by-the-planners-recommendation)).

- **DEC-1 Scope.** Context: #590 lists 23 items; some are conditional, rejected or unreachable.
  Options: (a) every item; (b) the triage of `inputs/qa.md#triage`: 17 in, 6 dropped; (c) the
  efficiency items only. **Recommended: (b).** Reason: the six dropped items either cannot be
  observed (I-19), only apply if something drifts (I-17), were rejected with a reason (I-20), are
  unreachable from `convert` (I-22), are tooling (I-23) or are deferred by DEC-2 (I-15); (c) leaves
  the structure items that cost the next change most.
- **DEC-2 Leave `aggregates.py` and `qea.py` whole.** Context: 845 and 946 lines; no gate refuses
  them (Xenon rank A; no line limit); each is one cohesive unit (the aggregate pass; the reader).
  Options: (a) leave both; (b) split both now along the seams in `inputs/qa.md` Q-2 (`pointers.py`,
  `owned_ends.py`, `qea_states.py`); (c) split `qea.py`'s state machines only. **Recommended: (a).**
  Reason: a split is a pure move that buys no reader a smaller unit to edit today, edits both
  purity lists, and makes GitNexus rate the stage CRITICAL by count, as the restructure's stage 1
  showed (its D-6). The seams stay recorded: the next change that adds a concern to either file
  splits along them first.
- **DEC-3 `Context` holds one `Classified`.** Context: `Context` and `Classified` declare the same
  seven attributes; `_store_classified` copies them one by one. Options: (a) `ctx.classified`,
  the 56 reading lines rewritten to `ctx.classified.<attr>`; (b) `Context` subclasses
  `Classified`; (c) leave. **Recommended: (a).** Reason: one declaration, one store line, and each
  read names where the value comes from; (b) makes a run's context *be* a pass's result and still
  copies; (c) keeps the drift.
- **DEC-4 No timing for the efficiency items.** Context: no large-model fixture exists; the
  repository's drawings hold a handful of classes. Options: (a) state the scan counts before and
  after in the PLAN, no timing; (b) a one-off timing on a synthetic model, numbers in
  `evidence/`; (c) a committed perf test. **Recommended: (a).** Reason: the converter runs once per
  command, offline; on today's models the scans cost microseconds, so a timing would show noise; the
  change is worth making for the single index it leaves, and the goldens prove it safe. (b) and (c)
  would build a fixture larger than the change.
- **DEC-5 Two stages: structure, then efficiency.** Options: (a) one stage; (b) structure then
  efficiency; (c) efficiency then structure. **Recommended: (b).** Reason: stage 2 holds the only
  edits whose order or first match could change a golden; alone in its PR it is reviewed on that
  and reverted cleanly. Stage 1 first removes `Layout.elements` and `_slot_names`' `ctx`, which
  stage 2's files would otherwise carry.
- **DEC-6 The 11 map rows #590 names become `none`.** Options: (a) `none`, evidence citing
  `uml-converter-restructure` design S3 to S5; (b) requirement/medium. **Recommended: (a)**:
  `rp-uml-import` states no requirement on internal predicates or purity, and the restructure's S7
  rows are already `none`.

## Rabbit-holes

- **Keeping the first match.** Today's label index is a dict comprehension: the *last* element of
  a label wins. A shared index must keep that, not switch to `setdefault`
  ([design.md#anti-patterns](design.md#anti-patterns)).
- **`make generate` in a shared worktree.** Every module of the generator is an input of all 28
  `rp-manifest.json` files: each building task runs in its own worktree
  ([tasks.md](tasks.md), preamble).

## No-gos

- No behaviour change: no problem, report line, schema, roles or workflow file changes; no golden
  is refreshed.
- No split of `aggregates.py` or `qea.py` (DEC-2); no new module under `uml/`.
- No change to `classes._check_clashes`, `_enumerations`, `connectors.wrong_direction` or
  `layout._references`' handling of a missing child (I-19, I-20, I-22).
- No change outside `rdf_persistence_generation/uml/`, `tests/generator/unit/test_uml_*.py`,
  `tests/audit/scenario-map.csv` and the regenerated `rp-manifest.json` files.

---

## What Changes

- Stage 1: `packages.py` owns `PATH_SEPARATOR` and gains `leaf_of`; `ea_terms.py` owns the EA
  aggregation marks; `SHAPE_FIELDS` uses `MINIMUM` and `MAXIMUM`; `Layout.elements`,
  `_slot_names`' `ctx` and `_write_module`'s `noqa` go; `_Reach` returns tuples; `convert()` gains
  `_check_slots`; `Context` holds `classified`; docstrings fixed; one new guard test, one new
  unit test, 11 map rows re-levelled.
- Stage 2: `layout.lay_out` builds the usage and label indexes once; `shared_slots` and
  `toolkit_slots` read them.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

(none: `rp-uml-import` holds unchanged; the output is byte-identical)

## Impact

`rdf_persistence_generation/uml/` (`context.py`, `convert.py`, `layout.py`, `shared_slots.py`,
`toolkit_slots.py`, `packages.py`, `modules.py`, `qea.py`, `ea_terms.py`, `shapes.py`, `links.py`,
`multiplicity.py`, `xsd_types.py`, `aggregates.py`, `classes.py`, `mixins.py`, `roles.py`,
`tags.py`, `workflows.py`), their unit tests, `tests/audit/scenario-map.csv`, the 28 regenerated
`rp-manifest.json` files. No docs page names a converter module. No library code, no consumer
change.
