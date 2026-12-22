> Derives from: EPIC `oversized-modules` (proposal.md); `split-the-themes` D-1 (the split rule) and its
> DEC-4, DEC-7, DEC-15. Decisions DEC-1 to DEC-11 are the EPIC's
> ([proposal.md#key-decisions](proposal.md#key-decisions)); D-1 to D-9 below are the PLAN's. Clarity
> gate: [evidence/clarity-gate.md](evidence/clarity-gate.md). No open question: the owner answered
> on 2026-12-22 (DEC-9 `Session` breaks, DEC-10 `ServiceKit` stays listed, DEC-11 MEDIUM).

## Context

Read on `origin/develop` at `14f0666a7` (2026-12-21). `floor` is what the module measures with every
docstring cut to its first line (`temp/est.py`, an `ast` count of the lines each multi-line docstring
holds beyond its first); it is the least a docstring trim alone can reach.

| Module | Lines | Floor | What it is today |
|---|---|---|---|
| `persistence/services/session.py` | 685 | 392 | `Session`: 40 public delegates to `SessionParts`, `KeyReads`, `Outbox`; `open_session` (69 lines); a 20-keyword constructor |
| `api/entrypoints/kit.py` | 658 | 443 | `ServiceKit`: about 35 public delegates to `KitEvents`, `KitAccess`, `KitTenants`, `KitFiles`, `KitLookup`, `KitWrites`, `KitCollaboration`, `CallerSessions`; a 135-line constructor |
| `api/services/aggregates.py` | 563 | 455 | `Aggregates`: seven public methods and eleven private helpers of four responsibilities |
| `api/entrypoints/problems.py` | 408 | 376 | the kinds table and its constants (`:43-175`), the builders and the handlers (`:178-408`) |
| `api/services/documents.py` | 315 | 197 | `Documents`: a face over six parts already; 118 lines of delegate docstring |
| `api/entrypoints/kit_wiring.py` | 308 | 304 | `KitParts` (`:91-124`), three helpers (`:127-147`), `wire` (`:150-308`) |
| `api/entrypoints/service.py` | 301 | 147 | `install_service` (a 154-line docstring) and `require_same_principals` (`:293-301`) |

- Importers of the moved names are found by `ast-grep` and Grep on the stage's day (D-8). Known: the
  one importer of `require_same_principals` is `api/entrypoints/mcp_server.py:20`; `open_session`
  has 60 files that mention it, the root name and its lazy-module row among them
  (`rdf_persistence/__init__.py`, `tests/fixtures/public-surface.json`).
- `Session` is constructed directly by about 20 tests (`Session(store, database=..., ...)`): its
  constructor is public, and no stage changes it.
- `Documents`, `Session` and `ServiceKit` are faces already (`split-the-session` B4,
  `split-the-api-kit` B6): this EPIC does not make them; it takes out what still makes them long.
- None of the seven modules is an input of an `rp-manifest.json` (`library_interface.READING` lists
  `schema.py`, `schema_structure.py`, `vocabulary.py`, `artifacts.py`, `sparql.py`, `layout.py`,
  `list_parameters.py`): no stage runs `make generate`.
- `tests/unit/persistence/test_session_face.py` and `tests/unit/api/test_api_faces.py` pin faces
  today; `tests/face_helpers.py` (`face_of`) exists from `split-the-themes` stage 1.

## Goals / Non-Goals

**Goals:** `problems`, `kit_wiring`, `service`, `documents` and `aggregates` at or under 300 lines
and out of `CEILINGS`; `session` at or under 300 by the outbox break (DEC-9); `kit` as short as a
non-breaking trim makes it, listed at that count (DEC-10); each stage green on its own.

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

**Stage 1, the four small modules.** Four independent moves, one PR, the tasks in parallel on
disjoint files. Estimates are from source ranges; the guard measures.

| Module | Holds (from) | Est. |
|---|---|---|
| `kit_parts.py` (new) | `KitParts` `:91-124`; `wrapped_stores` (was `_wrapped_stores` `:127`), `body_limits` (`:137`), `context_url` (`:144`) | 85 |
| `kit_wiring.py` (face) | `wire` `:150-308`, and its imports | 235 |
| `problem_kinds.py` (new) | `_ROWS` `:44`, `_kind`, the nineteen constants `INVALID_TOKEN` … `PREFIX_TAKEN` `:78-96`, `KINDS` `:98`, `ERROR_KINDS` `:101`, `kind_of` `:169`, `status_kind` `:267`, and the sets only those two read (`_OF_THE_FRAMEWORK`, `_EXPLAINED`, `_REFUSAL_STATUSES` `:150-166`, if the re-read confirms) | 165 |
| `problems.py` (face) | `WWW_AUTHENTICATE`, `BEARER`, `PROBLEMS_PATH`; `problem_for`, `in_use_problem`, `prefix_problem`, `structured_problem`, `problem_response`, `validation_detail`, `refusal_response`, `refusal_problem`, `problem_of`, `marked`, `install_problem_handlers` | 270 |
| `documents.py` (face) | its delegates cut to their first sentence, text checked on `DocumentScope`, `DocumentClasses`, `PlainBodies`, `PartSettler`, `Renderer`, `BodyParser` | 230 |
| `service_startup.py` | gains `require_same_principals` (`service.py:293-301`) and its `InvalidIri` import | 75 |
| `service.py` (face) | `install_service`; `__all__` loses `require_same_principals` | 290 |

Orders: `kit_wiring > kit_parts`; `problems > problem_kinds`; `mcp_server > service_startup`;
`service > service_startup`. The constants of `problem_kinds` are imported by about 14 files, each
one import line; `problems.py` imports the ones it uses. Fallbacks: `problems.py` over 300 after the
move moves `install_problem_handlers` and `marked` to `problem_handlers.py` (about 60); `service.py`
at 301 after the move cannot happen, since the move takes 10 lines.

### D-3

**Stage 2, `Aggregates`.** The face keeps `__init__`, `iri_of`, `read`, `create`, `replace`, `remove`
and a `write_all` delegate with their docstrings (the public text); the private helpers go to four
parts, each a class built with what it uses:

| Module | Holds (from) | Est. |
|---|---|---|
| `stored_classes.py` | `StoredClasses(documents)`: `require_class` (`_require_class` `:81`), `replace_class` (`:90`), `replacement` (`:466`), `require_own_parts` (`:485`) | 75 |
| `write_transforms.py` | `WriteTransforms(documents, transformers, require_class)`: `transforms` (`:105`), `transformed` (`:109`), `_plain` (`:155`), `_stored_model` (`:172`) | 120 |
| `written_triples.py` | `WrittenTriples(documents)`: `triples` (`:491`), `replace_triples` (`:508`), `_completed` (`:538`), `_validated` (`:550`), `require_no_parts` (`:461`) | 115 |
| `write_planning.py` | `Planned` (`:45`), `WritePlanning(documents, tenancy, stored_classes, transforms, triples, new_iri)`: `write_all` body (`:330`), `plan` (`:381`), `_planning_read` (`:421`), `_apply` (`:433`) | 190 |
| `aggregates.py` (face) | the rest; `_new_iri` (`:456`) stays; `transforms` stays a public delegate (only `Aggregates` calls it today; no public member is removed) | 200 |

Order: `aggregates > write_planning > write_transforms | written_triples > stored_classes`.
`write_planning` receives the other three as objects and `new_iri` as a callable (D-1). The face
passes `self._tenancy.tenant_session` through `write_all` as before. Fallback: `write_planning.py`
over 300 splits `_apply` and `_Planned` into `write_steps.py`. The 59 lines `fine-grained-access`
added (`_replace_triples`, `_completed`, `_validated`) move whole.

### D-4

**Stage 3, `Session`.** Moves: `open_session` (`:617-685`, its 22-line docstring kept whole: it is the
consumer's entry point) to `session_open.py` (new, about 95 with imports). Then the first-sentence
trim of the delegates (`:174-576`), D-1.1 checking each against `SessionParts`, `KeyReads`,
`Outbox`, `LoadedGraphs`. The face measures about 340 (floor 392 less about 50). Then the outbox
break (DEC-9, D-9): `Session.outbox` is a public `Outbox`, built in `__init__`, and the seven
outbox delegates go (about 50 lines): about 290.
`rdf_persistence/__init__.py`'s `_LAZY_MODULES` and `public-surface.json` change the module of
`open_session` and nothing else. `Session` and its constructor stay in `session.py`. The
`session-parts` contract of `.importlinter` (`:392`) names the face as the edge parts do not
import; `session_open` is above the face.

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
module, `kit_wiring.wire` and `install_service` get a case in a new `tests/unit/api/test_oversized_faces.py`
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
| 3 `Session` | DEC-9, break | `Session.outbox` is the public `Outbox` part, built in `__init__`; the seven delegates go; callers change (`relay.py`, `kit_events.py`, the tests, `howto/access.adoc`); the break is its own `feat!` PR after the stage's move PR, with a CHANGELOG migration note, as `Tenancy`'s. `CEILINGS` loses `session.py` in that PR |
| 4 `ServiceKit` | DEC-10, no break | `CEILINGS` keeps `kit.py` at its measured count, with the reason beside it; a later EPIC owns the group-wide break |

## Invariants

*Proposed by the planner, not confirmed by the owner.* The EPIC writes no data; the rows are the
behaviours a move must keep, and each path is the call that reaches the moved code.

| Id | Invariant | Example | Write paths that can break it | Test |
|---|---|---|---|---|
| INV-1 | A face keeps every public member's name, kind and parameters | holds: `Session.find(cls, **equals)` after the move; breaks: `find` loses `**equals` | create: none; update: none; replace: none; delete: none; bulk or import: none; internal: none (a face changes by an edit of its source, not by a write) | the face test of D-7, one table row per face |
| INV-2 | A write through the moved code is all or nothing, guarded in the same order | holds: a stale `replace` raises `Conflict` before `require_references`; breaks: the planning pass runs the transform after the guard | create: `Aggregates.create`; update and replace: `Aggregates.replace`; delete: `Aggregates.remove`; bulk or import: `Aggregates.write_all`, `Session.load_graph`; internal: `Session.mark_relayed` | the unchanged suite, by name: `test_write_all.py`, `test_write_round_trips.py`, `test_aggregates_completed.py`, `test_session_transaction.py`, `test_session_loaded_graphs.py`, `test_pending_mark.py`, each green before and after the stage |
| INV-3 | A problem answer is the same bytes: type, title, status, detail, headers | holds: a missing aggregate answers `404 not-found` with no detail; breaks: `NOT_FOUND` imported from a module that builds `409` | none of the six: the problems module answers, it does not write | the unchanged suite, by name: `tests/unit/api/test_problems.py` and `test_problem_of.py`, the feature tests that assert a problem, and a table of the 19 kinds' slug, title and status (task 1.2) |

## Error matrix

| Situation | What happens | Row |
|---|---|---|
| A stage's face measures over 300 after its fallbacks | the task stops; the lead asks the owner (but `kit.py`, kept by DEC-10) | D-1.2, D-9 |
| A moved name still imported from the old path | `ImportError` in the suite; the importer is fixed in the same task | DEC-3 |
| A trimmed docstring's sentence is on no part | the task's accept line fails: the sentence is added to the part | D-1.1 |
| `public-faces` landed first and `service.py` is at or under 300 | task 1.4 drops; its `CEILINGS` entry is already gone | RISK-2 |
| `model-extension` still holds `session.py` or `kit.py` | the stage does not start (Starts after) | RISK-1 |
| `make check-architecture` fails: a part imports its face | the part takes a callable (D-1) | D-1 |

## Anti-patterns

- **Generated delegates** (`delegated("_reads", "find")`, a `__getattr__`): the type checker and the
  reference lose the signature. Rejected in DEC-5.
- **A mixin per concern** to carry a face's methods: inheritance used as a file splitter
  (`split-the-themes` DEC-15).
- **A re-export at the old path** to spare the importers: DEC-3, the CHANGELOG lists them instead.
- **Raising a ceiling** in the same diff as a split: the guard's own message offers it, and the
  rule here is that a split lowers it.

## Risks

- **RISK-1 `model-extension` edits `session.py` and `kit.py` under the split.** Likely if the order
  is ignored; costly (every line moves). Mitigate: Starts after `model-extension` archived; the
  lead checks that before stage 3 and 4 (D-8).
- **RISK-2 `public-faces` edits `service.py` and its imports.** Possible; cheap. Mitigate: the second
  to land rebases; task 1.4 drops if the file is already at or under 300 (error matrix).
- **RISK-3 A trim loses an exception sentence** the API reference printed from the face. Possible;
  moderate. Mitigate: D-1.1, and the regenerated `python-api.adoc` diffs only where a first
  sentence changed.
- **RISK-4 A move changes a patch target** (`patch("…problems.kind_of")`). Likely in tests that patch
  by module path; cheap. Mitigate: DEC-3 allows a test to change a patch target; the stage's first
  task greps for `patch(` and `monkeypatch.setattr` on the moved names.
- **RISK-5 The outbox break (DEC-9) breaks the first consumer's calls** to the seven delegates, if
  it makes any. Likely low (they serve the relay and the bus, and `howto/access.adoc`); moderate if
  it does. Mitigate: the break is a `feat!` PR of its own after the stage's move PR, with a CHANGELOG
  migration note (old call → `session.outbox.<name>`); the consumer's repository is not read from
  here, so the note is the mitigation, and the consumer's change names this change id (D-12).

## Tests and lanes

None is moved, renamed or removed. Edited only as DEC-3 allows; each runs in its lane as today:
`tests/unit/**` unit, `tests/feature/**` feature, `tests/integration/**` in `make test-containers`
(not needed here: no adapter or store call moves), `tests/generator/**` the generator lane. New:
`tests/unit/api/test_oversized_faces.py` (unit) and two extended face tests (unit).
