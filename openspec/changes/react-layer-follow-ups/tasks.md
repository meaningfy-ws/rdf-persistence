> Derives from: EPIC `react-layer-follow-ups` (proposal.md), DEC-1 to DEC-13; design D-1 to D-12.

MEDIUM, two stages. Starts after `client-for-servers` (roadmap). Stage 2 starts after
`collaboration-for-clients` is delivered (owner decision, 2026-12-19, `evidence/decisions-log.md`).

**Every builder task.** Every task but the lead's edits a file of `T`
(`rdf_persistence_generation/templates/typescript/rp_react/`), a generator input listed in
`rp-manifest.json`: it stops every pytest session until `make generate` runs. So each builder works
in its own worktree and runs `make generate` there after each template edit. Test first: the
Vitest test named, seen red for its reason. Narrow check: `uv run pytest
tests/integration/client/test_react_layer.py -k test_the_component_tests_pass` (all Vitest files)
and `make lint`; `make typecheck-web` once the test is green. Task gate: `make lint check-quality`,
once, in the background. Guards, word for word: never run by hand `make test-fast`, `make test`,
`make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for a long
command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a `timeout`
around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree; stop a process
by PID only, never `pkill -f` or any kill by pattern. Builders never commit. Commit trace
`Refs: react-layer-follow-ups <task> <D-n>`. Vitest files are under
`tests/fixtures/library/web/src/layer-tests/`; the generated toy copy of each template changes with
`make generate` and is committed with it.

**Tests moved or rewritten:** [design.md#tests-moved-or-rewritten](design.md#tests-moved-or-rewritten).
Impact lines: GitNexus `impact` upstream, index 14 commits behind `develop` (stale; the lead
re-runs it at each stage start).

## 1. Stage 1: refresh and client plumbing (#1012, #1015, #1017, #1018, #1022)

- [ ] 1.0 **Stage start (lead).** Re-ground D-1: on the merge of `client-for-servers`, confirm `T`'s
  path, the toy's `typescript-client = true`, the toy copy's path, and that each service import in
  `T` reads `from "../rp_service"`. Branch `feat/react-layer-follow-ups-1` from `develop`;
  `make generate`; `make reindex-graph`; `impact` on `useWrite`, `useLiveRefresh`, `refusalOf`,
  `byTemplate`; HIGH or CRITICAL to the owner. Done when: each D-1 row holds, or the drift is with
  the planner.
- [ ] 1.1 **The client hook** · D-2 · DEC-2 · small 12. Files: `T/layer.ts`, `T/provider.tsx`,
  `T/index.ts`. Test first `provider.test.tsx`: `useRpClient()` under the provider returns the very
  client passed as `client`. Impact: `byTemplate` LOW, 2. Done when: that test is green.
- [ ] 1.2 **The refresh helper** · D-3 · DEC-2 · small 30 (after 1.1). Files: `T/hooks.ts`,
  `T/index.ts`. Test first `resources.test.tsx`: `refresh("Book", "b1")` rereads b1's member read
  and not the book list; `refresh("Book")` rereads both. Done when: both cases are green.
- [ ] 1.3 **Each write refreshes what it can change** · D-4 · DEC-3 · DEC-11 · small 30 (after
  1.2). Files: `T/hooks.ts`. Test first `resources.test.tsx`, one case per row of D-4 with a list,
  a member, a thread and a history mounted (INV-1), and one property over the five writes and
  `refresh("behaviour")`: the behaviour files are not fetched again (INV-2). Keep: "invalidates the
  class's queries" unchanged. Impact: `useWrite` MEDIUM, 13 (5 direct: the five write hooks).
  Done when: every case is green.
- [ ] 1.4 **Live refresh with backoff** · D-5 · DEC-4 · DEC-10 · DEC-12 · small 30. Files:
  `T/live.ts`. Test first `live.test.ts`: five failures wait 2, 4, 8, 16, 32 s, then 60 s, status
  `connecting`; the stream that then opens refreshes once; a clean end after a chunk reconnects at
  once with `Last-Event-ID`, no refresh; a clean end with no chunk backs off; a 401 after failures
  is `offline` with no further request; a new `events` URL aborts the old request (INV-3). Rewrite
  the two cases of DEC-10; keep the other five unchanged. Impact: `useLiveRefresh` LOW, 1. Done
  when: `live.test.ts` is green.
- [ ] 1.5 **The refusal component, in the form** · D-6 · DEC-5 · small 20. Files: `T/refusal.tsx`
  (new), `T/form.tsx`, `T/common.ts` (`RefusalRow`). Test first: none new; the form's conflict
  tests in `form.test.tsx` are the check. Impact: `refusalOf` LOW, 12. Done when: `form.test.tsx`
  is green unchanged.
- [ ] 1.6 **The refusal component in the moves panel, delete dialog and composer** · D-6 · DEC-5
  · small 20 (after 1.5). Files: `T/panels.tsx`, `T/detail.tsx`. Test first `panels.test.tsx`: a
  comment refused as a conflict (409 conflict) shows the alert and no Reload. Done when: that case
  and `detail.test.tsx`, `panels.test.tsx` are green, the existing cases unchanged.
- [ ] 1.7 **The state's name in the detail** · D-7 · DEC-6 · small 10 (after 1.6). Files:
  `T/common.ts`, `T/panels.tsx`, `T/detail.tsx`. Test first `detail.test.tsx`: the CURIE and the IRI
  forms of `workflow_status` both read `in_review`; an app viewer for the field still wins. Then
  `tests/integration/ui/steps.py` `status()`: `get_by_text(state, exact=True)` (RISK-6). Done when:
  the cases are green; the lead's `make test-ui` in 1.10 is green.
- [ ] 1.8 **The toy's pages on the hook and the helper** · D-2 · D-3 · DEC-2 · small 15 (after 1.2).
  Files: `tests/fixtures/library/web/src/app/Assignees.tsx`, `ScanUpload.tsx`, `Export.tsx`: no
  `createRpClient`, no `["rp", …]` key. Not a template: it starts on the stage branch once the lead
  has merged 1.2 and run `make generate` there. Test first: none new;
  `assignees.test.tsx` and `scan-content.test.tsx` are the check. Done when: both are green, and
  `rg 'createRpClient|"rp"' tests/fixtures/library/web/src/app` finds only `main.tsx`'s client.
- [ ] 1.9 **Docs, stage 1** · D-12. Files: `docs/modules/ROOT/pages/reference/react-layer.adoc`
  (`#hooks`, `#live`, `#detail`, `#app-owns`), `docs/modules/ROOT/pages/howto/react-layer.adoc`
  (`#own-page`). Done when: `make check-docs` is green (checker).
