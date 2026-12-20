<!-- Parents: module-size-and-layers DEC-7, follow-up F3 (#818; archived
     2026-12-05-module-size-and-layers, inputs/follow-ups.md); the archived uml-converter-followups
     and uml-layers-direction (the pattern); issues #629, #695, #698 item 1;
     capabilities rp-package-boundaries, rp-developer-checks, rp-generation.
     Seeds: inputs/seed.md, inputs/code-facts.md. -->

# EPIC: Split the generator's eight oversized modules

> Shaped 2026-12-18 by the shaping lead from the seed of the portfolio review (`../README.md`,
> § The portfolio review) and from #818, #629, #695 and #698. The owner is away and delegated the
> decisions: every DEC is the lead's choice, with its options under "Open questions", and the owner
> may overrule any at the PLAN's sign-off. Planned 2026-12-19: [`design.md`](design.md) and
> [`tasks.md`](tasks.md).

> **Cut 2026-12-19 by owner decision** ("apply the recommended cuts and order changes"): the four
> layers, the `layers` and domain-purity contracts, the placement test and the move of the 36
> modules at or under 300 lines are cut, and so is the feature test split by Rule. The splits of the
> eight oversized modules stay, in two stages. The layer half of #818 stays on #818 (open, commented
> with what remains), the feature test split goes back to #695, and the `uml/models/dump.py` item
> goes back to #629. The change id stays `generator-layers` (no rename).

