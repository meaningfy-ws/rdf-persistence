<!-- Parents: split-the-themes DEC-4, DEC-7, DEC-15 (the pattern; archived 2026-12-21);
     split-the-session (B4) and split-the-api-kit (B6), archived, which made the faces these modules
     are; module-size-and-layers DEC-7 (the guard); issues #914 (closed), #818 (open, stays apart).
     Capabilities rp-developer-checks, rp-package-boundaries. Seed: inputs/seed.md, inputs/qa.md.
     Code read on develop at 17cbe10a5 (2026-12-22). -->

# EPIC: split the oversized modules

> Shaped by the planner on the owner's request of 2026-12-20. The owner's answers of 2026-12-22 are
> under *Decided by the owner*; the history of the shaping is in `evidence/decisions-log.md`.

**Golden-thread parents:** `split-the-themes` DEC-4, DEC-7, DEC-15; `split-the-session` and
`split-the-api-kit`; `module-size-and-layers` DEC-7; capabilities `rp-developer-checks` (the guard),
`rp-package-boundaries` (face and parts).

**Starts after:** `model-extension` archived (met on 2026-12-21). Its stages 2 and 3 edited
`session.py` (`Session.history`) and `kit.py` (or `kit_wiring.py`); a split under their feet would
have moved the lines they change.

**Need served (D-12):** no consumer asks for it. A consumer imports `open_session` (a root name, whose
module changes, its import from `rdf_persistence` does not) and changes the outbox calls of DEC-9.

## Appetite

**MEDIUM**, four stages, five PRs (stage 3 is two). No new concept: the work moves code behind faces
that already exist. Six modules of 2,935 lines become faces and parts of at most 300 lines (but
`kit.py` and `session.py`), seven new modules, with their importers and tests. Not LARGE: no redesign, no theme move and no new
contract family; not SMALL: four stages and one public break.

## Why

The size guard stops six modules from growing and does not make them smaller. They are the
largest left in the library: `session.py` (698), `kit.py` (658) and `aggregates.py` (548) mix a
face with the work behind it, so a reviewer reads several hundred lines to check one rule, and each
change that adds a method raises a ceiling (`CEILINGS` carries one growth note per change on
`kit.py`, `aggregates.py` and `session.py`). Three more sit a few lines over (`problems.py` 408,
`documents.py` 315, `kit_wiring.py` 308) and a stage of any change that touches them has to split
first. `split-the-themes` left the list holding seven; `public-faces` took `service.py` out of it.
Three other entries (`schema_families.py`, `cascade.py`, `collaboration.py`) grew over 300 since,
by other changes; they are not this EPIC's (no-gos).

## Solution outline

1. **One split per module, by a module map** (`split-the-themes` D-1, its DEC-15). Each module
   keeps its public names as its face; what it held besides goes to parts of at most 300 lines.
   Code moves by symbol with its docstring; importers change their import lines; the module's entry
   leaves `CEILINGS` in the stage that splits it.
