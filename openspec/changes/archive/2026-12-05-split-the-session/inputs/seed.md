<!-- SECONDARY INPUT: preserved, never groomed. -->

# Seed of split-the-session (backlog B4)

The seed is backlog row 3, **B4 Split the session**, of the toolkit critical review, approved by
the owner on 2026-12-04:
`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog.

| Field | Value (as P8 states it) |
|---|---|
| Appetite | LARGE |
| Why | the strongest hotspot on every axis; enforcement (B5) needs its seams |
| Findings | F-P0-001 (F-P1A-001, F-P2-013, F-P7-015), F-P3-003, F-P1A-007, F-P1A-009 to F-P1A-011, F-P1A-020, F-P1A-023, F-P1A-029, F-P0-003 to F-P0-005, F-P0-015, F-P7-019, F-P7-020 |
| Risk | medium: import paths of session parts may move |
| Depends on | B3 (`faster-tests-and-ci-lanes`); in-flight `module-size-and-layers` (its "splits later" is this EPIC; it delivers the size guard and the owner's layer direction, F-P0-014, F-P2-011, F-P3-006, and answers Q-03) |
| Open questions | none in P8 |

The lead's brief added, for this change:

- `persistence/services/session.py` is the target; the split preserves behaviour; the public
  import surface stays (re-exports or a stated deprecation); tests stay green at every stage; one
  stage per seam.
- B5 (enforcement in the core, F-P5-005, F-P1A-003) puts one access check on
  `Session`/`Transaction`/`UnitOfWork`. This change leaves one named seam for it and does not plan
  the enforcement.
- `Tenancy` (20 constructor parameters, F-P1A-020) is in the row; B1's LD-1 has `Tenancy` keep
  deriving its keys (`safe-defaults-and-green-nightly` design D-2).
- `class-hierarchy-parts` may overlap in `session.py` (checked: it does not, see recheck.md).

The finding texts are in the stage reports of the same folder (`p0-baseline.md`,
`p1-code-library.md`, `p2-history.md`, `p3-declared.md`, `p7-maintainability-tests.md`); each id's
state on today's `develop` is in [recheck.md](recheck.md).
