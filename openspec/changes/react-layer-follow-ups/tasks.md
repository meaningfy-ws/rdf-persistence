> Derives from: EPIC `react-layer-follow-ups` (proposal.md), issues #1008, #1009, #1011, #1012, #1015, #1017, #1018, #1022 (`README.md` W10-5). Decisions: DEC-1 to DEC-9 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-8 ([design.md#decisions](design.md#decisions)). Q-1 to Q-6 answered (a) each by the owner, 2026-12-08 ([proposal.md#open-questions-for-the-owner-one-round](proposal.md#open-questions-for-the-owner-one-round)). Clarity gate: [evidence/clarity-gate.md](evidence/clarity-gate.md).

Every task: the failing test first, in the tier named, seen red for the reason the test names.
Narrow checks: `make react-copy`, then from `tests/fixtures/library/web` `npx vitest run
src/layer-tests/<file>` for a component test, `uv run pytest <file>` for a pytest file (each edited
test file only), and `make lint`; task gate `make lint check-quality` (it runs `typecheck-web`),
once, in the background (P-0049). Builders never commit, never run by hand `make test-fast`,
`make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for
a long command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a
`timeout` around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree; stop
a process by its PID only, never `pkill -f`. Commit body `Refs: react-layer-follow-ups <task>
<D-n>`. Review set for MEDIUM per `epic-delivery`; the checker per stage.

**Generator inputs (RISK-7).** Every task that edits `rdf_persistence_generation/templates/typescript/rp_react/`
(`T/` below; `app/` is `tests/fixtures/library/web/src/app/`) edits a file listed under `inputs` of every `rp-manifest.json`: it stops every pytest session until
`make generate` runs. Its builder works in its own worktree, runs `make react-copy` in the red-green
loop and `make generate` at the task's end; the regenerated files go into its commit. On merging a
wave into the stage branch, the manifests and the toy's `domain/generated/rp_react/` conflict: the
lead takes either side and runs `make generate` before the next wave starts. Tasks 1.6 and 2.4 edit
no template. Node 20 and `make web-deps` are needed by every task.

**Tests moved or rewritten.** Three, with their lanes: [design.md](design.md#tests-moved-or-rewritten).
Component tests (Vitest) live in `tests/fixtures/library/web/src/layer-tests/` and run in the
client lane through `tests/integration/client/test_react_layer.py`; journeys in
`tests/integration/ui/` (ui lane).

**Scenario map.** Each ADDED scenario of [specs/rp-react-layer/spec.md](specs/rp-react-layer/spec.md)
gets a test in `tests/integration/client/test_react_layer.py` that runs its one Vitest test by exact
title (`run_one_vitest_test`), carrying its `spec` marker; the close task adds them and runs
`make scenario-map`.

**Each stage starts** (lead): branch `feat/react-layer-follow-ups-<n>` from `develop`; the
coordinator grants the reindex slot; `make reindex-graph`; GitNexus impact on the symbols the stage
edits (stage 1: `useWrite`, `useLiveRefresh`, `RpLayerProvider`, `byTemplate`, `useBehaviour`,
`refusalOf`, `useResourceForm`, `DeleteDialog`, `Moves`, `Thread`, `Value`; stage 2: `useSubList`,
`useComment`, `ResourceDetail`, `DeleteDialog`, `Thread`, `RefSearch`, `ResourceRoutes`); a HIGH or
CRITICAL impact goes to the developer before the brief. **Each stage ends** (lead, its close task):
the CHANGELOG *Unreleased* entry; `make reindex-graph` and `detect_changes`; `make check-all` (it
runs the client and ui lanes); no `make test-containers` (no adapter changes); the review set and
the checker; PR into `develop` naming the issues it closes.

## 0. Before stage 1

- [x] 0.1 PLAN derived (planner, 2026-12-09); fresh reviewer 8.94/10, accepted with fold-ins
  (R-0005), no re-run: [evidence/clarity-gate.md](evidence/clarity-gate.md).
- [x] 0.2 Answered by the owner, 2026-12-09: (a) a move with a comment also refreshes the thread
  ([D-2](design.md#d-2-what-each-write-refreshes-dec-3)); (a) a clean end under 1 s counts as a
  failure and backs off, the count reset only once a stream stays open 1 s
  ([D-3](design.md#d-3-reconnect-with-a-growing-delay-dec-4)); the five added scenarios signed off;
  stage 1 waits for W10-1, stage 2 for `collaboration-for-clients` stage 2; DEC-4 supersedes the
  EPIC's "live tests unchanged" success line for `live.test.ts:118,137` (design § Tests moved).

## 1. Stage 1: refresh and client plumbing (#1012, #1015, #1017, #1018, #1022). Waits: `collaboration-for-clients` stage 1 merged (met on `30af2515d`); W10-1 `fix/react-layer-small` (#1019, #1023, #1016) merged (RISK-1). Open: `client-for-servers` (W9-4) if it merges first, rebase (DEC-1, RISK-2). Nearby, no file overlap: W10-4 (#1021, #1014, #1010) edits the server's relation reads.

Wave A: 1.1. Wave B: 1.2, 1.3, 1.4 (separate files). Wave C: 1.5. Wave D: 1.6.

- [ ] 1.0 Stage start (lead), as above; then re-read the anchors of
  [design.md#context](design.md#context) after W10-1's merge: a moved line is a delivery decision
  in `design.md`.
- [ ] 1.1 Keys, client hook, refresh helper ([D-1](design.md#d-1-one-client-one-refresh-keys-in-one-module-dec-2)).
  Layer: React layer. Own worktree. Files: `T/hooks.ts` (the key builders, `butBehaviour`,
  `useRefresh`), `T/layer.ts` (`typed`, `useRpClient`), `T/provider.tsx`, `T/index.ts`,
  `T/behaviour.ts` and `T/live.ts` (their keys from `T/hooks.ts`). Tests first, component:
  `provider.test.tsx` (`useRpClient` returns the client given; a `POST` through it carries the
  token); `resources.test.tsx` (`refresh("Book", "b1")` rereads the member and its comments, not
  the list; `refresh("Book")` rereads both; E1). Accept: no `"rp"` literal in `T/behaviour.ts`
  or `T/live.ts`.
- [ ] 1.2 Per-write refresh ([D-2](design.md#d-2-what-each-write-refreshes-dec-3)). Layer: React
  layer. Own worktree. File: `T/hooks.ts` (`useWrite`'s `refreshes`, one per write). Test first,
  component, `resources.test.tsx`: one `it.each` row per write kind over open reads of a Book
  list, member `b1`, its comments and transitions, an Author list and the behaviour files, each
  row asserting exactly D-2's set reread. Accept: `resources.test.tsx:313` unchanged.
- [ ] 1.3 Reconnect ([D-3](design.md#d-3-reconnect-with-a-growing-delay-dec-4)). Layer: React
  layer. Own worktree. File: `T/live.ts` (`FIRST_MS`, `CEILING_MS`, `SHORT_MS`, the table's
  events). Tests first, component, `live.test.ts`: `:118` and `:137` rewritten (design § Tests
  moved); attempts at 2, 4, 8, 16, 32, 60, 60 s; three failures then OK: `live`, one invalidate;
  clean end after 1 s: an attempt at once with `Last-Event-ID`, no invalidate; clean end under 1 s:
  the next attempt at 2 s; three short closes in a row: attempts at 2, 4, 8 s, no invalidate;
  401 on a reconnect: `offline`, no more attempts; a stream open 1 s resets the delay to 2 s; unmount during a wait: no attempt after (worked example
  [a lost stream](design.md#worked-example-a-lost-stream)).
- [ ] 1.4 One `Refusal` ([D-4](design.md#d-4-one-refusal-component-dec-5)). Layer: React layer.
  Own worktree. Files: `T/refusal.tsx` (new), `T/form.tsx`, `T/panels.tsx`, `T/detail.tsx` (their
  Reload with `memberKey`), `T/common.ts` (`RefusalRule`). Tests first, component: new
  `refusal.test.tsx` (the text; an empty text gives `SILENT`; Reload only with `conflict` and
  `onReload`, and it calls it); `panels.test.tsx` (a refused comment: E14, no Reload);
  `detail.test.tsx` (a delete refused 403 shows "You may not delete this." through `Refusal`, no
  Reload; the in-use list unchanged). Accept: the conflict tests of design § Tests moved run
  unchanged; no `"rp"` literal in `T/` outside `T/hooks.ts`.
- [ ] 1.5 The state's name ([D-5](design.md#d-5-the-states-name-in-the-detail-dec-6)). Layer:
  React layer. Own worktree. Files: `T/common.ts` (`stateName`), `T/detail.tsx` (`Value`, the
  comment at 16-18), `T/panels.tsx` (its import). Test first, component, `detail.test.tsx`: one
  `it.each` row each for `review:in_review`, `…/review#in_review` and `…/review/in_review`, each
  showing `in_review`; an app viewer for the field still wins.
