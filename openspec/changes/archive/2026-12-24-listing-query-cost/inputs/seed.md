<!-- SECONDARY INPUT: the seeds of this EPIC, 2026-12-22. Never groomed or deleted. -->

# Seeds for listing-query-cost

## The owner's order

- 2026-12-09: "clean, maintainable code first, then a performance assessment, then optimisations"
  (quoted in the archived `performance-assessment` proposal).
- 2026-12-22, in the shaping session: "shape the performance fixes EPIC". The two question rounds
  of that session are in `qa.md`.

## What was read

- `openspec/changes/archive/2026-12-21-performance-assessment/evidence/profile.md`: the figures,
  the ranked findings, the notes and the issue comments.
- `openspec/changes/archive/2026-12-21-performance-assessment/proposal.md`: DEC-4 (the ranking
  rule), DEC-12 (what "idle" means), DEC-13 (the profile's runs keep no budget), DEC-14 (#971 is not
  re-baselined there) and the no-gos.
- `openspec/changes/archive/2026-12-21-performance-assessment/inputs/code-facts.md`: where each
  issue's code is.
- Issues #963, #971, #252, #125 and #1052, with the figures posted on each on 2026-12-21.
- `rdf_persistence/api/entrypoints/listing_membership.py` (`held_plan`, `_members`) and commit
  `25291d760` "fix: count roots, not graphs, on a keyset page".

## The figures this EPIC starts from

All from `profile.md`: Fuseki 5.6.0 with a 512 MB heap, the in-process toy service, a loaded
machine (load average 14 to 29 on 20 cores), the median of three runs, commit `e3e43e30c`.

| Suspect | Issue | Size | Figure (range), ms | Budget, ms |
|---|---|---|---|---|
| `not_held_by` page of 50 | #963 | 10,000 held of 20,000 | 4,596 (4,052 to 5,481) | 300 |
| `held_by` page of 50 | #963 | 10,000 held | 1,663 (1,518 to 2,000) | 300 |
| stream of all summaries | #971 | 1,226 | 1,880 (1,537 to 2,073) | 1,045 |
| first referrers page | #252 | 10,000 books | 1,407 (1,349 to 1,468) | none |
| refused cascade | #252 | 499 authors | 10,657 (10,140 to 13,159) | none |
| delete of an unreferenced book | #252 | 10,000 books | 220 (153 to 310) | none |

The sizes of 100,000 were not measured: the quad import to Fuseki timed out in setup.
