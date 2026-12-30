# Decisions log of comment-activity-graph

- 2026-12-29 · comment-activity-graph · shaped from the owner's decision of the day · the layout
  change is planned as a change of its own.
- 2026-12-29 · comment-activity-graph · round 1 answered (`inputs/qa.md`): DEC-2 (the record is
  split), DEC-3 (the name is derived), DEC-4 (the optional field of a step) · each fixes the stored
  layout or a file format, so each was asked.
- 2026-12-29 · comment-activity-graph · after the plan attack: the placement rule names the
  toolkit's comment vocabulary (D-2); the migration has nine steps (D-7); the way back covers
  every stamped database (D-8); a provenance graph that ends with the suffix is refused (D-1);
  the success measure says that a test looking into the stored graphs reads both; RISK-8 added ·
  eleven counterexamples, each taken into the PLAN.
- 2026-12-29 · comment-activity-graph · the planner works for the owner through a coordinating
  session and asks the owner nothing directly; the closing round is the pull request's list of
  decisions and risks · the owner's order for this session.
- 2026-12-29 · comment-activity-graph · closing round · answered: the owner accepted the plan as it
  is; INV-6 confirmed; RISK-1, RISK-7 and RISK-8 accepted; built after the changes already queued;
  the next release waits for stage 3 · the gate's open gap is closed by the confirmation.
- 2026-12-30 · comment-activity-graph · facts of the code read again on `develop` at `d3df8c7c2`
  (first read at `589e1bde6`), after the merge of `develop` into the plan's branch. Changed, of
  the files the plan names: `commit_request.py` alone, where `send` awaits the new `_settled`,
  which reads `_confirmed` once more after a store fault and raises `CommitUnconfirmed`
  (confirm-stored-write D-1); `data-flows.adoc` and `upgrade-notes.adoc` changed in other
  sections. Corrected: the Context of `design.md` names `_settled`; one row of the error matrix;
  the Keep of task 2.9; the commit the facts were read at. Stayed true: the confirmation reads
  the record only through `RECORDED` and `ID_TAKEN`, which D-4 and task 2.6 already turn to both
  graphs, so the five call sites, `_record`, `RECORD`, `write_request.py`, `outbox.py`, the graph
  sets of the move and the restore, the policy check, the step model, the chain at version 3 with
  `1__2.yaml` and `2__3.yaml`, every named test file and line, the five spec deltas' base
  requirements and the baseline of the golden files (no module of events, relay, outbox, history
  or comments changed) are as planned. No tests new on `develop` look for a comment's record in
  the stored provenance graph · no DEC, scope, interface, layout or stage changes; the gate's
  score stands.
