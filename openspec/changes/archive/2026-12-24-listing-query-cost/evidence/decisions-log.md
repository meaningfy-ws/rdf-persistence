# Decisions log of listing-query-cost

- 2026-12-22 · PLAN derived · spec deltas by a subagent: `rp-service-api` (two requirements),
  `rp-reverse-references` (one); the proposal's "Modified Capabilities" now names them. No delta
  for the stream: `rp-catalogue` already pins the walk and allows the budget and a re-baseline.
- 2026-12-22 · re-shape, outline only · the solution outline and "What Changes" said the
  referrers route "reads and judges only the referrers of the page" and that the diagnosis asks
  "a yes-or-no question for the rest". DEC-3 (every answer stays the same) forbids the first:
  `total` and `hidden_count` are the whole answer's. Both sentences now say what D-5 and D-6
  do. No DEC changed.
- 2026-12-22 · plan attack (`plan-attacker`), 12 findings · folded in:
  - a root with two typed graphs, its own hidden, was listed by the join and hidden by the
    member list: D-1 gains the own-graph filter; the case is in D-4 and tasks 1.3 and 1.8;
  - D-7's first step was already in the code: D-7 now measures the parts (task 3.1), takes two
    reads per page only on that result, else the re-baseline; the old task 3.2 is dropped;
  - D-5 is built only when task 2.1 shows item building as the largest share (RISK-4);
  - the stages share `collaboration.py` and the close files; profile runs go one at a time and
    stage 3 closes last;
  - the race of two reads per page, the start set and order of D-6, the extra read of a ruled
    shelf: each stated, two as error-matrix rows;
  - the model rule of RISK-2 is dropped for a test on `held_plan`, the only producer;
  - RISK-5 (a re-baseline with no gain) and RISK-6 (the cascade's self-set budget) are named;
  - INV-1 and INV-4 name their cases per write path; task 1.7 is split in two.
  Kept against the attack: the two unbudgeted runs of task 1.8 (they are the figures of OQ-1).
- 2026-12-22 · open for the closing round · OQ-1: D-2 narrows DEC-2 (`deep` requests and
  collections with a rule keep the member list).
- 2026-12-22 · closing round · answered · OQ-1: "Join everything: deep walk and rules both move
  into the query. Likely beyond MEDIUM; the EPIC would be re-shaped." RISK-4: stop and bring the
  figures (D-5). RISK-5: bring the timing first (D-7). RISK-1, RISK-2, RISK-3 and RISK-6:
  accepted.
- 2026-12-22 · re-shape, MEDIUM to LARGE · the answer to OQ-1 makes DEC-2 hold in full, so D-2
  now joins rules and `deep` too, in a new stage 4 after stage 1 (tasks 4.1 to 4.9). A rule is
  carried as the `targets` and `conditions` of `rule_plan` and rendered with
  `condition_patterns`, the listing's own renderer. `deep` cannot be one query (a path does not
  cross named graphs; a query cannot raise the walk's refusals), so Python walks the collections
  only and the query joins each one's members. The plan gains `MemberJoin` (several sources and
  the structure) in place of one `MemberSource`; the two unbudgeted runs of task 1.8 become the
  before figures of stage 4 and are budgeted by task 4.8. RISK-5 reworded; RISK-7, RISK-8 and a
  new OQ-1 (the walk of the collections and their IRIs in the query text) added. Stages 2 and 3,
  D-5, D-6, D-7 and DEC-2's text unchanged.
- 2026-12-22 · plan attack 2, finding 1 (variable capture under `NOT EXISTS`) · PLAN fix: D-2
  "Variable names" (every join variable prefixed `held_` or `excluded_`), an anti-pattern row,
  D-4's case "both filters, a rule on both", and task 4.3's query-text test.
- 2026-12-22 · finding 2 (structure inside the excluded join) · PLAN fix: D-2 puts the
  structure `NOT IN` inside the `FILTER NOT EXISTS`; task 4.3c tests it on a listing of the
  collection class; spec scenario "a deep listing of collections".
- 2026-12-22 · finding 3 (query width) · RISK-7 measured by task 4.8 at 1,000 sub-shelves
  (reported, not a criterion: the success measure names no size, DEC-5); D-2 states the
  requests per collection against today's; PLAN fix: one `VALUES` table of sources in place of
  a `UNION` chain of `has_part` branches.
