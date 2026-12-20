Scenarios of `specs/rp-mcp-surface` and `specs/rp-messages` signed off by the lead, 2026-12-07,
on the developer's answer to the sign-off question: "Reassess, prioritise to have robust elegant
maintainable" (read as the developer's "choose what is best": the lead decides and records it; the
developer may overrule any scenario at a stage PR).

Reassessed against robustness, elegance and maintainability, after task 0.3 ([design.md
DD-1](../design.md#delivery-decisions)):

- Kept as written: every scenario states one observable answer of the surface (status, problem
  kind, what is listed or stored) and none names an implementation; each maps to a row of the
  design's error matrix, so each gets one test and no more.
- "a move under a read-only ceiling" is already true over REST since B5 (`decide_verb` runs
  `within_ceiling`); the scenario stays, as the proof that MCP keeps it (stage 3).
- "hidden from the user" has a read part (stage 1, `read_aggregate`) and a listing part (stage 2,
  `list_aggregates`); one scenario, marked by a test in each stage.
- "the classes come from the schema" names `Book` and `Shelf`, the toy service's classes, so it
  stays generic (AGENTS principle 3).

No scenario changed, so no re-sign is pending.
