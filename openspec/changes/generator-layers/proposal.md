<!-- Parents: module-size-and-layers DEC-7, follow-up F3 (#818; archived
     2026-12-05-module-size-and-layers, inputs/follow-ups.md); the archived uml-converter-followups
     and uml-layers-direction (the pattern); issues #629, #695, #698 item 1;
     capabilities rp-package-boundaries, rp-developer-checks, rp-generation.
     Seeds: inputs/seed.md, inputs/code-facts.md. -->

# EPIC: Give the generator four layers and split its oversized modules

> Shaped 2026-12-18 by the shaping lead from the seed of the portfolio review (`../README.md`,
> § The portfolio review) and from #818, #629, #695 and #698. The owner is away and delegated the
> decisions: every DEC is the lead's choice, with its options under "Open questions", and the owner
> may overrule any at the PLAN's sign-off. Not planned: the PLAN is derived in its own session.

**Golden-thread parents:** `module-size-and-layers` DEC-7, follow-up **F3** (#818); the archived
`uml-converter-followups` and `uml-layers-direction`, whose four layers and contracts this change
copies; the follow-ups #629, #695 and #698 (item 1); capabilities `rp-package-boundaries`,
`rp-developer-checks`, `rp-generation`.

**Starts after:** none

**Need served (D-12):** no consumer asks for it. A consumer sees the same generated files and the
same `rp-generate` command. It is touched only if it imports a deep path of
`rdf_persistence_generation` (assumed none: the consumer's repository was not read).

## Appetite

**LARGE** (4 stages), the issue's own estimate. Eight modules of 3,900 lines become modules of at
most 300 lines, and 36 more modules move into four layers with an import-linter contract. Boundaries
move inside one package; no behaviour and no generated file changes. Not VERY LARGE: one package,
and the pattern is proved on `uml/`. Not MEDIUM: 44 modules are placed, every task edits a manifest
input, and 171 test files import the package.

## Why

`uml/` has four layers, a contract per split package and no module over 300 lines. The rest of the
generator has none of the three (`inputs/code-facts.md`). Eight of its modules are listed in
`CEILINGS`, the largest `extensions/pydantic_split.py` (797 lines, `RpBaseModel`, `RpModule`,
`SplitPydanticGenerator` and eight override tests in one file) and `checks/hard.py` (682, one file
for every hard rule). The guard stops them growing; it does not make them smaller, and the
generator is the code every consumer's build runs. Nothing says which module may import which:
`checks/hard.py` and `cli.py` both read files, run processes or print beside pure rules.
`module-size-and-layers` DEC-7 put this split third, "the generator with its layers", and
`generator-boundary` (its stated wait) was archived on 2026-12-05. The floors left by two
reviews (#695, #698) sit in the modules the splits edit, so each module is touched once.

## Solution outline

1. **Four layers for the generator outside `uml/`, as `uml/` has them** (DEC-2, DEC-3). Folders
   `entrypoints`, `services`, `adapters`, `domain` under `rdf_persistence_generation/`; a `layers`
   contract `entrypoints > services > adapters > domain` in `.importlinter`; a unit test, like
   `test_every_sub_package_of_uml_is_one_of_the_four_layers`, that fails for a module in none of
   them. `uml/`, `testkit/` and `generated/` stay outside it. DEC-2 is the rule that places a
   module; the PLAN's `design.md` draws the map at symbol level.
2. **Four stages** (DEC-1, DEC-4):

   | Stage | What | Floors that ride with it |
   |---|---|---|
   | 1 Layers | the contract, the placement test, the move of the 36 modules at or under 300 lines, `cli.py` to `entrypoints/`, the `works-without-the-generate-extra` contract rewritten to the new paths. The eight oversized modules stay put, named in the test's list of modules not yet placed | #629 `models/dump.py` (DEC-5) |
   | 2 The checks and the run | split `checks/hard.py`, `checks/boundary.py`, `steps.py`, `lock.py`, each into its layer | #695 `project_iris.py`, `pipeline.py` options model, `lock_step.py` |
   | 3 The renderers | split `extensions/pydantic_split.py`, `extensions/typescript.py`, `extensions/asciidoc.py`, `components.py` | #698 item 1 (with `typescript.py`) |
   | 4 The floors with no module | the feature test split by Rule (#695); the list of modules not yet placed and `CEILINGS` end empty of generator rows; docs | #695 |

3. **Each split follows `split-the-themes` DEC-15** (DEC-6): one concern per part, a part of at
   most 300 lines, a class built with what it uses, no base-class chain used as a file splitter.
   Nothing is re-exported from an old path (DEC-7).
4. **Proof at every stage** (DEC-8). The generated files do not change: in the stage's own
   worktree, `make generate`, then `git diff` shows only `rp-manifest.json` files, and in them
   only `inputs` (every generator module is an input, `manifest._toolkit_files`). The unit and
   feature tests pass with only their imports changed. `make check-all` is green.

The design, the module map and the stage briefs belong to [`design.md`](design.md); the tasks to
[`tasks.md`](tasks.md). Neither exists yet.

## Key decisions

- **DEC-1 One EPIC, four stages, LARGE** (the seed asks for one EPIC; the issue says LARGE).
  Rejected: one EPIC per issue (the splits and the floors edit the same files, so each file would be
  edited twice); VERY LARGE (the generator is one package).
- **DEC-2 A module is placed by what it does, and the placement is by module here, by symbol in the
  PLAN.** Entrypoints parse the command line (`cli.py`). Adapters read or write files, run a
  process or print (`config.py`, `manifest.py`, `schema_cache.py`, `behaviour_files.py`,
  `strays.py`, the file side of `pipeline.py` and `lock_step.py`). Domain holds pure values and
  rules that import no file, process, YAML, TOML or LinkML library (`problems.py`, `exceptions.py`,
  `library_interface.py`, `schema_reading.py` by their imports, assumed: the PLAN reads each).
  Services hold the rest, the checks and the renderers (`checks/`, `extensions/`, `components.py`,
  `steps.py`, `lock.py`). A module that mixes file work with rules is split by that line; this is
  the first cut of the splits, not a new one. Evidence: `inputs/code-facts.md`, "Where the file
  work is". Rejected: the renderers as adapters (see Q-1).
- **DEC-3 Contracts as `uml/` has them.** A `layers` contract for the four folders; a
  `forbidden` contract for the domain's libraries (the generator's counterpart of
  `uml-passes-are-pure`); one sibling-order contract per package a split makes
  (`uml-qea-order` is the pattern), with `exhaustive = true` where the siblings are all listed. A
  split package with no contract fails the existing kind of test
  (`test_uml_package_contracts.py`), extended to the new folders. The `works-without-the-generate-extra`
  contract keeps the same chains at the new paths (a rewritten source list, the same forbidden
  module `linkml`).
- **DEC-4 The eight oversized modules move once, in their split.** Stage 1 places the 36 modules
  at or under 300 lines. The eight stay at their paths, named in a short list the placement test
  allows; each stage removes its modules from that list and from `CEILINGS` (the size guard's
  own rule). Rejected: moving all 44 first (each oversized module would be touched twice).
- **DEC-5 #629: take the layer item, leave the rest.** The guard items are done (`code-facts.md`,
  "#629": six sibling-order contracts, the failing signature test, the `layers` pin, the packaging
  test). Take `uml/models/dump.py` importing `yaml` (L3-W1): it is a layer-purity fault the new
  domain contract would call out, and the fix is a move. The other open items (pass counts,
  `Findings`, `_End`, slot modules, efficiency, docs, scenario map) touch no module this EPIC
  splits and stay on #629. Rejected: all of #629 (a mixed bag in a package that is already
  layered, which the appetite does not hold).
- **DEC-6 Splits follow `split-the-themes` DEC-15 (Cosmic Python composition by responsibility).**
  The generator has no face: its importers are internal, so a moved name changes its importers'
  import lines (DEC-7). Where a class (`SplitPydanticGenerator`, `ToolkitTypescriptGenerator`,
  `ToolkitDocGenerator`) is a subclass of a LinkML generator, it stays one class and calls
  functions of its parts; it is not cut into base classes.
- **DEC-7 No shim at an old path** (as `split-the-themes` DEC-4 and `rp-package-boundaries`'
  "the old deep paths do not" survive). Test imports, the `Makefile` line that imports
  `extensions.typescript.react_files`, `pyproject.toml`'s `rp-generate` script and the docs change
  in the stage that moves the module. These paths do not move: `rdf_persistence_generation.testkit`
  and `.testkit.freshness` (public, `tests/unit/testkit/test_public_imports.py`),
  `rdf_persistence_generation.generated`, `rdf_persistence_generation.uml`, and
  `rp-uml2linkml`. `rp-generate` stays a command; only its target module path moves.
- **DEC-8 Output is proved unchanged by regeneration, not by a new test.** Every stage's builder
  works in its own worktree and runs `make generate` there; the diff of tracked files must be the
  `inputs` entries of `rp-manifest.json` files and nothing else. No byte-comparison test is
  added (YAGNI: `make generate` plus the freshness check already compare every output). The
  generator's own goldens (`tests/generator/unit/golden.py` users) stay unedited.
- **DEC-9 #695: take what touches a module of this EPIC; cut the rest.** In: `project_iris.py`
  (`Entry` as a `NamedTuple`, `where()` with `ids.get`, the shared namespace constant: the
  constant is one of two literals, the other in `uml/services/schemas.py`), the `pipeline.py`
  options model (it removes both `noqa: PLR0913`; the file has 17 lines to spare),
  `lock_step.py`, and the feature test split by Rule (tests only, stage 4). Done already, so out:
  the dotted-name test (`schema_reading.is_dotted_name`). Out: `element_iri()` (a library module
  `schema.py`, owned by `split-the-themes` DEC-2, stage 3); the test nits that touch no listed
  module; the owner's call on duplicate proofs (not ours to decide).
- **DEC-10 #698 item 1: pass the folder at construction.** `ToolkitTypescriptGenerator` takes
  `source_folder` as an argument; `written` can then never find it missing. Rejected: a clear error
  on a missing field (keeps the failure state it was meant to report).
- **DEC-11 One spec delta, in `rp-package-boundaries`.** Three requirements: "The generator's
  modules live in four layers", "Every generator module is placed in a layer" and "A split of the
  generator leaves its generated files unchanged" (`specs/rp-package-boundaries/spec.md`). `rp-developer-checks`' "A module holds at
  most 300 lines" already says the list empties; no change. `rp-generation` is unchanged: no
  generated output changes.
- **DEC-12 Starts after none; it rebases.** `client-for-servers` (PLAN written, 0 of 10) and the
  fix session for #1046 and #1058 edit `extensions/typescript.py` and its templates;
  `react-layer-follow-ups` edits the templates. Two EPICs that edit the same files both start; the
  second to land rebases, and this one says so. Stage 3 is placed after stage 2 so the typescript
  split lands last among the splits, to rebase once. See Q-2.

## Rabbit-holes

- **Paths that are relative to a module.** `pydantic_split.py` and `typescript.py` find the
  templates with `Path(__file__)`-relative paths; `manifest.py` finds the generator by its own
  constants. A moved module must still resolve them; one test per moved renderer (the existing
  renderer tests cover it) is the check.
- **The `works-without-the-generate-extra` contract.** It names modules by path and ignores
  `cli -> steps`. Moving them rewrites the list; a wrong rewrite hides a `linkml` import chain.
  The stage that moves them runs `make check-architecture` before and after and compares the
  chains it checks.
- **Domain purity.** `schema_reading.py` and `problems.py` import generated models and, perhaps,
  LinkML types: whether they are domain or services follows their imports. A module that does not
  fit goes to services, not a loosened contract.
- **Splitting by line count.** A part is a concern, never a slice (DEC-6); a module that does
  not reach one coherent part at 300 lines goes back to the planner.
- **`CEILINGS` hygiene.** `asciidoc.py` is listed at 409 and holds 387. It leaves with its split;
  nothing else in the list is edited.

## No-gos

- No change to any generated file, to any generation rule, error message or exit code of
  `rp-generate`, or to `rp-uml2linkml`; no new check.
- No change to `rdf_persistence/` (the library), to the generator's `testkit/`, `generated/`,
  `model/` or `templates/` contents, or to the four layers of `uml/`, but the one move of DEC-5.
- No shim or re-export at an old path (DEC-7); no public path of DEC-7's list moves.
- No library module of #695 (`element_iri()` in `schema.py`: `split-the-themes`); no #698 item 2
  (`review-floor-sweep-two`).
- The open items of #629 beyond DEC-5, the test nits of #695 outside the split modules, and the
  owner's call on duplicate proofs stay on their issues; the issues are not closed by this change
  (#629, #695 stay open with their remainder named).
- No new abstraction, option or plug-in point for the splits; no behaviour "improved" while it
  moves.
- No consumer term in package code, tests or pages (`make check-docs`).

## Open questions (for the owner)

Delegated on 2026-12-18; every answer below is the lead's choice. Overrule at the PLAN's sign-off.

- **Q-1: where the renderers go (DEC-2).** (a) services: they compute a file's text from a model
  and return it, writing nothing (`render` returns `GeneratedFile`s); (b) adapters: they wrap
  LinkML's generators, an outside library. **Recommended (a):** the converter keeps the same
  line (`uml/services` use `linkml_runtime`); the adapter layer stays the small file edge, and (b)
  would put 4,000 lines in the lowest rung that services alone may call.
- **Q-2: wait for `client-for-servers` (DEC-12).** (a) `Starts after: none`, rebase; (b) start
  after `client-for-servers` is archived; (c) start now but hold stage 3 until its stage 1 merges
  (a stage waiting on a stage, which the method forbids). **Recommended (a):** stages 1 and 2 touch
  no file the client work edits; stage 3 meets its edits last and rebases once; (b) would hold a
  LARGE bet behind a PLAN with 0 of 10 tasks, with no end date.
- **Q-3: where the floors ride (DEC-1, DEC-4).** (a) with the split of the module they touch
  (stages 2 and 3); (b) one floors stage at the end. **Recommended (a):** the portfolio review's
  rule: each module is touched once. Only the floors that touch no split module (the feature test
  split) wait for stage 4.
- **Q-4: `cli.py`'s path (DEC-7).** (a) `entrypoints/cli.py`, the script in `pyproject.toml`
  changes; (b) `cli.py` stays at the root as an entrypoint outside the layers. **Recommended (a):**
  one rule for all 44 modules; users run the command, not the module. Overrule if a consumer
  invokes `python -m rdf_persistence_generation.cli` (not checked).
- **Q-5: how much of #629 (DEC-5).** (a) the layer item only; (b) also the `Findings` and `_End`
  structure items; (c) all open items. **Recommended (a):** the rest touches no module this EPIC
  splits; it fits `review-floor-sweep-two`'s kind of change, which does not take it (its seed
  names it as this EPIC's).
- **Q-6: closing the issues.** (a) comment on #629 and #695
  with what is done and what remains, close #818 and #698 item 1 only; (b) close all four.
  **Recommended (a):** #629 and #695 keep open items (No-gos); a change must not claim them.

---

## What Changes

- `rdf_persistence_generation/`: four layer folders; 44 modules placed in them (`cli.py` in
  `entrypoints/`); eight oversized modules split into parts of at most 300 lines.
- `.importlinter`: a `layers` contract for the four folders; a domain-purity contract; sibling
  orders for the new split packages; the `works-without-the-generate-extra` sources at their new
  paths.
- `pyproject.toml`: the `rp-generate` script's target. `Makefile`: the `react_files` import path.
- Tests: a placement test; imports of 171 test files that import a moved module; the size guard's
  `CEILINGS` lose eight rows; `test_generation_across_targets.py` splits by Rule (#695).
- `ToolkitTypescriptGenerator` takes `source_folder` at construction (#698 item 1).
- `project_iris.py`, `pipeline.py` and `lock_step.py` take their #695 floors; `uml/models/dump.py`
  loses its `yaml` import (#629).
- Docs: `docs/modules/ROOT/pages/` pages that name a moved generator module; CHANGELOG (the new
  module paths; the `rp-generate` script's target).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-package-boundaries`: ADDED "The generator's modules live in four layers", "Every generator
  module is placed in a layer" and "A split of the generator leaves its generated files unchanged"
  (a delta in `specs/rp-package-boundaries/`).

## Impact

`rdf_persistence_generation/` (outside `uml/`, but `uml/models/dump.py`), `.importlinter`,
`pyproject.toml`, `Makefile`, `tests/unit/tooling/test_module_size.py`, `tests/generator/`,
`tests/unit/testkit/` where it names a moved module, the docs pages that name one, `CHANGELOG.md`.
Every `rp-manifest.json` changes in its `inputs` at every stage and in nothing else.

**Delivery constraint** (`AGENTS.md`, guards for builders): every task edits a file listed under
`inputs` of an `rp-manifest.json` (the generator package), so until `make generate` runs every
pytest session stops. Each builder works in its own worktree and runs `make generate` there; its
brief says so; only the lead runs `make generate` or `uv sync` in a shared worktree. It should
not run beside the fix session for #1046 and #1058, which edits the same extensions
(DEC-12).
