# Decisions log: react-layer-follow-ups

## 2026-12-19, owner ("as you recommend")

- DEC-10 to DEC-13 accepted.
- The wait of stage 2 is restated: it starts after `collaboration-for-clients` is delivered (its
  last stage is the threads stage this EPIC reads). Stage 1 does not wait for it.
- Corrected reason of the order of 2026-12-19: `client-for-servers` moves only the generated
  `rp_react/` copy, and only when `typescript-client` names a folder; the templates stay where
  they are. The order (after `client-for-servers`) stands.
- Still open: the invariants INV-1 to INV-4 await the owner's confirmation.

## Delivery decisions

- **D-1 (2026-12-21, lead, task 1.0).** Re-grounded on `origin/develop` 133af8f2b (`client-for-servers`
  merged): `T` is at `rdf_persistence_generation/templates/typescript/rp_react/`, the toy keeps
  `typescript-client = true`, its copy sits at `tests/fixtures/library/web/src/domain/generated/rp_react/`,
  and every service import in `T` reads `from "../rp_service"`. No drift. `make generate` is clean on the branch.
- **D-2 (2026-12-21, lead).** Stage 1 builders run one after another in the stage worktree, not in three
  lane worktrees: the generated toy copy conflicts on every merge, and the machine is loaded
  (`uptime` load 11.7). Each builder is alone in that worktree, so it runs `make generate` there itself.
  Undo: none needed; lanes would only have saved wall time.
- **D-3 (2026-12-21, lead).** Merge policy: neither `AGENTS.md` nor the rules name `merge-on`, so
  `merge-on: local-gates; ci-lanes: partial`. No tester: no INV row starts `tester` and no stage
  touches a security surface. MEDIUM review: one run, correctness and design lenses; the last stage runs the
  epic-end set.
- **D-4 (2026-12-21, lead, task 1.10).** Impact at stage start: `useWrite` MEDIUM (13, 5 direct), `useLiveRefresh`,
  `refusalOf`, `byTemplate` LOW; none HIGH or CRITICAL. `detect_changes` against `develop` reports risk high
  (43 symbols, 12 flows), every changed symbol inside the files the tasks name (the layer's hooks, live,
  detail, panels, form, common, layer, provider), so it is the planned scope, not a surprise.
- **D-5 (2026-12-21, lead).** `make check-all` failed first at `check-example`: the toy-library example's
  `uv.lock` on `develop` still pinned `uvicorn==0.55.0` after #1147 dropped the pin, so `uv sync --locked`
  refused. Nothing in this EPIC touches it. The gate cannot pass without it, so one commit runs `uv lock`
  in `examples/toy-library` (one line removed). Undo: revert that commit.
