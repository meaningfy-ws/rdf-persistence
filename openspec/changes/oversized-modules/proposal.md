<!-- Parents: split-the-themes DEC-4, DEC-7, DEC-15 (the pattern; accepted 2026-12-20, not yet archived);
     split-the-session (B4) and split-the-api-kit (B6), archived, which made the faces these modules
     are; module-size-and-layers DEC-7 (the guard); issues #914 (closed), #818 (open, stays apart).
     Capabilities rp-developer-checks, rp-package-boundaries. Seed: inputs/seed.md, inputs/qa.md.
     Code read on develop at 14f0666a7 (2026-12-21). -->

# EPIC: split the oversized modules

> **Shaped 2026-12-21** by the planner as a dispatched worker, on the owner's request of
> 2026-12-20. The owner could not be asked a round; every choice below is the planner's, and the
> two that are the owner's are under *Open questions*.

**Golden-thread parents:** `split-the-themes` DEC-4, DEC-7, DEC-15; `split-the-session` and
`split-the-api-kit`; `module-size-and-layers` DEC-7; capabilities `rp-developer-checks` (the guard),
`rp-package-boundaries` (face and parts).

**Starts after:** `model-extension` archived. Its stages 2 and 3 edit `session.py` (`Session.history`)
and `kit.py` (or `kit_wiring.py`); a split under their feet would move the lines they change.

**Need served (D-12):** no consumer asks for it. A consumer imports `open_session` (a root name, whose
module changes, its import from `rdf_persistence` does not) and changes the outbox calls of DEC-9.

## Appetite

**MEDIUM**, four stages, four PRs. No new concept: the work moves code behind faces that already
exist. Seven modules of 3,238 lines become faces and parts of at most 300 lines, seven new
modules, with their importers and tests. Not LARGE: no redesign, no theme move and no new contract
family; not SMALL: four stages and two faces that cannot reach 300 without a public break.

## Why

The size guard stops seven modules from growing and does not make them smaller. They are the
largest left in the library: `session.py` (685), `kit.py` (658) and `aggregates.py` (563) mix a
face with the work behind it, so a reviewer reads several hundred lines to check one rule, and each
change that adds a method raises a ceiling (`CEILINGS` carries one growth note per change on
`kit.py`, `aggregates.py` and `session.py`). Four more sit a few lines over (`problems.py` 408, `documents.py` 315, `kit_wiring.py`
308, `service.py` 301) and a stage of any change that touches them has to split first. Until they
are split the list cannot empty, and `split-the-themes` left it holding exactly these seven.

## Solution outline

1. **One split per module, by a module map** (`split-the-themes` D-1, its DEC-15). Each module
   keeps its public names as its face; what it held besides goes to parts of at most 300 lines.
   Code moves by symbol with its docstring; importers change their import lines; the module's entry
   leaves `CEILINGS` in the stage that splits it.
2. **Four stages, each waiting for nothing but this EPIC's start** (DEC-2):

   | Stage | Modules | What moves | Lines now → face after (estimate) |
   |---|---|---|---|
   | 1 small four | `kit_wiring`, `problems`, `documents`, `service` | `KitParts` and three helpers; the problem kinds; `Documents`' delegate docstrings (its parts exist); `require_same_principals` | 308 → 235; 408 → 270; 315 → 230; 301 → 291 |
   | 2 `Aggregates` | `api/services/aggregates.py` | four parts: the stored class, write transforms, the validated triples, write planning | 563 → 200 |
   | 3 `Session` | `persistence/services/session.py` | `open_session` to its own module; the delegates' long docstrings to the parts that hold them | 685 → about 340, then the outbox delegates go (DEC-9) → under 300 |
   | 4 `ServiceKit` | `api/entrypoints/kit.py` | the delegates' long docstrings to the parts that hold them | 658 → about 443, stays listed (DEC-10) |

3. **Proof at every stage** (DEC-3). A move PR changes no expected value of any test; a face test
   holds each face's public members before and after; the guard, the layer contracts and
   `make check-all` are green.
4. **The faces that cannot fit** (DEC-5). `Session` and `ServiceKit` are already faces over parts
   (`SessionParts`, `Outbox`, `KeyReads`, the `Kit*` classes): what is left over 300 is their public
   delegates, one per public method. The owner chose: `Session` takes the outbox break in stage 3
   (DEC-9); `ServiceKit` does the non-breaking part and stays in `CEILINGS` at its measured count
   (DEC-10).

The design, the module maps and the stage briefs are in [`design.md`](design.md); the tasks are in
[`tasks.md`](tasks.md).

