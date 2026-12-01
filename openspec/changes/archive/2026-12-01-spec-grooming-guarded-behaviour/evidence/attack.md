# Attack on the PLAN of spec-grooming-guarded-behaviour (planner, 2026-12-01)

Inline, by the planner (P-0006 for this appetite: no separate attacker before the lead's gate).
Each counterexample ends as an error-matrix row, a `RISK-` or a PLAN fix.

- **A-1 A MODIFIED block silently changes a rule.** Probe: `temp/probe_modified_diff.py` (throw-away,
  run with `uv run --no-sync python -I`) diffed each MODIFIED block against its living requirement.
  Result: the `rp-iri-policy` and `rp-service-api` blocks differ only by their added sentence and
  scenario; `rp-developer-checks` "The tests of the changed files run on their own" loses exactly
  the sentences the `rp-testkit` planner requirement states (the same changes select the same
  tests, packages that differ, parallel or one process, `PYTEST_CHANGED_N`). → RISK-1, task 2.6.
- **A-2 A MODIFIED block that drops scenarios.** `openspec validate --strict` refused four
  MODIFIED blocks of `rp-developer-checks` ("archive refuses to drop them"). → PLAN fix: DEC-5,
  remove and re-add under new names; validation now passes.
- **A-3 The map is sound before the archive and stale after it.** `refresh_map.spec_names` reads
  the open change's deltas, where a removed requirement still has its heading; after the archive
  it does not. → RISK-2, error row, task 2.4.
- **A-4 A row of a removed scenario stays on it.** `test_nothing_changed_selects_nothing`
  (`tests/unit/tooling/`) maps to "nothing changed", which the first draft moved to `rp-testkit`.
  → PLAN fix: the scenario stays in `rp-developer-checks` (this repository's target); the
  planner's own scenario is named "no changed path" (gate run 1, gap F), so no name is in both.
- **A-5 A new text claims more than the code.** The first metamodel draft said "each `rp_` tag";
  `owned`, `internal` and `graph` carry no `rp_` prefix, and the generator has its own
  `GenerationAnnotation`. → PLAN fix: "the tags the library reads … and the UML converter writes";
  the library reads tags only through `RpAnnotation` (grep of `flag(`/`annotation(` calls).
  `ABSENT_KEY_VALUE` is never written to a graph (`vocabulary.py`), so the plumbing text says the
  report shows it, not that stored data holds it. → RISK-3, task 1.4.
- **A-6 A string slot holding an IRI.** Writing the order rule invites stating the text reading of
  an IRI, which contradicts the strictness of a tagged literal in the same slot. → DEC-6, Q-3.
- **A-7 The owner cuts stage 2 after stage 1 merged.** The open change still carries the stage-2
  deltas, so `check-map` keeps knowing both sets of names, and an archive would apply them. →
  task 0.3: the deltas leave the change before 1.1, the archive closes stage 1.
- **A-8 A parallel change edits the same requirement.** An archive of another change that
  modifies "The tests of the changed files run on their own" between our rebase and archive would
  be overwritten by our MODIFIED block. → RISK-4, error row (rebase, validate, re-read the block).
- **A-9 Assumption that sinks it:** the archive applies a REMOVED in one capability and an ADDED of
  the same name in another independently. Holds: each delta file is applied to its own spec
  (RENAMED → REMOVED → MODIFIED → ADDED per file); names are keyed per capability in `check-map`.
- **A-10 The probe left a side effect.** `uv run --no-sync` created an empty `.venv` in the
  worktree (CPython 3.13); the planner deleted it. Reported to the lead.
