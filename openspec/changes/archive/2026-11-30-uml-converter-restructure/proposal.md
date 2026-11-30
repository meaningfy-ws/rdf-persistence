# EPIC: uml-converter-restructure

## Appetite

MEDIUM. A behaviour-preserving restructure of the UML converter (`rdf_persistence_generation/uml/`)
in three stages, one PR each: stage 1 moves code into the homes it lacks; stage 2 gives each rule
one owner; stage 3 makes the passes that fill `Context` return what they fill. Golden-thread
parents: issue #343 (the deferred restructure of #229, `converter-hardening` DEC-1), the rest after
`aggregate-composition` DEC-13 and `session-and-converter-structure` DEC-8; the floor of
`session-and-converter-structure` D-17 (the association direction rule in two homes). No consumer
need: no consumer imports the converter's modules, and its output does not change.

## Why

The converter works, and each change to it costs more than it should: one rule is written in two
or three places (package paths and exclusion, the association-class test, the direction rule, the
"no note" rule), `slots.py` mixes five concerns in 783 lines, `convert.py` carries the import-graph
code beside the pipeline, peer passes import helpers from each other, and passes fill `Context` in
an order nothing enforces, so a reordering in `convert()` fails at a distance. Two earlier changes
took the parts of #343 they rewrote anyway; what is left is a separate restructure, planned now
that nothing else open touches `uml/`.

## Solution outline

- **Homes for code that lacks one.** `slots.py` splits into sibling modules by concern; the
  import-graph code leaves `convert.py` for `uml/layout.py`; the helpers peer passes share move to
  `uml/definitions.py`, where the "no note" rule is written once.
- **One owner per rule.** A pure `uml/packages.py` owns the package path, the exclusion test and
  the subtree root, called by the reader and the converter alike; a pure `uml/connectors.py` owns
  the association-class test and the direction rule. `Composed` becomes a generated record;
  `Usage` stays hand-written, with the reason recorded beside it. The repeated scans the code check
  found get indexes.
- **Passes return values.** Each pass that writes `Context` returns what it wrote; `convert.py`
  alone stores it, so the order is the data flow. A test binds it, and an import contract plus a
  unit test state that the passes are pure.
- **Proof.** Characterisation goldens recorded before the first move, the existing goldens and
  generator tests, and `make generate` leaving every generated output as it was.

What the PLAN builds and how it is checked: [`design.md`](design.md), [`tasks.md`](tasks.md).

## Key decisions

Each decision was proposed by the planner on 2026-11-30 and **accepted by the owner** at sign-off
the same day, all as recommended ([`evidence/signoff.md`](evidence/signoff.md)). Evidence is in [`inputs/qa.md`](inputs/qa.md) under the
question named; what of #343 is already done is its first table.

