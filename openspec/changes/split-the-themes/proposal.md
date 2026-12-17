<!-- Parents: module-size-and-layers DEC-7 (archived 2026-12-05-module-size-and-layers,
     inputs/follow-ups.md), follow-ups F4 #819, F5 #820, F6 #821, F7 #822; split-the-session (B4)
     DEC-2 to DEC-5 (the pattern) and its open issues F4, F5; toolkit critical review findings
     F-P1A-009, F-P7-020, F-P1A-011, F-P1A-029 (provenance half), F-P1A-020, F-P7-019, F-P0-005;
     capabilities rp-developer-checks, rp-package-boundaries, rp-tenancy, rp-messages.
     Seeds: inputs/seed.md, inputs/qa.md. -->

# EPIC: Split the themes

> **Status 2026-12-18 (portfolio review):** stage 1 (#870) and the moves of stage 2 (#1072) are
> delivered. Next: task 2.5, the bundle (**BREAKING** `Tenancy` constructor), then stage 3, whose
> wait is met (#914, #920 to #924 closed, #1060). Stages 4a and 4b wait for nothing else. Issues
> #1054 and #863 are this change's (`tasks.md` § Open issues).

**Golden-thread parents:** `module-size-and-layers` DEC-7, follow-ups **F4** (#819), **F5** (#820),
**F6** (#821) and **F7** (#822); `split-the-session` (B4) DEC-2 to DEC-5, whose pattern this change
reuses, and its open issues F4 and F5, which name the redesigns; the toolkit critical review's
findings F-P1A-009 and F-P7-020 (three rule registries), F-P1A-011 and F-P1A-029 (activity ids
and provenance without one home), F-P1A-020, F-P7-019 and F-P0-005 (`Tenancy`); capabilities
`rp-developer-checks`, `rp-package-boundaries`, `rp-tenancy`, `rp-messages`.

**Need served (D-12):** no consumer asks for it. The first consumer builds `Tenancy` (through the
service kit or directly) and changes that call once (DEC-12); a deep import of a moved name
changes one line.

**The answers:** the owner answered four rounds and one gate question on 2026-12-05
([inputs/qa.md](inputs/qa.md)). Three answers go against the planner's recommendation: the
redesigns are in (Q-4, Q-5), and the module maps are full now (Q-10). Q-15 set the split rule in
the owner's words. Each decision cites its question.

## Appetite

**VERY LARGE.** It is delivered in five stages and eight PRs. Twenty-two modules of 11,130 lines
become modules of at most 300 lines each, with their importers and tests. Three redesigns change
internal structure, and one of them breaks a public constructor. Boundaries move inside five
themes and between `collaboration`, `persistence` and `provenance`. The theme move that would make
the bet HUGE is a separate EPIC (DEC-6).

## Why

The size guard of `module-size-and-layers` stops 39 modules from growing. It does not make them
smaller. Twenty-two of them are in the themes this change covers: `tenancy.py` is the largest
module of the library (1,047 lines when shaped, 1,058 on 2026-12-09; 20 constructor parameters,
five concerns), and
`aggregate_validators.py` repeats one registry three times. Each module mixes concerns that change
for different reasons, so a reviewer reads several hundred lines to check one rule. The review
also found that activity ids are minted in three places and that provenance has three homes. Until
this change lands, the guard's list cannot empty, and the debts B4 left for these themes stay
open.

## Solution outline

1. **One split per concern, by a module map** (`split-the-session`'s pattern). Each listed module
   becomes a face, which keeps its public names, plus parts of at most 300 lines. Code moves by
   symbol with its docstrings; importers change their import lines; the guard's ceiling for that
   module leaves `CEILINGS` in the stage that splits it.
2. **Five stages, each waiting only for what touches its files** (DEC-3, DEC-8):

   | Stage | Modules | PRs | Waits for (merged on `develop`) |
   |---|---|---|---|
   | 1 testkit | `fakes`, and `run_queue`, `selection_data`, `changed_tests` at their new home | move | B4; B14 stage 3 (the test-control distribution) |
   | 2 tenancy and migrations | `tenancy`, `tenant_dump`, `migration_runner`, `migrations` | move; then the `Tenancy` bundle | B4; B14 stage 1 (`tenant_dump`, `restore`); B5 stage 2 (`tenancy`); B6 (the kit's `Tenancy` call) |
   | 3 iris, schema, core, access | `iris`, `schema_structure`, `schema`, `vocabulary`, `sparql`, `access` | move (with `make generate`) | B4; B10 (`schema_structure`, the manifest's reading list); B5 (`access`); the refactors #914, #920 to #924 (owner, 2026-12-09) |
   | 4a commit-side rules | `aggregate_validators`, `write_guards`, `reference_collections` | move; then the keyed registry | B4; B5; B6 stages 2–3 (`kit.py`, `router.py`, `openapi.py`); B14 stage 2 (`aggregates.py`) |
   | 4b collaboration and bus | `workflows`, `assignments`, `discussion`, `collaboration`, `messagebus` | move; then the provenance and ids home | B4; B5; B6 stage 3 (`sse.py`); B10 (`iris/domain/layout.py` becomes a manifest input) |

   B4 is a wait of every stage: `fakes`, `tenancy`, the collaboration rules and the bus import the
   names it moves. The stages run in whatever order their waits clear.
3. **The redesigns after the move** (DEC-4, DEC-5). Each redesign is a second PR on the split
   modules, with its own tests: one keyed registry for the three rule registries (4a); one
   provenance home in the `provenance` theme, one place that mints activity ids, and one
   `urn:uuid:` constant (4b); `Tenancy` built from B1's `SessionInvariants` and one options bundle
   (stage 2, **BREAKING**).
4. **Proof at every stage** (DEC-13). A move PR changes no expected value of any test. A face test
   holds each face's public members. Each redesign proves equivalence: the same rules run in the
   same order with the same refusals, an AST test finds a single mint site, and the bundle opens
   the same sessions. `make check-all` is green.

The design, the module maps and the stage briefs are in [`design.md`](design.md); the tasks are in
[`tasks.md`](tasks.md).

## Key decisions

- **DEC-1 One EPIC for F4 to F7 and three redesigns** (Q-1, Q-8). One set of decisions, one
  gate, one face-test pattern. Rejected: four changes (the same decisions four times); one HUGE
  change with the theme move (the skill's HUGE rule, DEC-6).
- **DEC-2 `schema/services/schema.py` joins stage 3** (Q-7). It is listed (335) and is in no
  follow-up; it and `schema_structure.py` are both manifest inputs, so one `make generate` covers
  both. Rejected: leaving it listed with no owner.
- **DEC-3 Five stages: testkit, tenancy and migrations, iris-schema-core-access, commit-side
  rules (4a), collaboration and bus (4b)** (Q-2). F4 is cut in two: 3,489 lines is beyond one
  reviewable move. Rejected: one stage per issue.
- **DEC-4 Move first, redesign second, as separate PRs** (Q-6). The move PR keeps
  `split-the-session` DEC-4 (no logic changes; a body changes only the receiver or qualifier of a
  call that now reaches a collaborator or another module; a test changes only its imports, a patch
  target, a private accessor or a pinned module list) and DEC-5 (no shim at an old deep path; the
  CHANGELOG lists old → new). The redesign PR changes behaviour only where its DEC says so.
  Rejected: one PR per stage (no diff reads as a move).
- **DEC-5 Three redesigns are in** (Q-4, Q-5; against the planner's "pure moves only"): the keyed
  rule registry (F-P1A-009, F-P7-020) in stage 4a; the provenance and activity-id home (F-P1A-011,
  F-P1A-029's provenance half) in stage 4b; the `Tenancy` bundle (F-P1A-020) in stage 2.
- **DEC-6 The theme move is its own EPIC, `themes-follow-features`** (Q-8, Q-14). F-P1A-029's
  theme half (discussions, workflows, collections and prefixes out of `collaboration`) moves whole
  modules and generated packages; it comes after stages 4a and 4b, so each file moves once at
  its final size. This PR records its seed and a backlog row only. Rejected: a last stage here
  (HUGE).
- **DEC-7 Every module of this change leaves `CEILINGS`** (Q-8a). Faces included: a face that
  would pass 300 shortens its delegates' docstrings to their first sentence (what the API
  reference prints); `Tenancy` by DEC-17. Rejected: a face left listed, as B4's `session.py`
  (about 650).
- **DEC-8 A stage starts when its waits have merged** (Q-12). This change never edits a file
  another change has in flight; the table in the solution outline names each wait. Rejected:
  starting with the free files (stages cut in two, others rebase onto moved code).
- **DEC-9 The size guard follows the test-control distribution** (Q-3). `PACKAGES` in
  `test_module_size.py` gains the package B14 moves `run_queue`, `selection_data` and
  `changed_tests` into; their ceilings move with them and leave in stage 1. Rejected: letting the
  three leave the guard unsplit; splitting them before B14 (B14 re-plans).
- **DEC-10 Full symbol-level maps now** (Q-10; against the planner's provisional maps). Every
  stage's map is drawn on `develop` at `e15eea4bd`, where an in-flight change has a PLAN that
  reshapes a module, on that PLAN's stated result. A stage whose map has drifted on its start day
  (a symbol gone, added or past the estimate by more than the named fallback) goes back to the
  planner: re-plan the stage and re-gate it before the brief.
- **DEC-11 Provenance and activity ids live in the `provenance` theme; the `urn:uuid:` constant
  lives below it** (Q-9, Q-17). One function in `provenance/services/` mints an activity id. One
  constant, in `iris/domain/layout.py`, holds `urn:uuid:` for iris, provenance and commit markers,
  since iris ranks below provenance in `themes-ordered`. The LinkML `ifabsent` default stays a
  model literal. Rejected: the `messaging` theme; the constant in provenance (iris could not
  import it).
- **DEC-12 The `Tenancy` bundle is a hard break, over `SessionInvariants` moved down** (Q-10a,
  Q-18). `feat!`, a 0.x minor, a CHANGELOG migration note with before and after; the old keywords
  raise `TypeError`. `SessionInvariants` moves to `persistence/services/session_scope.py` (its root
  name unchanged), so `Tenancy` can import it; `Tenancy` keeps deriving the unique keys from its
  mapper and refuses invariants that carry keys. Rejected: a one-release deprecation (against
  `rp-package-boundaries` D-26 and B4's DEC-5); a Protocol in tenancy (a second type for one
  concept).
- **DEC-13 Four proofs every stage carries** (Q-11): the unchanged suite on moves; a face test
  per face, taken before the move; redesign equivalence; the guard and contracts (each module
  ≤ 300, new modules in the layer contracts and `test_lazy_exports.py`, root names unchanged but
  for DEC-12).
- **DEC-14 GitNexus HIGH and CRITICAL impacts are pre-approved for move PRs only** (Q-13),
  provided no expected value of a test changes and `make check-all` is green. A redesign PR's
  HIGH or CRITICAL impacts go to the owner before merge.
- **DEC-15 Splits follow Cosmic Python: composition by responsibility** (Q-15, the owner: "clean
  and robust and importantly maintainable and elegant"). A part is a cohesive unit with one reason
  to change (`cosmic-python` CC-SRP): a class that receives its dependencies (CC-DIP), or a module
  of pure functions over one concept. A face composes its parts and delegates. No class is cut into
  base classes to fit a file size; no part is a splinter of a concern (AP-OVER-FRAGMENTATION);
  module names say what they hold (AP-GENERIC-MODULE-NAMES); a constant has one home
  (AP-DUP-CONST). Rejected: a linear base-class chain (inheritance used as a file splitter).
- **DEC-16 A tool face keeps its public `__all__`** (Q-16). `selection_data` and `changed_tests`
  are tools whose `__all__` is their documented surface (`PUBLIC_NAMES`, `TOOL_MODULES`); their
  faces import the moved names and list them. This is the one exception to the no-re-export rule,
  for these two faces only. Rejected: shrinking the tools' public surface (breaks their users).
- **DEC-17 `Tenancy` exposes its access records if its face cannot fit** (Q-19, the gate's
  round). If the `Tenancy` face measures over 300 after the move, the bundle PR makes its access
  records one public part, `tenancy.records`, and drops the eight public delegates (**BREAKING**, in the
  same `feat!`); until then the face keeps a ceiling at its measured size. Rejected: `Tenancy`
  staying listed (against DEC-7).

## Rabbit-holes

- **Improving what moves.** Each smell the move reveals becomes a todo, not an edit (DEC-4);
  only the three named redesigns change code.
- **The theme map.** Which theme a discussion or a workflow belongs to is
  `themes-follow-features`' question; this change keeps every split module in its theme.
- **The registry's reach.** One keyed registry for three; not a plug-in system, not rules from
  the model (B10's roles and workflows are B10's).
- **The bundle's reach.** `Tenancy`'s session options go into one bundle; the five concerns of
  `tenancy.py` split by the map. Same-id restore or store rebalancing (F-P1A-021) are not here.
- **Waiting.** Waits may hold a stage for weeks; the order in the table is not a promise
  (DEC-8).
- **Manifest inputs.** Stage 3's split of `schema_structure.py` and `schema.py` regenerates every
  target; its builder works in its own worktree and runs `make generate` (AGENTS.md).

## No-gos

- No behaviour change in a move PR: no request text, stored triple, exception type or message,
  log record, logger name, span name or public signature changes.
- No root name is removed or changes object; `public-surface.json` changes only by DEC-12 (the
  `Tenancy` signature, the new root name `TenantSessionOptions`, `SessionInvariants`' module) and
  by the module rows of public names whose defining module moves.
- No shim or re-export at an old deep path, but the two tool faces of DEC-16.
- No test file moves, is renamed or loses a test; no expected value changes in a move PR.
- No theme move and no new theme (DEC-6).
- No module of another follow-up: not `persistence/services/{session,mapper,listing}.py` (F1, B4),
  not `api/` (F2, B6), not `rdf_persistence_generation/` (F3).
- No edit of a file while another change has it in flight (DEC-8).
- No consumer term in package code, tests or pages.

## Dependencies and position

After `split-the-session` (B4) for stages 2 to 4b, which import the session's moved names; after
B5, B6, B10 and B14 per stage (the outline's table). Before `themes-follow-features`. F3 (#818,
the generator) waits for B10 and is not here.

---

## What Changes

- Twenty-two modules each become a face and parts of at most 300 lines: nineteen in
  `rdf_persistence/`, three at their new home in the test-control distribution; the module maps
  are design.md D-1 to D-5.
- **BREAKING** `Tenancy(...)` takes `SessionInvariants` and one options bundle,
  `TenantSessionOptions` (a new root name), in place of its eight session keywords (DEC-12); the
  service kit's construction follows. `SessionInvariants` moves to
  `persistence/services/session_scope.py`, its root name unchanged.
- `AggregateValidators`, `DeleteValidators` and `WriteTransformers` become one keyed rule registry
  (DEC-5); public names keep or change as design.md D-7 states.
- Activity ids are minted by one function in `provenance/services/`; one `urn:uuid:` constant in
  `iris/domain/layout.py`; the
  provenance parts of `persistence/services/decoding.py` and
  `collaboration/services/aggregate_activities.py` move to `provenance/services/` (DEC-11).
- Deep paths change for every moved name; the CHANGELOG lists each, old → new.
- `tests/unit/tooling/test_module_size.py`: `PACKAGES` gains the test-control package (DEC-9);
  twenty-two ceilings leave `CEILINGS`, which then holds only F1's, F2's and F3's modules.
- `.importlinter`, `test_lazy_exports.py`, `test_model_guard.py`: the new modules.
- New tests: one face test per face; the registry table test; the mint-site test; the bundle test.
- `openspec/changes/themes-follow-features/inputs/seed.md` and a backlog row (DEC-6).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-developer-checks`: MODIFIED "A module holds at most 300 lines" (the test-control package is
  counted).
- `rp-package-boundaries`: ADDED "A theme module's concerns live in parts behind its face".
- `rp-tenancy`: ADDED "Tenancy is built from the session invariants and one options bundle".
- `rp-messages`: ADDED "An activity id is minted in one place".

## Impact

`rdf_persistence/{tenancy,migrations,iris,schema,core,access,collaboration,messaging,provenance,testkit}/`,
`rdf_persistence/persistence/services/decoding.py`, the test-control distribution; their importers
in the library, the generator package and `tests/`; `.importlinter`; the manifests (stage 3);
`docs/modules/ROOT/pages/architecture/` and every page that constructs `Tenancy`; `CHANGELOG.md`;
`tests/audit/scenario-map.csv`. The first consumer: one `Tenancy` construction, and a line per
deep import of a moved name.

## Reconciliation

What was built against this shape (P-0004, P-0060), stage by stage; rolling, one row per merged PR:

| Stage | PR | Delivered | Differs from the shape |
|---|---|---|---|
| 1 the testkit | this PR | the face test and `tests/face_helpers.py`; `fakes.py` a 73-line face over `fake_instruments`, `fake_store`, `fake_ports`, `fake_reader`, `fake_event_bus`; the three tools as faces over `queue_rule`, `queue_slots`, `selection_files`, `seed_cache`, `changed_git`, `changed_selection`; four `CEILINGS` entries gone | B14 (#841) had already moved the tools and extended `PACKAGES` (DD-1, task 1.3 re-scoped with the owner's yes); two helpers stay on the `selection_data` face for the quality gate (DD-2); `face_of` walks the MRO after the review (DD-3) |

Promised for stage 1 and not delivered: nothing. Stages 2 to 4b wait as their rows in the
solution outline say.
