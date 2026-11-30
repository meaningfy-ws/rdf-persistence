# Seeds of delivery-tooling-fixes (secondary; never deleted or groomed)

Captured 2026-11-30 from the owner's brief to the planner and the three issues it names. The
EPIC (`proposal.md`) is the shaped truth; this file is the record of what it was shaped from.

## The brief

One SMALL epic, ideally one stage, covering three issues found while delivering earlier changes.

- **#560**: `make refresh-map` deletes 17 rows of `tests/audit/scenario-map.csv` that belong to
  other changes, and lists about 990 collected tests with no row. Find the root cause before
  deciding the fix.
- **#558**: no `make fix-spec-links` target, though skillery's `spec-stewardship` says to run it
  after `openspec archive`. Owner's lean: if the specs never hold relative links, add a cheap
  check that fails on a broken relative link and report to skillery that the step should be
  conditional, rather than writing a link fixer. Record it as a decision with that
  recommendation.
- **#557**: the test-tightening findings below Critical from the `value-class-mapping` review
  (W1, W2, W3, S4, S5, S6, C1), in `tests/unit/persistence/test_mapper_values.py` and
  `docs/modules/ROOT/pages/user-manual/files.adoc`; record in
  `openspec/changes/archive/2026-11-30-value-class-mapping/`.

## Issue texts (abridged; the issues are the source)

- #560 *Done when*: `make refresh-map` on a clean `develop` changes no existing row. *To decide*:
  per row, renamed (re-key), removed (drop) or not collected in a normal environment; whether the
  unmapped tests are a known backlog.
- #558 options: a `fix-spec-links` target and/or a `check-docs` check, or report to skillery that
  the step is conditional.
- #557: W2 refusal tests match too little; W3 three error-matrix rows untested; W1 compare the
  written graph whole; S4 one table per rule in T6; S5 the `loaded_graphs=[loaded]` snippet drops
  earlier loads; S6 two `# noqa: PLR0913` not recorded in D-3; C1 one over-long docs line.
