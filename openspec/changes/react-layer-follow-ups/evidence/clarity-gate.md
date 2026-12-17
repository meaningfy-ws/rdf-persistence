# Clarity gate of react-layer-follow-ups

**Self-score, pending fresh reviewer.** The PLAN pair (`design.md` + `tasks.md`), scored by its
planner with the full 13-item checklist and the 6-criterion rubric of `clarity-gate`, appetite
MEDIUM. Bar 9. This line is not a pass: run 1 is a fresh read-only reviewer's (an attack against
the code, then the gate); run 2, if needed, reads only run 1's gaps.

Before scoring, the planner attacked the PLAN against the code on develop `30af2515d` and folded
in four fixes: the referrers read's `limit` counts items per referrer and slot, not IRIs (D-6); a
reference target without a shape shows the id, since `useRoutes` throws (D-6, E9); a 200 with no
body is a failure (D-3); a move also refreshes the thread, which holds its comment (D-2).

self, 2026-12-09, 9.2/10, pending fresh reviewer

## Checklist

| # | Item | Holds | Note |
|---|---|---|---|
| 1 | Actionable | yes | each D names files, symbols, constants |
| 2 | Current | yes | anchors re-read on `30af2515d`; W10-1 drift listed |
| 3 | Single source | yes | tasks cite D anchors; E rows named, not restated |
| 4 | Decision, not wish | yes | |
| 5 | Prompt-ready | yes | each task: files, tier, tests, accept |
| 6 | No future state | yes | |
| 7 | No fluff | yes | |
| 8 | Type identified | yes | header comment and first line cite the EPIC |
| 9 | Anti-patterns placed | yes | 6 rows (MEDIUM minimum 4) |
| 10 | Test cases placed | yes | spec delta 14 scenarios; no manual check |
| 11 | Error handling placed | yes | 14 rows (minimum 4) |
| 12 | Deep links | yes | every task links a `design.md#d-n` or `#context` |
| 13 | No duplication | yes | the EPIC is not copied |

Worked examples: 2 (minimum 2). `design.md`: 11,196 bytes of the 12,288 MEDIUM budget.

## Scores

| Criterion | Weight | Self |
|---|---|---|
| Actionability | 0.25 | 9.5 |
| Specificity | 0.20 | 9 |
| Consistency | 0.15 | 9 |
| Structure | 0.15 | 9.5 |
| Disambiguation | 0.15 | 9 |
| Reference clarity | 0.10 | 9 |

## For the fresh reviewer

- Two PLAN refinements of owner DECs await the owner's word (task 0.2): D-2's move also
  refreshes the thread; D-3's clean end under 1 s counts as a failure.
- The EPIC's stage-1 success line says the live tests stay unchanged; DEC-4 contradicts two of
  them (`live.test.ts:118,137`), rewritten in design § Tests moved.
