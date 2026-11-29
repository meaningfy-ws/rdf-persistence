# Hand-over: test-time-cuts, after stage 1

## Done
Stage 1 (tasks 1.1 to 1.7), the only stage, in one PR into `develop`, merged after this note.

## Decided since the PLAN
D-1 to D-8 (design.md, Delivery decisions).

## Open
- meaningfy-ws/rdf-persistence#505: `test_freshness_plugin.py` errors on a second `make_project`
  in one process (pre-existing on develop).
- meaningfy-ws/rdf-persistence#506: the review's findings under the floor (seed cache
  housekeeping, the freshness helper's reuse).
- Upstream: meaningfy-ws/skillery#389 to #393 (minimal tests, fewer test runs, the review set,
  reviewer output, parallel builders in one worktree). Once released, retire P-0048, P-0049 and
  the `develop/agents.adoc#challenge` overrides through the rulebook.
- Repository rule vs session hygiene: P-0049 overrides `epic-delivery`'s T1/T2 test re-runs here.

## Next
Close the change: no docs owed beyond those in the PR (`evidence/acceptance.md` records the
skipped demo); archive `test-time-cuts` per `spec-stewardship` (`openspec archive test-time-cuts
--yes`, then `openspec validate --all --strict`).

## Prompt
Act as the team lead. Close openspec/changes/test-time-cuts from handover.md: archive it and
open the archive PR into develop.
