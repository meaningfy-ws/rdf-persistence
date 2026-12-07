# Hand-over: react-layer, stage 3

Stages 1 and 2 are done (below). Stage 3 is the real attempt: the toy's web app built on the layer
(tasks 3.0 to 3.8). Branch `feat/react-layer-3` from `develop` once stage 2's PR is merged, in
`.worktrees/react-layer-3`.

## Start stage 3

1. Ask the coordinator for the reindex slot; `make reindex-graph`; GitNexus `impact` with the
   worktree's path as the repo; release the slot.
2. **Task 3.0:** confirm B3 on `develop` (B8 is not awaited, DD-1); read the toy's delivered policy
   and review workflow (RISK-9), the comment role and the lane names; fold into D-10 to D-12.
3. Then the waves of `tasks.md` § 3. Pages and `resources.ts` are 3.2's and not edited after.

## Owed to stage 3 or the epic's full review

- **DD-7's floor:**
  - the generated types `ServedWorkflows`, `TransitionPage`, `ThreadPage` and `InUseProblem` in
    place of hand-written ones and their casts (L3 W6);
  - `resources.tsx` (about 460 lines) split into routes, behaviour and hooks (L3 W4);
  - shared helpers out of the components (L3 W2, W3);
  - a stable context when the app passes inline `params` or `renderers` (L3 W5): pass them
    memoised in the toy app, or memoise by value in the provider;
  - the several-value and chip tests (L2 W6).
- **The application owns:**
  - "Live updates are off" (matrix row 24): `useLiveRefresh` gives only the status;
  - mounting `useLiveRefresh`;
  - keeping the list state in the URL with `listStateToSearch` and `listStateFromSearch`.
- **Open issues added in stage 2** (tasks.md): a comment's author and time (not served); the
  `rp-service-api` scenario for a replace that keeps the read-only keys (DD-8).

## Owed to task 3.7 (docs)

- `react-layer` and the reserved `rp_react` in `generation.adoc`, `howto/generate.adoc` and
  `reference/typescript.adoc` (DD-4).
- The layer's public API is `rp_react/index.ts`'s named exports (DD-7): document those and no
  helper.

## Done in stage 2

Tasks 2.0 to 2.6, one review pass, one fix pass, a check, and one safeguard.

- **Drift (2.0):** DD-5 records it:
  - the paths, with `{t}` and `/libraries/{t}/rp-events`;
  - listing item ids;
  - repeatable filters;
  - `workflow_status` as an IRI;
  - the transition and comment bodies (no author or time);
  - `Held-Roles`;
  - in-use referrers without a label.
- **Build:** `resources.tsx` (provider and hooks), `fields.tsx` (inputs and the hint tables),
  `form.tsx`, `list.tsx`, `detail.tsx`, `panels.tsx` and `live.ts`, all with tests in
  `src/layer-tests/` (141 Vitest tests), plus `tests/generator/unit/test_react_hint_tables.py`.
  DD-4's debts were paid in 2.1 and 2.3. DD-6 records the choices the PLAN left open.
- **Review:** one pass of L2 and L3. The reviewer rated no finding Critical. The lead raised
  seven, one fixer fixed them (`9f2e64399`), and the rest are under the floor in DD-7. The checker
  met 7 of 7 items.
- **Safeguard (DD-8):** an edit's body leaves out the read-only keys. A feature test proves that
  a replace keeps them. On the toy, the old body was refused on no served class.
- **Rebase and gate:** rebased on `develop` 968ebe8e8 (0.40.0) with no conflicts; git put the
  CHANGELOG entry under 0.40.0, moved back to Unreleased. The full gates found one stale stage-1
  test (`live.ts`'s `"use client"`, the index's named exports), fixed in the test (`17d7bb2d5`);
  then the generator, feature and unit lanes all green. `make check-map CHANGE=react-layer`: 13
  ADDED scenarios not yet named, owed to 3.8 (tasks.md, open issues).

## How things work here now

- **GitNexus:** query a fresh index with the worktree's path as the repo.
- **Vitest:** run a narrow Vitest from the web dir (`cd tests/fixtures/library/web && npx vitest
  run src/layer-tests/<file>`). `--prefix` from the repository root loads the `node`
  environment.
- **Test hygiene:** component tests need `afterEach(cleanup)`, since there are no Vitest globals,
  and a `console.warn` spy for the reader's warnings.
- **Serena:** builders do not use it. Its project is the main checkout, so they read and edit by
  absolute worktree paths (DD-6).
- **Templates and copies:** each template edit needs `make react-copy` for the tests and
  `make generate` for the manifests (RISK-3). Run one builder at a time on the templates.
- **Pins, make targets, module ceilings and the narrow runs' blind spots:** as in stage 1, kept
  in git history (`git show fc3265b54^:openspec/changes/react-layer/handover.md`).