2. **Four stages, in order, one PR each** (DEC-2; the files are disjoint, but the stages share the
   size guard's list, the CHANGELOG and the pins, so they run one after another):

   | Stage | Modules | What moves | Lines now → face after (estimate) |
   |---|---|---|---|
   | 1 small three | `kit_wiring`, `problems`, `documents` | `KitParts` and three helpers; the problem kinds; `Documents`' delegate docstrings (its parts exist) | 308 → 235; 408 → 285; 315 → 230 |
   | 2 `Aggregates` | `api/services/aggregates.py` | four parts: the stored class, write transforms, the validated triples, write planning | 548 → 250 |
   | 3 `Session` | `persistence/services/session.py` | `open_session` to its own module; the delegates' long docstrings to the parts that hold them | 698 → about 370, then the outbox delegates go (DEC-9) → about 325 (OQ-4) |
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

- **DEC-1 One EPIC for the six modules.** Because: one set of decisions, one face-test helper, one
  CHANGELOG list. Not: six changes (the decisions six times); one per theme (the modules sit in
  two layers, `api` and `persistence`, and no theme is the unit).
- **DEC-2 Four stages by what the files share, not one PR.** Because: stage 1's three modules are
  small and independent, `Aggregates` is a real split, `Session` carries a break and `ServiceKit` a
  trim; each PR stays reviewable. Not: one PR per module (six reviews for three one-day moves); one
  PR for all (no diff reads as a move).
- **DEC-3 Move first; behaviour does not change.** The rules of `split-the-themes` DEC-4: a body
  changes only the receiver or qualifier of a call that now reaches a collaborator; a test changes
  only its imports, a patch target or a pinned module list; no shim at an old deep path; the
  CHANGELOG lists old → new. The split rule of its D-1 (a part is a responsibility; a face composes,
  never inherits; collaborators receive callables; a part below 60 lines is a splinter) is cited,
  not restated.
- **DEC-4 The layer move of #818 stays separate.** Because: (a) it is another package, the
  generator, and no file of the six is in it; (b) it is another mechanism, new import-linter
  contracts and a move of 36 modules, which the owner cut from `generator-layers` on 2026-12-19
  (`openspec/changes/README.md`, the economy pass) and left on #818; (c) the two share no file, so merging them buys no rebase and costs
  the generator's review set; (d) `generator-layers` is archived (2026-12-20) and #818 is open for
  the layers, so it keeps its own EPIC when the owner wants it. So: this EPIC touches nothing under
  `rdf_persistence_generation/`. Not: folding #818 in (HUGE by `epic-planning`'s own table).
- **DEC-5 A face that cannot reach 300 is the owner's call.** Because: `Session` measures about 370
  lines and `ServiceKit` about 445 with every delegate cut to its first sentence and `open_session`
  moved out; the rest is one public method each, which `Tenancy` met in `split-the-themes` (its
  DEC-17, a `feat!`). Not: deciding the break unasked; generated delegates
  (`delegated("_reads", "find")`: the API reference and the type checker lose the signature). So:
  the owner chose (DEC-9, DEC-10): `Session` takes the break in stage 3, `ServiceKit` stays listed;
  and the break leaves `Session` at about 325 (OQ-4).
- **DEC-6 `service.py` leaves the EPIC** (re-shaped 2026-12-22). Because: it was one line over
  (301) when shaped, and `public-faces` stage 2 (#1177) brought it to 300 and out of `CEILINGS`.
  Not: moving `require_same_principals` anyway (a move nobody needs, YAGNI).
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
  370 lines (measured with each docstring cut to its first sentence; the first reading used the
  first line and said 340). The outbox becomes a public part, `session.outbox`, and its eight delegates
  (`activities`, `history`, `pending_activities`, `relayed_since`, `mark_relayed`, `mark_failed`,
  `activity_iri`, `is_recorded`, about 45 lines once trimmed) go: a `feat!` as `Tenancy`'s was. It
  leaves `Session` at about 325, not under 300 (OQ-4). `history` is the
  eighth: `model-extension` added it to the same group after the question was shaped (it has one
  caller, `Collaboration.history`), and the planner reads the owner's "drop the Session delegates of
  the outbox" as the whole group; the PR review is where the owner can object. Callers are the
  toolkit's relay and bus, `Collaboration`, the tests, and `howto/access.adoc` (two sentences).
  Because: the break is narrow and the owner took the same for `Tenancy`; the owner answered it
  believing it reaches the guard, and the planner's first estimate said so (see OQ-4). The answer is
  also the owner's pre-approval of this one `feat!`. Not: keeping `session.py` at 698 (A), dropping
  another group (C).
- **DEC-10 `ServiceKit` stays listed (was OQ-2, answer A).** After stage 4 it is about 443 lines. Its
  delegates are the consumer's route API (`kit.require`, `kit.session`, `kit.authorise`); only a
  group-wide break (`kit.access.require`, about 30 methods) reaches 300. `CEILINGS` keeps `kit.py` at
  its measured count with the reason beside it; a later EPIC takes the break when the first
  consumer's routes can migrate in one change. The EPIC ends with one module listed, named and
  measured. Not: the group-wide break now (large, and the consumer is a separate repository).
- **DEC-11 Appetite is MEDIUM (was OQ-3).** Four stages, as shaped.

## Decided by the owner's delegate (2026-12-22, by the planner's recommendation)

- **DEC-12 `session.py` stays listed (was OQ-4, answer A).** `CEILINGS` keeps it at its measured
  count after the break (about 325), the reason beside it; a later EPIC may take a second group.
- **DEC-13 `Session.history` is the eighth outbox delegate.** It goes in the same break as the other
  seven. Its one library caller is `Collaboration.history` (`collaboration.py`); the PLAN names it
  in design D-4 and task 3.5, and the tests that call `session.history` move in task 3.6.

The reasoning of OQ-4, kept for the record:

- **OQ-4 `Session` after the break is about 325 lines: 25 over. Drop a second group, or stay
  listed?** The re-measure (design.md D-4) found that the first estimate (about 285) counted every
  docstring cut to one line; the PLAN's trim cuts to one sentence. Options: **(A)** `session.py`
  stays in `CEILINGS` at its measured count, lowered from 698, as `kit.py` does (DEC-10); **(B)**
  drop a second delegate group in the same `feat!` (candidate: the `LoadedGraphs` delegates; the
  planner has not sized it), which the owner would have to name; **(C)** also cut the constructor's
  docstring (public text; not recommended). **Recommend A**: the guard then stops growth, no second
  break is made on an estimate, and a later EPIC can take B with `kit.py`'s. **Default the PLAN
  follows: A** (task 3.7 lowers the ceiling); answered A as DEC-12.

## Rabbit-holes

- **Improving what moves.** A smell the move reveals becomes a todo, not an edit (DEC-3).
- **Redesigning the faces.** `Session`'s twenty constructor keywords and `ServiceKit`'s 22 are the
  public surface; a bundle for them is `Tenancy`'s redesign, not this EPIC's.
- **The guard's list.** It ends with `kit.py` (DEC-10) and the three modules of other changes; the
  spec scenario names only what this EPIC owns, and does not promise an empty list.
- **Trimmed docstrings.** The text the face loses must exist on the part's method (tasks 3.3, 4.2),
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
- No split of `schema_families.py`, `cascade.py`, `collaboration.py` or `service.py`: they belong to
  other changes or are at the limit (DEC-6).
- No consumer term in package code, tests or pages.

---

## What Changes

- Four modules become a face and parts of at most 300 lines; `kit.py` stays listed (DEC-10) and
  `session.py` stays listed at about 325 (DEC-12); the maps are design.md D-2 to
  D-5. Stage 3 carries one `feat!` (DEC-9).
- New modules: `kit_parts`, `problem_kinds`, `stored_classes`, `write_transforms`,
  `written_triples`, `write_planning`, `session_open` (names are design.md's).
- `open_session` moves from `session.py` to `session_open.py`.
- Deep paths change for every moved name; the CHANGELOG *Unreleased* lists each, old → new.
- `tests/unit/tooling/test_module_size.py`: four entries leave `CEILINGS` (`kit_wiring`, `problems`,
  `documents`, `aggregates`); `session.py` and `kit.py` stay, lowered to their measured counts.
- `.importlinter`, `tests/unit/layout_table.py`, `test_lazy_exports.py`, `test_model_guard.py`,
  `tests/fixtures/public-surface.json`: the new modules.
- New tests: one face test for each of the six faces; the existing `test_session_face.py` and
  `test_api_faces.py` are extended, not replaced.

**As delivered** (archive, 2026-12-23; PRs #1202, #1204, #1207, #1209, #1212): `session.py` is
listed at 493 lines, not about 325 (D-16, D-19), and `kit.py` at 515 (D-22). The sentences of the
delegates were not all moved into the parts, which had no room for them.

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-package-boundaries`: ADDED "An oversized service module lives in parts behind its face";
  MODIFIED "A session's concerns live in their own modules behind one face" (added at the archive,
  D-28).
  `rp-developer-checks` is not modified: `split-the-themes` (archived) merged its text of "A module
  holds at most 300 lines", and this change adds nothing to that requirement.

## Impact

`rdf_persistence/api/entrypoints/{kit,kit_wiring,problems}.py`,
`rdf_persistence/api/services/{aggregates,documents}.py`,
`rdf_persistence/persistence/services/session.py`, their importers in the library and `tests/`,
`.importlinter`, the pins above, `CHANGELOG.md`, `docs/modules/ROOT/partials/reference/python-api.adoc`
(regenerated), `tests/audit/scenario-map.csv`. The first consumer: a line per deep import of a moved
name, and the calls DEC-9 names (`session.outbox.…`).

**Overlap with other changes** (cross-check 2026-12-22):

| Change | Shared files | Order and rebase |
|---|---|---|
| `model-extension` (archived 2026-12-21) | `session.py` (`Session.history`), `kit.py` or `kit_wiring.py` | none left: its lines are in the counts above |
| `public-faces` (open) | `service.py` (stage 2 landed, 300 lines), `kit_arguments.py`, `api/__init__.py`, `kit.py` (its later stages edit the kit's imports) | None imposed; this EPIC no longer edits `service.py` (DEC-6). The second to land rebases; a `kit.py` or `api/__init__.py` edit by `public-faces` after stage 2 is re-read by the D-8 check of the stage that touches it |
| `generator-layers` (archived), #818 | none | none (DEC-4) |
| `themes-follow-features` | the theme folders, not these modules | none |
