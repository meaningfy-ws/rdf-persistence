# Clarity gate: uml-workflow-assignee-tags

Full gate on `design.md` + `tasks.md`, run by the planner after its own attack on the PLAN
(counterexamples folded in: a `.qea` with no `t_diagram.ParentID`; the library rule now judging
the IRI at conversion; a machine outside the converted packages; states moved under the machine).

- run 1, 2026-11-28, 8.8/10, pass under R-0005 (gaps: D-1 rests on an EA shape not yet seen in a
  file, closed by task 1.1 or a D-1 revision; four decisions provisional until the developer
  answers Q-1 to Q-4)

Accepted: none.

2026-11-28: the developer answered Q-1 to Q-4 as recommended (`inputs/qa.md`); DEC-1, DEC-4,
DEC-5 and DEC-6 are no longer provisional. The developer signed off the scenarios in
`features/uml-workflow-assignee-tags.feature` and the spec delta. Not re-scored here: a fresh
reviewer gates the PLAN next.

- run 2, 2026-11-28, 9.1/10, pass (fresh reviewer). Claims checked against the code (`uml/qea.py`
  `TABLE_COLUMNS`, `_unexpected`, `_nodes`, `_charts`, `_tags`; `uml/workflows.py` `_tags_of`,
  `_validated`; `collaboration/services/workflows.py` `_file_problem`; `Workflow` field order;
  `write.py` `_check_staged`): all hold. Gaps found and fixed: D-1 said revise "before task 1.4"
  while 1.3 builds on the probe's shape (now before 1.2, and 1.1 blocks 1.2 to 1.8); the builder's
  `DDL["t_diagram"]` lacks `ParentID`, so the new column check would fail every fixture (1.3 adds
  it; `EA_COLUMNS` confirms EA has it); D-1 did not say whether a non-Statechart diagram owned by
  the machine counts (it does not) or how the machine's tags are read (`_tag_text`); D-3 did not
  say whether a machine-tag problem stops the transition checks (it does not); RISK-4 claimed no
  parallel change touches `collaboration/services/workflows.py`, but `kit-api-gaps` does and
  `model-reference-docs` edits `rp_generation.yaml` (rewritten). Left: RISK-1,
  closed only by the probe.