- [ ] 1.10 **Close stage 1 (lead)** · D-2 to D-7 · DEC-2 to DEC-6. CHANGELOG *Unreleased*: *Added* `useRpClient`, `useRefresh`,
  the backoff; *Changed* the query keys are internal (shape unchanged), what each write refreshes.
  `make reindex-graph`, `detect_changes`; `make check-all`; `make test-client`; `make test-ui`;
  review set and checker; PR into `develop`. Done when: all are green and the PR is open.

## 2. Stage 2: the panels (#1008, #1009, #1011)

- [ ] 2.0 **Stage start (lead).** `collaboration-for-clients` delivered; branch
  `feat/react-layer-follow-ups-2`; `make generate`; confirm in the toy's `rp_service.ts` that
  `ThreadPage` has `authors` (`PersonName`: `principal`, `display_name`), `audience_roles`,
  `caller_roles` (D-11, RISK-3); `make reindex-graph`; `impact` on `useSubList`, `ResourceDetail`.
  Done when: the fields hold, or the drift is with the planner.
- [ ] 2.1 **`referrers` and `content` routes** · D-8 · DEC-7 · DEC-8 · small 4. Files: `T/routes.ts`,
  `tests/fixtures/library/web/src/app/resources.ts` (`content` for Scan, `referrers` for each class
  whose path `paths.ts` holds). Done when: `make typecheck-web` is green.
- [ ] 2.2 **Referrers' labels in the delete dialog** · D-8 · DEC-7 · small 30 (after 2.1). Files:
  `T/hooks.ts`, `T/detail.tsx`. Test first `detail.test.tsx`: after an in-use 409, the dialog names
  a referrer by its label from `?with=label`; with the read refused, by class and id; with no
  `referrers` route, no read. Done when: the cases are green.
- [ ] 2.3 **A reference's label** · D-9 · DEC-7 · small 25 (after 2.2). Files: `T/detail.tsx`. Test
  first `detail.test.tsx`: a reference to a labelled book shows the label; to a 403 target, the id
  and no alert. Done when: both are green.
- [ ] 2.4 **Download** · D-10 · DEC-8 · small 30 (after 2.3). Files: `T/layer.ts`, `T/detail.tsx`.
  Test first `detail.test.tsx`: Download sends the bearer token, saves under `file_name` and
  revokes the URL; a failing click revokes it too (INV-4); a 404 shows the refusal; a class without
  `content` shows no Download. Done when: the cases are green.
- [ ] 2.5 **Who said what, when, to whom** · D-11 · DEC-9 · DEC-13 · small 30 (after 2.1). Files:
  `T/hooks.ts` (`pages`), `T/panels.tsx`. Test first `panels.test.tsx`: a comment shows the author's
  name, its time, its audience and its references; without `authors`, the creator's IRI. Done when:
  the cases are green.
- [ ] 2.6 **The composer's audience and references** · D-11 · DEC-9 · DEC-13 · small 30 (after
  2.5). Files: `T/hooks.ts` (`useComment` input), `T/panels.tsx`. Test first `panels.test.tsx`: the
  checkboxes are `audience_roles ∩ caller_roles`; Post sends the checked roles and the typed IRIs;
  none checked sends no `comment_audience`. Done when: the cases are green.
- [ ] 2.7 **Docs, stage 2** · D-12. Files: `reference/react-layer.adoc` (`#registry`, `#detail`,
  `#panels`). Done when: `make check-docs` is green (checker).
- [ ] 2.8 **Close (lead)** · D-8 to D-11 · DEC-7 to DEC-9. CHANGELOG *Added*: the labels, Download, comment metadata. `make
  reindex-graph`, `detect_changes`; `make check-all`; `make test-client`; `make test-ui`; review set
  and checker; PR into `develop`; answer the eight issues with the release.

## Roadmap

- [ ] 1.0 · [ ] 1.1 · [ ] 1.2 · [ ] 1.3 · [ ] 1.4 · [ ] 1.5 · [ ] 1.6 · [ ] 1.7 · [ ] 1.8 · [ ] 1.9 · [ ] 1.10
- [ ] 2.0 · [ ] 2.1 · [ ] 2.2 · [ ] 2.3 · [ ] 2.4 · [ ] 2.5 · [ ] 2.6 · [ ] 2.7 · [ ] 2.8

Parallel lanes: stage 1 {1.1 → 1.2 → 1.3, 1.8}, {1.4}, {1.5 → 1.6 → 1.7}; stage 2 {2.2 → 2.3 → 2.4},
{2.5 → 2.6} after 2.1, but 2.2 and 2.5 both edit `T/hooks.ts`: the second to land rebases.

## Verification

Each task's Vitest cases green in `make test-client`; `make test-ui` green; `openspec validate
react-layer-follow-ups --strict`; the clarity gate on this pair.