- [ ] 1.6 Close stage 1 (lead, a builder, a writer). The builder moves the fixture pages to the
  hook and helper ([D-1](design.md#d-1-one-client-one-refresh-keys-in-one-module-dec-2)):
  `Assignees.tsx`, `ScanUpload.tsx`, `Export.tsx`; `assignees.test.tsx`, `scan-content.test.tsx`
  (W10-1's, there once it merges) and the ui lane's s6 run unchanged. Docs: `reference/react-layer.adoc` (§ hooks: both; § useLiveRefresh: the status
  table to D-3; § ResourceDetail: the state's name; § What the application owns: the keys are
  internal, `useRefresh`), `howto/react-layer.adoc` (§ 7 `#own-page`, lines 241-246 on `30af2515d`), their
  `:page-checked:`; `make check-docs`.
  CHANGELOG *Unreleased* (Added: the hook, the helper, narrower refresh, reconnect; Changed: the
  keys are internal, shape unchanged; `offline` on 401 only). Scenario tests (integration, client
  lane, `test_react_layer.py`), one per scenario of the first four requirements of the spec delta
  (nine; "a conflict on the form" runs the existing form.test.tsx title "offers Reload when the
  answer is 409 conflict, and Reload re-reads and resets"); `make scenario-map`; the stage's end gates. PR closes #1012, #1015, #1017, #1018,
  #1022.

## 2. Stage 2: the panels (#1008, #1009, #1011). Waits: stage 1 merged; `collaboration-for-clients` stage 2 merged (#1008 needs `ThreadPage`'s `authors`, `audience_roles`, `caller_roles`, its tasks 2.1-2.2). Nearby: W10-4 must keep what `caller_roles` serves (#1021 refactors `roles_held`'s read, behaviour unchanged).

Wave A: 2.1, 2.2 (separate files). Wave B: 2.3. Wave C: 2.4.

- [ ] 2.0 Stage start (lead), as above; then read `ThreadPage` and `PersonName` in the regenerated
  `rp_service.ts` against [D-8](design.md#d-8-who-said-what-when-to-whom-dec-9) (RISK-3): a renamed
  field is a delivery decision in `design.md`.
- [ ] 2.1 Labels ([D-6](design.md#d-6-labels-from-reads-that-exist-dec-7)). Layer: React layer,
  toy app. Own worktree. Files: `T/routes.ts` (`referrers?`), `T/detail.tsx` (`DeleteDialog`,
  `ReferrerRow`, `ReferenceButton`), `app/resources.ts` (`referrers` for Author and Book). Tests
  first, component, `detail.test.tsx`: a referrer named by the read's label; the 409's
  `referrer_label` wins; E8 both causes; one read with `limit=2` for a 409 naming one referrer by
  two slots; the reference button shows the target's label; the id while loading, on 404 and for a
  target with no shape (E9). Ui: `test_s1_screens.py` `_dialog` and its step to labels (design
  § Tests moved).
- [ ] 2.2 Who said what ([D-8](design.md#d-8-who-said-what-when-to-whom-dec-9)). Layer: React
  layer. Own worktree. Files: `T/hooks.ts` (`useSubList`'s `pages`, `useComment`'s input),
  `T/panels.tsx` (`Thread`), `T/fields.tsx` (`RefSearch` exported). Tests first, component,
  `panels.test.tsx`: the worked example [a thread page](design.md#worked-example-a-thread-page);
  authors merged over two pages; E12; E13; a post sends the checked audience and the picked
  references, then clears both; one `listitem` per comment.
- [ ] 2.3 Download ([D-7](design.md#d-7-download-through-the-providers-client-dec-8)). Layer:
  React layer, toy app. Own worktree. Files: `T/routes.ts` (`content?`), `T/layer.ts`
  (`Call.parseAs`), `T/detail.tsx`, `app/resources.ts` (`content` for Scan). Tests first,
  component, `detail.test.tsx`: Download with `content`, none without; the request carries the
  bearer token; saved under `file_name`, else the id; the URL revoked; E10 (no URL made); E11.
  Accept: the ui lane's s2 journey runs unchanged (its "Content" link stays; Download sits outside
  the `dl` it counts buttons in); its comment at `test_s2_submit.py:102` says the layer now offers
  Download.
- [ ] 2.4 Close stage 2 (lead and a writer; [D-6](design.md#d-6-labels-from-reads-that-exist-dec-7)
  to [D-8](design.md#d-8-who-said-what-when-to-whom-dec-9)). Docs: `reference/react-layer.adoc` (§ registry:
  `referrers`, `content`; § ResourceDetail: labels, Download; § Transitions and Discussion: the
  comment's line, the composer), `howto/react-layer.adoc` (§ 2: the two routes), their
  `:page-checked:`; `make check-docs`; CHANGELOG *Unreleased*; scenario tests (integration, client lane,
  `test_react_layer.py`), one per scenario of the last three requirements (five);
  `make scenario-map`; `make check-map CHANGE=react-layer-follow-ups`; the stage's end gates. PR
  closes #1008, #1009, #1011. Then the follow-ups below, with the owner's consent.

## Open issues

| Issue | What | Task | Why it stays visible |
|---|---|---|---|
| #1012 | client hook, refresh helper | 1.1, 1.6 | closed by stage 1's PR |
| #1015 | narrower refresh | 1.2 | closed by stage 1's PR |
| #1017 | reconnect | 1.3 | closed by stage 1's PR |
| #1018 | one refusal | 1.4 | closed by stage 1's PR |
| #1022 | state name | 1.5 | closed by stage 1's PR |
| #1009 | labels | 2.1 | closed by stage 2's PR |
| #1008 | comment metadata | 2.2 | closed by stage 2's PR |
| #1011 | download | 2.3 | closed by stage 2's PR |
| to open | narrow live refresh by the event's object | 2.4 | Q-6 (a) defers it to a later EPIC; nothing else records it |
| to open | a workflow state's label | 2.4 | no-go here (a model change); #1022 asked for it |

Q-2 (b), a server read of labels by IRI, is opened only if a detail with many references proves
slow (RISK-5).

## Roadmap

Stage 1 after W10-1 merges; stage 2 after stage 1 and `collaboration-for-clients` stage 2, in the
order their waits clear.
