# Decisions log of file-hooks

## Shaping and planning

2026-12-29 · shape · shaped from the brief in `inputs/seeds/brief-2026-12-29.md` and issues 1278 and 1279 · the owner's decision of 2026-12-28 to shape it; five questions went to the owner through the coordinating session
2026-12-29 · DEC-6 · the owner: a callback runs on a deletion, only for applications that ask for it · question 1 of `inputs/qa.md`, option (a)
2026-12-29 · DEC-5 · the owner: a callback receives the whole earlier document · question 2, option (a)
2026-12-29 · DEC-2 · the owner: the filled fields are named in the model, on the file class · question 3, option (a)
2026-12-29 · DEC-4 · the owner: when the fields cannot be filled the upload is refused and nothing is stored · question 4, option (a)
2026-12-29 · No-gos · the owner: no removal callback for a file removed together with something else · question 5, option (a)
2026-12-29 · closing round · answered · the five answers above, each the recommended option; they reached the session through the coordinating session
2026-12-29 · C-7 · the shaping session's assumption settled by reading: a file class may not carry `rp_derived` today and has no write form · the generator's hard check and its test; so the PLAN adds two generator edits and a requirement in `rp-generation`
2026-12-29 · D-5 · the TypeScript generator and the typed client template are not changed, though the proposal said the generated client leaves the filled slots out · the upload's document is an untyped object there; the generic form already drops read-only keys
2026-12-29 · D-6 · a fill hook is registered for the served file class by its own name, one per class; the arguments are named `file_fills` and `after_removal` · the planner's choice; the proposal left the names to the PLAN
2026-12-29 · D-7 · a graph class with a fill hook parses its bytes twice · the planner's choice, RISK-3; parsing once changes the persistence session's public call
2026-12-29 · D-1 · for a removal the record's `version` is the version the aggregate was removed at · DEC-7 left it to the PLAN
2026-12-29 · INV-1 to INV-5 · proposed by the planner, not confirmed by the owner · no invariants answer was available; `design.md`, Open Questions, Q-1, and the precondition of `tasks.md`
2026-12-29 · D-6 · the filled slots are read as JSON names in one place, `FileHooks.filled` · the plan attack, counterexample 1
2026-12-29 · Q-2 to Q-4 · three questions for the owner, each with a default the plan builds: the typed client gives no sign, an inherited `rp_derived` now needs a hook, a filled slot is written with the uploader's rights · the plan attack and gate run 1
2026-12-29 · gate · run 1 8.6/10 fail; gap check 6 of 8 closed, the independent reader's score 8.9/10; fail on the unconfirmed invariants alone · `evidence/clarity-gate.md`; the owner accepts 8.7
2026-12-29 · INV-1 to INV-5 · the owner: "Yes, all five" · second round, shown in plain words; the gate closes with pass
2026-12-29 · RISK-2 · the owner: the typed client gives no warning, accepted, with a warning in the documentation · second round, question 2
2026-12-29 · RISK-12 · the owner: an inherited `rp_derived` needs a hook, accepted, "the error says what to do" · second round, question 3
2026-12-29 · row 22 · the owner: a filled field the uploader may not write refuses the upload with 403, documented and proven by one test, task 2.6 d) · second round, question 4
2026-12-29 · build · the owner: yes, after the queued fixes and the build of `confirm-stored-write` · second round, question 5; `tasks.md` precondition, `openspec/roadmap.yaml`
2026-12-30 · re-read · every fact of the PLAN read again at `develop` `86202132d` (0.44.0); no decision, scope or public interface changed, and the three living requirements the deltas touch are unchanged · what went first is merged: the queued fixes, `confirm-stored-write`, `comment-activity-graph`; corrected: moved lines, `NAMES`, D-9 (the size is counted without the filled slots)
2026-12-30 · D-3, D-6 · the toolkit's own texts quote no stored or answered value: the warning of `previous-undecoded` uses `traceable`, and the errors of `fill` name the hook, the slots and the kind of fault · the rule 0.44.0 set for log records; status codes and rows unchanged
2026-12-30 · row 23 · an unconfirmed commit calls no callback, though the change may be stored · follows from `CommitUnconfirmed` and the No-go on a delivery guarantee; stated on the how-to page

## Delivery decisions

