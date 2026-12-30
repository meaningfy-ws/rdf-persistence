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

## Delivery decisions

2026-12-30 · D-11 · the EPIC is delivered on one branch, `feature/comment-activity-graph`, in the worktree of the same id, one pull request per stage, where `tasks.md` and D-10 name a branch per stage · `meaningfy-git-workflow` keeps one branch per live EPIC · undo: cut the stage branch from `develop`
2026-12-30 · D-12 · stage 1 goes to one builder as one bundle, tasks 1.1 to 1.7 (24 estimated lines), one commit per task · every task is marked small and the sum is within the small-stage limit; a builder of its own for the riskiest task (1.5) is out of proportion here · undo: none needed
2026-12-30 · D-13 · task 1.1 also runs `make generate`, and its commit holds the regenerated manifests · `rdf_persistence/iris/domain/layout.py` is an input of the generator (`rdf_persistence_generation/library_interface.py`), which `tasks.md` does not say; the stage has one builder, so the worktree is its own · undo: none needed
2026-12-30 · D-14 · security surface of stage 1: yes, a restore accepts one more graph name from an uploaded dump (task 1.5) · so the review is not skipped as for a small stage, and the adversarial tester runs once, at Challenge, over the stage's diff · undo: none needed
2026-12-30 · D-15 · no `impact` run at stage start; `detect_changes` runs after the last code edit · the planned files did not change on `develop` since the facts were read at `d3df8c7c2`, and the plan rates both symbols this stage edits LOW · undo: run `impact` on `check_graphs` and `_require_distinct_graphs_of`
2026-12-30 · D-16 · the default-policy case of task 1.1 (no aggregate, aggregate graph or loaded graph) is proven by the INV-1 property in `tests/unit/iris/test_iris_policy.py`, not in `tests/unit/iris/test_layout.py` · it needs the minter, and a domain test may import nothing above the domain (`make check-architecture`) · undo: none needed
2026-12-30 · D-17 · task 1.6 uses the callers `tests/unit/api/test_gated_sparql.py` has: nothing hidden, one aggregate hidden, a grant on one aggregate; the file has no reader of one class · its `GRAPH` query asks `?s a ?o`, because the checked subset refuses a variable predicate · undo: add a caller who reads one class
2026-12-30 · D-18 · in stage 1 the review and the tester run before the full gate, which runs once, on the commit that holds the tester's tests and any fix · a gate before them would be void after the first added test, and other full gates hold the machine · undo: run `make check-all` on the reviewed commit
2026-12-30 · D-19 · review of stage 1, finding C1 (Critical, accepted): the policy check refused the default templates with random ids of length 8, because `comments` reads as such an id under `provenance` · the reader of aggregate IRIs takes no layout word as the path of a class, which no class can have, so reason 1 of D-1 holds for every id length; the id `comments` is not reserved, because a stored aggregate may have it · undo: reserve the id instead
2026-12-30 · D-20 · tester of stage 1, finding F1 (Critical, accepted): the dataset of gated SPARQL leaves the comment activity graph out by its name, whatever the registry lists; `gated_sparql.py` changes, where task 1.6 kept it unchanged · INV-4 then rests on the name alone, for a restored tenant too · undo: none needed
2026-12-30 · D-21 · replaces D-19, whose premise was wrong: only the IRI type of a class is kept from the layout words, its path is not, so a reader that skips them would read stored IRIs differently · the reader stays as it is; the policy check ignores a match whose path is a layout word, and `require_roots_apart`, which knows the schema, refuses every root whose IRIs can meet the comment activity graph · an application with a root of path `provenance` and ids that can read as `comments` is refused when it starts; the default ids cannot · undo: reserve the id `comments`
2026-12-30 · D-22 · a `Tenancy` built directly, without `ServiceKit`, never ran `require_roots_apart` · it now runs the comment-graph part of that check, so D-21 holds for both ways to start; the activity-template part stays with `ServiceKit`, because running it here could stop an application that starts today · undo: remove the call in `tenancy_wiring.py`
2026-12-30 · D-23 · the findings of stage 1 that are not Critical are in #1389 · its first three (map rows, how-to page, table of D-1) are done by the end of stage 3, before `make check-map CHANGE=comment-activity-graph`; the rest are outside this change · undo: none needed
2026-12-30 · D-24 · verifier of stage 1, verdict fail, three findings on the root check · accepted: it judges with the reserved words of the `Iris` in use, and the policy check leaves to it every match that has a path, which widens D-21 · not fixed: with a loaded graph template such as `{root}/{id}` and random ids of length 8 the policy check refuses at start a policy that started before, though nothing meets; rare, and stage 3 names it in the upgrade text · undo: check loaded graphs against the roots too
2026-12-30 · D-25 · second check of stage 1, verdict pass, one Minor finding (accepted as it is) · an aggregate template `{tenant}/{type}/{id}` with random ids of length 8, and a provenance template ending in the type of a root that has no path, is refused at start though nothing meets · stage 3 names it in the upgrade text beside the case of D-24 · undo: judge matches without a path against the roots too
2026-12-30 · D-26 · the follow-ups of #1389 that belong to this change are tasks 3.10 to 3.12; "a tenant is deleted" gets one small test, where D-1 says none is needed · every scenario of the change is checked against the tests before the last stage merges · undo: drop the scenario and step 3 of task 3.10
2026-12-30 · D-27 · stage 2 is built in the EPIC's worktree in this order: 2.1 beside a bundle of 2.2, 2.7 and 2.8 (disjoint files, and no module that 2.1 runs is edited); then a bundle of 2.3 to 2.6; then 2.9 with 2.10, one commit; then 2.11 · the golden files are taken before the reads change, and the reads come before the write (D-10) · undo: none needed
2026-12-30 · D-28 · security surface of stage 2: yes, INV-4 rests on where a record is placed; riskiest task: 2.9, one write across two graphs · the adversarial tester runs right after the commit of 2.9 and 2.10, with the security checklist; the recorded risks are RISK-1 to RISK-3 · undo: none needed
2026-12-30 · D-29 · no `impact` run at the start of stage 2, as in D-15 · none of the files stage 2 edits changed since the facts were read at `d3df8c7c2`, and the owner accepted the CRITICAL rating of `Outbox` (RISK-1); `detect_changes` runs after the last code edit · undo: run `impact` on `Outbox`
2026-12-30 · D-30 · the query templates of `outbox.py` move to a new module, `persistence/services/outbox_queries.py`, which `tasks.md` 2.3 does not name · the forms of D-5 take the module over the limit of 300 lines, and `catalogue_queries.py` already has this form; raising the limit for one module would weaken a guard · undo: move the templates back and raise the limit
2026-12-30 · D-31 · stage 2 gets the deep review, three independent runs (correctness, design, security), as the plan's RISK-1 to RISK-3 name its files; review and tester run before the full gate, which runs once on the commit that holds the tests and fixes, as in D-18 · undo: none needed
2026-12-30 · D-32 · RISK-2 measured in task 2.11 on 500 records, divided against whole: on Fuseki the history takes 0.75 and the pending records 1.07 times as long, on Oxigraph 1.07 and 0.69, at a machine load of about 25 · about the same on both stores, far below the limit of three · undo: none needed
2026-12-30 · D-33 · review of stage 2, Critical: a part whose entity another part of the record gives the class `oa:Annotation` is a comment part too and goes apart whole, with its link · a commit that changes the class of an entity gave a record whose other part lost its `rp:entity` and could not be decoded (INV-3) · undo: none, the record must decode
2026-12-30 · D-34 · review of stage 2, Critical: the comment statements of D-2 go apart in every record, one with no comment part included · the spec says "every", D-2 item 3 said otherwise; the design follows the spec · undo: restore item 3 and narrow the spec
2026-12-30 · D-35 · review of stage 2, decided by the owner ("Yes, keep its kind and the object it was about apart too"): in the record of a comment command, all types but `rp:Activity` and the command's own slots go apart too · it widens DEC-2 and D-2 and narrows RISK-8; the migration of stage 3 follows the same rule (D-7, tasks 3.5 and 3.6) · undo: the owner's decision
2026-12-30 · D-36 · after the merge of `develop`, `commit_request.py` has 301 lines, so its smallest self-contained piece moves to the module of `persistence/services/` it belongs to · the limit of 300 is a guard and is not raised, and stage 2 filled the module to it · undo: move the piece back
2026-12-30 · D-37 · three files that state scenarios change in stage 2: `openspec/changes/comment-activity-graph/specs/rp-messages/spec.md` and `openspec/changes/comment-activity-graph/specs/rp-schema-migrations/spec.md` for D-33 to D-35, and `tests/feature/surface_parity.feature`, whose rule on comments becomes the one of D-9 (task 2.10) · no scenario is dropped · undo: with D-33 to D-35 and task 2.10
2026-12-30 · D-38 · the golden request texts under `fixtures/cascade_requests` that `test_session_cascade_requests.py` compares are refreshed · D-4 and D-5 change the text of the commit's request and no golden of what an event, a history or a comment read gives; the differences are read before they are accepted · undo: with D-4
