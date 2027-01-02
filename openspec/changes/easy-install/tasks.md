> Derives from: [`proposal.md`](proposal.md) (EPIC `easy-install`), DEC-1, DEC-3 to DEC-7, DEC-9, DEC-10.

`C-n`, `D-n`, `INV-n` and `RISK-n` are in [`design.md`](design.md). Two stages, one pull request
each into `develop`, stage 1 first; each is of use alone. Stage 2 uses nothing of stage 1 but the
install page's section on versions, and it can merge before or after the release that holds stage 1.
The riskiest task is 1.3.

A `Files:` line names at most three source files; tests, pages, lock files and generated files follow.

**Guards for builders** (`AGENTS.md`, "Guards for builders"): the lead pastes them word for word into
each brief. No task edits an input of an `rp-manifest.json`; task 0.1 checks it again.

**Impact** (GitNexus, the index of the main checkout, 1,585 commits behind, so a floor; the lead runs
it again at stage start): `S3FileStore` CRITICAL, 5 direct, 475 in all, because the package's
`__init__` names it. Task 1.2 changes the module's imports only; the class, its arguments and its
behaviour stay. The coordinator and the owner get the CRITICAL line with the PLAN's report; the break
itself is DEC-5. `check_example_pin` MEDIUM, 9 direct; not edited. `boto3` has no other importer (C-4).

## 0. Before the first task (the lead)

- [ ] 0.1 Check the PLAN against `develop` after file-hooks is merged · design "Where file-hooks meets this EPIC"
  Files: none; a dated entry in `evidence/decisions-log.md`
  Steps:
  1. Confirm that `file-hooks` is merged into `develop`. If not, stop: the build does not start.
  2. Branch `feature/easy-install` from `develop` and go through the six points of the design's list.
     For point 1, in a clone under the session's scratch folder with the ranges of D-1 written in,
     run `tests/unit`, `tests/feature` and `tests/generator` (without its `e2e`) for each set:
     `UV_RESOLUTION` exported as `lowest-direct`, then `highest`, and each time
     `uv lock --upgrade` and `uv sync --all-extras` before the tests.
  3. A lower end that fails now moves up to the lowest version that passes: change D-1's table and
     log it. A test that fails only at the newest end gets D-5's exclusion. Anything else that no longer fits goes to the planner before a builder starts.
  Reuses: the commands of `inputs/plan-measurements.md`.
  Keep: D-1's table as the only home of the ranges. Done when: the entry states a result for each of
  the six points.

## 1. Stage 1: an installable package (pull request 1, `feat!:`)