- 2026-12-22 · finding 4 (`head_graph` samples one `has_part`) · PLAN fix: D-3 samples the
  worst value (`ORDER BY DESC(isLiteral(?o)) LIMIT 1`) and says what "invalid" means today;
  error rows for a tagged and a plain literal; D-4's tagged-literal case; new OQ-5 for the
  plain literal.
- 2026-12-22 · finding 5 (`Forbidden` from the walk) · PLAN fix: D-2 runs the rule's checks in
  `find`'s order, `require_listing` included; task 4.4b tests the order; error row "may read
  the collection but not list the tenant".
- 2026-12-22 · finding 6 (OQ-1 is the owner's) · PLAN fix: OQ-1 rewritten to stand alone with
  options (a), (b) and (c), (a) recommended, not decided; task 4.1 waits for the answer.
- 2026-12-22 · finding 7 (invariants) · PLAN fix: INV-1 gains `edit_member_slot`,
  `change_sub_shelf_nests`, `change_sub_shelf_member_class` and `restore_tenant`; D-4 says the
  stage-1 fallback cases hold by identity until stage 4.
- 2026-12-22 · finding 8 (generated artefacts) · read, not run: `ListPlan` is absent from the
  served OpenAPI golden but present in the served TypeScript types; PLAN fix: tasks 1.2 and 4.2
  list what `make generate` writes and the goldens refreshed by `make refresh-snapshot` and
  `make refresh-served-golden`, the OpenAPI golden with no diff; new OQ-4 (the served types
  change), blocking task 1.2.
- 2026-12-22 · finding 9 (task size) · PLAN fix: task 4.3 split into 4.3, 4.3b and 4.3c, task
  4.4 into 4.4, 4.4b and 4.4c, each one behaviour within three files.
- 2026-12-22 · finding 10 (spec delta) · PLAN fix: the requirement says a collection of
  collections holds the collections it enters; task 4.6b owns the `deep` scenarios end to end
  at the API (pages, total, cursor).
- 2026-12-22 · surplus dropped · task 4.1's re-check of the guarded `kit.collaboration` and its
  error row (`kit_collaboration.py:56` passes the guard); the duplicate row "a collection is
  deleted between `member_source` and the query", merged into the row on changes.
- 2026-12-22 · closing round, second part · answered · OQ-1 (a): Python walks the collections
  only and the query joins their members; task 4.8 measures 1,000 sub-shelves. OQ-4 (a): the
  added optional types in the served TypeScript file are accepted. OQ-5 (a): a collection with a
  plain literal in `has_part` keeps the member list.

## Delivery decisions

- D-8 · 2026-12-22 · impact HIGH on `_membership_parts`, accepted: the HIGH comes from the process
  and modules axes, the shared-axes risk is LOW, and the symbol is internal (8 upstream symbols,
  one direct caller); no public interface changes. Task 1.3 keeps the existing member-list
  rendering and stage 1 proceeds; the equivalence tests of task 1.7 and the Fuseki test of task 1.8
  are the guard.
- D-9 · 2026-12-23 · OQ-2 answered by the owner 2026-12-23: accept the join answer for an imported
  member whose IRI the policy does not mint; INV-1 worded for IRIs the policy mints; the
  banned-root-with-two-graphs gap is pre-existing and goes to the EPIC's follow-up issue, #1193.
- D-10 · 2026-12-22 · owner's item 176, optimise the listing query before stage 1 merges. Finding:
  the membership join was not the main cost. Fuseki joins patterns as written, so a registry
  pattern read with nothing bound scans every aggregate: the summary's join of the 51 page roots to
  the registry took about 800 ms, and a plain page with no filter paid it too. Rewrite (`1657494f8`):
  `MATCHING` matches `GRAPH ?graph` before the registry, and the summary join names `ownedBy ?root`
  before `kind`. Join order does not change an answer; `_BEFORE_MATCHING` is the one pinned text
  that moved. Result at 10,000: held is under 300 ms; excluded is not (321 to 438 ms), its cost
  being `FILTER NOT EXISTS`, run once in the count and once in the page. `MINUS` and moving the
  join out of the graph group gave no gain on the whole query, so neither was taken. An excluded
  page over 300 ms goes to the owner (OQ-3).
- D-11 · 2026-12-23 · recorded and carried on, under the owner's standing order as the coordinator
  relays it. Final figures at `66146a6d2` (`figures.md`, "Stage 1, final"): the held page meets
  300 ms at 10,000 in all three runs; the excluded page misses it in one of three (325.9 ms; 262.2
  and 272.8 in the others). Recommendation: stage 1 merges; the 300 ms assertion in `tests/perf`
  stays unchanged (it is in the perf lane, not in `check-all`); the remaining `FILTER NOT EXISTS`
  cost goes to stage 4's profile (task 4.9), and OQ-3 is opened there if it persists on a quiet
  machine. No budget is raised.
- D-12 · 2026-12-23 · stage 1 review of PR #1205 (correctness and design lenses); only the Critical
  is fixed. Rejected findings are in the follow-up issue #1206.
  - Accepted: correctness 1 (Critical), the delta spec states D-9 and the #1193 gap.
  - Rejected under the floor: correctness 2, the sampled `has_part` against class constraints (#1206).
  - Rejected under the floor: correctness 3, how-to and changelog omit cases resolved first (#1206).
  - Rejected under the floor: correctness 4, cursor docstring omits the joins (#1206).
  - Rejected under the floor: design 1, access checks copied into `member_source` (#1206).
  - Rejected under the floor: design 2, shape of `head_graph` and `constructed` (#1206).
- D-13 · 2026-12-23 · task 2.2: D-6 and one error-matrix row said a removed root the caller cannot
  read is not asked about. The code says otherwise: the diagnosis reads in system reach
  (`session_parts.py:79`, DD-31). Today's behaviour is kept and tested (DEC-3, INV-4); the two
  texts in `design.md` are corrected. Undo: revert that text.
- D-14 · 2026-12-23 · OQ-3 for the referrers page, recorded and carried on as D-11 did for the
  excluded page. At 10,000 referrers the page is 552.6 to 952.5 ms, from 1218.2 to 1518.3 ms
  (`figures.md`, "Stage 2, after"): under half to two thirds, but over 300 ms. What is left is the
  read, naming and judgement of every referrer, which `total` and `hidden_count` need (D-5).
  Stage 2 merges; no budget is raised and the 300 ms assertion in `tests/perf` (not in
  `check-all`) stands. For the owner: a budget from the measured figure, or a deeper change
  (redefining `total` is breaking). Undo: none needed until the owner answers.
- Stage 2 review (PR #1216) · 2026-12-23: the one Critical finding (stale per-root text in
  `data-flows.adoc`) is fixed. Rejected findings are in the follow-up issue #1206.
  - Rejected under the floor: correctness 1, a race on the first root yields a lost-race
    `Conflict` instead of `InUse` (#1206).
  - Rejected under the floor: correctness 2, "exactly two reads" omits the `heads` read (#1206).
  - Rejected under the floor: design 1, the `hidden_count` rule written twice (#1206).
  - Rejected under the floor: design suggestions, negative `offset` and query placement (#1206).
- D-15 · 2026-12-23 · task 3.1 done, the choice of D-7 step 3 or 4 recorded and carried on, as D-11 and D-14 did. Medians on a loaded machine (`figures.md`, "Stage 3, before"): count 11.7 ms, `BEFORE` 12.2, page sub-select 24.4, whole request 43.7; the summary join is not measurable (-4.6 ms), so D-7's condition for task 3.2 (the join the largest share) is not met. Both budgets hold: stream 706 to 791 ms (budget 1,045), page 74 to 81 ms (300). Recommendation: task 3.2 is not taken and task 3.3 is not needed (no median over 1,045 ms); 3.2b and 3.4 follow. Undo: the owner may still choose 3.2 or 3.3 from these figures; nothing here blocks it.
- D-16 · 2026-12-23 · task 4.1: impact HIGH on `_membership_parts` again (fresh index; shared axes
  LOW, one direct caller), accepted by the coordinator. Recommendation: the same HIGH as D-8, a
  private function with no interface change; tasks 4.3 to 4.3c only add branches. Undo: revert
  stage 4's edits of `listing_query.py`.
- D-17 · 2026-12-23 · stage 4 builders are Orca workers in the stage's own worktree. Task 4.2 runs
  alone in it (no other writer, so the generate guard holds without a child worktree); tasks
  4.3 to 4.3c and 4.4 to 4.4c run in parallel on disjoint files, one builder each (all marked
  small). Recommendation as written. Undo: none needed.
- D-18 · 2026-12-23 · tasks 4.4 to 4.4c moved `member_join` and the rule checks from
  `collection_reads.py` to `reference_collections.py` for the 300-line module limit; task 4.5 may
  add a module for the `deep` walk for the same reason. Task 4.6 also rewrites
  `test_each_filter_of_a_plan_takes_one_form`, which the "Tests moved or rewritten" paragraph
  omits: a ruled shelf is now joined (DEC-2). Recommendation as written. Undo: revert the move.
- D-19 · 2026-12-23 · the tester of task 4.5 showed a leak (INV-2): a collection of collections
  entered a sub-collection by a rule met only in a graph hidden from the caller, and the join
  listed its members, which `members(deep=True)` does not. The level walk now carries the guard's
  hidden graphs, as `find` does. This departs from D-2 ("it adds no hidden graph"); DEC-3 wins.
  Recommendation: keep. Undo: none that keeps INV-2.
- D-20 · 2026-12-23 · a deep held page over 1,000 sub-shelves answered 503, where the member-list
  form before stage 4 answered 200. Fuseki does not finish `FILTER (?root NOT IN (1,000 IRIs))` on
  joined members, so the held side leaves the structure out with a grouped `MINUS`; this departs
  from D-2. The excluded side is unchanged. Recommendation: keep. Undo: revert that commit.
- D-21 · 2026-12-23 · two more pages answered 503 on Fuseki: the ruled held page at 10,000 (the
  rule read the registry before the member graph, against D-10) and the deep excluded page over
  1,000 sub-shelves (`NOT EXISTS` ran the 1,000-row join per aggregate). The rule now reads the
  member graph first; a join with a structure is left out with `MINUS`, one without keeps
  `NOT EXISTS`, which is faster there. This departs from D-2. Recommendation: keep. Undo: revert
  that commit.
- D-22 · 2026-12-23 · task 4.9: the `deep` page at 10,000 held takes 369 to 395 ms and the ruled one
  279 to 351 ms, against 300 (before stage 4: about 725 and 3,400 ms). The time is Fuseki answering
  the joined query (figures.md). The error-matrix row applies: the shares go to the owner as OQ-3,
  no budget is raised, and the two perf cases stay red. Recommendation: merge, since both are far
  better than before; the owner chooses a budget or a deeper change. Undo: none needed.
- D-23 · 2026-12-23 · `collaboration/services/member_sources.py` is added to the files that may
  open a trusted block (`tests/unit/tooling/test_trusted_blocks.py`): D-2 has the level walk run
  trusted, and the walk sits in its own module for the 300-line limit (D-18). It carries the
  guard's hidden graphs (D-19). The two equivalence properties ran past 600 s under load, the limit
  of a timeout mark, so each given step sequence is now its own test and the generated sequences
  another. Recommendation: keep. Undo: move the walk into `collection_reads.py`.
- D-24 · 2026-12-23 · checker: the D-4 case "may read the collection but not list the tenant" is not
  in the equivalence property, because no route reaches it. It is covered at the service tier in
  `tests/unit/api/test_member_source.py`. Recommendation: keep. Undo: none needed.
- D-25 · 2026-12-23 · checker, the task 4.9 gates. `make test-containers`: 686 passed at 89492809e.
  `make check-all` at 89492809e: failed on the trusted-block allowlist and on the hiding property's
  timeout; at 19d37bdd0 on the timeout rules and the equivalence property's timeout; all fixed
  (D-23). The verdict of `make check-all` on the head commit is in the pull
  request body and `handover.md`, since a commit after that run would void it. Production code is
  the same at 89492809e and the head. Recommendation: keep. Undo: none needed.
- D-26 · 2026-12-24 · lead, at the archive: the archive pull request closes issue #971 (the stream of
  1,226 summaries measures 523 to 700 ms against 1,045, a pass in `acceptance.md`) and leaves #963
  open, because the nested and rule-based pages are still over 300 ms (accepted exceptions), with
  #252, #1206, #1193, #125 and #1052. The departures from `design.md` D-2 (D-19 to D-21) stay in
  this log and in the proposal's As delivered section; no `deviations.md` is written. No docs owed
  (`docs-owed.md`). Recommendation: keep. Undo: reopen #971; close #963 by hand.