2026-12-30 · D-11 (stage 1) · one builder does tasks 1.1 to 1.5, one after another, and they are one commit · the tasks share `E/kit_files.py`, `T/test_after_commit.py` and the generated files, and the plan sizes the stage at 90 added lines, within the small-stage limit; undo: none needed
2026-12-30 · D-12 (stage 1) · no re-index and no impact run at the start of the stage; the impact lines of `tasks.md` are used · they were read at `86202132d` the same day and no source file has changed since; the re-index slot was not granted; undo: run `make reindex-graph` before the full gate
2026-12-30 · D-13 (stage 1) · the review runs before the stage's full gate, on the task gate's result · the full gate waits for two other jobs (`tasks.md`, "Gates of each stage"); the gate then runs once, on the reviewed code merged with `develop`; undo: none needed
2026-12-30 · D-14 (stage 1) · no adversarial tester · no invariant of the stage names one, and the stage touches no access control, input parsing, secret, subprocess or serving of files; undo: brief a tester before the merge
2026-12-30 · D-15 (stage 1) · `E/service.py` stays at its limit of 300 lines by a shorter paragraph on `after_commit` in the docstring of `install_service`; the reviewer judges whether a caller loses something · the callback order and the record's slots are on the how-to page and on `FileHooks`; stage 2 must free lines there before it adds `file_fills`; undo: restore the paragraph and free lines elsewhere
2026-12-30 · D-16 (stage 1) · the review found nothing Critical; its four findings are under the floor and not fixed, listed here and not in an issue, since the owner's instructions allow no follow-up issue unasked · `epic-delivery`, the floor; undo: one fixer brief with the four lines below
  - W1 (correctness) `T/test_after_commit.py:145`, `T/test_after_removal.py:46`: no test covers a file whose stored class differs from the class of its route; the reviewer's probe shows the code is right
  - W2 (design) `E/file_commit.py:32`: a failing `after_removal` callback is logged as "after_commit callback failed"
  - W3 (correctness) `docs/modules/ROOT/pages/howto/event-driven.adoc:750` and `howto/files.adoc:32`: "Follow a file commit", which the how-to page links for removals, names neither a removal nor `after_removal`
  - S1 (design) `S/file_hooks.py:22`: the docstring of `FileHooks` does not name the removal callbacks
2026-12-30 · D-17 (stage 1) · the checker runs before the full gate and before `develop` is merged in, for the reason of D-13; if that merge conflicts in a source file of the stage, the checker reads the resolved files again · undo: none needed
2026-12-30 · D-18 (stage 1) · `tell_committed` takes `Iterable[Callable[[FileCommit], object]]`, not the planned `Iterable[AfterCommit]` · `FileHooks` is a service and cannot import `AfterCommit` from the entrypoints; the reviewer and the checker agree; the public arguments keep `AfterCommit`; undo: none needed
2026-12-30 · D-19 (stage 1) · the checker's verdict is pass; its two warnings are under the floor and not fixed, as in D-16 · undo: one fixer brief with the two lines below
  - C1 `docs/modules/ROOT/pages/howto/serve-collaboration-routes.adoc:608,621`: the examples are registered for `CatalogueFile` and name, in a comment, the slot `edition`, which that class does not have
  - C2 `E/kit_files.py:83` and the same page: `previous` holds also the slots the caller may not read, and the page does not say so; a callback that forwards it could disclose them
2026-12-30 · D-20 (both stages) · stage 2 is built now, on this branch on top of stage 1; both stages go in one pull request, with one merge of `develop`, one full gate on the head commit and one merge, instead of the two pull requests of `tasks.md` (DEC-1) · the owner, on the item of this build, 2026-12-30: "do the minimum necessary ot get you to the end result. nothing more"; the coordinating chat turned it into this order; undo: open one pull request per stage from the two build commits
2026-12-30 · D-21 (both stages) · the close is one pull request with one full gate: acceptance report, acceptance under the owner's standing acceptance if every criterion passes, archive · as D-20; if a criterion does not pass, nothing is accepted and the owner is asked; undo: one pull request per step
2026-12-30 · D-22 (stage 2) · tasks 2.1 to 2.7 are one builder's and one commit; one review run (correctness and design, with the refusal of a client's filled slots and the 403 of row 22 as its security focus) and one checker; no adversarial tester and no second epic-end run · security surface: yes, a client's document is checked for slots it may not set; the plan's tests 2.4 b) and h), 2.5 b) and 2.6 a) and d) are the attacks on it; the rest as D-20; undo: brief a tester before the merge
2026-12-30 · D-23 (stage 2) · `E/service.py` is at its limit of 300 lines: the lines for `file_fills` come from tightening the docstring paragraphs of `install_service` on its file arguments, whose detail is on the how-to page; no code moves for it · the smallest way; undo: restore the paragraphs and split the module