- [ ] 1.1 Declare the ranges and the reasons · D-1 · D-2 · D-3 · DEC-3 · DEC-4 · INV-1 · small 30
  Files: `pyproject.toml`; test: `tests/unit/package/test_packaging.py`; lock files:
  `uv.lock`, `examples/toy-library/uv.lock`
  Steps:
  1. In the test file add `test_the_shared_libraries_are_ranges`: each library of D-1's table but
     `boto3` has a `>=` and no `==`; further `!=` are allowed (D-5). Add `test_every_declared_lower_end_is_installed`, the
     property of D-4, over every requirement with `>=` of `[project]` and its extras, comparing with
     `packaging.version.Version`. Change `test_tc43_…` to the range and rename it to
     `test_tc43_the_settings_extra_brings_pydantic_settings`. Run the file: the first and the
     changed test are red; the second is green (today's three ranges), which is expected.
  2. Write the ranges, the comments of D-2, the cap's comment of D-3 and the SDK's range.
  3. Run `make lock`. The difference of both lock files holds requirement lines only, no changed
     `version =`; if a version moved, stop and report.
  4. Run the file: green. Then the lead tries the property in a clone in the scratch folder, never in
     the shared worktree, since the variable makes uv rewrite the lock file and the environment: with
     `anyio>=4.0` and `UV_RESOLUTION=lowest-direct`, the test fails naming `anyio`, 4.0 and the
     installed version.
  Marks: the two new tests carry `spec` of `rp-release`, "The libraries an application shares are
  ranges, tested at both ends"; the second names the scenario "a lower end that is not tested". The
  file's own marker is about another requirement and would map them wrongly.
  Reuses: `ROOT` and the `tomllib` reading of `test_tc43_…`.
  Keep: every exact pin's version; `pyoxigraph`'s and `hbreader`'s ranges; `requires-python`.
  Done when: `uv run pytest tests/unit/package` passes and the lock files hold no version change.

- [ ] 1.2 Make the S3 client the extra `s3` · D-6 · DEC-5 · small 15 · after 1.1
  Files: `pyproject.toml`, `rdf_persistence/files/adapters/s3.py`; test:
  `tests/unit/files/test_s3_extra.py` (new), `tests/unit/package/test_packaging.py`; lock files as
  1.1; pages: `howto/serve.adoc`, `howto/settings.adoc`, `howto/files.adoc`,
  `reference/upgrade-notes.adoc`; `CHANGELOG.md`
  Steps:
  1. In the new file, each case in a subprocess, because `rdf_persistence` keeps a name once it is
     loaded and the tests run in random order: `test_the_s3_store_names_its_extra`, once with
     `sys.modules["boto3"] = None` and once with `botocore.client` (reading
     `rdf_persistence.S3FileStore` raises `ImportError` naming `rdf-persistence[s3]`), and
     `test_the_service_module_loads_without_the_s3_client` (with `boto3` set to `None`, importing
     `rdf_persistence` and `rdf_persistence.api` works). In the package test: `boto3` is in the extra
     `s3` and in no base dependency. Red, but for the last of the new file, which guards C-4.
     Marks: `rp-file-store`, "The S3 store needs the extra `s3`", with its scenarios.
  2. Move `boto3` to the extra with the range of D-1; wrap the imports of `s3.py`; `make lock`. In
     `uv.lock` no version moves. `examples/toy-library/uv.lock` loses the blocks of `boto3`,
     `botocore`, `jmespath` and `s3transfer`, which that example no longer installs; no other version
     moves there.
  3. Pages: where `serve.adoc` and `settings.adoc` build an `S3FileStore`, and where `files.adoc`
     names the `FileStore` port, one sentence with `uv add 'rdf-persistence[s3]'`. Upgrade note first under Unreleased: who is touched, the one
     command, the error text, and the star import (D-6). Changelog: `BREAKING`, under Changed.
  Reuses: the guard of `rdf_persistence/testkit/containers/__init__.py`.
  Keep: `S3FileStore`, its arguments and its errors; `rdf_persistence/__init__.py` unedited.
  Done when: `uv run pytest tests/unit/files tests/unit/package` passes and `make check-docs` is
  green.

- [ ] 1.3 Test both sets each night · D-4 · DEC-9 · INV-1 · small 45 · after 1.1
  Files: `Makefile`, `.github/workflows/nightly.yaml`; test:
  `tests/unit/tooling/test_ci_workflows.py`
  Steps:
  1. Tests over the job `version-set`: its resolutions are exactly `lowest-direct` and `highest`; its
     lanes are exactly `test-unit-ci GROUP=1` to `SPLITS`, `test-feature-ci GROUP=1` to
     `FEATURE_SPLITS` and `test-generator` (`makefile_number` reads both numbers); `UV_RESOLUTION`
     stands in the job's `env`, and on no step; `make lock-upgrade` comes after the set-up and before the
     lane; no step restores the durations; `fail-fast` is false; it stops after 60 minutes; `ci.yaml` has no such job. Red.
     Marks: the requirement of 1.1, "a new release of a library breaks the toolkit"; the test of the
     durations `rp-developer-checks`, "Shards are balanced on durations the nightly keeps fresh", "a
     version-set shard".
  2. Add `lock-upgrade` to the Makefile and the job to the workflow, as D-4 says. Extend the
     workflow's head comment by one sentence.
  Reuses: the set-up action; the lanes; `load_workflow`, `steps_of`, `makefile_number`.
  Keep: every existing job; `is_sharded` and the tests of the durations unedited.
  Done when: `uv run pytest tests/unit/tooling/test_ci_workflows.py tests/unit/tooling/test_lanes.py`
  passes and `make check-makefile` is green.

- [ ] 1.4 Accept both answers to `HEAD` · D-13 · DEC-4 · small 2 · after 1.1
  Files: `rdf_persistence/api/entrypoints/sparql_routes.py`; test, all in `tests/unit/api/`:
  `test_sparql_route.py`, `test_allowed_actions_adversarial.py`, `test_comment_routes_adversarial.py`,
  `test_graphql_context_attacks.py`, `test_problems.py`, `test_service_written.py`,
  `test_transition_route.py`
  Steps:
  1. In `test_sparql_route.py`: `query_text` of a request with the method `HEAD` and a `query` in its
     address returns that query. Red with any FastAPI: it asks for a media type.
  2. In `query_text`, `request.method != HTTPMethod.POST` in place of `== HTTPMethod.GET`. Green.
  3. Make the nine cases hold for both. The three that compare `Allow` with `GET`: its methods, `HEAD`
     left out, are `GET` alone. `test_head_is_not_routed_…` becomes
     `test_head_shows_no_more_than_the_read`: a 405 without the header of the allowed actions, or the
     status and that header of the `GET`, with an empty body. The comments test: `HEAD` may also answer as
     `GET` does. The GraphQL context test: for `HEAD` both addresses give the same status, 405 or 200,
     and no body.
  4. The lead runs the seven files in a clone in the scratch folder, as in 1.1 step 4, with
     `UV_RESOLUTION=highest`: green there and in the worktree.
  Reuses: `served`, `problem_of` and the scenes those tests have. Impact: the lead runs `query_text`
  at the stage's start; its callers are `add_sparql_route` and tests.
  Keep: every 405 to a write, and the address of the spec in each test. Done when:
  `uv run pytest` on the seven files passes with both versions.

- [ ] 1.5 Say it on the pages · D-3 · D-5 · D-13 · DEC-4 · DEC-9 · small 0 · after 1.2, 1.3 and 1.4
  Files: none of source; pages: `howto/install.adoc`, `develop/index.adoc`, `develop/testing.adoc`,
  `reference/upgrade-notes.adoc`; `CHANGELOG.md`, `tests/audit/scenario-map.csv`
  Steps:
  1. `howto/install.adoc`, a section "Which versions of your libraries fit": the ranges are in
     `pyproject.toml`; the two sets that are tested; the three things that are not (DEC-9); what
     stays exact and is refused (D-3, No-gos); a new release can break an install until our PATCH
     release, and the way out is the new tag.
  2. `develop/index.adoc`: `make lock-upgrade` in the table of targets; D-5 in the release section,
     with RISK-3's sentence. `develop/testing.adoc`: the nightly's two sets.
  3. Changelog and upgrade notes: the ranges, and the answer to `HEAD` with FastAPI 0.170 or later. Move `:page-checked:` where a claim changed. Run
     `make scenario-map`.
  The scenarios of `easy-install-manual.feature` have no automated test; `make check-map` warns about
  them and passes.
  Reuses: `questions.adoc` needs no new question: no page is added.
  Keep: the install instruction of the page; that is stage 2. Done when: `make check-docs` and
  `make check-map` are green.

- [ ] 1.6 Prove the stage at both ends (the lead) · DEC-9 · RISK-4 · RISK-5 · small 0 · after 1.5
  Files: none of source; `develop/index.adoc` (durations table), `evidence/`
  Steps:
  1. Push the branch and start `gh workflow run nightly.yaml --ref feature/easy-install`. All jobs
     are green, and the log of a lowest job lists D-1's lower ends.
  2. In a clone in the scratch folder, twice, first with `UV_RESOLUTION=lowest-direct` and then with
     `UV_RESOLUTION=highest` exported: `make lock-upgrade`, then `make test-containers`. Keep the
     versions that the first command prints.
  3. Write the run's end-to-end time beside that of the last normal nightly in the durations table,
     and apply RISK-4's rule.
  4. Build the wheel with `uv build` and run the stage 1 scenarios of
     `features/easy-install-manual.feature`.
  Reuses: the workflow's `workflow_dispatch`.
  Keep: no lower end lowered, no test left out of a set. Done when: the outputs are in `evidence/`.

## 2. Stage 2: one instruction and the documentation online (pull request 2, `feat:`)

- [ ] 2.1 Write the one instruction on every page · D-7 · D-9 · DEC-7 · DEC-10 · INV-2 · small 5
  Files: `docs/antora.yml`, `docs/antora-playbook.local.yml`,
  `docs/supplemental-ui/partials/header-content.hbs`; pages: `README.md`,
  `howto/install.adoc`, `howto/test.adoc`, `howto/change-model.adoc`, `tutorials/toy-service.adoc`,
  `questions.adoc`, `develop/index.adoc`
  Steps:
  1. `docs/antora.yml`: `display_version: '<VERSION>'` with `# x-release-please-version`. The
     playbook: `site.url`, the address of DEC-6 without a closing slash. The header partial: the
     `href` of D-9.
  2. `README.md`, Installation: the command of DEC-10 between the markers of D-7, and the line that
     adds the generator. Documentation: the link to the site, "the documentation of the latest
     release", first; the local build after it. The table "Where to start" keeps its links.
  3. `howto/install.adoc`, "Add the dependency": the first sentence and the whole `pyproject.toml`
     block go. In their place: `uv init` for a reader without a project, `uv add` of the tag, then
     `uv add --dev "rdf-persistence[generate,testkit]" hypothesis pytest`, one sentence on what each
     adds, and one on the wheel of the GitHub Release. The paragraphs after the block stay.
     `howto/test.adoc`: `vX.Y.Z` and `X.Y.Z` become the attribute. `tutorials/toy-service.adoc`: the
     source table names the tag, and the paragraph on pinning goes. `questions.adoc` and the last
     paragraph of the release section: the tag, not `develop`. The GitHub install is the way to
     install, so three sentences lose their mention of PyPI: the warning at the top of `README.md`, the
     last paragraph of the release section, and "Install it" in `howto/test.adoc`.
  4. `howto/change-model.adoc`, "Upgrade the toolkit": the first command again with the new tag,
     because `uv lock --upgrade-package` does not move a tag; then regenerate, as today.
  5. `make install-antora build-docs`; read the six built pages for the version and for an unresolved
     `{page-component-display-version}`, and follow the title link, which stays in the local build.
  Reuses: the wording of `tutorials/first-api.adoc#install`.
  Keep: the first tutorial and its example; every anchor other pages link to. Done when:
  `make check-docs` is green and no built page holds the unresolved attribute.

- [ ] 2.2 Check the instructions and move them with the release · D-8 · DEC-10 · INV-2 · small 50 · after 2.1
  Files: `docs/tools/check_docs.py`, `release-please-config.json`, `.github/workflows/docs.yaml`;
  test: `tests/unit/tooling/test_check_docs.py`
  Steps:
  1. Cases over a temporary tree. Passing: all in step, with the command form and with the table
     form; a page that only mentions 0.45.0 in prose; a literal tag in the upgrade notes. Failing:
     the README's version behind; no markers in the README; a README instruction outside them;
     `display_version` behind, missing, or without its marker; a page with `branch = "develop"`, with
     `@develop`, with no reference, with `.git@v0.45.0`, with `tag = "v0.45.0"`, with `@vX.Y.Z`. Two
     tests over the real files: both are `generic` extra files of the configuration, and `docs.yaml`
     lists `README.md` under both events. Red.
     Marks: `rp-developer-checks`, "Every install instruction names the current release", with its
     four scenarios.
  2. Write `check_install_pins()` and add it to the list in `main` beside `check_example_pin()`; add
     the two files to the configuration and the path to the workflow.
  Reuses: `check_example_pin`, its tests' way of replacing `ROOT`.
  Keep: `check_example_pin` and its test unedited. Done when:
  `uv run pytest tests/unit/tooling/test_check_docs.py` passes and `make check-docs` is green on the
  tree of 2.1.

- [ ] 2.3 Publish the site with each release · D-9 · DEC-6 · DEC-7 · small 35 · after 2.1
  Files: `.github/workflows/release.yaml`; test: `tests/unit/tooling/test_ci_workflows.py`
  Steps:
  1. Tests over the two jobs of D-9. `site` needs `release-please` only and has the `if` of `build`;
     it checks out the release's tag, runs `make install-antora` and `make build-docs`, and uploads the
     folder that `build-docs` writes, kept 30 days. `publish-site` needs `site` only, has exactly the
     two permissions and the environment `github-pages`, and its one step deploys. No other job has
     `pages` or `id-token`, and `build` needs neither. Red.
     Marks: `rp-release`, "Each release publishes its documentation", "a push that releases nothing".
  2. Add the jobs. Correct the head comment: consumers install a release tag from GitHub, and the two
     jobs publish the documentation. Its sentence on PyPI goes.
  Reuses: the Node and Antora steps of `.github/workflows/docs.yaml`; the tag output of
  `release-please`.
  Keep: `release-please` and `build` unedited; no `workflow_dispatch`. Done when:
  `uv run pytest tests/unit/tooling/test_ci_workflows.py` passes.

- [ ] 2.4 Describe the release with its site, and accept the stage without one · D-10 · DEC-6 · small 0 · after 2.2 and 2.3
  Files: none of source; page: `develop/index.adoc`; `CHANGELOG.md`,
  `tests/audit/scenario-map.csv`, `evidence/`
  Steps:
  1. The release section: the two jobs; after the release, open the site and compare its version; the
     recovery of D-9 and its trap; the files that the release pull request now moves.
  2. Changelog: the site and the one instruction. `make scenario-map`.
  3. The lead runs the stage 2 scenario "The site built from the branch", with the README's command
     in a new project, and records it. The check record says: "Each release publishes its
     documentation: proven by shape, not seen live; seen at the first release after the merge".
  Reuses: `make preview-docs`.
  Keep: the order of the release steps; no release is made for this task. Done when: `make check-docs`
  and `make check-map` are green and the record is written.

- [ ] 2.5 **For a person:** switch on GitHub Pages and set the site's address · D-11 · DEC-6 · small 0 · after 2.4, just before the merge
  Files: none
  Steps:
  1. The lead asks the owner for the yes when the pull request is reviewed and green, with the two
     settings of D-11 and what becomes public.
  2. The owner or an administrator sets them.
  3. The lead reads, and changes nothing: `gh api repos/meaningfy-ws/rdf-persistence --jq .has_pages`
     answers `true`. Then stage 2 merges.
  Reuses: nothing. Keep: no agent changes a repository setting. Done when: the answer is `true`.

- [ ] 2.6 See the first publication (the lead, at the next release the owner approves) · D-10 · RISK-7 · small 0 · after 2.5
  Files: none; `evidence/`
  Steps:
  1. Run the two release scenarios of `features/easy-install-manual.feature`; the second only if a
     publishing job failed.
  2. Take the success measure from the tag: the scenario "A project that holds another FastAPI" and
     the same in an empty project, both with the README's command in place of the wheel.
  Reuses: nothing. Keep: the release is the owner's decision, never made for this task. Done when:
  the record shows the site's version and the release's, equal, and both projects' output. The change
  is archived after that.

## Verification

Each stage: the narrow tests of its tasks, then `make check-all` once by the lead before the pull
request and after the fix pass, `openspec validate easy-install --strict` and `make check-spec`.
Stage 1 adds the two sets and the container tests of task 1.6; stage 2 adds the site built from the
branch (task 2.4) and the owner's step (task 2.5). The EPIC's success measure is read with the manual
scenarios of both stages; its last part, the site online, with task 2.6.
