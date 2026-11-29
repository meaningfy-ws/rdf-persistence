# Clarity gate of generic-write-contract

PLAN = `design.md` + `tasks.md`, with the spec delta and the two feature files.
`openspec validate generic-write-contract --strict`: valid (2026-11-29).

- run 1 (planner, owner away), 2026-11-29, 8.83/10, pass under R-0005 (≥ 8.8 accepted)

Rubric (weighted): actionability 9 (every task names files, the failing test and acceptance; PD-7
gives the step order); specificity 9 (signatures, messages, statuses, keys named); consistency 9
(DEC ↔ PD ↔ spec ↔ features cross-checked; MODIFIED requirement copied whole); structure 9;
disambiguation 8.5; reference clarity 8 (tasks cite `PD-n` under `design.md#decisions`, not one
anchor per decision). Checklist: 13 items ticked except item 12 (as above) and the byte budget.
Minimums for MEDIUM met: 7 anti-pattern rows, 23 error rows, 2 worked examples.

Grounding checked against the code at 77480736: `Documents._typed`/`_type_of` read `type`
(documents.py); the served context has a term per class and pyld compaction answers the class name
(probe); two existing tests PUT a GET body (`test_dependent_routes.py`, `test_open_event_stream.py`);
`RpModel` forbids extras (base.py); the shapes run in `Aggregates._triples` before any session; the
validators' reader, key checks and error policy (aggregate_validators.py); the wiring lines in
kit.py; `_body` and `AggregateOpenApi` (openapi.py).

Gaps folded in: tasks.md now points `PD-n` at `design.md#decisions`; a test file named in 2.4 that
does not exist was replaced by the folder it means.

Gaps left for the owner (not fixed, no re-run, R-0005):
- `design.md` is 25.6 KB against MEDIUM's 12 KB budget (`design-budgets.json`), as the repository's
  recent PLANs are; trim on request.
- Item 12: one anchor per decision would need explicit anchors in `design.md`.
- Every DEC is proposed, not decided (tasks.md §0); a different answer re-opens the PLAN.
- PD-1 expects green from F-2; a red class adds a `_type_of` fix recorded in delivery.

Accepted gaps (`DEC-` ids): none yet; the owner confirms or rejects at sign-off.