## Key decisions

- **DEC-1 One EPIC for the seven modules.** Because: one set of decisions, one face-test helper, one
  CHANGELOG list. Not: seven changes (the decisions seven times); one per theme (the modules sit in
  two layers, `api` and `persistence`, and no theme is the unit).
- **DEC-2 Four stages by what the files share, not one PR.** Because: stage 1's four modules are
  small and independent, `Aggregates` is a real split, and the two faces wait for an owner answer;
  each PR stays reviewable. Not: one PR per module (seven reviews for four one-day moves); one PR
  for all (no diff reads as a move).
- **DEC-3 Move first; behaviour does not change.** The rules of `split-the-themes` DEC-4: a body
  changes only the receiver or qualifier of a call that now reaches a collaborator; a test changes
  only its imports, a patch target or a pinned module list; no shim at an old deep path; the
  CHANGELOG lists old → new. The split rule of its D-1 (a part is a responsibility; a face composes,
  never inherits; collaborators receive callables; a part below 60 lines is a splinter) is cited,
  not restated.
- **DEC-4 The layer move of #818 stays separate.** Because: (a) it is another package, the
  generator, and no file of the seven is in it; (b) it is another mechanism, new import-linter
  contracts and a move of 36 modules, which the owner cut from `generator-layers` on 2026-12-19
  (`openspec/changes/README.md`, the economy pass) and left on #818; (c) the two share no file, so merging them buys no rebase and costs
  the generator's review set; (d) `generator-layers` is archived (2026-12-20) and #818 is open for
  the layers, so it keeps its own EPIC when the owner wants it. So: this EPIC touches nothing under
  `rdf_persistence_generation/`. Not: folding #818 in (HUGE by `epic-planning`'s own table).
- **DEC-5 A face that cannot reach 300 is the owner's call.** Because: `Session` measures about 345
  lines and `ServiceKit` about 443 with every delegate cut to its first sentence and `open_session`
  moved out; the rest is one public method each, which `Tenancy` met in `split-the-themes` (its
  DEC-17, a `feat!`). Not: deciding the break unasked; generated delegates
  (`delegated("_reads", "find")`: the API reference and the type checker lose the signature). So:
  the owner chose (DEC-9, DEC-10): `Session` takes the break in stage 3, `ServiceKit` stays listed.
