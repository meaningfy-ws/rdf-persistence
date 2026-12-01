<!-- Parents: issue #635 (#632 its duplicate, closed), raised by #584 items 18 and 19. Direction:
     archive/2026-12-01-tooling-and-changelog-hygiene DEC-5 (the 23 capability-level rows go to one
     grooming issue) and DEC-6 (the testkit / developer-checks overlap joins it, D-13's rule as its
     proposal); archive/2026-11-30-delivery-tooling-fixes D-13 (the boundary used while mapping) and
     D-2 (a removed requirement stays known to check-map). Requirement: `rp-developer-checks` "Every
     test is mapped to what it serves". No consumer change waits on it (D-12: none). Seeds:
     inputs/seed.md. Questions: inputs/qa.md (Q-1 to Q-7). Method: spec-stewardship (groom). -->

# EPIC: spec-grooming-guarded-behaviour

## Appetite

MEDIUM, in two stages, one PR each; specs and the scenario map only, no code and no test changed.
Stage 1, the 26 rows, is SMALL on its own: six capabilities touched in a few requirements. Stage 2,
the overlap, moves the test queue, the seed, the planner and the memory release from
`rp-developer-checks` to `rp-testkit` (eight requirements removed there, four of them re-added
under new names for this repository's part, eight added to `rp-testkit`) and re-maps about 99 rows: a boundary between two owners moves, hence MEDIUM. The
owner expected SMALL; cutting stage 2 to an issue of its own keeps this change SMALL (Q-5).

## Why

Mapping every test to the specs (PR #581) left 23 tests, and the re-judging of
`tooling-and-changelog-hygiene` three more, at the `capability` level: each guards behaviour no
requirement states, so a reader of the specs cannot learn it and `make check-map` cannot tell
whether a change to it is intended. Two capabilities state parts of the test queue and planner:
the code moved into the testkit (`test-control-testkit`), the requirements stayed in
`rp-developer-checks`, so a consumer that runs the queue reads half of it in the wrong place.

## Solution outline

- **Each of the 26 rows ends in one of three outcomes** (DEC-1): a requirement states its
  behaviour (a new one, or one extended by a sentence and a scenario), an existing requirement
  already does, or the behaviour is an implementation detail and the row says why.
- **Seven requirements written or extended** (DEC-3): how an aggregate's slots map to its graph;
  a generation run's schema parses; the allowed values of an annotation; the annotation tags and
  the plumbing IRIs of the metamodel; a bounded write body with no internal slot; the default page
  of a listing; a frozen `Iris` and `InvalidIri` as a `ValueError`.
- **Five implementation details named** (DEC-2), **one row to an existing requirement**, **one
  row a question** (DEC-6): an IRI read as text from a string slot may be a defect, not a rule.
- **One boundary for test control** (DEC-4): `rp-testkit` states what the testkit's queue, seed,
  planner and memory plugin do for any project; `rp-developer-checks` states how this
  repository's Makefile and classifier use them. Moved texts are generalised from the make target
  to the module (DEC-8); split ones are re-added under new names (DEC-5).
- **Re-map, then archive**: the rows follow their requirements; `make check-map` passes before and
  after the archive.

The PLAN: [`design.md`](design.md) (the row table, the re-map rules, the risks) and
[`tasks.md`](tasks.md).

## Key decisions

Each decision was proposed by the planner and decided by the owner on 2026-12-01, as
recommended. Options and evidence: `inputs/qa.md`, the question named.

- **DEC-1** (Q-1) A row's outcome is a requirement (scenario level when a scenario names the
  test's case, else requirement level), or an implementation detail kept at `capability` level
  with evidence starting `implementation detail:` and its reason. Evidence: `refresh_map.py`
  `_inconsistency` (a `capability` row needs evidence; `none` forbids a capability), #635 "say so
  in the row's evidence". *Rejected:* level `none` with `design decision …` (a capability does
  hold the behaviour); dropping the tests (no-go).
- **DEC-2** (Q-2) Five rows are implementation details: the cache entry kept as pickled bytes, the
  private `hbreader` attribute the cache sets, the served TypeScript schemas built once per
  process, `AggregateHead` requiring `head_version`, `caller_access` copying the tenant record.
  Evidence: `design.md#rows`. *Rejected:* a requirement for each (it would pin a cache form, a
  memo or an internal model).
- **DEC-3** (Q-6) The new texts are ADDED requirements where no requirement covers the subject,
  and a MODIFIED sentence plus scenario where one does (the listing's default page, the `Iris`
  built once, `InvalidIri`). Evidence: the deltas; the planner's probe (`evidence/attack.md`, A-1) shows
  that the three MODIFIED blocks of this decision differ from the living ones only by their
  additions. *Rejected:* mapping
  `rp_loaded_graph`'s check to "Generation fails on missing IRIs, labels or definitions" as its
  siblings are (the text says nothing of annotation values).
- **DEC-4** (Q-4) The boundary: `rp-testkit` owns what the testkit's modules do for any project
  (`run_queue`, `selection_data`, `changed_tests`, `memory_plugin`); `rp-developer-checks` owns
  this repository's use of them (which targets, which classifier paths, which defaults). It turns
  D-13's mapping tie-break into a split by subject. Evidence: a consumer's Makefile runs
  `rdf_persistence.testkit.run_queue` and its conftest enables `memory_plugin`;
  `user-manual/test.adoc#test-control` documents them for consumers; the rows already split by
  folder (`tests/unit/testkit/` against `tests/unit/tooling/`). *Rejected:* D-13 as a tie-break only
  (the overlap stays; #635's done-when is not met); all of test control to `rp-testkit` (the
  Makefile and the classifier are this repository's).
- **DEC-5** (Q-4) A requirement wholly about a module moves under its name, worded as DEC-8 says
  (rows change capability only); a mixed one is REMOVED from `rp-developer-checks` and its parts ADDED, the
  module's part to `rp-testkit` with the scenarios under their names, this repository's part
  under a new name. Evidence: `openspec validate --strict` refuses a MODIFIED block that drops a
  scenario ("archive refuses to drop them"). *Rejected:* MODIFIED (refused); scenarios kept in
  both capabilities (the overlap stays).
- **DEC-6** (Q-3) `test_an_iri_among_the_objects_of_a_string_slot_does_not_break_the_order` goes to
  the owner: the mapper reads an IRI in a string slot as its text, while a tagged literal there is
  refused as undecodable stored data. Here the row maps at requirement level to the order rule,
  and no text says how an IRI in a string slot reads. Evidence: `mapper.py` `_value`;
  `rp-service-api` "A language tag is never dropped". *Rejected:* stating the text reading (it
  would bless a possible defect); refusing it here (a code change, a no-go).
- **DEC-7** (Q-7) Only the 26 rows and the rows whose requirement moves are re-mapped. Other
  `capability` rows the new requirements could hold are listed as candidates, not moved.
  *Rejected:* re-mapping all of them (the owner's sample decides, as `tooling-and-changelog-hygiene`
  DEC-4 did).
- **DEC-8** (Q-8) A moved sentence is generalised from this repository's make target to the
  testkit module it states (`make test-seed` → the seed, `make test-changed` → the planner,
  `make test-fast` → a run with `-n @workers`), and gains only what a test of the module already
  asserts (e.g. "before any git call", the exit statuses); each old sentence and its new wording
  are listed in `inputs/moves.md#moves`. Evidence: a consumer runs the modules from its own targets, so
  `rp-testkit` text naming this repository's targets would not hold for it. *Rejected:* verbatim
  moves with the make-target wording, leaving the wording to `rp-developer-checks` (a consumer
  would read this repository's targets as the module's contract).

## Rabbit-holes

- Rewording moved requirements beyond DEC-8's generalisation: every change is in
  `inputs/moves.md#moves`, and nothing else changes.
- The `@manual` memory scenarios name a test file of this repository; they move with it named,
  their titles pointing at the archived `agent-test-control` task that measured them.
- Other `capability` rows the new requirements could hold (seven `test_documents.py` rows, the
  strict-body rows of `test_documents_strict.py` on "One generic router serves every aggregate
  type", the hard-check rows on "Generation fails on missing IRIs, labels or definitions",
  `test_changing_the_settings_after_building…` on "Each kind of IRI follows its configured
  template"): <a id="candidates"></a>the candidates, left for the owner's next sample (DEC-7).

## No-gos

- No code or test changed, added or removed; no generated file.
- No living spec under `openspec/specs/` edited by hand; only the deltas, applied by the archive,
  and the two Purpose lines groomed at archive review (task 2.5).
- No decision on how a string slot reads an IRI (DEC-6): a follow-up issue if the owner wants one.
- No change to `refresh_map.py`, `make check-map` or the OpenSpec validator.

---

## What Changes

- `rp-aggregate-store`, `rp-generation`, `rp-metamodel`, `rp-service-api`: requirements ADDED for
  behaviour the tests guard; `rp-service-api` "Listings are filtered and paged" MODIFIED.
- `rp-iri-policy`: "Each kind of IRI follows its configured template" and "Only IRIs the policy
  would mint are accepted" MODIFIED.
- `rp-testkit`: eight requirements ADDED (the queue, the planner, the seed, the memory plugin).
- `rp-developer-checks`: eight requirements REMOVED, four ADDED, "The tests of the changed files
  run on their own" MODIFIED.
- `tests/audit/scenario-map.csv`: the 26 rows and about 99 rows of moved requirements re-mapped.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-aggregate-store`, `rp-generation`, `rp-metamodel`, `rp-service-api`, `rp-iri-policy`:
  behaviour stated that tests guarded unstated. No behaviour changes.
- `rp-testkit`, `rp-developer-checks`: requirements moved between them. No behaviour changes.
- `rp-tenancy`, `rp-uml-import`: no delta; their rows are re-mapped only.

## Impact

`openspec/specs/` (by the archive), `tests/audit/scenario-map.csv`. No code, test, docs page or
generated file. No feature file: no behaviour is new or changed; the proof is the strict
validation, `make check-map` and the scenario of each delta traced to its test (`design.md#rows`).
