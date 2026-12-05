# Clarity gate of docs-generated-reference

PLAN = `design.md` + `tasks.md`, with `partials-map.md`, the spec deltas (`rp-developer-checks`,
`rp-service-api`) and `features/docs_generated_reference_manual.feature`. Scored by the planner
(the shaping brief asks for the planner's own score). Threshold 9/10; the owner accepts 8.8 (R-0005).
Q-1 to Q-6 are open and taken as recommended.

Attack before the gate (step 7), each counterexample folded in:
- An xref to `models.adoc#rp_<Name>` fails today's link check, which reads only a page's own text;
  links inside partials are never checked → D-9 "Links through partials", TC-1.2e/f, MODIFIED
  "Every docs link resolves".
- `str(inspect.signature(open_session))` holds `<function utc_now at 0x…>` and full module paths, so
  the partial would change on every run → D-6 rebuilds signatures, TC-1.6c/d, MODIFIED scenario
  "two runs give one text".
- Tasks 1.3 to 1.6 all edit `reference.py` and its test file → made sequential.
- A code-only PR changing a settings default: `docs.yaml` does not run, but `ci.yaml`
  (`check-spec-docs`) does → D-1 states both paths.

- run 1, 2026-12-05, 8.9/10, pass under R-0005 (owner's 8.8 floor; not re-run)
  Rubric: actionability 9.0, specificity 9.0, consistency 8.5, structure 9.0, disambiguation 8.5,
  reference clarity 9.0 (weighted 8.85, rounded 8.9). Minimums for MEDIUM met: anti-patterns 6 rows
  with "instead" and "why"; error matrix 13 rows; worked examples 2 (D-5 routes merge, D-6
  `open_session`). `openspec validate`: `make check-spec` 39 passed, 0 failed.
  Gaps left:
  - `design.md` is 15.8 KB against the MEDIUM budget of 12 KB, after moving D-1's table to
    `partials-map.md`.
  - Six decisions (DEC-1, 4, 5, 6, 7, 9) rest on assumed answers; an answer other than (a) changes
    D-6, D-5, D-7, D-8 or the stage cut.
  - The `Needs:` text of each operation is named by source (`http-api.adoc:44-69`), not listed per
    operation; the builder derives 30-odd sentences from it.

After run 1, 2026-12-05: the developer answered Q-1 to Q-6, each (a) (inputs/qa.md), which closes
the second gap; the word-for-word detail of D-2 to D-9 moved into tasks 1.1, 1.2, 1.4, 1.6, 2.1 to
2.4, bringing `design.md` from 15.8 KB to 9.6 KB, within the 12 KB budget; this closes the first gap. Not re-scored (R-0005).

- run 2, 2026-12-05, 8.7/10, fail (a fresh reviewer, given the files). Every item was checked
  against the code on `9e2de5aa6` before it was folded in; all held. Fixes:
  - False claim: "nothing in code states what a route needs". The gates do (`router.py:874-1036`,
    `gate.tenant(Action.X)`, `gate.aggregate(rp_path, Action.X)`). Corrected in `inputs/recheck.md`
    and `inputs/qa.md` Q-2 (the answer stands).
  - False value: TC-1.5a expected `604800.0`; the default is the int `604800`
    (`rp_events_settings.py:44`). Corrected.
  - Blocker 1, a second hand-typed source: design.md D-5 "One source for the need" and task 2.1: a
    `Need` value passed to `route_options` (`openapi.py:336`) and to the gate; TC-2.1e asserts that
    each `Needs:` equals its gate's `Need`; rp-service-api gains the scenario "the stated need is
    the checked need".
  - Blocker 2, rows that would raise on the real golden: `DELETE …/{aggregate_id}` takes `cascade`
    only on `ReferenceCollection` classes; `/context.jsonld` has no tag (`router.py:1117`). D-5
    "Rows" and task 2.2: different Does text gives one row per text, only a different `Needs:`
    raises; untagged operations are kept as they are; TC-2.2e, TC-2.2g.
  - Blocker 3, tags: DEC-10, D-8, the tasks preamble, tasks 1.6 and 2.3: new pages carry both
    `:page-quadrant:` and `:page-checked:` (B15 D-11); every edited page gets B15 D-12's check
    before its date moves, logged in `evidence/page-check.md`.
  - Task 1.6: type aliases (`AggregateValidator`, `LangString` and five more), `shared_key`
    (`lru_cache` wrapper), `no_network` (pytest fixture) each get a kind; theme from the import site
    (`_LAZY_MODULES`, `__init__.py:256`); no full module paths; TC-1.6f.
  - Task 2.2: where the old Does column's facts go (parameter and response descriptions in code; how-to
    links in a hand list below the table).
  - Task 2.1: `make refresh-openapi-snapshot` (B6's `tests/unit/api/data/openapi-toy.json`, not yet
    on develop). RISK-2 names B6 task 3.5, whose sentences follow `Needs:`.
  - Task 1.2: `tag=`/`tags=` includes expand to their regions; `example$` includes are not expanded.
  - D-1 and task 1.3: `render()`'s keys become repository-root-relative paths.
  - D-5 and task 2.2: class names and `rp_path` replaced as whole words, longest first; TC-2.2f.
  - Impact: a consumer's own OpenAPI goldens change on upgrade (unverified); task 2.5 adds the
    upgrade note.
  Not re-run (R-0005; the coordinator records the next gate).

- fresh re-score, 2026-12-05, 9.1/10, pass (a fresh reviewer). One blocker and one gap from the
  run-2 fixes, plus one minor, each checked in the code or the files and folded in:
  - Blocker: B5 `enforcement-in-the-core` edits `auth.py` (the gate), `sse.py`,
    `catalogue_routes.py`, `kit.py`, which task 2.1 rewires: RISK-8 in design.md; task 0.2 checks B5
    merged or `gate.need` named in B5's brief. B5's folder not edited (the lead tells its planner).
  - Gap: `Need` could not state needs decided at run time (`rp-transactions`, each operation's own
    permission, `router.py:746`; transitions, the transition's roles): an optional `extra` sentence
    on `Need` (D-5, task 2.1), TC-2.1g, TC-2.1h.
  - Minor: `proposal.md:7` "MWBv2 cost: none" contradicted Impact; now "none in code; an OpenAPI
    golden it keeps changes on upgrade (unverified)".

Scenario sign-off by the developer: pending.
