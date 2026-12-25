# Acceptance criteria: `themes-follow-features`

Checked 2026-12-25 on `develop` at `5f41a9030`, for the [acceptance report](acceptance-report.md).
**18 criteria: 18 pass, 0 fail, 0 not checked.**

- "Gates": `make check-all` and `make test-containers`, passed in delivery on `41e5bbf`. The library,
  its tests and its generated files have not changed since.
- "Trial": run for this report. One import at a time was added to a scratch copy of the code, and the
  repository's own import rules were run on it. The unchanged copy kept all 69 rules; each of the
  eight forbidden imports broke exactly one.
- "Script": run for this report on this code, or comparing it with `7b949f01f`, the commit before
  stage 1.

| # | Criterion | Evidence | Verdict |
|---|---|---|---|
| | **Specification `rp-generation`** | | |
| 1 | Requirement: each domain module is generated in its theme | `test_theme_domain_targets.py`, `test_theme_layout.py`, in the gates; no generated root module `rp.py` that imports every theme | pass |
| 2 | Scenario: the access concepts | Script: the four classes are defined in `access`; a search finds none in `core` | pass |
| 3 | Scenario: the combined shapes | `test_combined_artefacts.py`, in the gates; the CI job "Spec, docs and generated code" of #1241 regenerated the files and found no difference | pass |
| 4 | Scenario: a feature's domain module | `rdf_persistence/workflow/domain/generated/rp_workflow.py` holds the classes; `collaboration/` has no `domain/` folder | pass |
| | **Specification `rp-package-boundaries`** | | |
| 5 | Requirement: themes import in one order | The rule `themes-ordered` in `.importlinter` lists the specified order, and the code keeps it | pass |
| 6 | Scenario: a theme imports one above it | Trial, `collaboration` importing `messaging`: fails, names both modules | pass |
| 7 | Scenario: two themes of one rank | Trial, `events` importing `collaboration`: fails, names both modules | pass |
| 8 | Scenario: files above provenance | Trial: `files` importing `provenance` passes; the reverse fails, names both modules | pass |
| 9 | Scenario: one feature imports another beside it | Trial, `prefixes` importing `workflow`: fails, names both modules | pass |
| 10 | Requirement: each collaboration feature has a theme of its own | The four folders hold the modules the plan lists, plus `member_sources.py` (D-10); none of the 22 moved modules or 4 moved service types is at its old path (`test_theme_layout.py` and script) | pass |
| 11 | Scenario: a feature module's old path | Script: the old `prefixes` path raises `ModuleNotFoundError`, the new one holds `PrefixRegistry`; `test_the_old_path_of_a_module_moved_out_of_collaboration_cannot_be_imported` covers all 22 | pass |
| 12 | Scenario: a route module reaches a feature's services | Trial, with each of the four themes: fails; the report for `workflow`, the scenario's case, names both modules | pass |
| | **Proposal and design** | | |
| 13 | Stated benefit: a feature is changed and tested apart | Script: a change to the main module of each new theme selects only that theme's test folder | pass |
| 14 | INV-1: top-level names stay and are the moved objects | `test_public_surface.py`, in the gates; script: the recorded list has the same keys as before | pass |
| 15 | INV-2: the served API and the combined core files are unchanged; only `MemberList` moves in the TypeScript | Script: that block is the only difference in the reference files; in `core` only manifests differ | pass |
| 16 | INV-3: the import and lint rules still cover what moved | `test_theme_contracts.py`, in the gates; criterion 12; `make lint check-quality` | pass |
| 17 | INV-4 and DEC-3: one home for each moved name, no alias; the changelog lists old and new paths | As 10; `CHANGELOG.md`, Unreleased, one entry per stage | pass |
| 18 | DEC-4 and the No-gos: a move only, no change of behaviour | Script: every moved module has the same code but for its imports and descriptions, and for `decode_typed`, which moved whole; the metamodel's domain files differ only in their package name | pass |

`make check-map CHANGE=themes-follow-features`: "scenario map in step: 8922 rows, 8740 collected
tests".

**Reading taken in criterion 1.** The delta says "no root module SHALL import every theme". It is read
as the generated root module, as the living specification words it. The hand-written top-level
`rdf_persistence/__init__.py` does import from the themes, by design.
