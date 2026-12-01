# Questions for the owner: review-floor-sweep

Secondary input. The planner could not ask (subagent mode, 2026-12-01); each question carries
the planner's recommended answer, which the PLAN follows provisionally. The lead brings them to
the owner in one round. Evidence for every item: [triage.md](triage.md).

## Round 1: scope and where the leftovers live

**Q-1 Do the batch route's code tidies come in?** The open items of #516 include four small
refactors of the batch route (516-6 the reach into `DocumentApi._version_of`, 516-7 an `assert`,
516-8 `Operation-Index` set and cleared by hand twice, 516-9 rules `write_all` repeats from
`create` and `replace`) and one characterisation test (516-3). They change no behaviour; they edit
`router.py` and `api/services/aggregates.py`, which #630 may later split.
- (a) In, as a second stage after the tests and docs stage. **Recommended:** each is a few lines,
  the review already named the fix, and leaving them means a fourth floor issue for the same code.
- (b) Out: only tests, docs, tooling and the spec; the code items stay in #516.
- (c) In, but only 516-3 (the test) and 516-7 (the `assert`).
Evidence: `rdf_persistence/api/entrypoints/router.py:548-557,591,596`; `aggregates.py:219-225,
373-411`.
Owner's answer (2026-12-01): as recommended, (a).

**Q-2 Where do the referrer query costs wait?** 252-b (the DELETE route opens a collaboration for
every class), 252-c (a refused cascade's diagnosis reads every row) and 516-5 (the referrers route
judges every referrer on every page) all wait for a profile under load (`review-floors` OPEN-2).
- (a) #252 stays open, trimmed to these three. **Recommended:** one issue per topic; all three are
  referrer queries, and #252 already holds two with their trigger.
- (b) Fold them into #125, retitled as the one "waits for a real load" issue.
- (c) A new issue; close #252 and take 516-5 out of #516.
Evidence: #252 comment 2026-11-29; `archive/2026-11-25-review-floors/inputs/qa.md:22-26`.
Owner's answer (2026-12-01): as recommended, (a).

**Q-3 Where do #192's generator-structure items go?** 192-c (theme targets recognised three
ways), 192-d (`pyproject.toml` re-read, `--project` ignored on the toolkit's own run), 192-g
(resolved paths) were parked for "a later EPIC on the generator's structure". #630 now asks for
that survey of the generator outside `uml/`.
- (a) Move them to #630 and close #192. **Recommended:** #630 will restructure `steps.py`; fixing
  them here first would be rewritten there.
- (b) Do them here (a third stage).
- (c) Keep #192 open for them.
Evidence: `rdf_persistence_generation/steps.py:136-190`; `temp/issues/630.md`.
Owner's answer (2026-12-01): as recommended, (a).

**Q-4 The `Operation-Index` hint of a cross-operation commit refusal (516-2).** When a key or
reference conflict at commit involves two writes of the batch, the header names the lower one.
- (a) Won't do; close the item with that reason. **Recommended:** both writes are at fault; the
  header is a hint, no caller acts on which one; a fix needs a rule per error kind.
- (b) Name the operation whose write raised the error (a behaviour change, a spec delta).
Evidence: `rdf_persistence/api/services/aggregates.py:354-359`.
Owner's answer (2026-12-01): as recommended, (a): won't do for the code, plus the one
`serve.adoc` sentence of design D-10.

**Q-5 "Another class" tests (607-1): prove the claim, or rename?** Today they ask an IRI where
nothing is stored.
- (a) Serve the toy with a flat IRI policy (`{tenant}/{id}`), so the same IRI holds a shelf and
  the book route asks it. **Recommended:** it proves what the requirement says (404 when the IRI
  holds another class); `test_cascade_delete_route.py:225` already does it.
- (b) Rename the tests and their map rows to "nothing stored".
Owner's answer (2026-12-01): as recommended, (a).

**Q-6 One PR or two?**
- (a) Two stages: stage 1 tooling, tests, docs and the spec (no production code but docstrings);
  stage 2 the code tidies. **Recommended:** stage 1 lands quickly and conflicts with nothing in
  flight; stage 2's `router.py` edits sit apart, easy to rebase if #630 moves first.
- (b) One stage, one PR.
Owner's answer (2026-12-01): as recommended, (a).

## The general risk questions (R-0002)

**Q-7 What outside this work could change under it?**
- (a) #630 (module-size-and-layers) splits `router.py` or `aggregates.py` before stage 2.
  **Recommended to plan for:** stage 2 waits for, or rebases onto, whatever lands first (RISK-1).
- (b) `spec-grooming-guarded-behaviour` (#635) edits `rp-reference-collections` or the scenario
  map at the same time (RISK-2).
- (c) Nothing likely.
Owner's answer (2026-12-01): as recommended, (a) planned for, with (b) as RISK-2.

**Q-8 Who is hurt, and how badly, if it goes wrong?**
- (a) The toolkit's developers only: a refactor slip shows as a red test; no consumer-facing
  behaviour changes. **Recommended reading:** `DocumentApi` and `TenantApi` are not in
  `tests/fixtures/public-surface.json`, so dropping `caller` breaks no consumer.
- (b) A consumer that calls `DocumentApi.transitions` directly (none found).
Owner's answer (2026-12-01): as recommended, (a).

**Q-9 What do we do, and what do we accept?**
- (a) Mitigate RISK-1 and RISK-2 by order (stage 2 rebases last); accept RISK-3 (516-3's
  characterisation finds a write that stores: stop and bring it to the owner as a new item, not a
  fix in this change). **Recommended.**
- (b) Fix whatever 516-3 finds inside this change.
Owner's answer (2026-12-01): as recommended, (a).

## The test-scenario interview (what the EPIC must prove)

**Q-10 What must the change prove?** Proposed, each a test named in `design.md#tests`:
1. The fixer rewrites a link that follows an inline code span on its line, and only it (T1).
2. The changelog and map checks answer exactly as before after the refactors (existing tests
   unchanged, T2, T3).
3. A cascade member removed before the cascade adds its removal is skipped: the new spec scenario,
   proven by the existing unit test, mapped (T4).
4. The transition routes answer 404 for an IRI that holds a shelf, under a flat IRI policy (T5);
   a deleted book that was moved twice has no history route answer (T6); a principal granted
   `read` and no edge role reads the history (T7).
5. A planned write missing its IRI, version or body stores nothing (T8).
6. The batch route answers as before: every existing batch test unchanged (T9).
- (a) These. **Recommended.**
- (b) Add a feature (Gherkin) file. Not recommended: nothing changes behaviour; the one new spec
  scenario is existing behaviour, already tested.
Owner's answer (2026-12-01): as recommended, (a).

## Answers

The owner answered "all as recommended" on 2026-12-01 (each question above), and approved the
per-issue close and trim proposals of [triage.md](triage.md): the lead closes #189 and #192 now
and carries out the rest on GitHub after the merge (tasks.md, *Open issues*).