**Golden-thread parents:** `module-size-and-layers` DEC-7, follow-up **F3** (#818, its split half);
the archived `uml-converter-followups` and `uml-layers-direction`, whose split pattern and
sibling-order contracts this change copies; the follow-ups #695 and #698 (item 1); capabilities
`rp-package-boundaries`, `rp-developer-checks`, `rp-generation`.

**Starts after:** none

**Need served (D-12):** no consumer asks for it. A consumer sees the same generated files and the
same `rp-generate` command. It is touched only if it imports a deep path of
`rdf_persistence_generation` (assumed none: the consumer's repository was not read).

## Appetite

**MEDIUM** (2 stages). Eight modules of 3,900 lines become parts of at most 300 lines, at or beside
their present paths. Boundaries move inside one package; no behaviour and no generated file
changes. Not LARGE any more: the layers and the move of 36 modules are cut, so no module that
breaks no guard moves and the imports of 171 test files stay as they are. Only the tests that
import one of the eight modules change (not counted). Every task that edits generator code edits
a manifest input; the test-only and docs tasks do not.

## Why

`uml/` has a contract per split package and no module over 300 lines. The rest of the generator has
neither (`inputs/code-facts.md`). Eight of its modules are listed in `CEILINGS`, the largest
`extensions/pydantic_split.py` (797 lines, `RpBaseModel`, `RpModule`, `SplitPydanticGenerator` and
eight override tests in one file) and `checks/hard.py` (682, one file for every hard rule). The
guard stops them growing; it does not make them smaller, and the generator is the code every
consumer's build runs. The size guard fails only for these eight, so these are the ones this EPIC
splits. The four layers the first shaping promised are not this EPIC's any more: the facts stay in
`inputs/code-facts.md` ("Where the file work is": `checks/hard.py` and `cli.py` both read files,
run processes or print beside pure rules), and the work stays on #818. `module-size-and-layers`
DEC-7 put this split third and `generator-boundary` (its stated wait) was archived on 2026-12-05.
The floors left by two reviews (#695, #698) sit in the modules the splits edit, so each module is
touched once.

## Solution outline

1. **Eight splits, in two stages** (DEC-1, DEC-4). Each oversized module becomes parts of at most
   300 lines at or beside its present path: a package where the module was. One sibling-order
   contract per split package stays in `.importlinter` (DEC-3). `CEILINGS` loses its generator rows
   by the end of stage 2.

   | Stage | What | Floors that ride with it |
   |---|---|---|
   | 1 The checks and the run | split `checks/hard.py`, `checks/boundary.py`, `steps.py`, `lock.py` | #695 `project_iris.py`, `pipeline.py` options model, `lock_step.py` |
   | 2 The renderers | split `extensions/pydantic_split.py`, `extensions/typescript.py`, `extensions/asciidoc.py`, `components.py`; `CEILINGS` ends empty of generator rows; docs | #698 item 1 (with `typescript.py`) |

   Docs ride with each stage.

2. **Each split follows `split-the-themes` DEC-15** (DEC-6): one concern per part, a part of at
   most 300 lines, a class built with what it uses, no base-class chain used as a file splitter.
   Nothing is re-exported from an old path (DEC-7).
3. **Proof at every stage** (DEC-8). The generated files do not change: in the stage's own
   worktree, `make generate`, then `git diff` shows only `rp-manifest.json` files, and in them
   only `inputs` (every generator module is an input, `manifest._toolkit_files`). The unit and
   feature tests pass with only their imports changed. `make check-all` is green.

The design, the module map and the stage briefs belong to [`design.md`](design.md); the tasks to
[`tasks.md`](tasks.md).

## Key decisions

- **DEC-1 One EPIC, two stages, MEDIUM** (the seed asks for one EPIC; the issue said LARGE, with
  the layers, now cut). Rejected: one EPIC per issue (the splits and the floors edit the same
  files, so each file would be edited twice); LARGE (the layers are cut).
- **DEC-2 Cut 2026-12-19 (owner):** the four layers and the rule that placed a module in one are
  not this EPIC's; they stay on #818.
- **DEC-3 Sibling-order contracts as `uml/` has them.** One sibling-order contract per package a
  split makes (`uml-qea-order` is the pattern), with `exhaustive = true` where the siblings are
  all listed. A split package with no contract fails the existing kind of test
  (`test_uml_package_contracts.py`), extended to the new packages. Cut 2026-12-19 (owner): the
  `layers` contract, the domain-purity contract and the rewrite of the
  `works-without-the-generate-extra` contract; that contract keeps its present sources, and a split
  that changes a path it names edits that path only.
- **DEC-4 The eight oversized modules are split once, in place.** Each stage splits its modules
  and removes them from `CEILINGS` (the size guard's own rule). Cut 2026-12-19 (owner): the
  placement test, its list of modules not yet placed and the move of the 36 other modules.
- **DEC-5 Cut 2026-12-19 (owner):** the #629 item (`uml/models/dump.py` importing `yaml`) was
  justified by the domain contract that is cut; it stays on #629 with the rest of that issue.
- **DEC-6 Splits follow `split-the-themes` DEC-15 (Cosmic Python composition by responsibility).**
  The generator has no face: its importers are internal, so a moved name changes its importers'
  import lines (DEC-7). Where a class (`SplitPydanticGenerator`, `ToolkitTypescriptGenerator`,
  `ToolkitDocGenerator`) is a subclass of a LinkML generator, it stays one class and calls
  functions of its parts; it is not cut into base classes.
- **DEC-7 No shim at an old path** (as `split-the-themes` DEC-4 and `rp-package-boundaries`'
  "the old deep paths do not" survive). Test imports, the `Makefile` line that imports
  `extensions.typescript.react_files`, and the docs change in the stage that splits the module.
  These paths do not move: `rdf_persistence_generation.testkit` and `.testkit.freshness` (public,
  `tests/unit/testkit/test_public_imports.py`), `rdf_persistence_generation.generated`,
  `rdf_persistence_generation.uml`, `rdf_persistence_generation.cli` and `rp-uml2linkml`.
  `rp-generate` stays a command and its script target does not change.
- **DEC-8 Output is proved unchanged by regeneration, not by a new test.** Every stage's builder
  works in its own worktree and runs `make generate` there; the diff of tracked files must be the
  `inputs` entries of `rp-manifest.json` files and nothing else. No byte-comparison test is
  added (YAGNI: `make generate` plus the freshness check already compare every output). The
  generator's own goldens (`tests/generator/unit/golden.py` users) stay unedited.
- **DEC-9 #695: take what touches a module of this EPIC; cut the rest.** In: `project_iris.py`
  (`Entry` as a `NamedTuple`, `where()` with `ids.get`, the shared namespace constant: the
  constant is one of two literals, the other in `uml/services/schemas.py`), the `pipeline.py`
  options model (it removes both `noqa: PLR0913`; the file has 17 lines to spare) and
  `lock_step.py`, all in stage 1. Done already, so out: the dotted-name test
  (`schema_reading.is_dotted_name`). Out: `element_iri()` (a library module `schema.py`, owned by
  `split-the-themes` DEC-2, stage 3); the test nits that touch no listed module; the owner's call
  on duplicate proofs (not ours to decide). Cut 2026-12-19 (owner): the feature test split by Rule
  goes back to #695.
- **DEC-10 #698 item 1: pass the folder at construction.** `ToolkitTypescriptGenerator` takes
  `source_folder` as an argument; `written` can then never find it missing. Rejected: a clear error
  on a missing field (keeps the failure state it was meant to report).
- **DEC-11 One spec delta, in `rp-package-boundaries`.** One requirement: "A split of the generator
  leaves its generated files unchanged" (`specs/rp-package-boundaries/spec.md`). The two layer
  requirements are cut. `rp-developer-checks`' "A module holds at most 300 lines" already says the
  list empties; no change. `rp-generation` is unchanged: no generated output changes.
- **DEC-12 Starts after none; it rebases.** `client-for-servers` (PLAN written, 0 of 10) and the
  fix session for #1046 and #1058 edit `extensions/typescript.py` and its templates;
  `react-layer-follow-ups` edits the templates. Two EPICs that edit the same files both start; the
  second to land rebases, and this one says so. `client-for-servers` also edits `steps.py`
  (`_client_folder`, `_write_typescript`), which stage 1 splits, so this EPIC may rebase on it in
  both stages: `steps.py` in stage 1, `extensions/typescript.py` in stage 2. See Q-2.
- **DEC-13 A split module becomes a package of the same dotted path** (planner's choice, open to
  the owner's overrule). `checks/hard.py` becomes `checks/hard/`, and so on; its `__init__.py`
  holds the old module docstring and nothing else. An importer imports each name from the part
  that defines it. A name a sibling part imports loses its leading underscore; nothing else is
  renamed. Rejected: parts beside the module under new names (two paths for one concern).
- **DEC-14 What counts towards a task's three files** (planner's choice, open to the owner's
  overrule). A new package counts as one file. An edit that only changes where a moved name is
  found (an import line, a module qualifier such as `steps.HARD_STEP`, a `monkeypatch` target,
  the `Makefile` import) is not counted, as the Appetite says of test imports.
- **DEC-15 `uml/services/tags.py` follows the split of `checks/hard.py` in its import line only**
  (planner's choice, open to the owner's overrule). It imports `ALLOWED_ANNOTATIONS`,
  `PATTERNED_ANNOTATIONS` and `pattern_of` from `checks.hard`; with no re-export (DEC-7) the line
  must change. The no-go on `uml/` holds for everything else in it.
- **DEC-16 The floors use hand-written values, as the generator does** (planner's choice, open to
  the owner's overrule). The options of `pipeline.py` and `project_iris.Entry` are a frozen
  dataclass and a `NamedTuple`, as `pipeline.Run` and `Step` are. A new LinkML class would change
  `generated/rp_generation.py`, a generated file (No-gos, DEC-8). The kind enum #695 also asks
  for is not taken: DEC-9 does not list it and the kinds are named constants already.
- **DEC-17 The shared LinkML namespace constant of DEC-9 is cut** (planner's choice, open to the
  owner's overrule). Sharing it makes `checks` import from `uml/` (nothing outside `uml/` does
  today) or `uml/` import from `checks` (a change to `uml/`, a no-go). It goes back to #695.

## Rabbit-holes

- **Paths that are relative to a module.** `pydantic_split.py` and `typescript.py` find the
  templates with `Path(__file__)`-relative paths; `manifest.py` finds the generator by its own
  constants. A split module must still resolve them; one test per split renderer (the existing
  renderer tests cover it) is the check.
- **The `works-without-the-generate-extra` contract.** It names modules by path. A split of
  `steps.py` changes a path it names; the stage runs `make check-architecture` before and after and
  compares the chains it checks, so a wrong edit does not hide a `linkml` import chain.
- **Splitting by line count.** A part is a concern, never a slice (DEC-6); a module that does
  not reach one coherent part at 300 lines goes back to the planner.
- **`CEILINGS` hygiene.** `asciidoc.py` is listed at 409 and holds 387. It leaves with its split;
  nothing else in the list is edited.

## No-gos

- No change to any generated file, to any generation rule, error message or exit code of
  `rp-generate`, or to `rp-uml2linkml`; no new check.
- No change to `rdf_persistence/` (the library), to the generator's `testkit/`, `generated/`,
  `model/` or `templates/` contents, or to `uml/`.
- No shim or re-export at an old path (DEC-7); no public path of DEC-7's list moves.
- No four layer folders, no `layers` or domain-purity contract, no placement test, no move of the
  36 modules at or under 300 lines, no move of `cli.py` to `entrypoints/`, no rewrite of the
  `works-without-the-generate-extra` contract: cut 2026-12-19 (owner), they stay on #818 (the issue
  stays open, commented with what remains).
- No `uml/models/dump.py` change: it stays on #629 with all its open items.
- No feature test split by Rule: it goes back to #695.
- No library module of #695 (`element_iri()` in `schema.py`: `split-the-themes`); no #698 item 2
  (`review-floor-sweep-two`).
- The test nits of #695 outside the split modules and the owner's call on duplicate proofs stay on
  their issues; #695 is not closed by this change (its remainder is named).
- No new abstraction, option or plug-in point for the splits; no behaviour "improved" while it
  moves.
- No consumer term in package code, tests or pages (`make check-docs`).

## Open questions (for the owner)

Delegated on 2026-12-18; every answer below is the lead's choice. Overrule at the PLAN's sign-off.

- **Q-1: Cut 2026-12-19 (owner):** where the renderers go among layers fell away with the layers;
  it stays on #818.
- **Q-2: wait for `client-for-servers` (DEC-12).** (a) `Starts after: none`, rebase; (b) start
  after `client-for-servers` is archived; (c) start now but hold stage 2 until its stage 1 merges
  (a stage waiting on a stage, which the method forbids). **Recommended (a):** the client work
  edits `steps.py` (stage 1) and `extensions/typescript.py` (stage 2), so whichever lands second
  rebases, up to once per stage; the conflicts are in moved functions and import lines. (b) would
  hold the bet behind a PLAN with 0 of 10 tasks, with no end date.
- **Q-3: where the floors ride (DEC-1, DEC-4).** (a) with the split of the module they touch
  (stages 1 and 2); (b) one floors stage at the end. **Recommended (a):** the portfolio review's
  rule: each module is touched once. The feature test split is cut, so no floor waits.
- **Q-4: Cut 2026-12-19 (owner):** `cli.py`'s path fell away with the layers; `cli.py` does not
  move.
- **Q-5: how much of #629 (DEC-5).** Changed: none of it is taken; all of #629 stays on its
  issue. The layer item was the only one this EPIC held.
- **Q-6: closing the issues.** (a) comment on #818, #629 and #695 with what is done and what
  remains, close #698 item 1 only; (b) close all four. **Recommended (a):** #818 keeps the layer
  half, #629 and #695 keep open items (No-gos); a change must not claim them. #818 is not closed.

---

## What Changes

- `rdf_persistence_generation/`: eight oversized modules split into parts of at most 300 lines,
  at or beside their present paths (a package where the module was).
- `.importlinter`: one sibling order per new split package; the `works-without-the-generate-extra`
  sources edited only where a split changes a path they name.
- `Makefile`: the `react_files` import path.
- Tests: the imports of the tests that import a split module (not counted); the size guard's
  `CEILINGS` lose eight rows.
- `ToolkitTypescriptGenerator` takes `source_folder` at construction (#698 item 1).
- `project_iris.py`, `pipeline.py` and `lock_step.py` take their #695 floors.
- Docs: `docs/modules/ROOT/pages/` pages that name a split generator module; CHANGELOG (the new
  module paths).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-package-boundaries`: ADDED "A split of the generator leaves its generated files unchanged"
  (a delta in `specs/rp-package-boundaries/`).

## Impact

`rdf_persistence_generation/` (outside `uml/`), `.importlinter`, `Makefile`,
`tests/unit/tooling/test_module_size.py`, `tests/generator/`, `tests/unit/testkit/` where it names a
split module, the docs pages that name one, `CHANGELOG.md`. Every `rp-manifest.json` changes in its
`inputs` at every stage and in nothing else.

**Delivery constraint** (`AGENTS.md`, guards for builders): every task edits a file listed under
`inputs` of an `rp-manifest.json` (the generator package), so until `make generate` runs every
pytest session stops. Each builder works in its own worktree and runs `make generate` there; its
brief says so; only the lead runs `make generate` or `uv sync` in a shared worktree. It should
not run beside the fix session for #1046 and #1058, which edits the same extensions
(DEC-12).
