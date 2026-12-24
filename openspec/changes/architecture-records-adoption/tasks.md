> Derives from: [`proposal.md`](proposal.md) (EPIC `architecture-records-adoption`), DEC-1 to DEC-6.

Stages 1 and 2 share no file with each other or with the work `assurance-retrofit` has left
(`design.md`, *With `assurance-retrofit`*), so they can run at once, and they start before
`assurance-retrofit` is archived (DEC-4 as changed by the owner on 2026-12-24). Stages 3 and 4 wait
for that archive.

"Records check", "semgrep count", "reason count" and `SK` are defined in `design.md`. A task that
adds a `spec` marker refreshes `tests/audit/scenario-map.csv` (`uv run python -m
tests.audit.refresh_map`, generated).

## 1. One checked home for architecture facts

- [ ] 1.1 Make the docs checks read the `architecture` module · D-2 · small 40
  Files: `docs/tools/check_docs.py`, `tests/unit/tooling/test_check_docs.py`
  Steps: test first, on a temporary tree: a broken `architecture:` anchor, a consumer term, a page
  without a quadrant and a page missing from the nav, each in the new module, are reported; a
  `:page-aliases: ROOT:x.adoc` resolves a link to `x.adoc`; mark the anchor and term tests with the
  two scenarios of "The docs checks cover the architecture module"; an `include::` in the new module
  naming a missing file is reported too (`check_includes` resolves against the page's own module);
  then read both modules.
  Keep: every existing case of the file.
  Impact: `pages`, `rel`, `check_links` are used by this script and its test only.
  Done when: `uv run pytest tests/unit/tooling/test_check_docs.py` and `make check-docs` pass.
- [ ] 1.2 Make `llms.txt` list the pages of both modules · D-2 · small 25
  Files: `docs/tools/llms_index.py`, `tests/unit/tooling/test_docs_llms.py`, `llms.txt`
  Steps: test first: a nav line `xref:architecture:index.adoc[...]` gives the path under
  `architecture/modules/architecture/pages/` and that page's description.
  Keep: the order and sections of `llms.txt`.
  Impact: `description`, `_line` are used by this script and its test only.
  Done when: the test and `make check-docs` pass.
- [ ] 1.3 Add the module to the site · D-1 · *sweep* · small 25
  Files: `architecture/antora.yml`, `architecture/modules/architecture/pages/index.adoc` (stub),
  `docs/modules/ROOT/nav.adoc`, `docs/antora-playbook.yml`, `docs/antora-playbook.local.yml`,
  `.github/workflows/docs.yaml`, `llms.txt`
  Steps: these only: `architecture/antora.yml` names the same component as `docs/antora.yml`;
  `start_paths: [docs, architecture]` in both playbooks; `architecture/**` in the docs workflow's
  paths; the stub carries `:description:`, `:page-quadrant:` and `:page-checked:`; add it to the nav
  and run `make docs-reference`. No scaffold run, no page moves here.
  Done when: `make build-docs check-docs` pass.
- [ ] 1.4 Move the overview and the ADRs, with aliases · D-1 · DEC-2 · *sweep* · small 30
  Files: `docs/modules/ROOT/pages/architecture/index.adoc` to
  `architecture/modules/architecture/pages/index.adoc`, `pages/adr/*.adoc` to
  `architecture/modules/architecture/pages/decisions/`, `docs/modules/ROOT/nav.adoc`, `llms.txt`,
  `openspec/config.yaml`, `README.md`, `CONTRIBUTING.md`,
  `docs/rules/P-0056 name it as change-id DEC-n in.md`
  Steps: `git mv -f` (the overview replaces the stub of 1.3); add the aliases; point the moved pages' own xrefs at `ROOT:` where the target
  stayed; point the listed Markdown and YAML files at the new paths (in the rule P-0056 only the
  path of its `do:` line). `CHANGELOG.md` names the old path in a past entry, which stays.
  Keep: every anchor.
  Done when: `make build-docs check-docs` pass with no edit to `develop/index.adoc`, and `git grep
  -nE 'pages/adr/|pages/architecture/index\.adoc|of architecture/index\.adoc' -- '*.md' '*.yaml'
  llms.txt ':!openspec/changes' ':!CHANGELOG.md'` prints nothing.
- [ ] 1.5 Add the record scripts and the reader · DEC-3 · D-5 · *sweep* · small 0
  Files: `scripts/quality/`, `architecture/readers.txt`,
  `architecture/modules/architecture/examples/{artefacts,components,contracts,decisions,drivers,nodes,risks,rules,stakeholders}.csv`
  (the template's header line only, its draft rows dropped), `architecture/use-cases/.gitkeep`,
  `architecture/modules/architecture/pages/decisions/adr-0001-record-architecture-decisions.adoc`,
  `docs/modules/ROOT/nav.adoc`, `llms.txt`
  Steps: run the scaffold with `--dry-run` once and copy from its templates only: the files of
  `quality/`, `assurance-tiers.tsv` and `assurance-limits.tsv` (`tiers.tsv` and `limits.tsv` of
  `skills/assurance-profile/assets/`, renamed), `setup-rubric.tsv`, and the ADR page `check-setup`
  asks for (D-10), its title without a number and with the three page headers of 1.3; add that page
  to the nav and run `make docs-reference`. `architecture/readers.txt` holds the assumed name of D-14.
  Done when: records check and `make check-docs` pass.
- [ ] 1.6 Record the needs and who holds them · DEC-2 · DEC-3 · D-3 · small 25
  Files: `examples/drivers.csv`, `examples/stakeholders.csv`,
  `architecture/modules/architecture/pages/index.adoc`
  Steps: one driver per need N-1 to N-11 (`DR-1` to `DR-11`), the need's id kept in its title;
  `source` is `consumer need N-<n>`, `shapes` empty (no need's row cites an ADR), `owned_by` as
  D-14 assumes. The stakeholders are `SH-1` to `SH-4` of D-14, `expectation` the actor's "Who"
  sentence of `requirements/use-cases.adoc`. Every row: values of `design.md` D-12. Replace the needs table by
  the guide's include of the drivers rows, and include the stakeholders table.
  Done when: records check and `make build-docs check-docs` pass, 11 driver rows.
- [ ] 1.7 Record the decisions that outlive a change · DEC-2 · D-3 · D-10 · small 30
  Files: `examples/decisions.csv`, `architecture/modules/architecture/pages/index.adoc`
  Steps: one `draft` row per ADR page, `ADR-0001` to `ADR-0019` for `adr-001` to `adr-019`, `title`
  the page's title, `level` and confirmation from D-12, `supersedes` empty; include
  the decisions table in the overview; keep the "Superseded decisions" and "Decisions
  taken" (O-1 to O-3) tables as prose.
  `file` is relative to the module's `pages/` (`decisions/adr-001-sparql-client.adoc`).
  Done when: records check and `make build-docs check-docs` pass, 19 rows, and this prints nothing
  (the records check skips the file of a draft row):
  `grep -o 'decisions/[^,]*\.adoc' architecture/modules/architecture/examples/decisions.csv | while
  read -r f; do test -f "architecture/modules/architecture/pages/$f" || echo "$f"; done`
- [ ] 1.8 Record the components and the risks · DEC-3 · D-3 · D-5 · small 30
  Files: `examples/components.csv`, `examples/risks.csv`,
  `architecture/modules/architecture/pages/index.adoc`
  Steps: one component (`title` the folder name) per folder of `rdf_persistence/` and one for the
  generator, without a `package` (so `.importlinter` stays hand-written); the risks `RK-1` to `RK-4`
  of D-12; include both tables.
  Done when: records check and `make check-docs` pass and `git status` shows `.importlinter`
  unchanged.
- [ ] 1.9 Register the architecture artefacts · DEC-3 · D-3 · small 30
  Files: `examples/artefacts.csv`, `architecture/modules/architecture/pages/artefacts.adoc`,
  `docs/modules/ROOT/nav.adoc`, `llms.txt`
  Steps: give the page the three headers of 1.3 and run `make docs-reference`; the template's rows for the artefacts that exist here; its `checks` column holds ids of
  `assurance-tiers.tsv` (`records`, `specs`, `layers`, `integrity-guard`, `fit`), not target names.
  Done when: records check and `make build-docs check-docs` pass.

## 2. Code that meets the strict floors

Every task leaves the four library files of `assurance-retrofit` alone. A task that edits a
generator input runs `make generate` in its own worktree.

- [x] 2.1 Type the generics of the `api` theme under strict mypy · D-6 · *sweep* · small 60
  Files: `rdf_persistence/api/`
  Done when: `uv run mypy --strict rdf_persistence rdf_persistence_generation
  test-control/rdf_persistence_test_control` names no file of `api/`, and `make typecheck` passes.
- [x] 2.2 Type the other themes and the testkit under strict mypy · D-6 · *sweep* · small 60
  Files: `rdf_persistence/{access,core,events,migrations,persistence,schema,tenancy,testkit}/`
  Done when: the same command names no file of those folders except `testkit/fake_store.py`;
  `make typecheck` passes. The other themes and test control have no finding today.
- [x] 2.3 Type the generator under strict mypy · D-6 · *sweep* · small 50
  Files: `rdf_persistence_generation/`
  Done when: the same command names no file of the generator; `make typecheck check-freshness` pass.
- [x] 2.4 Give a reason to every SPARQL line of the persistence services · D-4 · *sweep* · small 40
  Files: `persistence/services/{write_request,listing_query,keyset_query,catalogue_queries,unique_keys}.py`
  Steps: read each line first; an interpolation that is neither a constant nor an escaped term stops
  the sweep (D-4).
  Done when: semgrep count on the five files is 0 and `uv run ruff check` on them passes.
- [x] 2.5 Give a reason to the other rule findings of the packages · D-4 · *sweep* · small 10
  Files: `api/services/components.py`, `core/domain/base.py`, `persistence/services/jsonld.py`,
  `rdf_persistence_generation/{behaviour_documents,schema_reading}.py`
  Steps: the reason says why the class stays where it is.
  Done when: semgrep count on `rdf_persistence_generation test-control` and on `rdf_persistence`
  names only `testkit/store_conformance.py`.
- [x] 2.6 Give each silenced warning its reason, in the library · DEC-6 · D-4 · *sweep* · small 0
  Files: `rdf_persistence/` (about 80 lines)
  Steps: the form is `# noqa: <code> -- <reason>` or `# type: ignore[<code>]  # -- <reason>`.
  Done when: reason count on `rdf_persistence` names at most the four assurance files; `make lint
  typecheck` pass.
- [x] 2.7 Give each silenced warning its reason, in the generator and test control · DEC-6 · D-4 · *sweep* · small 0
  Files: `rdf_persistence_generation/`, `test-control/`
  Done when: reason count on both is 0; `make lint typecheck check-freshness` pass.
- [x] 2.8 Tell consumers which public types changed · D-6 · RISK-4 · small 0
  Files: `CHANGELOG.md`
  Steps: under the unreleased version, name the public generics that 2.1 and 2.2 gave arguments.
  Done when: the entry names them and `make check-docs check-version` pass.

## 3. The tier's gate is switched on

Starts after `assurance-retrofit` is archived (DEC-4). The queue does not hold it (`starts_after`
is empty so that stages 1 and 2 can start), so two things do (D-13):

- the hand-over that closes the later of stages 1 and 2 sets `handover.md` `## Open` to `Waits for
  assurance-retrofit to be archived (DEC-4).`, which makes the lead precheck skip this EPIC; a pull
  request sets it back to `none` once the archive is on `develop`;
- whoever takes a task of stage 3 first runs `ls -d openspec/changes/archive/*-assurance-retrofit`
  on `origin/develop` and stops if it prints nothing.

The new tooling tests are in `tests/unit/tooling/test_shared_checks.py`.

- [ ] 3.1 Clear the findings left, then type strictly · D-4 · D-6 · *sweep* · small 20
  Files: `mypy.ini`, the four assurance files, any file the counts now name
  Steps: rerun semgrep count and reason count over the packages; then `strict = True`, keeping the
  other settings of `mypy.ini`.
  Done when: both counts are 0 and `make typecheck` passes.
- [ ] 3.2 Count the new included file as a shared test input · D-5 · small 2
  Files: `tests/changed.py`
  Steps: add `test-targets.mk` to `SHARED_FILES`.
  Impact: `SHARED_FILES` is a constant of the changed-tests selection; adding a name widens a run.
  Done when: `uv run ruff check tests/changed.py` passes.
- [ ] 3.3 Make the `Makefile` pass checkmake and the profile's floors · D-5 · small 25
  Files: `Makefile`, `test-targets.mk` (new), `tests/unit/tooling/test_lanes.py`
  Steps: move the target-specific variable lines into the included file; point the assertions that
  read those lines at it; reword the comment that holds `--cov-fail-under=0`.
  Keep: every target's behaviour (`make -n test-ui test-containers test-seed test-changed
  check-all` shows the same variables).
  Done when: `uv run pytest tests/unit/tooling/test_lanes.py` passes.
- [ ] 3.4 Give the artefacts job its dependencies · D-11 · small 2
  Files: `pyproject.toml`, `uv.lock`
  Steps: add `linkml==1.12.1`, the pin of the `generate` extra, to the `dev` group; `make lock`.
  Done when: in a fresh worktree, `uv sync --only-group lint --only-group dev --locked` then the
  records check with `UV_NO_SYNC=1` passes.
- [ ] 3.5 Add the shared check targets · D-4 · D-7 · small 110
  Files: `Makefile`, `.gitignore`, `tests/unit/tooling/test_shared_checks.py`
  Steps: test first for the scenario "the packages gate and the tests report" (D-4); then the template's
  "Shared checks" block and what it calls, the pins, `generate-models`, `page-read`, `records-rdf`,
  `specs-project`, `specs-absorb`, `records-flip`, `install-lint`, `install-checks`,
  `check-artefacts`, `check-setup`; `check-semgrep` as D-4; `check-features` with `RP_WIDE_RUN=1`;
  `validate-spine` runs `check-spec`; ignore `.quality/`.
  Keep: `lint`, `typecheck`, `check-architecture`, `test` as they are.
  Done when: the test passes and `make check-records check-semgrep check-specs` pass
  (`check-profile`, `check-artefacts` and `check-setup` pass in 3.6 and 3.8).
- [ ] 3.6 Put the tier's checks in the gate · D-5 · small 40
  Files: `Makefile`, `tests/unit/tooling/test_shared_checks.py`
  Steps: test first for "an enforced check removed from the gate" (the profile script on a copy of
  the `Makefile`), "the full gate reads the records" and "the full gate keeps the type checks"
  (`make -n check-all` lists the commands of `typecheck-generated`, `typecheck-ts`,
  `typecheck-openapi-ts`, `typecheck-client` and `typecheck-web`); then `CHECKS` as the template's
  Critical list without `check-port-contracts`, `ADVISORY` empty, `JOBS ?= 1`; `check-all` runs
  `$(CHECKS)`, and its prerequisites become `check-map check-example test-client test-ui
  check-version check-guards check-style check-spec-docs check-freshness typecheck-generated
  typecheck-ts typecheck-openapi-ts typecheck-client typecheck-web` (`check-quality` stays as it is;
  `CHECKS` runs the rest, `typecheck` and `test` included), so no test lane runs twice.
  Done when: `make check-profile check-artefacts` and `make check-all` pass, and
  `tests/unit/tooling/test_lanes.py` still counts one `--maxfail=5` per lane.
- [ ] 3.7 Run the record checks on pull requests · D-7 · small 30
  Files: `.github/workflows/ci.yaml`, `tests/unit/tooling/test_lanes.py`,
  `tests/unit/tooling/test_shared_checks.py`
  Steps: test first for "the artefacts job", and add `artefacts` to the job list `test_lanes.py`
  asserts; then the job of the template's `ci/ci.yaml.tmpl`, base `origin/<base branch>`, full
  history.
  Done when: both test files pass and the job is green on the stage's pull request.
- [ ] 3.8 Add the files `check-setup` asks for · D-5 · *sweep* · small 10
  Files: `.semgrepignore`, `.serena/project.yml`, `.gitignore` (keep `.serena/*` ignored but
  `project.yml`), `.claude/memory/MEMORY.md`
  Done when: `make check-setup` prints nothing.
- [ ] 3.9 Tell developers and agents where facts live · DEC-2 · small 30
  Files: `AGENTS.md`, `docs/modules/ROOT/pages/develop/agents.adoc`,
  `docs/modules/ROOT/pages/develop/index.adoc`
  Steps: the table of fact homes from the proposal, the new checks in the gates, that a change to a
  planned or present record needs the owner's reading.
  Done when: `make check-bindings check-docs` pass.
- [ ] 3.10 Name the kind of each open change · DEC-2 · *sweep* · small 0
  Files: `openspec/changes/*/proposal.md` without a `## Kind`
  Steps: [4.x step 6](https://github.com/meaningfy-ws/skillery/blob/v5.1.0/docs/development/upgrading-to-5.md#from-4x),
  the `## Kind` part only.
  Done when: `make check-spec` passes and no open proposal lacks the heading.

## 4. The records say what is present

- [ ] 4.1 Have the owner read the page, then mark the rows present · DEC-3 · D-3 · D-8 · small 0
  Files: the record tables, `openspec/architecture-read-back.txt` (written by `make page-read`)
  Steps: the lead asks the owner to confirm or correct what D-14 assumes (each need's owner, the
  reader's name) and applies the answer before the reading; only the owner's reading is recorded (`make page-read
  READER="<name>"`); flip what exists to `present`; commit with the D-8 line.
  Done when: `make check-records check-integrity` pass, and both `@manual` scenarios of
  `features/records.feature` hold (their edits are not committed); the pull request says so.

## Roadmap

| Stage | Value | Starts |
|---|---|---|
| 1 | every need, decision, component and risk has one home a check can read | at once (DEC-4) |
| 2 | the packages meet strict typing and the shared rules before the gate exists | at once (DEC-4) |
| 3 | the tier's checks block locally and on pull requests | after `assurance-retrofit` is archived |
| 4 | records are confirmed by a person and guard against drift | after stage 3; needs the owner |

## Verification

- `make check-all` passes; its result line is in the pull request.
- `make check-setup` prints nothing; `make build-docs` passes; the CI job `artefacts` is green.
- A `present` row naming a missing file fails `make check-records`.
- `make test-containers` is not needed unless an adapter changes.
