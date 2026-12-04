# Archive ledger

This ledger records what became of the archived items that read as not done (F-P2-009) and of the
four dead documentation targets (F-DOC-002). Archived changes are never edited (DEC-10); this file
is the record. File paths are relative to `openspec/changes/archive/`. "PR #n" is a merged pull
request of `meaningfy-ws/rdf-persistence` (`gh pr view n`); an issue is read with `gh issue view n`.

The 30 `tasks.md` files hold 86 unticked `- [ ]` boxes. Under D-4, 59 of them are open todos
(R-0012) and are left out: each sits under a heading named "Open issues", "Follow-ups", "Open
items" or "Open" (and "Todos") and states a reason. The other 27 get a row below. Eight of those
27 sit under such a heading but give no reason, so they are rows (section C). Section A holds the
eleven lines F-P2-009 cites, section B the other unticked boxes, section C the eight, section D
the ticked boxes whose text says "not done" or "moved", section E the dead targets. Inline roadmap
boxes (`[ ]` inside a `- [x]` line) are rows only where they carry a fact the task boxes do not.
The rule behind most rows: the lead's last task (gates, review, PR, archive) was archived unticked
while its PR was merged; the box was never ticked afterwards.

Searches used throughout: `gh pr view <n>`, `gh issue view <n>`, `git -C W log --oneline --all -i
--grep=<change id>`, `git -C W log --merges`, `CHANGELOG.md`.

## A. The eleven lines of F-P2-009

| Archived file and line | What it says | What happened | Source |
|---|---|---|---|
| 2026-11-21-nested-collections/tasks.md:55 | 1.8 lead: gates, review, PR, CI, acceptance, archive | Done. PR #234 merged 2026-11-21; accepted and archived (#236), reconciled (#237) | `gh pr view 234`; `git log --grep=nested-collections` |
| 2026-11-21-uml-to-linkml/tasks.md:50 | 1.9 lead: verdicts, stage 1 gates, review, stage PR merged | Done. Stage 1 PR #212 merged 2026-11-20; archived in #230 | `gh pr list --search 'uml-to-linkml'`; `git log --grep=uml-to-linkml` |
| 2026-11-28-consumer-write-rules/tasks.md:61 | 2.6 lead: gates, full review, PR, reconcile, archive | Done. Stage 2 PR #447 merged 2026-11-28; archived in #456 | `gh pr view 447`, `456` |
| 2026-11-28-uml-workflow-assignee-tags/tasks.md:29 | 1.8 lead: `make refresh-surface`, gate, review, PR closing #471 | Done. PR #500 merged 2026-11-28; #471 closed 2026-11-29; archived in #501. That `refresh-surface` ran: not recorded | `gh pr view 500`; `gh issue view 471` |
| 2026-11-28-write-rules-followups/tasks.md:32-33 | roadmap: fix to the floor, `make check-all`, PR unticked | Done. PR #464 merged 2026-11-28; archived in #465 | `gh pr view 464`, `465` |
| 2026-11-28-openapi-refusal-problems/tasks.md:22 | roadmap: review, fix, `make check-all` unticked | Done. PR #462 merged 2026-11-28; archived in #463 | `gh pr view 462`; `git log --grep=openapi-refusal-problems` |
| 2026-11-30-generic-write-contract/tasks.md:131 | 2.9 lead: gates, MEDIUM review, fix pass, PR, acceptance, archive | Done. Stage 2 PR #568 merged 2026-11-30; archived in #570, reconciled in #575 | `gh pr view 568`; `git log --grep=generic-write-contract` |
| 2026-12-02-review-floor-sweep/tasks.md:197-200 | roadmap: every task, the three stage PRs, Q-18 to Q-20, the issue todos, archive unticked | Done. Stage PRs #676, #687, #689 merged 2026-12-02; Q-18 to Q-20 answered (ticked at :211); archived in #690, accepted in #696. The issue todos below are open-todo rows, left out | `gh pr view 676 687 689`; `git log --grep=review-floor-sweep` |
| 2026-11-25-generator-module-cycles/tasks.md:149-150 | roadmap: stages 1 and 2 (tasks 1.1 to 2.6) unticked | Done. Stage 1 PR #358, stage 2 PR #368 merged 2026-11-25; archived in #373 | `git log --merges`; `gh pr view 368` |
| 2026-11-30-test-and-cache-hygiene/tasks.md:14 (and :26) | 1.3 owner: `make check-all`, review, PR naming #537 and #534 | Done. PR #548 merged 2026-11-30; #537 and #534 closed 2026-11-30. The box says the task stays open until the PR merges | `gh pr view 548`; `gh issue view 537 534` |
| 2026-11-30-family-filters-follow-ups/tasks.md:20-22 | ticked 2.4b: one planning session for a batch's replaces; "Not done here, moved to #594" | Moved to #594, then done: #594 closed 2026-12-01 by hand after PR #609 (ratio 1.11, re-run 1.08) | `gh issue view 594`; `gh pr view 609`; `2026-12-01-batch-class-reads/tasks.md:47` |

