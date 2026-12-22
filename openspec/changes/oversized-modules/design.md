> Derives from: EPIC `oversized-modules` (proposal.md); `split-the-themes` D-1 (the split rule) and its
> DEC-4, DEC-7, DEC-15 (archived 2026-12-21). Decisions DEC-1 to DEC-11 are the EPIC's
> ([proposal.md#key-decisions](proposal.md#key-decisions)); D-1 to D-9 below are the PLAN's. Clarity
> gate: [evidence/clarity-gate.md](evidence/clarity-gate.md). The owner answered on 2026-12-22
> (DEC-9 `Session` breaks, DEC-10 `ServiceKit` stays listed, DEC-11 MEDIUM); the owner's delegate
> decided DEC-12 (`session.py` stays listed) and DEC-13 (`history` is the eighth delegate). No question is open.

## Context

Read on `origin/develop` at `17cbe10a5` (2026-12-22); D-8 re-reads each row on its stage's day.
`floor` is what the module measures with every docstring cut to its first line; the method and the
figures are in [evidence/measurement.md](evidence/measurement.md).

| Module | Lines | Floor | What it is today |
|---|---|---|---|
| `persistence/services/session.py` | 698 | 396 | `Session`: 41 public delegates to `SessionParts`, `KeyReads`, `Outbox`; `open_session` (69 lines); a 20-keyword constructor |
| `api/entrypoints/kit.py` | 658 | 443 | `ServiceKit`: about 35 public delegates to `KitEvents`, `KitAccess`, `KitTenants`, `KitFiles`, `KitLookup`, `KitWrites`, `KitCollaboration`, `CallerSessions`; a 135-line constructor |
| `api/services/aggregates.py` | 548 | 440 | `Aggregates`: seven public methods and eleven private helpers of four responsibilities |
| `api/entrypoints/problems.py` | 408 | 376 | the kinds table and its constants (`:43-175`), the builders and the handlers (`:178-408`) |
| `api/services/documents.py` | 315 | 197 | `Documents`: a face over six parts already; 118 lines of delegate docstring |
| `api/entrypoints/kit_wiring.py` | 308 | 304 | `KitParts` (`:91-124`), three helpers (`:127-147`), `wire` (`:150-308`) |

`service.py` is 300 lines and out of `CEILINGS` (`public-faces` stage 2): it left the EPIC (DEC-6).

- Importers of the moved names are found by `ast-grep` and Grep on the stage's day (D-8). Known:
  `open_session` has 60 files that mention it, the root name and its lazy-module row among them
  (`rdf_persistence/__init__.py`, `tests/fixtures/public-surface.json`).
- `Session` is constructed directly by about 20 tests (`Session(store, database=..., ...)`): its
  constructor is public, and no stage changes it.
- `Documents`, `Session` and `ServiceKit` are faces already (`split-the-session` B4,
  `split-the-api-kit` B6): this EPIC does not make them; it takes out what still makes them long.
- None of the six modules is an input of an `rp-manifest.json` (`library_interface.READING` lists
  `schema.py`, `schema_structure.py`, `vocabulary.py`, `artifacts.py`, `sparql.py`, `layout.py`,
  `list_parameters.py`): no stage runs `make generate`.
- `tests/unit/persistence/test_session_face.py` and `tests/unit/api/test_api_faces.py` pin faces
  today; `tests/face_helpers.py` (`face_of`) exists from `split-the-themes` stage 1.

## Goals / Non-Goals

**Goals:** `problems`, `kit_wiring`, `documents` and `aggregates` at or under 300 lines
and out of `CEILINGS`; `session` as short as the outbox break (DEC-9) makes it, about 325, listed at its measured count
(DEC-12); `kit` as short as a non-breaking trim makes it, listed at that count
(DEC-10); each stage green on its own.

**Non-Goals:** the EPIC's no-gos; the layers of the generator (DEC-4); a new public interface.

## Decisions

### D-1

**The split rule.** `split-the-themes` D-1 applies as written (a part is a responsibility; a face
composes and never inherits; collaborators receive callables, not the face; below 60 lines a part is
a splinter; a private name another module imports becomes public; a logger keeps its name, injected).
Three things are this EPIC's:

1. **A trimmed docstring loses no text.** A delegate keeps the first sentence (what
   `docs/tools/reference.py` prints). Each later sentence is checked in the part's method docstring
   and added there if it is missing; the task's accept line lists the methods checked. Because: the
   `Raises:` paragraphs are the only place a reader learns an exception; the face's copy is what the
   reference does not print, but the part's is what the IDE shows after the move.
2. **A face that is only delegates may be over 300 after the trim.** Named fallbacks, in order: the
   moves of its row; a first-sentence trim of every delegate; then the owner's answer (D-9). A
   third kind of cut does not exist: no generated delegate, no `__getattr__`, no mixin.
3. **A module keeps its logger** (`log = logging.getLogger(__name__)`) in the module that logs;
   `test_log_calls.py` (`INJECTED_LOGGER`) already checks `self._log` calls.

### D-2

**Stage 1, the three small modules.** Three independent moves, one PR, the tasks in parallel on
disjoint files. Estimates are from source ranges; the guard measures.

| Module | Holds (from) | Est. |
|---|---|---|
| `kit_parts.py` (new) | `KitParts` `:91-124`; `wrapped_stores` (was `_wrapped_stores` `:127`), `body_limits` (`:137`), `context_url` (`:144`) | 85 |
| `kit_wiring.py` (face) | `wire` `:150-308`, and its imports | 235 |
| `problem_kinds.py` (new) | `_ROWS` `:44`, `_kind`, the nineteen constants `INVALID_TOKEN` … `PREFIX_TAKEN` `:78-96`, `KINDS` `:98`, `ERROR_KINDS` `:101`, `kind_of` `:169`, `status_kind` `:267`, and `_OF_THE_FRAMEWORK` (`:152`, read only by `status_kind`, `:269`) | 150 |
| `problems.py` (face) | `WWW_AUTHENTICATE`, `BEARER`, `PROBLEMS_PATH`; `_EXPLAINED` (`:157`, read by `problem_for`, `:180`) and `_REFUSAL_STATUSES` (`:150`, read by `refusal_problem`, `:309`), which stay; `problem_for`, `in_use_problem`, `prefix_problem`, `structured_problem`, `problem_response`, `validation_detail`, `refusal_response`, `refusal_problem`, `problem_of`, `marked`, `install_problem_handlers` | 285 |
| `documents.py` (face) | its delegates cut to their first sentence, text checked on `DocumentScope`, `DocumentClasses`, `PlainBodies`, `PartSettler`, `Renderer`, `BodyParser` | 230 |

Orders: `kit_wiring > kit_parts`; `problems > problem_kinds`. The constants of `problem_kinds` are
read by 11 files, 59 uses, most as `problems.NOT_FOUND` (`aggregate_openapi.py` 15,
`tenant_openapi.py` 14, `file_openapi.py` 9 and others): each use changes its qualifier or import,
with no re-export (DEC-3), a mechanical edit that task 1.2 counts. `problems.py` imports the
constants it uses. Fallbacks: `problems.py` over 300 after the move moves `install_problem_handlers`
and `marked` to `problem_handlers.py` (about 60); the re-read of D-8 settles the estimates.

### D-3

**Stage 2, `Aggregates`.** The face keeps `__init__`, `iri_of`, `read`, `create`, `replace`, `remove`
and a `write_all` delegate with their docstrings (the public text); the private helpers go to four
parts, each a class built with what it uses:

| Module | Holds (from) | Est. |
|---|---|---|
| `stored_classes.py` | `StoredClasses(documents)`: `require_class` (`_require_class` `:81`), `replace_class` (`_replace_class` `:90`), `replacement` (`_replacement` `:453`), `require_own_parts` (`_require_own_parts` `:472`) | 75 |
| `write_transforms.py` | `WriteTransforms(documents, transformers, require_class)`: `transforms` (`:105`), `transformed` (`_transformed` `:109`), `_plain` (`:153`), `_stored_model` (`:170`) | 120 |
| `written_triples.py` | `WrittenTriples(documents)`: `triples` (`_triples` `:478`), `replace_triples` (`_replace_triples` `:495`), `_completed` (`:523`), `_validated` (after it), `require_no_parts` (`_require_no_parts` `:448`) | 115 |
| `write_planning.py` | `Planned` (`_Planned` `:45`, public in its new module; the `HAND_WRITTEN` pin of `test_model_guard.py:139` changes with it), `WritePlanning(documents, tenancy, stored_classes, transforms, triples, new_iri)`: the `write_all` body (`:320`), `plan` (`_plan` `:371`), `_planning_read` (`:408`), `_apply` (`:420`) | 190 |
| `aggregates.py` (face) | `__init__`, `iri_of`, `read`, `create`, `replace`, `remove` (`:182-319`, about 140 lines) and the `write_all` delegate; `_new_iri` (`:443`) stays; `transforms` stays a public delegate (only `Aggregates` calls it today; no public member is removed) | 250 |

Order: `aggregates > write_planning > write_transforms | written_triples > stored_classes`.
`write_planning` receives the other three as objects and `new_iri` as a callable (D-1). The face
passes `self._tenancy.tenant_session` through `write_all` as before. Fallback: `write_planning.py`
over 300 splits `_apply` and `_Planned` into `write_steps.py`. The 59 lines `fine-grained-access`
added (`_replace_triples`, `_completed`, `_validated`) move whole.

### D-4

**Stage 3, `Session`.** Moves: `open_session` (`:617-685`, its 22-line docstring kept whole: it is the
consumer's entry point) to `session_open.py` (new, about 95 with imports). Then the first-sentence
trim of the delegates (`:174-576`), D-1.1 checking each against `SessionParts`, `KeyReads`,
`Outbox`, `LoadedGraphs`. Measured with the first-sentence cut of
[evidence/measurement.md](evidence/measurement.md): 698, less the 69 lines of
`open_session`, less about 259 of trim, leaves about 370. Then the outbox break (DEC-9, D-9):
`Session.outbox` is a public `Outbox`, built in `__init__` (a property of about 4 lines), and the
eight outbox delegates go (about 6 lines each trimmed, `history` included): **about 325, not 300**.
The break does not reach the guard alone; `session.py` stays listed at its measured count (DEC-12).
`rdf_persistence/__init__.py`'s `_LAZY_MODULES` and `public-surface.json` change the module of
`open_session` and nothing else. `Session` and its constructor stay in `session.py`. The
`session-parts` contract of `.importlinter` (`:392`) names the face as the edge parts do not
import; `session_open` is above the face, and the layers chain of `.importlinter` (`:346-385`) names
`session` and gets a row for the new module. The importers of `open_session` that change their
import line are `tenant_sessions.py`, `schema_sessions.py`, `testkit/fakes.py` and the tests that
import it from `session`.

**The break's callers** (grep of the eight names, 29 files and 88 hits at planning; the lead
re-greps at the stage start): the library's `relay.py`, `kit_events.py`, `collaboration.py`,
`events/services/event_stream.py` (its `Reader` protocol requires `relayed_since`; it takes the
outbox), `api/entrypoints/sse.py` (the real `Session` reaches the `Reader`),
`provenance/services/activity_reads.py` (`activities`); the tests and testkit that call them
(`tests/relay_helpers.py`, `tests/feature/test_testkit_faults.py`,
`tests/perf/store/test_profile_events.py`; the grep's file list is the done-when of task 3.6); the docs `howto/access.adoc`,
`howto/event-driven.adoc`, `howto/iri-policy.adoc`, `howto/serve-collaboration-routes.adoc`,
`howto/test.adoc`, `architecture/access-control.adoc`, and the docstrings of `messagebus.py` and
`provenance.py`. A fake that satisfies `Reader` structurally passes the suite whatever the real
`Session` does, so task 3.5 switches the callers while the delegates still exist, and task 3.7
removes them with a test that fails if the real `Session` still has one.

### D-5

**Stage 4, `ServiceKit`.** Nothing moves out of `kit.py` but docstring text: the delegates
(`:224-652`) are cut to their first sentence, checked against `KitEvents`, `KitAccess`, `KitTenants`,
`KitFiles`, `KitLookup`, `KitWrites`, `KitCollaboration`, `CallerSessions`; the constructor's
docstring stays. The face measures about 443 (the floor). The `api` contract of `.importlinter`
(`:724-745`) already orders the parts under the face.

### D-6

**The structure pins** each stage edits for its modules (`split-the-themes` D-10 lists them):
`test_module_size.py` (`CEILINGS`), `tests/unit/layout_table.py` (a `created=` row per new module,
else "has no row in LAYOUT"), `test_lazy_exports.py` (`HEAVY`), `test_model_guard.py`
(`HAND_WRITTEN`), `tests/fixtures/public-surface.json` (the module row of `open_session`),
`.importlinter` (a contract per face: the parts do not import it) and the importers' import lines.

### D-7

**The face tests.** Each stage's first task records, before the move, the public members of its
faces with `face_of` (`tests/face_helpers.py`) and checks them after. `Session` and `ServiceKit`
extend `test_session_face.py` and `test_api_faces.py`; `Aggregates`, `Documents`, the problems
module and `kit_wiring.wire` get a case in a new `tests/unit/api/test_oversized_faces.py`
(one module, one table). A face test fails on a changed or missing member, and on a moved name still
in a face's `__all__`.

### D-8

**Drift.** Every stage's first task re-reads its rows on the stage's day: each symbol, line range,
importer and size. A row whose symbol is gone, added or past its estimate by more than 40 lines, or
a file a merged change edited, goes back to the planner: re-plan the row and re-gate it before the
brief. A face over 300 after its fallbacks stops the task (D-1.2) and goes to the lead, who asks
the owner; `kit.py` is the one the owner already chose to keep (D-9).

### D-9

**The owner's two answers** (2026-12-22).

| Stage | Answer | What the PLAN does |
|---|---|---|
| 3 `Session` | DEC-9, break | `Session.outbox` is the public `Outbox` part, built in `__init__`; the eight delegates go (`history` included, DEC-9); callers change (`relay.py`, `kit_events.py`, `collaboration.py`, the tests, `howto/access.adoc`); the break is its own `feat!` PR after the stage's move PR, with a CHANGELOG migration note, as `Tenancy`'s. The face lands at about 325 (D-4): `CEILINGS` keeps `session.py` at the measured count, the reason beside it (OQ-4 default A; B re-plans task 3.7) |
| 4 `ServiceKit` | DEC-10, no break | `CEILINGS` keeps `kit.py` at its measured count, with the reason beside it; a later EPIC owns the group-wide break |

## Invariants

None: this EPIC adds no stored fact and changes no write path; DEC-3 holds every behaviour in
place, so the facts that must stay true are the ones the specs already state (`rp-aggregate-store`,
the atomic write; `rp-problem-details`, the answer's type, title and status; `rp-package-boundaries`,
a face keeps its members), cited and not restated. What proves a move changed nothing is
D-7's face tests, the unchanged suites each task names (`test_write_all.py`,
`test_write_round_trips.py`, `test_aggregates_completed.py`, `test_session_transaction.py`,
`test_session_loaded_graphs.py`, `test_pending_mark.py`, `test_problems.py`, `test_problem_of.py`),
green before and after the stage, and the call-order test of task 2.1.

## Error matrix

| Situation | Found by | What happens | Row |
|---|---|---|---|
| A stage's face measures over 300 after its fallbacks | `test_module_size.py` | the task stops; the lead asks the owner (but `kit.py`, kept by DEC-10, and `session.py`, kept by OQ-4's default) | D-1.2, D-9 |
| A moved name still imported from the old path | the suite (`ImportError`) | the importer is fixed in the same task | DEC-3 |
| A trimmed docstring's sentence is on no part | the task's accept line (D-1.1 check) | the sentence is added to the part | D-1.1 |
| `public-faces` edits `kit.py` or `api/__init__.py` between planning and a stage | the D-8 re-read at the stage start | a row moved by more than 40 lines goes back to the planner | RISK-2 |
| A caller of an outbox delegate is missed by the break | the suite (`AttributeError`) and `make typecheck` | the caller is fixed in the same task | RISK-5 |
| `make check-architecture` fails: a part imports its face | `make check-architecture` | the part takes a callable (D-1) | D-1 |
| A test patches a moved name at its old module path | the suite (`AttributeError` on `patch`) | the patch target changes in the same task | RISK-4 |

## Anti-patterns

- **Generated delegates** (`delegated("_reads", "find")`, a `__getattr__`): the type checker and the
  reference lose the signature. Rejected in DEC-5.
- **A mixin per concern** to carry a face's methods: inheritance used as a file splitter
  (`split-the-themes` DEC-15).
- **A re-export at the old path** to spare the importers: DEC-3, the CHANGELOG lists them instead.
- **Raising a ceiling** in the same diff as a split: the guard's own message offers it, and the
  rule here is that a split lowers it.

## Risks

- **RISK-1 A change lands on `session.py` or `kit.py` between planning and its stage.** `model-extension`
  did (it is archived, and this PLAN's counts include it). Possible again; costly (every line
  moves). Mitigate: D-8's re-read at each stage start; a file edited by a merged change goes back
  to the planner.
- **RISK-2 `public-faces` edits `kit.py`, `kit_arguments.py` or `api/__init__.py`.** Possible; cheap.
  Mitigate: the second to land rebases; D-8 re-reads the rows (error matrix).
- **RISK-3 A trim loses an exception sentence** the API reference printed from the face. Possible;
  moderate. Mitigate: D-1.1, and the regenerated `python-api.adoc` diffs only where a first
  sentence changed.
- **RISK-4 A move changes a patch target** (`patch("…problems.kind_of")`). Likely in tests that patch
  by module path; cheap. Mitigate: DEC-3 allows a test to change a patch target; the stage's first
  task greps for `patch(` and `monkeypatch.setattr` on the moved names.
- **RISK-5 The outbox break (DEC-9) breaks the first consumer's calls** to the eight delegates, if
  it makes any. Likely low (they serve the relay and the bus, and `howto/access.adoc`); moderate if
  it does. Mitigate: the break is a `feat!` PR of its own after the stage's move PR, with a CHANGELOG
  migration note (old call → `session.outbox.<name>`); the consumer's repository is not read from
  here, so the note is the mitigation, and the consumer's change names this change id (D-12).

## Tests and lanes

None is moved, renamed or removed. Edited only as DEC-3 allows; each runs in its lane as today:
`tests/unit/**` unit, `tests/feature/**` feature, `tests/integration/**` in `make test-containers`
(not needed here: no adapter or store call moves), `tests/generator/**` the generator lane. New:
`tests/unit/api/test_oversized_faces.py` (unit) and two extended face tests (unit).
