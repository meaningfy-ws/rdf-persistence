> Derives from: EPIC `safe-defaults-and-green-nightly` (proposal.md), backlog B1 of the toolkit critical review. Decisions: DEC-1 to DEC-9 ([proposal.md#key-decisions](proposal.md#key-decisions)), D-1 to D-6 ([design.md#decisions](design.md#decisions)). The owner answered Q-01, Q-B1-1, Q-B1-2, Q-B1-3, Q-14 and Q-17 on 2026-12-04, as recommended (inputs/qa.md). Clarity gate: evidence/clarity-gate.md.

Every task: the failing test first, in the tier named, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (the edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049). Commit body
`Refs: safe-defaults-and-green-nightly <task> <D-n>`. Builders never commit, never run by hand
`make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest
--testmon`; wait for a long command through its completion notice, never `tail --pid`, `tail -f …
| grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or `uv sync` in a
shared worktree. One stage, one PR (SMALL); review set for SMALL: one review pass and the checker.

**`rp-manifest.json` inputs.** Task 1.3 edits `rp_iris_services.yaml`, an input of generation:
its builder works in its own worktree and runs `make generate` there after each edit; the
regenerated code goes into its commit. Task 1.2b may edit `schema_structure.py` or the generator
package (inputs too): same rule. No other task edits an input.

**Scenario map.** `tests/audit/scenario-map.csv` is strict (`make check-map`): every new test gets
its row; each ADDED or MODIFIED scenario of `specs/` is named by at least one row. Builders list
their new test ids; the lead adds the rows (1.8).

**Tests moved or rewritten.** None removed. `test_lock_step.py` tests gain a mark only and still run
in `make test-generator` (nightly, and now generator PRs), proving the lock-step rules as before.

## 0. Before the stage

- [x] 0.1 The owner's answers to inputs/qa.md folded into proposal.md, design.md and this file;
  the clarity gate run and logged in [evidence/clarity-gate.md](evidence/clarity-gate.md)
  (planner, 2026-12-04). Accept: no assumed answer left; gate at or above 8.8 (R-0005).
  The owner signed off the scenarios of the three spec deltas on 2026-12-04.
- [x] 0.2 Branch `feat/safe-defaults-and-green-nightly` from `develop`; re-read
  [inputs/recheck.md](inputs/recheck.md) on it; `make reindex`; GitNexus impact on
  `open_session`, `Tenancy.__init__`, `AccessRules`, `add_tenant_routes` (lead). Accept: facts
  still hold, a drifted one folded in first; a HIGH or CRITICAL impact goes to the owner.

## 1. Stage 1: the doors and the lane

Wave A: 1.1 ∥ 1.3 ∥ 1.5. Wave B: 1.2 and 1.2b (after 1.1) ∥ 1.4 (after 1.3). Wave C: 1.6 (after
1.4: both edit `kit.py`). Wave D: 1.7. Wave E: 1.8 (lead).

- [x] 1.1 The timing run ([D-3](design.md#d-3), DEC-6). Files: `evidence/timing.md` (new). Run
  the two commands of D-3 once, with no other test run on the machine. Accept: the file holds the load
  averages before and after, wall time, top 10 cumulative
  calls, the largest single call's share, and the verdict of D-3's rule (1.2b needed or not).
- [x] 1.2 Explicit timeouts ([D-4](design.md#d-4), DEC-9), after 1.1. Files: `tests/unit/tooling/test_timeouts.py`
  (new, unit), the whole-pipeline tests of `tests/generator/` (marks only),
  `.github/workflows/nightly.yaml` (`timeout-minutes: 45` on `test-generator`). Test first:
  `test_timeouts.py` with a positive and a negative case per rule (outside `tests/generator/`, not
  `slow`, above 600, a class mark, a module `pytestmark` as a name and as a list), red on a planted fixture file, then green over the repository. Accept:
  every candidate is listed in the report with its local time and N (or "no mark", under 40 s);
  the failing test of F-P7-010 carries a mark unless its local time is under 40 s.
- [x] ~~1.2b~~ Struck: [evidence/timing.md](evidence/timing.md) found no single call at 30 % or
  more (the largest, the `bootstrapped_template` fixture, 25.1 %). 1.2b The hot-spot fix, only if 1.1's verdict says so ([D-3](design.md#d-3)). Files: the module 1.1 names
  (`rdf_persistence_generation/extensions/typescript.py` or
  `rdf_persistence/schema/services/schema_structure.py`), its unit test. Own worktree and
  `make generate` (inputs). Test first: a test pinning the generated TypeScript of the toy schema
  (existing golden, unchanged) and a test of the cached call. Accept: generated output identical;
  the test's local time down by the share 1.1 measured, ± 20 %. Otherwise struck through citing
  `evidence/timing.md`.
- [x] 1.3 The setting ([D-1](design.md#d-1), DEC-2). Files: `rdf_persistence/model/technical/iris/rp_iris_services.yaml`
  and its regenerated code; own worktree, `make generate`. Test first: a unit test that
  `ServiceSettings(...)` without the slot has `tenant_creator_roles is None`, with `["*"]` keeps
  it, and `settings_from_env` reads `RP_TENANT_CREATOR_ROLES='["founder"]'` as `["founder"]`. Accept: green; `make check-generated` clean after the lead commits.
- [x] 1.4 The rule and the route ([D-1](design.md#d-1), DEC-1, DEC-3), after 1.3. Files:
  `rdf_persistence/access/services/access.py` (`require_tenant_creation`),
  `rdf_persistence/api/entrypoints/{auth.py,router.py,kit.py}` (`Gate.tenant_creation`,
  `ServiceKit.require_tenant_creator`, the `POST` route, `restore_tenant` docstring),
  `tests/toy.py` (`SETTINGS` gets `tenant_creator_roles=["*"]`), unit tests in
  `tests/unit/access/` (one parametrised table: the five rows of
  [the worked example](design.md#algorithm--approach) other than 401 and 422, plus
  `["*", "founder"]`, a caller with `global_roles=None`, a setting of `None` through
  `require_tenant_creator`, and `Founder` against `founder`), feature tests in
  `tests/feature/` for the five scenarios of `specs/rp-access`. Test first: the table and the
  "nobody by default" feature test red. Accept: all green; the existing root-validator scenario
  of `rp-service-api` still green in its file.
- [x] 1.5 The PR generator workflow ([D-5](design.md#d-5), DEC-7, DEC-8). Files:
  `.github/workflows/generator.yaml` (new), `Makefile` (`GENERATOR_SPLITS`,
  `test-generator-ci`, `coverage-combine-generator`, `.PHONY`), `tests/unit/tooling/test_lanes.py`
  (`test-generator-ci` added to `LANES`, `PARALLEL_LANES` and `LANES_WITHOUT_CONTAINERS`, not to
  the unit-only checks at `:131` and `:226`, design.md#d-5), `tests/unit/tooling/` (a test that
  `generator.yaml`, loaded with `yaml.safe_load`, has `paths:` covering every `inputs` path of
  every `rp-manifest.json`, a matrix of `GENERATOR_SPLITS` groups, and `run:` steps that call only
  make targets). Test first: that tooling test red (no workflow). Accept: green;
  `test_lanes.py` green with the new lane in its lists; `make test-generator-ci GROUP=1` collects between 25 % and
  42 % of the generator tests locally (counts in the report); branch protection on `develop` read with `gh api` and the new check confirmed not
  required (report it).
- [x] 1.6 The schema-driven session ([D-2](design.md#d-2), DEC-4, DEC-5). Files:
  `rdf_persistence/collaboration/services/schema_sessions.py` (new),
  `rdf_persistence/api/entrypoints/kit.py` (`Tenancy` from `schema_invariants`),
  `rdf_persistence/__init__.py` and `tests/unit/package/test_public_api.py` (the three names of
  D-2), `tests/fixtures/public-surface.json` (three rows by hand) and
  `tests/unit/package/test_public_surface.py` (`NAMES` raised by 3; no `make refresh-surface`),
  `docs/modules/ROOT/partials/reference/public-api.adoc` (by `make docs-reference`), unit tests in
  `tests/unit/collaboration/` for the first four scenarios of `specs/rp-aggregate-store` (the toy
  schema, the testkit's fake store), plus a schema without the discussion module and
  `limits=None`; the fifth, "the kit and the factory agree", in `tests/feature/` through the kit
  and the factory, by behaviour only (LD-1 in design.md#d-2). Test first: the
  duplicate-key and unknown-name tests red (no module). Accept: green; `make check-architecture`
  green (in `make check-quality`); `make check-docs` (in `make check-quality`) finds the reference
  fresh.
- [x] 1.7 Docs and example ([D-6](design.md#d-6)), after 1.2, 1.4, 1.5, 1.6. Files:
  `docs/modules/ROOT/pages/develop/testing.adoc`, `docs/modules/ROOT/pages/user-manual/store-and-read.adoc`,
  `docs/modules/ROOT/pages/user-manual/tenants.adoc`, `docs/modules/ROOT/pages/user-manual/access.adoc`,
  `docs/modules/ROOT/pages/user-manual/serve.adoc` (the settings example at `:124-130` and the
  environment form `RP_TENANT_CREATOR_ROLES`), `examples/toy-library/{app.py,try_it.py,sign_token.py,try_it.expected}`
  and `docs/modules/ROOT/pages/tutorials/toy-service.adoc` where a line it shows changes. Test first: `make check-example` red after
  1.4 (the example's creation answers 403). Accept: `make check-example` green; the docs gate
  (`make check-docs`, run by the checker) green; no consumer term in the pages.
- [x] 1.8 Close the stage (lead): scenario-map rows for every new test; `make check-all` and
  `make test-containers` (adapters untouched, so only `check-all` unless 1.2b touched an adapter);
  one review pass; the checker; PR into `develop` with the `feat!` commit carrying
  `BREAKING CHANGE: tenant creation is closed until tenant_creator_roles is set`; GitNexus
  `detect_changes` before the last commit.

## 2. After merge

- [x] 2.1 Trigger the nightly by hand on `develop` (`gh workflow run nightly.yaml --ref develop`)
  and record its generator job time and result in `evidence/timing.md` (lead). Accept: green.
  Green on the second run, after PR #793 (D-16); both runs in `evidence/timing.md`.
- [x] 2.2 Tell MWBv2's owner the setting to add and the change id to name (lead, through the
  owner; nothing sent without consent). The note is `evidence/consumer-note.md`, handed to the
  owner on 2026-12-04 to pass on.

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 1.1 ∥ [x] 1.3 ∥ [x] 1.5 · [x] 1.2 · ~~1.2b~~ · [x] 1.4 · [x] 1.6 · [x] 1.7 · [x] 1.8 · [x] 2.1 · [x] 2.2

## Verification

The spec scenarios of `specs/` each map to a test in `tests/audit/scenario-map.csv`; `make check-all`
green; the generator workflow green on the PR (it changes `Makefile` and `tests/generator/`); one
nightly green after merge; `openspec validate safe-defaults-and-green-nightly --strict` green.
