# Decisions log: graphdb-store

## Shaping and planning

- 2026-12-22 · EPIC · split from `second-store` and parked · the owner chose Oxigraph next and
  parked GraphDB; the decisions are `second-store`'s old DEC-3, DEC-5, DEC-7, DEC-8, DEC-12 and
  DEC-14, renumbered DEC-1 to DEC-6 here.
- 2026-12-22 · resume condition · assumed by the planner (`second-store` A-8): the owner un-parks
  it, the trial licence expected first · the owner named the licence, not a date.
- 2026-12-22 · appetite · MEDIUM, the planner's estimate · no PLAN exists; the gated one in git
  (`eb4fb2537`) covered GraphDB together with streaming at LARGE.
- 2026-12-22 · DEC-6 · kept from the gated shape (the adapter after the streaming port) · the
  owner's choice of that day; the Oxigraph adapter is written against the port as it is, so the
  owner may lift it on resume.
- 2026-12-22 · the split and the resume condition · confirmed by the owner ("yes to all") ·
  `second-store`'s closing round.
- 2026-12-22 · spike evidence · carried from `feature/second-store` at `bdb8ab832` (PR #1200, which
  this EPIC's PR #1201 replaces) · `spike.md`, `re-ground-1-1.md` and the delivery decisions
  below; that branch's `handover.md`, `tasks.md` and roadmap changes are not carried, they
  describe the old GraphDB PLAN. DEC-1 and the Rabbit-holes now start from the spike's results.

## Delivery decisions carried from the old `second-store` PLAN

As written on `feature/second-store`; "D-6", "RISK-3", the task and stage numbers are the old
PLAN's.

- 2026-12-22 · D-10 · stage 1 works on `feature/second-store` in one EPIC worktree, not `feat/second-store-<n>`
  as `tasks.md`'s preamble says: the branch rule of `meaningfy-git-workflow` allows no `feat/`
  prefix. Undo: rename the branch before the PR merges.
- 2026-12-22 · D-11 · task 1.1 found that `tests/audit/scenario-map.csv` is generated (`make scenario-map`) and
  keyed without parameter ids. Stage 6 runs that target and edits no row by hand (D-6 and the
  `tasks.md` preamble say otherwise). Undo: none needed, no code yet.
- 2026-12-22 · D-12 · the CRITICAL impact of `Store`, `ToolkitStore` and `TracedStore` (152 symbols) is the
  port change the EPIC is for (RISK-3, accepted); reported to the owner, not a stop by itself.
- 2026-12-22 · stage 1 · spike: S-1 to S-5 and S-9 to S-11 pass, S-8 licence passes, **S-6 and S-7
  fail** (`spike.md`). By task 1.2's rule the EPIC is stopped until the owner records go or stop
  (task 1.3).
- 2026-12-22 · D-13 · the stage check found the S-6 reductions misreported (the `FILTER` had been dropped) and an
  S-7 server setting untried; one fix run. S-6: only the `CONCAT(STRUUID(), …)` rewrite gives
  distinct tokens on both stores; S-7: the setting changed nothing. Both verdicts stay.
- Upstream (this repository): two faults in `query_within` found by the spike, filed as issues
  #1198 and #1199; they concern the Fuseki code as it is and stay open.
- 2026-12-22 · D-14 · stop (task 1.3): the owner first answered a (re-spike with a query rewrite and
  an adapter clock), then replaced that answer: Oxigraph is the second store (PR #1201), GraphDB is
  parked. The re-spike is stopped unfinished (`spike.md`); no stage starts from the GraphDB plan.