## B. Other unticked boxes that are not open todos

| Archived file and line | What it says | What happened | Source |
|---|---|---|---|
| 2026-11-24-converter-hardening/tasks.md:115 (roadmap :131) | 1.10 lead: gates, review, PR closing #229, #258 to #261, archive; a new issue for the deferred restructure | Done. PR #349 merged 2026-11-24; archived in #350; #229 and #258 closed 2026-11-27. The deferred restructure moved to #343 (closed) and the change `session-and-converter-structure` (archived in #546) | `gh pr view 349`; `gh issue view 229 258 343`; `git log --grep=session-and-converter-structure` |
| 2026-11-25-consumer-friction/tasks.md:41 (roadmap :47) | 1.5 lead: map rows, gates, review, PR naming MWB2 `v2-05`, #371 and #372 closed, archive | Done. PR #391 merged 2026-11-25; #371 and #372 closed 2026-11-25; archived in #409 | `gh pr view 391`; `gh issue view 371 372` |
| 2026-11-25-consumer-test-gaps/tasks.md:52 (roadmap :59) | 4.2 reconcile, archive, ask for a release, comment on #319, #320, #323, #332 | Done. Archived in #362; released in v0.13.0; each of #319, #320, #323, #332 carries a "Released in v0.13.0" comment and was closed 2026-11-25 | `gh issue view 319 320 323 332`; `CHANGELOG.md` 0.13.0 |
| 2026-11-25-grant-roles/tasks.md:39 (roadmap :44) | 3.2 reconcile, archive, comment on #307 and #310 | Done. #307 and #310 commented (PR #345, #367) and closed 2026-11-25; released in v0.14.0; recorded in #375 and #380 | `gh issue view 307 310`; `git log --grep=grant-roles` |
| 2026-11-28-consumer-write-rules/tasks.md:29 | 1.4 "stopped (D-5, the developer, 2026-11-27): back to shaping": `refusals` on `AggregateOpenApi`, components in the OpenAPI document | Moved to the change `openapi-refusal-problems`: PR #462 "list the registered refusal problems in the OpenAPI document" merged 2026-11-28 | `gh pr view 462`; `git log --grep=openapi-refusal-problems` |
| 2026-11-28-consumer-write-rules/tasks.md:67 | roadmap: stages 1 and 2 (tasks 1.1 to 2.6) all unticked | Done. Stage 1 PR #434 and stage 2 PR #447 merged 2026-11-28 (1.4 moved, row above) | `gh pr view 434 447` |
| 2026-11-28-narrowed-slot-followups/tasks.md:40 (roadmap :45) | 1.6 lead: `make check-all`, one review, acceptance evidence, #428 closed by the PR | Done. PR #444 merged 2026-11-28; #428 closed 2026-11-29; archived in #445 | `gh pr view 444`; `gh issue view 428` |
| 2026-11-30-value-class-mapping/tasks.md:59-60 | roadmap: `make check-all`, `make test-containers`, PR unticked | Done. PR #550 merged 2026-11-30; archived in #554. Open issues at :53 and :55 state their reasons (left out) | `gh pr view 550`; `git log --grep=value-class-mapping` |
| 2026-11-30-test-tooling-hygiene/tasks.md:16 (roadmap :22) | 1.4 owner: `make check-all`, review, PR closing #505 and #506 | Done. PR #556 merged 2026-11-30; #505 and #506 closed 2026-11-30. The box says the task stays open until the PR merges | `gh pr view 556`; `gh issue view 505 506` |
| 2026-11-25-agent-test-control/tasks.md:153 | roadmap: 4.1 to 4.4 unticked, while the task list ticks 4.1 to 4.4 (:139-149) | Done; the roadmap line is stale. PR #394 merged 2026-11-25. 4.3 was carried forward at the archive to the follow-up EPIC `test-memory-followups` | `gh pr view 394`; `tasks.md:143`; `git log --grep=test-memory-followups` |
| 2026-11-30-guard-hardening/tasks.md:84 | roadmap: `make check-all`, `make test-containers`, PR stage 2 unticked | Done. Stage 2 PR #571 merged 2026-11-30; archived in #573 | `gh pr view 571`; `git log --grep=guard-hardening` |
| 2026-12-01-framing-and-context-fixes/tasks.md:97 | roadmap: `[ ] release` (the owner's; entries under Unreleased) | Done. The pyld entries ship in 0.24.0 (2026-12-01, `CHANGELOG.md:259-307`). PR #660 merged 2026-12-01, archive #661 | `CHANGELOG.md`; `gh pr view 660` |
| 2026-12-02-generic-api-client-types/tasks.md:127 | roadmap: `[ ] PR 2`, `[ ] the issue todos below` | Done. Stage 2 PR #682 merged; archived in #683, accepted in #697. The todos below: see section C and the left-out open todos | `gh pr list --search generic-api-client-types`; `git log --grep=generic-api-client-types` |
| 2026-12-01-toy-service-without-workarounds/tasks.md:92; 2026-12-03-toy-library-example/tasks.md:112; 2026-12-01-collections-of-route/tasks.md:80; 2026-11-30-delivery-tooling-fixes/tasks.md:75 | roadmap: `[ ] the issue todos below` (or `the follow-ups below`) | Moved to the open-todo sections of the same files, left out of this ledger. The stage PRs are merged: #606, #747 (and #743), #642, #581 (and #578) | `gh pr view 606 747 642 581` |
| 2026-12-04-toolkit-critical-review/tasks.md:77 (roadmap :149) | 4.4 owner: open the copy in EA, run the Project Integrity Check, revise | Not done at archive; carried as an open todo in the same file (:114, Q-26). Later outcome: unknown; searched `git log -S target.qea` (only the review's own commits) | `tasks.md:114`; `git log -S` |

## C. Boxes under an open-todo heading that give no reason

| Archived file and line | What it says | What happened | Source |
|---|---|---|---|
| 2026-12-01-batch-class-reads/tasks.md:48 | #614: the review findings under the floor (perf bound, N = 10 ratio, duplicate table file) | Done. #614 closed 2026-12-01; PR #639 (change `batch-perf-guard-followups`) settled the bound and the ratio | `gh issue view 614` |
| 2026-12-01-tooling-and-changelog-hygiene/tasks.md:106 | #602: closed by the PR | Done. #602 closed 2026-12-01; its comment names #619 (CHANGELOG sections moved to the releases that shipped them) | `gh issue view 602` |
| 2026-12-02-generic-api-client-types/tasks.md:141 | #633: comment `with=label`, `referrer_label`; let PR 1 close it | Done. #633 closed 2026-12-01 by #659, with the parameter and field comment | `gh issue view 633` |
| 2026-12-02-generic-api-client-types/tasks.md:147 | Consumer trace (D-12): tell the first consumer's change the toolkit change id and releases | Unknown. This repository holds no record of the message; the consumer repository was not searched | `git log --grep=generic-api-client-types`; issue comments |
| 2026-12-03-catalogue-port/tasks.md:197 | 7.1 open the issue "aggregate-only grantees cannot list" (naming `ListPlan`'s missing `granted_graphs`) | Unknown. No issue with that title found | `gh issue list --state all --search 'aggregate-only grantees'` |
| 2026-12-03-catalogue-port/tasks.md:199 | 7.2 answer #647 point 3 with DEC-7 and D-15; tell mapping-workbench-v2 #224 | Partly done. #647 closed 2026-12-03 with a comment from `catalogue-port`; whether point 3 was answered, and whether #224 was told: unknown | `gh issue view 647` |
| 2026-12-03-catalogue-port/tasks.md:204 | 7.4 ask `graphql-read-api` to resolve its listings through the Catalogue | Unknown. The change `graphql-read-api` exists (unarchived); its proposal does not mention the Catalogue | `grep` of `openspec/changes/graphql-read-api/proposal.md` |
| 2026-12-03-catalogue-port/tasks.md:215 | 7.10 take the label predicates from every served class the scope matches, with a test | Unknown. No issue or commit found | `gh issue list --search`; `git log --grep` |

## D. Ticked boxes whose text says "not done" or "moved"

| Archived file and line | What it says | What happened | Source |
|---|---|---|---|
| 2026-11-28-langstring-support/tasks.md:99-100 | ticked 2.12: the consumer told the change id "not done, the owner's decision" | Not done, by the owner's decision, as the line itself says | the line |
| 2026-12-02-generation-across-targets/tasks.md:145-147 | ticked: follow-ups under the floor "was not done here. Filed as #695" | Moved to #695 (still OPEN, 1 comment) | `gh issue view 695` |
| 2026-11-30-replace-keeps-its-class/tasks.md:120 and :127 | ticked: "One family helper" and "A bootstrap for the generator's own models", both "moved to #587" | Moved to #587 (closed 2026-11-30). Whether each item was built: unknown | `gh issue view 587` |

## E. F-DOC-002: the four dead targets

The site sets `idprefix: ''` (`docs/antora-playbook.yml:29`), so anchors read `#the-gates`, not
`#_the_gates`.

| Archived file and line | Dead target | What happened | Source |
|---|---|---|---|
| 2026-11-28-workflow-assignees/tasks.md:27 and :45 | `develop/agents.adoc#_the_gates` | Section `== The gates` exists; the default-id anchor does not. Live target: `develop/agents.adoc#the-gates` | `docs/.../develop/agents.adoc:132` |
| 2026-11-28-workflow-assignees/tasks.md:40 | `user-manual/access.adoc#_grant_and_prohibit` | Section `== Grant and prohibit` exists. Live target: `user-manual/access.adoc#grant-and-prohibit` | `access.adoc:45`; `reference/http-api.adoc:193` |
| 2026-11-28-model-reference-docs/tasks.md:59 | `develop/agents.adoc#_the_gates` | As above: `develop/agents.adoc#the-gates` | as above |
| 2026-11-10-tenant-root-loads/tasks.md:64 | `howto/adopt.adoc#sweep-live-tenant` | Page deleted by a6b09c598 "restructure the docs". Content now in `user-manual/files.adoc`, "Sweep a live tenant" (`#sweep-a-live-tenant`) | `git log --diff-filter=D`; `files.adoc:238` |
| 2026-11-28-aggregate-composition/inputs/consumer-model-rules.md:30 | `develop/rdf-persistence.adoc#schema-change` | Not a page of this repository: it is a consumer's page, quoted in an input file. No toolkit target exists | `ls docs/modules/ROOT/pages/develop` |