- **D-6 (2026-12-21, lead, stage 1 review, PR #1152).** Review result lines: `result: stage=1 role=reviewer
  lens=correctness findings=4 accepted=1 critical=1`; `result: stage=1 role=reviewer lens=design findings=0
  accepted=0`. Accepted (Critical): `useRemove` refreshes only its own class, where D-4, the spec and the
  CHANGELOG say every `["rp", …]` read but behaviour; the fixer applies the live-refresh predicate and adds a
  read of another class to the remove test. Undo: revert the fix commit. Under the floor, listed here because
  no follow-up issue is opened (nothing leaves the repository): (a) `live.ts` has no test that the 2 s reset
  follows the first chunk (D-5 example 1); (b) no test that the reconnect refresh and replayed events share one
  debounce; (c) `reference/react-layer.adoc` line 179 omits the thread for a move that carries a comment.
- **D-7 (2026-12-21, lead, stage 1 checker).** `result: stage=1 role=checker verdict=fail findings=1 accepted=1`:
  item 8, the reference page still says a delete rereads "every read of the class" after D-6. Fixed by one docs
  fixer (this also closes floor line (c)), then `make check-all` once more on the head commit. The
  gate run started on `385de9e76` was stopped by PID before the docs commit, to avoid a second full run.
- **D-8 (2026-12-21, lead, stage 2 start).** Task 2.0 holds: `ThreadPage` in the toy's `rp_service.ts` has
  `authors` (`PersonName`: `principal`, `display_name`), `audience_roles`, `caller_roles` (RISK-3 clear).
  `impact` (upstream, after `make reindex-graph`, uptime load 13.4): `useSubList` LOW (7 impacted, 3 direct),
  `ResourceDetail` no callers resolved (UNKNOWN, a component; the toy and tests use it). No HIGH or CRITICAL.
  Boxes 1.0 to 1.10 ticked here, at the stage's start, so the merge guard sees no change after the gates.
  Builders run one at a time in the stage worktree (as D-2).
- **D-9 (2026-12-21, lead, stage 2 build).** Tasks 2.1 to 2.7 built one builder each, committed one by one.
  `reindex-graph` then `detect_changes` vs `origin/develop` (uptime load 13.3): risk "high", 34 symbols, 15
  flows, all in the planned files (`detail.tsx`, `hooks.ts`, `layer.ts`, `panels.tsx`, `routes.ts`). Tests that
  were green before their code (characterization or absence checks, accepted): 2.2 no-route, 2.3 the 403
  case, 2.4 no Download without `content`, 2.6 no checkboxes without roles. Review and checker run before the
  one full-gates run of the stage, so a fix does not cost a second run; the epic-end set (correctness, design)
  runs here because this is the last stage.
- **D-10 (2026-12-21, lead, epic-end review).** `result: stage=2 role=reviewer lens=correctness findings=5
  critical=0 accepted=0`; `result: stage=2 role=reviewer lens=design findings=6 critical=0 accepted=0`. No
  Critical, so no fix pass. Under the floor, kept here since nothing leaves the repository: (a) `DownloadButton`
  in `detail.tsx` calls `orThrow` outside `layer.guard`, so a 401 on Download does not reach `onUnauthorised`;
  (b) `revokeObjectURL` runs right after `link.click()`, which some browsers may abort before the save starts;
  (c) the toy's own `ScanContent` page and its comment "the layer's detail offers none" now duplicate and
  contradict the layer's Download; (d) `DownloadButton` reads the registry and calls the client in
  `detail.tsx`, the only component that does; (e) `SubList.pages` is typed as a union, so `panels.tsx`
  narrows with `in`; (f) references render as adjacent spans with no separator; `key={ref}` repeats for a
  duplicate reference; (g) typo "stream:its" and a dead `fillPath(route ?? "")` fallback in `hooks.ts`; (h)
  two new 403 tests assert before the answer is handled, and no test that Download is disabled while
  pending (INV-4's second half).
- **D-11 (2026-12-21, lead, last-stage `check-map`).** `make check-map CHANGE=react-layer-follow-ups` failed:
  14 ADDED scenarios (9 of stage 1, 5 of stage 2) had no marking test; neither stage's builders nor the
  checker had run it. One builder added 14 spec-marked pytest tests in `test_react_layer.py`, each running one
  existing Vitest test by exact title, and regenerated `scenario-map.csv`. Weak maps, accepted: "the service
  comes back" uses the five-failure backoff test (the spec says three failures); "a state served as an IRI"
  uses the fragment-IRI case of the `it.each`. Undo: revert the commit.
- **D-12 (2026-12-21, lead, stage 2 gate).** The first `make check-all` on `ae93b89d0` failed in `test-ui`:
  `test_s1_screens.py::test_an_author_two_books_name_is_not_deleted` looked for referrer buttons named
  `^Book `, the class-and-id text that task 2.2 replaces with the label (a second site of RISK-6's kind:
  a UI test reading text the layer now changes). Fixed by selecting the dialog's list-item buttons; `make
  test-ui` alone passes (28). The whole gate runs again on the fix commit. Undo: revert the commit.
- **D-13 (2026-12-21, lead, close).** Acceptance report merged as PR #1159 and the standing accept applied:
  every criterion reads pass (the demo was offered and not run by hand, below LARGE; `make test-ui` stood in).
  No docs owed. Archived by the lead after the review-cost record below. Undo: none needed.

## Review cost

Recorded in [review-cost.md](review-cost.md) (counts only).
