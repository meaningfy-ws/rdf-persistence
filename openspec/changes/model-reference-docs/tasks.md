EPIC: model-reference-docs (proposal.md, #481). Decisions: DEC-1 to DEC-12; design.md D-1 to D-9.

> Derives from: `proposal.md`. Appetite MEDIUM, one stage, one PR.
> Review per stage: the appetite's review set (`develop/agents.adoc`).

## 1. The reference fragments, PR 1, branch `feat/model-reference-docs`

- [ ] 1.1 Lead: the model of [D-1](design.md#d-1-the-model-one-key-the-view-models-one-enum) in
  `rdf_persistence_generation/model/rp_generation.yaml`, then `make generate`. Accept:
  `make check-quality`; `rp-generate --help` lists `--docs-out`; the generated
  `rp_generation.py` has the `Doc*` classes, `DocRole` and `ReferenceRole`.
- [ ] 1.2 Move `features/model_reference.feature` of this change to
  `tests/generator/feature/model_reference.feature`; write T1 to T16 and the steps of S1 to S6
  (`design.md#tests`; the unit tests use `DOCS_TARGET`, the toy's `pyproject.toml` is not edited
  here). RED: no `DOCS_STEP`, no `docs` pages in the toy, no `workflow_files`, no `roles_files`.
- [ ] 1.3 Move `ROLES_SUFFIX` and `WORKFLOWS_SUFFIX` to `config.py` with `WORKFLOWS_FOLDER`, the
  converter importing them; `config.workflow_files`, `config.roles_files` and the `docs` inputs in
  `manifest.current_inputs` ([D-4](design.md#d-4-workflows-dec-5),
  [D-9](design.md#d-9-the-roles-table-dec-6), DEC-5, DEC-6, DEC-11); rename the toy's
  `library_roles.yaml` to `library.roles.yaml` with `git mv` and update its six readers
  ([D-8](design.md#d-8-the-step-and-the-toy), DEC-12, RISK-8): `tests/toy.py` (`ROLES`), the
  docstring of `tests/unit/collaboration/assignees_world.py`, and
  `docs/modules/ROOT/pages/user-manual/access.adoc` (two places, the path and the
  `# models/library_roles.yaml` comment), `user-manual/model.adoc`, `howto/discussion.adoc`,
  `howto/application-data.adoc`; then grep `library_roles` in `tests/`, `docs/`, `rdf_persistence*/`,
  `Makefile`, `pyproject.toml` and expect no hit (archived changes under `openspec/changes/archive/`
  keep the old name as history). Accept: T11, T12; the converter's tests and every test that reads
  the toy's roles green unchanged, each run as `uv run pytest <file> -p
  no:rdf_persistence_generation.testkit.freshness` (RISK-7); `make check-architecture` (the
  `works-without-the-generate-extra` contract still holds).
- [ ] 1.4 Rename `schema_structure._all_keys_of` to `unique_keys_of`
  ([D-6](design.md#d-6-keys)). Accept: the existing schema-structure and unique-key tests
  unchanged and green, run with the freshness plugin off as in 1.3 (`schema_structure.py` is a
  generator input, RISK-7); `make lint`; a failing public-surface test goes to the lead
  (`make refresh-surface`).
- [ ] 1.5 `extensions/asciidoc.py`, `templates/asciidoc/module.adoc.jinja`, the two filters, the
  roles table, and `DOCS_STEP` in `steps.py` ([D-2](design.md#d-2-the-writer-extensionsasciidocpy-dec-2),
  [D-3](design.md#d-3-the-aggregate-role-from-the-existing-helpers-dec-4),
  [D-5](design.md#d-5-text-and-escaping-dec-9), [D-7](design.md#d-7-order-and-determinism-dec-10),
  [D-8](design.md#d-8-the-step-and-the-toy), [D-9](design.md#d-9-the-roles-table-dec-6);
  DEC-1 to DEC-10). Accept: T2 to T10, T13 to T16 (T1 waits for 1.6), run as `uv run pytest
  <file> -p no:rdf_persistence_generation.testkit.freshness` until 1.6 regenerates (RISK-7).
- [ ] 1.6 Lead, once 1.3 to 1.5 are in: `docs = "domain/generated/docs"` in
  `tests/fixtures/library/pyproject.toml` (DEC-12), `make generate` (the toy's pages, and every
  manifest's new generator inputs, RISK-5), then the generator lanes; update in place any test
  that lists the toy's generated files exactly (RISK-6); then the builders' task gates
  (`make test-changed check-quality`). Accept: T1, S1 to S6, the existing `generation.feature`
  scenarios and `test_check_reads_no_converter_side_files.py` green unchanged;
  `make check-quality`.
- [ ] 1.7 Docs: `docs/modules/ROOT/pages/user-manual/generate.adoc` (the key table row for `docs`,
  the flag list, a section "Include the reference" with the fragment's shape, the `leveloffset`
  include, one page per target (RISK-2), regenerate after adding a key (RISK-3), where the
  workflow and roles files are found and which fragment holds the roles (DEC-5, DEC-6, RISK-9));
  `docs/modules/ROOT/pages/architecture/generation.adoc` (the key list and the step list gain
  `docs`; the `workflow` annotation row says a `docs` target also reads the workflow files);
  `docs/modules/ROOT/pages/howto/uml-to-linkml.adoc` (where it says what reads the roles and
  workflow files, add that a `docs` target reads both, to document them). Accept:
  `make check-docs`; `openspec validate model-reference-docs --strict`.
- [ ] 1.8 Lead: the stage gate of `docs/modules/ROOT/pages/develop/agents.adoc#_the_gates`
  (`make check-all`; no adapter changed, so no `make test-containers`), the review set, PR into
  `develop`. Comment on #481 with the key, the include line, the anchor form and the roles-file
  rule, for the consumer's change.

## 2. Close

- [ ] 2.1 After merge: `spec-stewardship` archives the change and syncs the `rp-generation` delta.

## Roadmap

- [ ] 1.1 · [ ] 1.2 · [ ] 1.3 · [ ] 1.4 · [ ] 1.5 · [ ] 1.6 · [ ] 1.7 · [ ] 1.8 · [ ] 2.1

1.3 and 1.4 touch disjoint files and may run in parallel after 1.2; 1.5 needs 1.1, 1.3 and 1.4.

## Verification

`make check-all` green with T1 to T16 and S1 to S6; `openspec validate model-reference-docs
--strict`; the clarity gate in `evidence/clarity-gate.md`.