- The spec delta gained five scenarios (task 0.2's sign-off).

## Scenario sign-off

Signed off by the owner, 2026-12-09 (task 0.2).

## Fresh reviewer, 2026-12-09

Read-only, scored before reading the self-score above. Read `proposal.md`, `design.md`,
`tasks.md`, `specs/rp-react-layer/spec.md`, the model `collaboration-for-clients/`, `README.md`
rows W9-4, W10-1, W10-4, W10-5. Anchors checked with `git show 30af2515d:<path>` (the worktree's
HEAD `a28ed87bb` is older than the PLAN's base). `openspec validate react-layer-follow-ups`: valid.

**Score: 8.9/10 (8.94). Verdict: under the bar by a hair; in the owner's 8.8 band (R-0005). No
blocking finding; fold in F-1 to F-6, no re-run.**

| Criterion | Weight | Score | Why not 10 |
|---|---|---|---|
| Actionability | 0.25 | 9.0 | 1.1's accept line cannot hold at 1.1's end (F-2) |
| Specificity | 0.20 | 9.0 | the how-to lines in 1.6 are stale (F-4) |
| Consistency | 0.15 | 8.8 | "every anchor holds" is false for the how-to; the EPIC's "live tests unchanged" vs D-3 not in 0.2 (F-5) |
| Structure | 0.15 | 9.3 | tables, waves, error matrix; fine |
| Disambiguation | 0.15 | 8.5 | D-3's short-stream case loops with a full refresh every 2 s (F-1); D-4 leaves the delete dialog's use of `Refusal` open (F-3) |
| Reference clarity | 0.10 | 9.0 | a few bare file names in Context (N-2) |

Checklist: items 1-11 and 13 hold; item 12 holds but for N-2. Minimums (MEDIUM): 6 anti-patterns,
14 error rows, 2 worked examples; `design.md` 11,196 of 12,288 bytes.

### Anchors checked (on `30af2515d`)

| Anchor | Holds |
|---|---|
| `T/layer.ts:24-29` `RpClient`, `:37-41` `byTemplate` | yes |
| `T/hooks.ts:69,101,161` keys; `:197` `useWrite` invalidates `["rp", c]` | yes |
| `T/live.ts:46` `butBehaviour` predicate; `failed()` one retry | yes |
| `T/detail.tsx:16-18` comment ("No class name, key or role is written here") | yes |
| `T/panels.tsx:76-80` history reads the thread; `:96` `stateName(…workflow_status)` | yes |
| three Reloads `form.tsx:211`, `detail.tsx:177`, `panels.tsx:121` | yes (three) |
| `T/hooks.ts` `useRoutes` throws without a shape (D-6, E9) | yes |
| `ScanUpload.tsx:13-35` `ScanContent` | yes |
| `event_stream.py:85-86` `except (Forbidden, NotFound): return` | yes (`rdf_persistence/events/services/`) |
| `sse.py:42-44` `RESET` as an event | yes |
| `reference_collections.py:207-218` `delete_cascade` | yes |
| `live.test.ts:118` TC-2.6-6, `:137` | yes |
| `resources.test.tsx:313` uses replace, asserts the list reread | yes, D-2 keeps it green |
| `test_s1_screens.py:168-177` `^Book `; `test_s3_discuss.py:76-77`; `test_s2_submit.py:102` | yes |
| `with=label`, `referrer_label`, limit max 200 | yes (`reach_api.py:110-130`, openapi) |
| `ThreadPage` `authors`/`audience_roles`/`caller_roles` vs `collaboration-for-clients` D-3 | yes |
| `collaboration-for-clients` stage 1 merged on `30af2515d` | yes (tasks 1.1-1.5 ticked) |
| `make react-copy`, `web-deps`, `scenario-map`, `check-map CHANGE=`, `check-quality` → `typecheck-web` | yes |
| `howto/react-layer.adoc` § 7 lines 217-222 | **no**: 241-245 on `30af2515d` (F-4) |
| `Export.tsx:24-27` as the `finally` precedent | **no**: it revokes inline, no `finally` (N-1) |

### Fold-in

- **F-1 `design.md:63-73` (D-3): a 200 that closes under 1 s loops every 2 s with a full refresh.**
  An OK sets `failures = 0`; the short close makes it 1, so the delay never grows past 2 s, and
  each OK after it refreshes every read (`failures > 0`). Fix: reset `failures` and refresh only
  once the stream has stayed open 1 s (or delivered an event); add the row to task 1.3's tests
  ("three short closes in a row: attempts at 2, 4, 8 s, no invalidate").
- **F-2 `tasks.md:64` (1.1): "no `"rp"` literal outside `T/hooks.ts`" cannot hold at 1.1's end.**
  The three Reloads (`form.tsx:211`, `detail.tsx:177`, `panels.tsx:121`) move to `memberKey` only
  in 1.4. Fix: make it 1.4's accept (or the stage's, checked in 1.6), and keep 1.1's to
  `hooks.ts`, `behaviour.ts`, `live.ts`.
- **F-3 `design.md:79-81` (D-4): the delete dialog's use of `Refusal` is unstated.** "Its in-use
  list and 403 text stay" does not say that its text refusal renders through `Refusal` with
  `onReload` = its member refetch, nor whether the in-use list sits beside it. The spec
  (`spec.md:51-52`) names the dialog. Fix: one line, "text kind: `<Refusal … onReload={reload}>`;
  in-use: `InUseList`, unchanged", and one `detail.test.tsx` row in 1.4.
- **F-4 `tasks.md:94` (1.6) and `design.md:7-8`: stale how-to lines.** On `30af2515d` the keys text
  is `howto/react-layer.adoc:241-245`, not 217-222 (`inputs/anchors.md:60` was taken on
  `42ae138eb`), so "every anchor holds" overclaims. Fix: cite `#own-page` (§ 7) or 241-245, and
  scope the Context claim to `T/`.
- **F-5 `tasks.md:46-49` (0.2): the EPIC's stage-1 success line is not in the sign-off.** It says
  the `live` tests stay unchanged and fails if one is edited (`proposal.md:43-45`); D-3 rewrites
  `live.test.ts:118,137`. Fix: add it to 0.2 as a third item for the owner's word.
- **F-6 `tasks.md:89-99, 130-137` (1.6, 2.4): no docs gate.** Both edit the reference and how-to;
  AGENTS.md's docs gate is `make check-docs` by the checker, and `make check-all` does not run it.
  Fix: name `make check-docs` in both close tasks.

### Nits

- **N-1 `design.md:105`:** "as `Export.tsx:24-27`" implies a `finally` there; say "unlike
  `Export.tsx:27`, in `finally`".
- **N-2 `design.md:24-27`:** give paths for `rp_discussion.ts` (golden
  `tests/fixtures/library/golden/served_typescript/`) and the `tests/integration/ui/` files.
- **N-3 `design.md:116-118` (D-8):** `RefSearch` takes `{ field, items, emit, attrs }` and `Field`
  also requires `path`, `order`, `required`, `multiple`, `minCount`; name the full literal or a
  helper building it.
- **N-4 `tasks.md:89-91` (1.6):** the fixture pages are code, done by "lead and a writer"; name a
  builder for them, and note `scan-content.test.tsx` exists only after W10-1 merges.
- **N-5 `tasks.md:96-98` (1.6):** the scenario "a conflict on the form" maps to an existing test;
  name its title.

### Coverage

Every spec scenario has a task: req 1 (3) → 1.1, 1.2; req 2 (3) → 1.3; req 3 (1) → existing
conflict tests, 1.4; req 4 (2) → 1.5; req 5 (2) → 2.1; req 6 (2) → 2.3; req 7 (1) → 2.2. Counts
match 1.6 (nine) and 2.4 (five). Every task names its tier and its test first; both stage headers
name their waits (W10-1 for stage 1, `collaboration-for-clients` stage 2 for stage 2, W9-4
rebase, W10-4 nearby) and agree with `README.md` W10-5. The generator-input guard (own worktree,
`make react-copy`, `make generate` at the task's end, the lead's merge rule) is stated.

fresh reviewer, 2026-12-09, 8.9/10 (8.94), owner may accept with F-1 to F-6 folded in

## Fold-in, 2026-12-09

By the planner, from the fresh reviewer's findings and the owner's answers of 2026-12-09; no
re-run (R-0005).

| Finding | Where fixed |
|---|---|
| F-1 short closes loop every 2 s with a refresh | `design.md` D-3: `failures` reset and the refresh only once a stream stays open 1 s (or reads an event); worked example; spec scenario "the service comes back"; task 1.3 row "three short closes in a row: 2, 4, 8 s, no invalidate" |
| F-2 `"rp"` check unreachable in 1.1 | task 1.1 accept limited to `behaviour.ts`, `live.ts`; the whole-`T/` check moved to task 1.4 |
| F-3 delete dialog and `Refusal` | `design.md` D-4: text refusal through `<Refusal … onReload={reload}>`, in-use through `InUseList`; task 1.4 `detail.test.tsx` row (403) |
| F-4 stale how-to lines, overclaim, Export precedent | `design.md` Context scoped to `T/`, how-to at 241-246 (`#own-page`); task 1.6 cites it; D-7 says `Export.tsx` revokes inline |
| F-5 EPIC's "live tests unchanged" | task 0.2 records DEC-4's supersession; `design.md` § Tests moved; one-line pointer in `proposal.md`'s stage-1 success line |
| F-6 no docs gate | `make check-docs` in tasks 1.6 and 2.4 |
| N-1 | with F-4 (D-7) |
| N-2 | `design.md` Context: golden and `tests/integration/ui/` paths |
| N-3 | `design.md` D-8: the full `Field` literal |
| N-4 | task 1.6 names a builder for the pages; `scan-content.test.tsx` after W10-1 |
| N-5 | task 1.6 names the form test's title |

Owner answers (task 0.2): (a) a move refreshes the thread; (a) a clean end under 1 s is a
failure; the five scenarios signed off; stage 1 waits for W10-1, stage 2 for
`collaboration-for-clients` stage 2.

**Verdict: accepted 8.94 with fold-ins (R-0005).**
