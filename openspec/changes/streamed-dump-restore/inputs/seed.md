<!-- SECONDARY INPUT. Never groomed. The EPIC (../proposal.md) is the shaped truth. -->

# Seeds of streamed-dump-restore

Split from `second-store` on 2026-12-22, when the owner chose Oxigraph next and asked to "revise
the epcis and shape and plan". The planner asked whether streaming stays in `second-store` and
got no answer; the split is the planner's recommendation, taken as an assumption
(`../../second-store/inputs/qa-oxigraph.md`, Q2 and A-2).

- The seed is issue #1051 ("perf: stream the quads of a tenant dump and restore", open).
- The question rounds that settled the streaming design are in
  `../../second-store/inputs/qa.md` and `../../second-store/evidence/decisions-log.md` (attack 2,
  G1 to G12; the closing round's OQ-1 and OQ-5); they are not copied.
- The PLAN gated on 2026-12-22 (9.0/10; stage 3 the streaming port, stage 4 the dump and the
  restore, D-8, D-9, INV-4 to INV-6) is in git at `eb4fb2537`:
  `openspec/changes/second-store/design.md` and `tasks.md`. Re-derive from it on resume.
