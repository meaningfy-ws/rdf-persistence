# Decisions log: streamed-dump-restore

## Shaping and planning

- 2026-12-22 · EPIC · split from `second-store` and parked · `second-store` became Oxigraph only;
  the split is the planner's assumption (`second-store` A-2), not yet the owner's word. The
  decisions are `second-store`'s old DEC-12 and its closing-round answers OQ-1 (a) and OQ-5 (a).
- 2026-12-22 · resume condition · assumed by the planner (`second-store` A-8): the owner schedules
  #1051 · no date or trigger was given.
- 2026-12-22 · appetite · MEDIUM, the planner's estimate · no PLAN exists; the gated one in git
  (`eb4fb2537`) covered streaming together with GraphDB at LARGE.
- 2026-12-22 · DEC-4 · new · the old shape put streaming before the second adapter so that the
  adapter was written once; with Oxigraph first, its two whole-database members are moved here.
- 2026-12-22 · the split and the resume condition · confirmed by the owner ("yes to all") ·
  `second-store`'s closing round.