- **DEC-6 `require_same_principals` moves to `service_startup.py`** (the one-line overshoot of
  `service.py`). Because: it checks a verifier at start-up, as `_run_at_startup` does; its one
  importer is `mcp_server.py`. Not: shortening `install_service`'s docstring (public text) or
  growing the ceiling (the guard's rule).
- **DEC-7 `Aggregates` splits into four parts; `Documents` only shortens its delegates.** Because:
  the private helpers of `Aggregates` are four responsibilities (the class a route answers for,
  transforming a body, validating a body into triples, planning a multi-write) and its public
  methods are seven; `Documents` is already a face over `DocumentScope`, `DocumentClasses`,
  `PlainBodies`, `PartSettler`, `Renderer` and `BodyParser`, and 118 of its lines are delegate
  docstrings beyond the first line. Not: a base-class chain (`split-the-themes` DEC-15); a new part
  for `Documents` (a splinter beside the six it has).
- **DEC-8 A HIGH or CRITICAL `impact` on a move PR is pre-approved, as `split-the-themes` DEC-14.**
  Because: a move keeps every name and member; `Session` (130 direct dependents) and `ServiceKit`
  (42) are CRITICAL for that reason alone, and the face test (D-7) is what guards them. Not: the
  pre-approval of a `feat!` PR; the one this EPIC carries (DEC-9) the owner approved on 2026-12-22.

## Decided by the owner (2026-12-22, taking the planner's recommendations)

- **DEC-9 `Session` takes the break (was OQ-1, answer B).** After stage 3's moves `Session` is about
  340 lines: 40 over. The outbox becomes a public part, `session.outbox`, and its seven delegates
  (`activities`, `pending_activities`, `relayed_since`, `mark_relayed`, `mark_failed`,
  `activity_iri`, `is_recorded`, about 50 lines) go: a `feat!` as `Tenancy`'s was. Callers are the
  toolkit's relay and bus, the tests, and `howto/access.adoc` (two sentences). Because: it reaches
  the guard, the break is narrow and the owner took the same for `Tenancy`. The answer is also the
  owner's pre-approval of this one `feat!`. Not: keeping `session.py` listed (A), dropping another
  group (C).
- **DEC-10 `ServiceKit` stays listed (was OQ-2, answer A).** After stage 4 it is about 443 lines. Its
  delegates are the consumer's route API (`kit.require`, `kit.session`, `kit.authorise`); only a
  group-wide break (`kit.access.require`, about 30 methods) reaches 300. `CEILINGS` keeps `kit.py` at
  its measured count with the reason beside it; a later EPIC takes the break when the first
  consumer's routes can migrate in one change. The EPIC ends with one module listed, named and
  measured. Not: the group-wide break now (large, and the consumer is a separate repository).
- **DEC-11 Appetite is MEDIUM (was OQ-3).** Four stages, as shaped.

No open question remains.

## Rabbit-holes

- **Improving what moves.** A smell the move reveals becomes a todo, not an edit (DEC-3).
- **Redesigning the faces.** `Session`'s twenty constructor keywords and `ServiceKit`'s 22 are the
  public surface; a bundle for them is `Tenancy`'s redesign, not this EPIC's.
- **The guard's list.** It may end with one or two listed faces (DEC-5); the spec scenario says so
  rather than promise an empty list.
- **Trimmed docstrings.** The text the face loses must exist on the part's method (task 3.1, 4.1),
  or the API reference loses it.

## No-gos

- No behaviour change: no request text, stored triple, exception type or message, log record,
  logger name, span name or public signature changes, but by the owner-approved break (DEC-9).
- No root name is removed or changes object; `public-surface.json` changes only in the module row of
  a moved name (`open_session`) and by the approved break (DEC-9).
- No shim or re-export at an old deep path.
- No test file moves, is renamed or loses a test; no expected value changes in a move PR.
- Nothing under `rdf_persistence_generation/`, no layer contract for the generator (DEC-4), no theme
  move, no new theme.
- No edit of a file while `model-extension` has it in flight (Starts after).
- No consumer term in package code, tests or pages.

---

## What Changes

- Six modules become a face and parts of at most 300 lines; `kit.py` stays listed (DEC-10); the
  maps are design.md D-2 to D-5. Stage 3 carries one `feat!` (DEC-9).
- New modules: `kit_parts`, `problem_kinds`, `stored_classes`, `write_transforms`,
  `written_triples`, `write_planning`, `session_open` (names are design.md's).
- `require_same_principals` moves from `service.py` to `service_startup.py`; `open_session` from
  `session.py` to `session_open.py`.
- Deep paths change for every moved name; the CHANGELOG *Unreleased* lists each, old → new.
- `tests/unit/tooling/test_module_size.py`: entries leave `CEILINGS`; the two faces may stay at the
  measured count.
- `.importlinter`, `tests/unit/layout_table.py`, `test_lazy_exports.py`, `test_model_guard.py`,
  `tests/fixtures/public-surface.json`: the new modules.
- New tests: one face test for each of the six faces; the existing `test_session_face.py` and
  `test_api_faces.py` are extended, not replaced.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-package-boundaries`: ADDED "An oversized service module lives in parts behind its face".
  `rp-developer-checks` is not modified: `split-the-themes` holds its MODIFIED text of "A module
  holds at most 300 lines", unarchived; this change adds nothing to that requirement.

## Impact

`rdf_persistence/api/entrypoints/{kit,kit_wiring,problems,service,service_startup,mcp_server}.py`,
`rdf_persistence/api/services/{aggregates,documents}.py`,
`rdf_persistence/persistence/services/session.py`, their importers in the library and `tests/`,
`.importlinter`, the pins above, `CHANGELOG.md`, `docs/modules/ROOT/partials/reference/python-api.adoc`
(regenerated), `tests/audit/scenario-map.csv`. The first consumer: a line per deep import of a moved
name, and the calls DEC-9 names (`session.outbox.…`).

**Overlap with other changes** (cross-check 2026-12-21):

| Change | Shared files | Order and rebase |
|---|---|---|
| `model-extension` | `session.py` (`Session.history`), `kit.py` or `kit_wiring.py` (the history's wiring) | This EPIC starts after it is archived (Starts after) |
| `public-faces` | `service.py` (its 2.1 keeps it under 300 lines, 4.2 edits imports), `kit_arguments.py`, `api/__init__.py` | None imposed; both start. If `public-faces` lands first and `service.py` is at or under 300, task 1.4 drops (its `CEILINGS` entry is already gone); if this EPIC lands first, `public-faces` rebases onto `service_startup.require_same_principals`. The second to land rebases |
| `generator-layers` (archived), #818 | none | none (DEC-4) |
| `themes-follow-features` | the theme folders, not these modules | none |