- **DEC-1**: Every open item of #343 is in, except dissolving `Context` (DEC-3). Recorded as done
  and left alone: the boundary geometry (#448), the indexes for ancestors, part ids and connector
  rows (#545), `Context.dependent_on` (#545), the new passes' signatures (#448). *Evidence:* Q1.
  *Rejected:* a SMALL cut to the moves only (it leaves the duplicated rules, the costliest item).
- **DEC-2**: One owner for package paths is one pure module, `uml/packages.py`, that the reader and
  the converter both call; the generated `UmlModel` is unchanged. *Evidence:* Q2. *Rejected:* the
  reader writing `below` and `is_excluded` on `UmlPackage` (a model change, and every hand-built
  `UmlModel` in the tests would have to carry them); leaving it.
- **DEC-3**: Every pass that writes `Context` returns what it wrote; `convert.py` is the only module
  that assigns or mutates a `Context` attribute, bound by a test. Passes keep reading `Context`.
  *Evidence:* Q3. *Rejected:* no pass taking a `Context` at all (LARGE: every signature and test
  helper changes; a no-go here); deferring.
- **DEC-4**: `Composed` becomes a generated record in `rp_generation.yaml`; `Usage` stays
  hand-written, because it holds `linkml_runtime` `SlotDefinition` objects and its `order` is a
  tuple sort key (`session-and-converter-structure` D-14), recorded in its docstring. *Evidence:* Q4. *Rejected:* generating `Usage` (a generated model does not
  sort as a tuple and cannot type a `SlotDefinition`); justifying `Composed` too (it is two plain
  values, which P-0007 says to model).
- **DEC-5**: `slots.py` splits into sibling modules of `uml/`, one per concern; `slots.py` keeps
  reading attributes into usages; no module re-exports another's names. *Evidence:* Q5.
  *Rejected:* a sub-package (a deeper path for no gain in a flat package).
- **DEC-6**: The import-graph code moves to a new `uml/layout.py`. *Evidence:* Q6. *Rejected:*
  `modules.py` (the shared-slot code imports it and the layout imports the shared-slot code: a
  cycle).
- **DEC-7**: `annotation`, `description_of` and a new `has_note` live in `uml/definitions.py`; every
  pass that turns a note into a description or tests for one calls them. *Evidence:* Q7.
- **DEC-8**: "The passes are pure" is two checks: an import-linter contract (the passes import
  neither the reader `qea.py`, the writer `write.py` nor the command `cli.py`) and a unit test (no
  pass imports `sqlite3`, `os`, `pathlib`, `shutil`, `tempfile` or `io`, or calls `open`).
  `toolkit.py`, which loads the metamodel once and is passed in, is outside the pass list.
  *Evidence:* Q7.
- **DEC-9**: Three stages, one PR each, in this order: moves; one owner per rule, `Composed`, the
  indexes; passes return values. *Evidence:* Q1.
- **DEC-10**: Behaviour is proven unchanged by characterisation goldens recorded and committed
  before the first move, the existing goldens and generator tests, and `make generate` changing no
  generated output but the `rp-manifest.json` input lists and DEC-4's model class. *Evidence:* Q8.

## Rabbit-holes

- **The association-class test.** The reader already refuses an association class, so the
  converter's two checks only ever see hand-built models, and they differ: `links.py` also tests
  `sub_type == "Class"`, `aggregates.py` does not. One predicate changes `aggregates.py` only for a
  hand-built model `links.py` already refuses; a characterisation case pins it (`design.md#pd-5`).
- **The exclusion texts.** The reader matches strings (`/{base}/` in `/{path}/`) over the full path;
  the converter matches the full and the below-subtree path. `packages.py` keeps both as they are;
  making them agree is a behaviour change.
- **`make generate` in a shared worktree.** Every module of the generator package is an
  `rp-manifest.json` input: each building task runs in its own worktree and runs `make generate`
  there; the lead brings the commit across.
- **Order of problems and report lines.** `Findings` sorts both on output; a move that writes them
  through another path keeps that sort.

## No-gos

- No behaviour change: no new or changed problem, report line, schema, roles or workflow file;
  the converter's output is byte-identical.
- No pass loses its `Context` parameter; `Context` is not split (DEC-3).
- No change to the generated `UmlModel`, `UmlPackage` or `UmlPackagePath` (DEC-2); the only model
  change is DEC-4's record.
- No change to the reader's or the converter's exclusion semantics, the module names, or how
  shared-slot homes are chosen (`choose_homes`, `shared_edges` move unchanged).
- No re-export shims: callers and tests import from the new homes.
- No change outside `rdf_persistence_generation/uml/`, its tests, `rp_generation.yaml` and its
  generated files, `.importlinter` and the generated manifests.

---

## What Changes

- `uml/slots.py` splits into `multiplicity.py`, `xsd_types.py`, `shapes.py`, `shared_slots.py`,
  `toolkit_slots.py`; `slots.py` keeps the attribute usages.
- New `uml/layout.py`, `uml/definitions.py`, `uml/packages.py`, `uml/connectors.py`.
- `Composed` becomes the generated `UmlBases`; `Usage` keeps its class with its reason recorded.
- Passes that wrote `Context` return records; `convert.py` stores them.
- A new import-linter contract and a purity test for the converter passes.
- Indexes for the repeated scans the code check listed.
- New characterisation goldens of the converter and the reader.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

None: the converter's requirements in `rp-uml-import` hold unchanged.

## Impact

`rdf_persistence_generation/uml/*.py`, `rdf_persistence_generation/model/rp_generation.yaml` and
its generated files, `.importlinter`, `tests/generator/unit/test_uml_*.py`,
`tests/generator/fixtures/uml/characterisation/`, the regenerated `rp-manifest.json` files. No docs page names a converter module. No library code, no
consumer change, no migration.

## Reconciliation with the shape (2026-11-30)

Delivered in three stages: PR #580 (moves), PR #585 (one owner per rule, `UmlBases`, indexes)
and PR #589 (passes return values). What Changes, Capabilities (none) and Impact hold as
delivered, with one addition: Impact also takes `tests/audit/scenario-map.csv` (the rows of the
new tests) and `rp_generation.yaml`'s generated `shapes.ttl`, `context.jsonld` and
`rp_generation.py` (the `UmlBases` shape). There are no spec deltas, and `rp-uml-import` holds
unchanged. Every characterisation golden was recorded before the code it pins moved, and
`make check-generated` was green at each stage close. The text above "What Changes" is left as
shaped. Each row below is a place where the delivery differs from the shape, with its decision in
[design.md](design.md).

| The shape said | What was built | Why | Decision | State |
|---|---|---|---|---|
| Eight characterisation goldens (PD-1) | Ten. Before stage 2, `reader_excluded` and `toolkit_slots` were sharpened and `reader_nested` re-recorded, because it shares their drawing (task 2.0, on unchanged code) | A problem drawing suppresses every schema; the stage-1 review found two goldens too weak for stage 2's moves | D-4, D-7 | built (#580, #585) |
| `slots.py` and `convert.py` move with bodies unchanged | Three functions in stage 1 and two in 2.4 give statements, in order, to private helpers beside them | `make clean-code` refuses a module at Xenon rank B | D-5, D-9 | built (#580, #585) |
| `aggregates._accepted` calls the one association-class predicate (PD-5) | It calls `wrong_direction` only and keeps its own association-class test | The shared predicate removed a `boundary_owned` problem from a golden, a behaviour change (the error-matrix fallback) | D-8 | built (#585) |
| The direction rule in two homes (`session-and-converter-structure` D-17's floor) | One home, `connectors.wrong_direction` | The fallback above still let `_accepted` call it | D-8 | built (#585) |
| Each pass result stored "on the line after the call" (PD-9) | One store per pass in `convert.py`, two of them through small helpers | Xenon and readability of `_build` | D-11 | built (#589) |
| A pass-signature test binds stage 3 | S7 and the goldens bind it; the signature test pins the older passes | The signature test never listed these four passes | D-11 | built (#589) |
| GitNexus `detect_changes` before each stage commit | Run at stage 1 (CRITICAL by moved-symbol count only); skipped at stages 2 and 3 | The re-index could not take the graph DB that the session's GitNexus server held | D-6 | open: #590 |
| Review findings below Critical | Light chores fixed by the lead; the rest listed | The floor (only a Critical is fixed in a stage) | D-7, D-10, D-11 | open: follow-up #590 |
| One owner for package paths (DEC-2) | `qea.py` also takes `PATH_SEPARATOR` from `modules`, so the reader and `packages` share one separator. The constant still lives in `modules.py`, not `packages.py` | Found by the full review (L4+L5 W1); moving the constant is a follow-up | D-11 | built (#589); home of the constant open: #590 |
| Three stages, one PR each (DEC-9) | Three stage PRs, then the archive in its own PR | The close: acceptance demo not offered (no use case changed), no docs owed | `evidence/acceptance.md`, `evidence/docs-owed.md` | built (#591); #343 closed |

**Retrospective (2026-11-30):** one epic session of about 6 h 50 min, with 22 subagents (11 builders,
10 reviewers and checkers, 1 explorer). Each stage took one review round and one fix pass; no
review found a Critical. Counts and caveats are in [`evidence/retrospective.md`](evidence/retrospective.md).
