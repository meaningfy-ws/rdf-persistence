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

## Round 2 (amendment, 2026-12-01)

The three follow-ups of the delivered `collections-of-route` (#643, #644, #645), checked on
`develop` at `b57109fbb`: [triage.md](triage.md) *Amendment*. The PLAN follows each recommended
answer provisionally; the owner decides at review.

**Q-11 Where do the three follow-ups go? (DEC-7)** #643 drops four route unit tests the feature
file repeats; #645 adds an optional `database` to `testkit.fake_session`; #644 changes which class
the `…/collections` route names a holder by: a behaviour change in a change planned without one
(DEC-2).
- (a) All three in stage 2, #644 with a spec delta and a feature file. **Recommended:** each is a
  few lines; all three edit `tests/unit/api/test_collections_route.py`, so one builder does them
  in turn; #644 also edits `router.py`, which stage 2 already holds.
- (b) #643 and #645 in stage 2; #644 as its own TINY change, keeping this one free of behaviour
  changes.
- (c) #643 in stage 1 (tests only), the other two in stage 2.
Evidence: `router.py:129-136`, `testkit/fakes.py:533-579`, `test_collections_route.py:146-190`.

**Q-12 At which tier is #644 proven? (DEC-8)** The toy library has no subclass collection.
- (a) Unit tests of `collection_items` over two copies of the toy schema with a `SpecialShelf`
  (one without a path, one with), the feature file kept as the scenario's specification and
  mapped by name. **Recommended:** the result is a function of the schema and a head's types; no
  toy schema change, no `make generate`.
- (b) A feature test over HTTP on the same copies: proves it end to end, but needs a holder
  stored with two types past the write path.
Evidence: `tests/fixtures/library/books.yaml:42-58`; `test_collections_route.py:253-276` (a served copy).

**Q-13 The same "first class found" in two other places.** `collection_class`
(`reference_collections.py:69`, used by the cascade and the nesting check) takes the first type
in graph order, and `located` (the referrers' address) gives a subclass with no path of its own no
address.
- (a) Not here: a new issue for each, after this change. **Recommended:** they serve the cascade
  and the referrers, whose requirements this change does not touch; `Documents.most_specific`,
  made public by D-13, is ready for them.
- (b) Fix them here too (a wider behaviour change: two more requirements).
Evidence: `rdf_persistence/collaboration/services/reference_collections.py:69-78`,
`referrer_naming.py:23-39`.

**Q-14 #644's second symptom: the address of a subclass holder.** Reading #644 shows that a holder
stored only as a subclass with no path of its own gets no `rp_path` and `id` today, though the
router serves it at its parent's path (`documents.py:167-173`).
- (a) Fix it with #644: the address is that of `Documents.served_class` for the holder's class,
  the path the router reads it at. **Recommended:** the same lines and the router's own rule;
  once the name is the subclass, every two-type holder would otherwise lose its address too
  (D-13 table, row 2).
- (b) Name the subclass but keep today's address rule (row 2 would then lose its address).
Evidence: `referrer_naming.py:30-37`, `documents.py:167-185`, `design-details.md` D-13.

**Q-15 What outside this work could change under it, and who is hurt?**
- (a) #630 moves `documents.py`, `router.py` or `testkit/fakes.py` first (RISK-1, a rebase);
  a client that keys on a subclass holder's parent class name sees the subclass name (RISK-6).
  **Recommended reading:** the toy has no subclass collection; the consumer's five concrete
  collections derive from an abstract `Collection` (`archive/2026-11-22-abstract-collection-member-class/proposal.md:21-22`),
  and the mapper types an object with its own class only (`persistence/services/mapper.py:249`), so
  a holder written through the models carries one type and keeps its name. Hurt, if at all: a
  client of a schema whose subclass collection has no path of its own (it gains an address) or a
  holder written with two types (it gets the subclass name). Low.
- (b) Nothing likely.

**Q-16 What do we do, and what do we accept?**
- (a) Stage 2 order as planned (RISK-1); accept RISK-6 with a CHANGELOG *Fixed* entry.
  **Recommended.**
- (b) Hold #644 until a consumer reports it.

**Q-17 What must the amendment prove?**
1. `fake_session` writes into the database it is given and only there (T12).
2. A holder is named by its most specific collection class and addressed where the router reads
   it, for the five rows of the D-13 table (T13; `features/collection_holder_class.feature`).
3. The trimmed unit file stays green and every scenario it dropped keeps its feature test (T14).
- (a) These. **Recommended.**
- (b) Also a feature test over HTTP for 2 (Q-12 b).

### Owner's answers (2026-12-01)

- **Q-11:** (a), all three in the change after stage 1. (Re-plan: they go to a stage 3 of their own
  with Q-13's fixes, Q-18.)
- **Q-12:** changed from the recommendation: extend the toy library (`tests/fixtures/library/books.yaml`,
  precedent `SpecialIssue` is_a `Magazine`) with two subclass collections, one with its own
  `rp_path` and one without, so the fixes are proven over HTTP in feature tests. A lead-only task
  (fixture schema change: `make generate`, golden and snapshot refresh). A holder stored with two
  types stays a unit test (the write path writes one type).
- **Q-13:** changed to (b): fix `collection_class` and `located` here too, with the same
  most-specific rule as `Documents`; the requirements' deltas, scenarios and failing-test-first
  tasks; mind the layers.
- **Q-14:** (a), fix the address with #644.
- **Q-15, Q-16:** (a), proceed in the stage order; RISK-6 accepted with a CHANGELOG *Fixed* entry.
- **Q-17:** (a) plus (4): the cascade and nesting check and the referrers' address use the same
  most-specific rule, proven over HTTP where the toy allows.

## Round 3 (re-plan, 2026-12-01)

The planner's own choices in re-planning on Round 2. The PLAN follows each recommendation
provisionally; the owner decides at review.

**Q-18 One stage 2 or a stage 3, and the appetite? (DEC-10)** Round 2 adds a toy schema change
(`make generate`, goldens), a shared rule module, three call sites and two feature files to what
was a small batch-route tidy.
- (a) Keep stage 2 as planned (the batch route's tidies); put the amendment in a stage 3, one PR,
  after stage 2; the appetite becomes MEDIUM. **Recommended:** stage 2 stays a behaviour-preserving
  refactor that a reviewer can read alone; stage 3 carries every behaviour change, its own scenario
  sign-off and the generated diff; both edit `router.py`, so they go in order.
- (b) One stage 2 with everything (one larger PR mixing refactors, behaviour changes and generated
  files).
- (c) Take the amendment out into its own MEDIUM change.
Evidence: `design.md` (11 240 bytes, over SMALL's 8 192); `tasks.md` stage 3.

**Q-19 Where does the one rule live? (DEC-9)** `collection_class` and `located` are in
`collaboration/services`, which must not import `api`; the rule is today a private method of
`Documents` (`api/services/documents.py:222-232`).
- (a) A new module `rdf_persistence/schema/services/specificity.py` (`most_specific`,
  `served_root`), which `Documents` delegates to and `collaboration` imports. **Recommended:**
  `schema/services` is where `family` lives and both packages already import it; a new file is no
  `rp-manifest.json` input.
- (b) In `schema/services/schema_structure.py` beside `family`: same layering, but it is a
  manifest input, so every pytest session stops until `make generate`, and it is already a large
  module.
- (c) In `collaboration/services/referrer_naming.py`, with `api` importing it: `api` already
  imports `collaboration`, but the routes' class rule would then live in a collaboration module.
Evidence: `documents.py` and `reference_collections.py` import `schema_structure.family`;
`rdf_persistence_generation/generated/rp-manifest.json` lists `schema.py` and
`schema_structure.py` only.

**Q-20 A referrer stored with two types is listed twice.** `named` (`referrer_naming.py:56-70`)
keeps one row per known type (`persistence/services/referrers.py:137`), so a referrer stored as
`Shelf` and `StudyShelf` appears under both classes. Only data written past the API has two types.
- (a) A follow-up issue after stage 3. **Recommended:** a listing change (row counts, `total`)
  with its own requirement ("listed once per slot"), beyond the owner's Q-13 scope (the address).
- (b) Fix it here: one row per referrer and slot, named by the most specific class.
Evidence: `openspec/specs/rp-reverse-references/spec.md` "A session lists the referrers of a
resource".

Owner's answers to Round 3 (2026-12-01): "all as recommended": Q-18 (a), Q-19 (a), Q-20 (a), and
the stage 3 scenarios signed off.
