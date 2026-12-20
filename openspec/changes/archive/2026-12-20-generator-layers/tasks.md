> Derives from: EPIC `generator-layers` (proposal.md), DEC-1 to DEC-17; #818 (split half), #695, #698 item 1. Decisions: D-1 to D-12 ([design.md#decisions](design.md#decisions)). Owner questions: Q-2 open (its reason corrected: a rebase may come in both stages, RISK-2; written under its recommendation (a)); Q-3 and Q-6 as the lead chose; DEC-13 to DEC-17 below.

Appetite MEDIUM: two stages, review set and checker per `epic-delivery` for MEDIUM.

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (each edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). A split task has no new red test of
its own: its red is the size guard and C3 (task 1.1) on the new package before its contract, and
its proof is DEC-8 (design.md, Algorithm).

Guards for builders, word for word from `AGENTS.md`: never run by hand `make test-fast`,
`make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait
for a long command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a
`timeout` around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree;
stop a process by PID only, never `pkill -f` or any kill by pattern. A task that edits a file
listed under `inputs` of an `rp-manifest.json` (the generator package and the library modules in
`rdf_persistence_generation/library_interface.py` `READING`) stops every pytest session until
`make generate` runs: its brief says so, and its builder works in its own worktree and runs
`make generate` there. Here every task but 1.1, 1.2 and the docs tasks edits such a file. Builders
never commit. Commit body `Refs: generator-layers <task> <D-n>`.

**Tests moved or rewritten.** Rewritten: `tests/generator/unit/test_generate_cli.py`
(`without_linkml`; two `generate` calls) and `tests/generator/unit/test_freshness.py` (the
comparison without the extra), in the generator lane (`make test-generator-ci`, nightly
`test-generator`), proving what they proved (design.md, Test strategy). Moved: none. Every other
test edit changes where a name is found (DEC-14) and runs in its lane as before.

## 1. Stage 1: the checks and the run

**Stage start (lead).** Check RISK-3: neither `client-for-servers` stage 1 nor the fix session for
#1046 and #1058 is running. Branch `refactor/generator-layers-1` from `develop`. Re-read each
anchor of design.md's table and the D-2 rows of `checks/hard.py`, `checks/boundary.py`, `steps.py`
and `lock.py` on that commit; a definition the map does not place is drift and goes back to the
planner (RISK-1, RISK-2). `make check-architecture`, keep the report. Once the coordinating session
grants the slot: `make reindex-graph`, GitNexus impact on `hard_problems`, `boundary_problems`,
`STEPS`, `summarise`; HIGH or CRITICAL goes to the owner.

- [x] 1.1 **C3: every split package has a contract** (builder; parallel to 1.2). [D-4](design.md#d-4), DEC-3 · small 40
  - Test first (unit, generator lane) `tests/generator/unit/test_uml_package_contracts.py`: a
    `tmp_path` generator with a package `fresh/` of two modules and no contract is named; with a
    contract it is not; a depth-1 package (`fresh/` beside the root's `__init__.py`) is scanned;
    the root, `checks/`, `extensions/` and everything under `generated/`, `testkit/` and `uml/`
    are never named. `_uncovered` takes the `__init__.py` list; C1 passes its glob, C3 passes
    `rglob("__init__.py")` less the left-out set (D-4). Red: no test covers the generator outside
    `uml/`.
  - Files: `tests/generator/unit/test_uml_package_contracts.py`.
  - Done: the file green, C1 unchanged and green; the real-tree C3 green (no split package yet).

- [x] 1.2 **The without-the-extra fixtures drop the parts of `steps`** (builder; parallel to 1.1). [D-5](design.md#d-5) · small 15
  - Test first: none new; the edit must keep both tests green now and after 1.5.
  - Files: `tests/generator/unit/test_generate_cli.py` (`without_linkml`),
    `tests/generator/unit/test_freshness.py` (the comparison test).
  - Done: both files green; each deletes every `sys.modules` key equal to or under
    `rdf_persistence_generation.steps`.

- [x] 1.3 **Split `checks/hard.py`** (builder, own worktree, the generate guard; after 1.1). [D-1](design.md#d-1), [D-2](design.md#d-2), [D-3](design.md#d-3), [D-6](design.md#d-6), DEC-15
  - Files: new `rdf_persistence_generation/checks/hard/` (`check`, `classes`, `elements`, `keys`,
    `marks`, `annotations`; `hard.py` removed); `.importlinter` (`generator-hard-order`);
    `tests/unit/tooling/test_module_size.py` (row removed).
  - References (DEC-14): `cli.py`, `steps.py`, `uml/services/tags.py`; the tests importing
    `checks.hard` (design.md, Anchors; `git grep "checks.hard\|checks import hard"`).
  - Done: `make generate` diff is `inputs` only; `make check-architecture` keeps every contract
    of the stage-start report plus `generator-hard-order`; touched test files green.

- [x] 1.4 **Split `checks/boundary.py`** (builder, own worktree, the generate guard; after 1.3). [D-1](design.md#d-1), [D-2](design.md#d-2), [D-3](design.md#d-3)
  - Files: new `rdf_persistence_generation/checks/boundary/` (`check`, `references`, `holding`,
    `folders`, `kinds`; `boundary.py` removed); `.importlinter` (`generator-boundary-order`);
    `tests/unit/tooling/test_module_size.py`.
  - References: `checks/hard/` (`technical_classes`), `extensions/asciidoc.py`, `steps.py`;
    `tests/generator/unit/checks.py`, `uml_accept.py` and the boundary tests.
  - Done: `make generate` diff is `inputs` only; `make check-architecture` keeps every contract
    of the stage-start report plus `generator-boundary-order`; touched test files green.

- [x] 1.5 **Split `steps.py`** (builder, own worktree, the generate guard; after 1.2 and 1.4). [D-1](design.md#d-1), [D-2](design.md#d-2), [D-3](design.md#d-3), [D-6](design.md#d-6), [D-7](design.md#d-7)
  - Files: new `rdf_persistence_generation/steps/` (`order`, `lint`, `checks`, `writes`;
    `steps.py` removed); `.importlinter` (`generator-steps-order`, and the ignore line of D-6);
    `tests/unit/tooling/test_module_size.py`.
  - References: `cli.py` (the lazy import reads `order.STEPS`); the 23 test files importing
    `steps` (`steps.HARD_STEP` becomes `order.HARD_STEP`; `_toolkit_folder`, `_typescript_owners`
    from `steps.writes`). The four renderers are still modules here, so `steps/` parts keep
    calling `pydantic_split.render`, `typescript.render`, `components.render`, `asciidoc.render`
    until stage 2 changes them by D-1's render rule. `tests/unit/tooling/test_pre_commit_config.py` keeps its path string
    (a regex input, not an import).
  - Done: `make generate` diff is `inputs` only; `make check-architecture` keeps every contract
    of the stage-start report plus `generator-steps-order`; `test_generate_cli.py` and
    `test_freshness.py` green unchanged since 1.2; `test_lint_exclude.py` green (D-7).

- [x] 1.6 **Split `lock.py`** (builder, own worktree, the generate guard; after 1.1; parallel to 1.3). [D-1](design.md#d-1), [D-2](design.md#d-2), [D-3](design.md#d-3)
  - Files: new `rdf_persistence_generation/lock/` (`draft`, `changes`, `summary`; `lock.py`
    removed); `.importlinter` (`generator-lock-order`); `tests/unit/tooling/test_module_size.py`.
  - Underscore rule (D-1): every name one part imports from a sibling loses its leading
    underscore. On d5188e9dd `changes` imports only `_merged` from `summary` (it becomes
    `merged`), and `draft` imports `described` and `changes`, both public already; any other
    such name the builder finds follows the same rule and is reported.
  - References: `lock_step.py`; `tests/generator/unit/lock_helpers.py`, `test_lock.py`,
    `test_lock_adversarial.py`.
  - Done: `make generate` diff is `inputs` only; `make check-architecture` keeps every contract
    of the stage-start report plus `generator-lock-order`; touched test files green.

- [x] 1.7 **`lock_step.py` floors** (builder, own worktree, the generate guard; after 1.6). [D-10](design.md#d-10), DEC-9 · small 30
  - Test first (unit) `tests/generator/unit/test_lock_step.py`: `_reset_record` on a reset
    returns the accepted change lines and prints nothing (capsys empty). Red: today it returns
    only the record and prints each accepted line. The removal of `_refusals` (its guards move
    into `lock_problems`, D-10) has no red test: behaviour is unchanged, and the existing tests of
    a first lock, a lock of another schema, a left version and a reset stay green.
  - Files: `rdf_persistence_generation/lock_step.py`, `tests/generator/unit/test_lock_step.py`.
  - Done: `test_lock_step.py` and `tests/generator/feature/test_generation_across_targets.py`
    green (the printed lines unchanged); `make generate` diff `inputs` only.

- [x] 1.8 **`project_iris.py` floors** (builder, own worktree, the generate guard; after 1.1). [D-11](design.md#d-11), DEC-9, DEC-16, DEC-17 · small 25
  - Test first (unit) `tests/generator/unit/test_project_iris.py`: an `iri_index` entry of a class
    has `kind == "class"`, `name`, `file`, `slot_range == ""`. Red: a tuple has no `kind`.
  - Files: `rdf_persistence_generation/checks/project_iris.py`,
    `tests/generator/unit/test_project_iris.py`.
  - Done: the file green, every existing message unchanged; `ids.get(file, file)` in `where`
    (no test: `ids` and the entries come from the same schemas).

- [x] 1.9 **`pipeline.py` options** (builder, own worktree, the generate guard; after 1.5). [D-9](design.md#d-9), DEC-9, DEC-16 · small 40
  - Test first (unit) `tests/generator/unit/test_generate_cli.py`: the two `project_checks` calls
    pass `options=RunOptions(project_checks=(project_check,))` and keep their assertions. Red:
    `generate` has no `options`.
  - Files: `rdf_persistence_generation/pipeline.py`, `rdf_persistence_generation/cli.py`,
    `tests/generator/unit/test_generate_cli.py`.
  - Done: no `noqa: PLR0913` in `pipeline.py`; `pipeline.py` at or under 300 lines (RISK-4);
    the file green.

- [x] 1.10 **Docs: generation pages** (builder; after 1.5 and 1.6). DEC-7
  - Files: `docs/modules/ROOT/pages/architecture/generation.adoc` (the hard check, the steps
    list), `docs/modules/ROOT/pages/develop/generator.adoc` (the sample report line, adding a
    step, the check table, adding a rule), `docs/modules/ROOT/pages/develop/index.adoc` (the
    `steps.py` row); `:page-checked:` moved on each.
  - Done: every stage-1 path named is a part that exists; `make check-docs` green (the checker).

- [x] 1.11 **Docs: architecture pages** (builder; after 1.5 and 1.6). DEC-7 · small 4
  - Files: `docs/modules/ROOT/pages/architecture/index.adoc` (the lock row),
    `docs/modules/ROOT/pages/architecture/generate-and-configure.adoc` (`PYTHON_STEP`);
    `:page-checked:` moved on each.
  - Done: `make check-docs` green (the checker).

- [x] 1.12 **Close (lead).** Merge the worktrees in task order; `make generate` once in the stage
  worktree; `git diff develop --stat` of tracked generated files: `rp-manifest.json` only, `inputs`
  only (DEC-8). `make check-architecture` against the stage-start report. `CEILINGS` has no row
  for the four stage-1 modules. CHANGELOG *Unreleased* *Changed*: the new module paths (RISK-5).
  `make reindex-graph`, GitNexus `detect_changes`; `make check-all`; review set and checker; PR
  into `develop`.

## 2. Stage 2: the renderers

**Stage start (lead).** Stage 1 merged, named by its merge commit. Check RISK-3 again. Branch
`refactor/generator-layers-2`. Rebase concerns: `client-for-servers` and the #1046 and #1058 fix
edit `extensions/typescript.py`; re-read the D-2 rows of the four modules on the branch commit; a
definition the map does not place is drift (back to the planner). `make check-architecture`, keep
the report. `make reindex-graph` once granted, GitNexus impact on `SplitPydanticGenerator`,
`ToolkitTypescriptGenerator`, `ToolkitDocGenerator`, `components.render`.

- [x] 2.1 **Split `extensions/pydantic_split.py`** (builder, own worktree, the generate guard). [D-1](design.md#d-1), [D-2](design.md#d-2), [D-3](design.md#d-3), [D-7](design.md#d-7), [D-8](design.md#d-8), DEC-6
  - Files: new `rdf_persistence_generation/extensions/pydantic_split/` (`render`, `generator`,
    `fields`, `overrides`, `modules`, `aliases`; the docstring in `__init__.py`);
    `.importlinter` (`generator-pydantic-split-order`); `tests/unit/tooling/test_module_size.py`.
  - References (D-1 render rule): `steps/` parts call `pydantic_split_render(...)` imported from
    module `pydantic_split.render`; the nine tests that import `render as render_modules` (or
    `render`) change only the path to `pydantic_split.render`; `test_consumer_problem.py`'s seven
    `pydantic_split.render(...)` calls become `pydantic_split_render(...)`. `METAMODEL_DIR`
    patched as the dotted strings of D-8, in module `modules` and module `generator`.
  - Done: `make generate` diff is `inputs` only; `make check-architecture` keeps every contract
    of the stage-start report plus `generator-pydantic-split-order`; touched test files green;
    `test_templates.py` green (D-7).

- [x] 2.2 **Split `extensions/typescript.py`** (builder, own worktree, the generate guard; parallel to 2.1). [D-1](design.md#d-1), [D-2](design.md#d-2), [D-3](design.md#d-3), [D-7](design.md#d-7), [D-8](design.md#d-8)
  - Files: new `rdf_persistence_generation/extensions/typescript/` (`render`, `served`, `owners`,
    `generator`, `files`, `types`); `.importlinter` (`generator-typescript-order`);
    `tests/unit/tooling/test_module_size.py`.
  - References (D-1 render rule): `Makefile` (`react_files` from `extensions.typescript.files`);
    `steps/` parts call `typescript_render(...)` imported from module `typescript.render`; the
    `typescript.render(...)` calls of the tests D-1 lists become `typescript_render(...)`;
    `SERVED_SCHEMAS` patched as `"rdf_persistence_generation.extensions.typescript.served.SERVED_SCHEMAS"`
    (D-8); `_generator` from module `typescript.generator`.
  - Done: `make generate` diff is `inputs` only; `make check-architecture` keeps every contract
    of the stage-start report plus `generator-typescript-order`; touched test files green;
    `rp_react/` unchanged; `test_react_pins.py` green.

- [x] 2.3 **`source_folder` at construction** (builder, own worktree, the generate guard; after 2.2). [D-12](design.md#d-12), DEC-10 · small 15
  - Test first (unit) `tests/generator/unit/test_ext_typescript.py`: building
    `ToolkitTypescriptGenerator(path, importmap=…)` without `source_folder` raises `TypeError`;
    with it, `written` reads that folder. Red: today it builds and `written` fails later.
  - Files: `rdf_persistence_generation/extensions/typescript/` (`generator`),
    `tests/generator/unit/test_ext_typescript.py`.
  - Done: the file green; `make generate` diff `inputs` only.

- [x] 2.4 **Split `extensions/asciidoc.py`** (builder, own worktree, the generate guard; parallel to 2.1). [D-1](design.md#d-1), [D-2](design.md#d-2), [D-3](design.md#d-3), DEC-6
  - Files: new `rdf_persistence_generation/extensions/asciidoc/` (`render`, `generator`, `roles`,
    `text`); `.importlinter` (`generator-asciidoc-order`); `tests/unit/tooling/test_module_size.py`.
  - References (D-1 render rule): `steps/` parts call `asciidoc_render(...)` imported from module
    `asciidoc.render`; `tests/generator/unit/test_ext_asciidoc.py`'s local
    `from … asciidoc import render` changes its path to `asciidoc.render`.
  - Done: `make generate` diff is `inputs` only; `make check-architecture` keeps every contract
    of the stage-start report plus `generator-asciidoc-order`; touched test files green.

- [x] 2.5 **Split `components.py`** (builder, own worktree, the generate guard; after 2.1, 2.2 and 2.4 are merged into the stage branch). [D-1](design.md#d-1), [D-2](design.md#d-2), [D-3](design.md#d-3), [D-8](design.md#d-8)
  - Test first (unit) `tests/unit/tooling/test_module_size.py`: no `CEILINGS` key starts with
    `rdf_persistence_generation/`, marked `@pytest.mark.spec("rp-package-boundaries", "A split of
    the generator leaves its generated files unchanged", "the size guard after the last stage")`.
    Red: `components.py` is still listed.
  - Files: new `rdf_persistence_generation/components/` (`render`, `forms`, `properties`);
    `.importlinter` (`generator-components-order`); `tests/unit/tooling/test_module_size.py`.
  - References (D-1 render rule): `steps/` parts call `components_render(...)` imported from
    module `components.render`; `test_openapi_components.py` imports `render` from module
    `components.render` and `TYPE_SCHEMA` from module `components.properties`;
    `test_components_served.py`'s three `components.render(...)` calls become
    `components_render(...)`, and its patches target
    `"rdf_persistence_generation.components.render.SERVED_SCHEMAS"` (D-8).
  - Done: `make generate` diff is `inputs` only; `make check-architecture` keeps every contract
    of the stage-start report plus `generator-components-order`; touched test files green; the
    new test green.

- [x] 2.6 **Docs: the renderers** (builder; after 2.1 to 2.5). DEC-7 · small 8
  - Files: `docs/modules/ROOT/pages/architecture/generation.adoc` (the extensions table, steps 5b
    and 7b); `:page-checked:` moved.
  - Done: `make check-docs` green (the checker).

- [x] 2.7 **Close (lead).** Merge in task order; `make generate` in the stage worktree, the diff of
  DEC-8; `make check-architecture` against the stage-start report; the size guard green with no
  generator row (spec scenario "the size guard after the last stage"). CHANGELOG *Unreleased*
  *Changed*: the renderer paths, `ToolkitTypescriptGenerator(source_folder=…)`. Scenario-map row
  for "the size guard after the last stage" (`make check-map`); "a split is regenerated" has no
  test by DEC-8, so `make check-map CHANGE=generator-layers` would name it (RISK-6): the lead
  records the DEC-8 diff of both closes in the PR body. `make reindex-graph`, `detect_changes`;
  `make check-all`; review set and checker; PR into `develop`. Comment on #818, #629, #695 with
  what is done and what remains (DEC-17's constant back on #695); close #698 item 1 (Q-6 (a)).

## Todos for the owner (R-0012)

- [ ] DEC-13 to DEC-17: the planner's choices; overrule at the PLAN's sign-off or leave.
