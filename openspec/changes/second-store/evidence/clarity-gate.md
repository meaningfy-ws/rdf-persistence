# Clarity gate: second-store

The PLAN was re-derived on 2026-12-22 for Oxigraph (`decisions-log.md`, "Re-shape for Oxigraph");
the runs below are of that PLAN. The run of the GraphDB and streaming PLAN is kept under them.

run 1, 2026-12-22, 8.9/10, fail
run 2, 2026-12-22, 9.2/10, pass

Both run inline by the planner (MEDIUM), after an inline attack (H1 to H6 in `decisions-log.md`).
Run 2 read only the gaps run 1 listed. Its score was past the bar while item 10 still failed:
INV-3 was proposed, not confirmed. The owner confirmed INV-3 in the closing round of 2026-12-22
("yes to all"), which closes item 10; run 2 passes from that answer.

Run 1, weighted: actionability 9.5, specificity 8.5, consistency 8.5, structure 9, disambiguation
9, reference clarity 8.5. Gaps:

1. Item 10: a reason written beside `none` in INV-2; INV-3 not confirmed. First part folded in;
   second part closed by the owner's confirmation.
2. Specificity: the default graph of `query` left to the inventory. Folded in: not the union, with
   the evidence.
3. Specificity: "a join that needs about two seconds" could pass for nothing on a fast machine.
   Folded in: the test asserts the unlimited run took two to ten seconds.
4. Actionability: tasks 2.3 and 2.4 let a builder edit the adapter "if the three files are used".
   Folded in: the builder stops and the lead adds a task (error matrix, first row).
5. Item 12: the three close tasks cited no decision. Folded in.
6. Consistency: the Fuseki-only list is in `design.md` D-7 and again in `tasks.md`. Left as is:
   each task must name its files.

Unmeasured numbers, stated as such in `design.md`: `client_queries` 4 (D-1), the 50 ms retry
(D-5).

Accepted gaps: none.

## The earlier PLAN (GraphDB and streaming), superseded

run 1, 2026-12-22, 9.0/10, pass

Run by the named agent `gate-runner` over the `design.md` + `tasks.md` in git at `eb4fb2537`,
after two plan attacks (F1..F13, G1..G12 in `decisions-log.md`). Weighted sum 8.97. Its gaps and
their handling are in `decisions-log.md`, "Gate run 1". That PLAN is now the starting point of
`graphdb-store` and `streamed-dump-restore`.
