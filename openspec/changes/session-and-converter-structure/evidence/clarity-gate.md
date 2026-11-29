# Clarity gate: session-and-converter-structure PLAN

run 0 (planner self-check), 2026-11-28, 8.9/10 (actionability 9, specificity 9, consistency 8.5,
structure 9, disambiguation 9, reference clarity 9)

- Minimums for MEDIUM met: 6 anti-pattern rows (4 needed), 12 error-matrix rows (4), 3 worked
  examples (2). Every task cites a `design.md#pd-n` anchor and a test id; `tasks.md` cites its EPIC
  on line 1.
- Gaps left for the lead's gate (small, R-0005):
  - `design.md` is about 17 KB, over the 12 KB MEDIUM budget; the PD-1 table and the error matrix
    carry most of it.
  - S6's six drawings and PD-9's drawing are named by what they contain, not given as rows; the
    builder writes them with `tests/generator/uml_model.py`.
  - PD-6's argument that `cycle_through`'s first cycle is unchanged is a sketch; S7's property
    test is the proof, with DEC-5's fallback if it fails.
  - Consistency: a few PD-n restate the DEC-n they cite in more detail (PD-3 for DEC-4, PD-4 for
    DEC-10); no contradiction found.

run 1 (fresh reviewer), 2026-11-29, 8.7/10, fail
(actionability 9, specificity 8.5, consistency 8.5, structure 9, disambiguation 8, reference clarity 9)

Checked and holding: DEC-3 names the same root (the merged query returns the roots whose
`_NO_LATE_PART` body exists; `sorted(unlated)` reproduces today's first `false` ASK; the gone-whole
`VALUES` rows equal `whole_ask`'s `?wt IN (classes)`); DEC-5's `dead` set is Johnson's blocking
before the first success, so the first cycle is unchanged; the generator already imports
`schema_structure` (`checks/dependence.py:21`), which stays under `works-without-the-generate-extra`,
so `library-never-imports-the-generator` holds; DEC-4's callers are all in task 1.5 (14 test files
confirmed, plus `kit.py:47,289`, `tenancy.py:148,167,226`, `fakes.py:543,572`, the two pages).
No blocking gap; ten fold-ins:

1. PD-1 moves `_refuse_parts_of_removed` out of the `rp.session.cascade` span (today it runs inside
   `_cascade`, so its `Conflict` marks the span ERROR; `test_session_dependent_cascade.py:139`
   reads that span). Fix: the span wraps `expand` and `refuse_parts_of_removed`.
2. PD-7 misreads `convert.py`: there is no `class_definition` (it is `classes.build_class`, which
   reads `ctx.dependent_on` at `classes.py:254`), and `_usages` never calls `_classes` (`_classes`
   runs in `convert()` at line 457). Fix: `_build` returns the pointers as a fifth value,
   `convert()` passes them to `_classes`, which passes `pointer=` to `build_class`. Also say that
   `_record_pointer` on a second pointer records the problem and overwrites, as today (last wins).
3. PD-8's `UsageOrder`: `slots.py:393`, `links.py:213` and the tests (`test_uml_conventions.py:127,
   480, 555`, `test_uml_aggregates.py:176`) pass plain tuples, so `usage.order.source` would raise.
   Fix: `Usage.__init__` stores `UsageOrder(*order)`.
4. Task 1.5's acceptance `grep -rn "dependents="` fails on `referrers.py:102`
   (`fill(..., dependents=...)` for the `$dependents` placeholder PD-3 keeps). Fix: exclude that
   line by name; and add `uv run pytest --collect-only tests/perf/store/test_dependents_cost.py`,
   which no stage gate runs.
5. PD-4 says `ServiceKit.__init__` "keeps" `self.dependence`; there is none (`kit.py:290` passes
   `dependence_links(view)` inline). Fix: "adds"; compute `self.wholes = whole_class_iris(...)` on
   the kit once, since `router.py:566` builds `AggregateOpenApi` per class.
6. PD-5 leaves methods without a home: `not_generated`, `is_own_graph`, `exempt`, `is_dependent`,
   `kind_of`, `tenant_root`, `is_abstract_top`, `concrete_below`, and says not how
   `_RootComparison` reaches `wholes_of`. Fix: a row per method (the class it lands in), and
   `_RootComparison` takes the `_Reach`.
7. PD-10: `fake_session`'s default `clock=utc_now` puts the commit marker's and the activity's
   times into the update text, so S1 goldens differ per run. Fix: a fixed clock; record
   `sent("update")` and `sent("query")` in order.
8. PD-2's late-part query: say the inner `VALUES ?lroot$n` line is dropped, and write it as a plain
   join (`VALUES ?root {…} GRAPH ?lg { ?lpart ?lp ?root ; a ?lt } GRAPH $registry {…} FILTER (?lg
   NOT IN (…))`) rather than `FILTER EXISTS`, which avoids substituting an outer variable into an
   inner `VALUES` (a corner where stores differ).
9. Consistency: `tasks.md`'s preamble stops any task whose golden changes, but 1.4 refreshes S1's
   diagnosis goldens (name 1.4 as the one exception); `design.md#test-design` says S2 has a golden
   (it has none); task 2.1's `make refresh-golden` rewrites every `ext_`/`uml_` golden: use
   `RP_REFRESH_GOLDEN=1 uv run pytest tests/generator/unit/test_uml_characterisation.py`.
10. PD-6 `walk`: say that `top` is not in `seen` at the start (today a cycle back to the top
    appends it) and that `dead` is per `cycle_through` call.

gaps 1-10 folded in by the planner, 2026-11-29; accepted by the lead under R-0005 (no re-run)
