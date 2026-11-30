# Seeds of tooling-and-changelog-hygiene (secondary; never deleted or groomed)

Captured 2026-12-01 by the planner from the lead's brief and the two issues. The EPIC
(`proposal.md`) is the shaped truth; this file is what it was shaped from.

## The brief (the lead, 2026-12-01)

- Change id `tooling-and-changelog-hygiene`; appetite SMALL, ideally one stage, one PR;
  developer-tooling and docs changes, no library code.
- #584: go item by item; say for each whether it is still open on `origin/develop`; plan it or
  drop it with a reason. Items "for the owner" become DECs, not tasks.
- #602: a DEC with options (a) cut the hand-written section at each release (a procedure step plus
  a check that fails when *Unreleased* holds a released entry), (b) release-please writes
  `CHANGELOG.md`, breaking notes in commit footers, (c) drop the hand-written file and link the
  GitHub releases. Recommend from evidence. Plan the one-off clean-up of *Unreleased* into
  sections 0.19 to 0.22 from the GitHub release notes and git log, never invented.
- `toy-service-without-workarounds` and `batch-class-reads` are built in parallel and add rows to
  `tests/audit/scenario-map.csv` and lines to `CHANGELOG.md`: name the overlap and the rebase rule.
- Owner's rules carried by the brief: R-0002 (risks from this task's context), R-0003 (how success
  and failure are checked; test first), R-0005 (gate from 8.8 accepted), R-0012 (a todo per open
  issue), R-0014 (each decision with context, options, one recommendation and its reason; the
  plan defaults to it).

## Issue #584 (open): follow-ups of the delivery-tooling-fixes review

The body's 20 items (scenario map and `check-map`: 8; spec links: 3; tests and mapper: 2; map rows
to re-judge: 3; for the owner: 4) and the owner's comment (two more: whether CI runs `check-map`;
`make lint` misses formatting). Each item, its state on `origin/develop` and its fate:
`design.md`, [The #584 ledger](../design.md#the-584-ledger).

## Issue #602 (open): CHANGELOG.md's Unreleased section still holds released work

*Unreleased* holds entries released in 0.19.0 to 0.22.0 and two `### Added` headings;
release-please has `skip-changelog: true`; the GitHub release notes come from the release PR body.
Found while planning `cascade-refusals-docs` (#572). Decide one of three ways (the brief's a, b, c).

## Sources read

`AGENTS.md`; the archived `2026-11-30-delivery-tooling-fixes` (`design.md` D-11, D-14, DEC-8,
DEC-9; `tasks.md` Follow-ups; `evidence/map-agreement.md`); `tests/audit/refresh_map.py`;
`tests/unit/tooling/test_refresh_map.py`, `test_check_docs.py`;
`tests/unit/persistence/test_mapper_values.py`; `docs/tools/check_docs.py`; `Makefile`;
`.github/workflows/ci.yaml`, `release.yaml`; `release-please-config.json`,
`.release-please-manifest.json`, `VERSION`; `CHANGELOG.md`; `develop/index.adoc` (*Cutting a
release*, the Make table); `openspec/specs/rp-developer-checks/spec.md`,
`rp-service-api/spec.md`; `rdf_persistence/api/entrypoints/problems.py` (the 404's `detail`);
`tests/unit/api/test_dependent_routes.py`; the GitHub releases v0.19.0 to v0.22.0
(`gh release view`); `git blame` of *Unreleased* and `git merge-base --is-ancestor` against the
tags; the open changes `cascade-refusals-docs`, `toy-service-without-workarounds`,
`batch-class-reads` (their shared files).
