<!-- Parents: issue #597 (a tested examples/toy-library that the toy-service tutorial includes); the
     tutorial of #344 (`tutorials/toy-service.adoc`); `toy-service-without-workarounds` (#552 the
     generic transition routes, #553 `testkit.file_key`), whose re-scope (owner, 2026-11-30) moved
     the tutorial's rewrite, its replay test and its manual run here and superseded its DEC-8.
     Requirements: `rp-developer-checks` "CI runs the static checks and the tests in parallel
     jobs, without containers", "Every docs link resolves to a page and an anchor", "Every test is
     mapped to what it serves". No consumer change waits on it (D-12): the need is the toolkit's
     own tutorial. Seeds and what was read: inputs/seed.md. -->

# EPIC: A tested toy-library example that the toy-service tutorial includes

> **Priority (2026-11-30): low**, set by the developer. Shaped 2026-11-30 by the planner, owner
> away; planned 2026-12-01 (`design.md`, `tasks.md`). The questions below (Q-1 to Q-10, and Q-11 to
> Q-16 in `inputs/qa.md`) are answered by DEC-1 to DEC-13 of *Key decisions*, decided by the owner
> on 2026-12-01, as recommended.

**Golden-thread parent:** the tutorial `tutorials/toy-service.adoc` (#344) and the toolkit parts
`toy-service-without-workarounds` delivers (#552, #553). This EPIC turns the tutorial's code into a
project that runs on every PR, and makes the page show that project's files.

**Order.** Built after `toy-service-without-workarounds` merges into `develop`: the example uses
`POST/GET .../{id}/transitions` and `file_key`, which do not exist before.

## Appetite

**MEDIUM.** One new artefact (a small example project and its runner), one make target, one CI
job, one new docs check (includes resolve, with the docs build failing on a warning), and the
rewrite of one tutorial to include the example's files. No change to `rdf_persistence/` or
`rdf_persistence_generation/`; the test toy in `tests/` is not touched. Two stages (`tasks.md`):
the example and its gate; then the include check and the tutorial.

## Why

The toy-service tutorial is the toolkit's first full contact with a reader, and its code exists
only as prose: nothing runs it. It was checked by hand against `develop` after 0.20.0 and has
drifted before; it still teaches two workarounds the toolkit no longer needs once #552 and #553
land (its own `/moves` route; tokens printed by the server process). The earlier plan (DEC-8 of
`toy-service-without-workarounds`) was a feature test replaying the tutorial's story over the
*test* toy, which proves the toolkit but not the page: the reader's `app.py` could still be wrong.
The test toy cannot be what the reader copies: it is a fixture with many modules, TypeScript,
goldens and a `reader` role where the tutorial has `reviewer`.

## Solution outline

- **An example project** at `examples/toy-library/`, symlinked into the docs' examples (DEC-6),
  holding what the tutorial's step 1 lays out: a `pyproject.toml` with its `[tool.rp-generate]`
  table and its own `uv.lock`, `uml/prefixes.yaml`, `models/` (the converter's output for the
  tutorial's drawing: DEC-1), `app.py`, `try_it.py`, `sign_token.py` (DEC-11), and the expected
  output of `try_it.py` as a file. It is the tutorial's code, with no route of its own (the generic
  `.../transitions`) and no token printing (`file_key("toy-key.pem")`, `sign_token.py`).
- **It runs as a reader runs it.** `make check-example` (DEC-3) syncs the example's own
  environment against the local toolkit, locked (DEC-2), generates and checks the generated code
  (DEC-4), runs `try_it.py` and compares its output with the expected file (UUIDs aside), and
  checks that a token `sign_token.py` signs in another process is accepted by the app. A CI job
  runs the target on every PR.
- **The tutorial's drawing is proved too.** A generator test draws the tutorial's step-2 model
  with `QeaBuilder`, converts it with `rp-uml2linkml` as step 3 does, and asserts the output equals
  the example's `models/` and the report the page shows (Q-1).
- **The tutorial includes, never copies.** Every code, model, report and output block of
  `toy-service.adoc` comes from the example by `include::` with tags (Q-5); the prose about drawing
  in EA stays prose. `make check-docs` fails when an include names a file or a tag that does not
  exist (Q-5).
- **The live server stays a manual check**, run once at delivery and recorded: start `app.py`,
  sign with `sign_token.py`, `curl`, restart, the same token still accepted (DEC-8).

## How it succeeds, how it fails, and how that is checked

Written test-first, in the order the PLAN will keep.

| It succeeds when | It fails when | Checked by |
|---|---|---|
| A toolkit change that breaks what the tutorial teaches fails the PR that makes it | the example only runs nightly or by hand, and the page drifts again | the CI job on every PR (DEC-3); a scratch branch renaming the transitions route turns it red (`tasks.md` 1.6) |
| `try_it.py` prints what the page shows | the expected output and the page differ, or the comparison is so loose it passes anything | the page includes the expected-output file itself; the comparison masks UUIDs only, and a test feeds it a wrong status line and sees it fail |
| A token from `sign_token.py` in a second process is accepted | the key file is not shared, or the test signs in the same process and proves nothing | a subprocess runs `sign_token.py`; the app verifies in another process |
| The page's drawing instructions yield the example's model | the EA prose and `models/` drift; a reader's conversion gives other files | the `QeaBuilder` test compares the converter's output with `models/` file by file |
| Every include on the page resolves | a renamed file or tag leaves a blank block on the site, which Antora builds without failing | the new include check in `make check-docs`, with a test that a missing tag fails it |
| The example is generic and lint-clean | a consumer term or a lint error enters the example | `examples` added to the consumer-term scan and to `PYTHON_PATHS` |
| The test toy is untouched and still the toolkit's fixture | the example and the toy are merged, or the toy gains the tutorial's roles | `git diff --stat tests/fixtures tests/toy_service.py` is empty at the end of the epic |

## Open questions (answered by *Key decisions*; the shaping's text kept as asked)

Each gives the context, the options, and one recommendation with its reason.

**Q-1. Where the model comes from.** The tutorial draws the model in EA and converts the binary
`.qea`. The repository holds no `.qea`: the UML converter's tests build one in `tmp_path` with
`QeaBuilder` (PD-24, "no binary is checked in"), which can draw every element step 2 asks for.
- (a) Commit a `.qea` drawn in EA, and convert it in the example's run. Real, but a binary no review
  can read, editable only with EA, against PD-24.
- (b) Commit `models/` (the converter's output) and keep the EA step as prose only. Simple; nothing
  checks that the prose yields those files.
- (c) Commit `models/` as the converter's output, **and** a generator test that draws step 2 with
  `QeaBuilder`, converts it and compares with `models/` and the report.
- *Recommended: (c).* It proves steps 2 and 3 of the page without a binary in the repository and
  keeps PD-24; the cost is one test in `tests/generator/` (the nightly lane).

**Q-2. How the example depends on the toolkit.** The tutorial names it by git branch; the example
must test the toolkit of the PR.
- (a) A path dependency (`rdf-persistence = { path = "../..", editable = true }`) in the example's
  own `pyproject.toml`, its own environment.
- (b) A uv workspace member of the root project: one lock, but the root environment gains the
  example's dependencies and its `pyproject.toml` shows `workspace = true`, which no reader can use.
- (c) The released version: it tests the last release, not the PR, and cannot run before the
  routes of #552 are released.
- *Recommended: (a).* It is what a reader's project looks like with one line changed; the page
  shows the `[project]` and `[tool.rp-generate]` regions by tag and states the git source line in
  prose. A probe (inputs/seed.md) locked in 0.5 s and synced in 0.1 s with a warm cache.

**Q-3. Which make target and CI job run it, and how long it may take.**
- (a) A target `make check-example` and a new parallel job "Example" in `ci.yaml`, on every PR,
  `timeout-minutes: 10`; budget 3 minutes on a cold runner.
- (b) The target in the nightly workflow only.
- (c) The target folded into the existing "Spec, docs and generated code" job.
- *Recommended: (a).* The change that breaks the tutorial is a toolkit PR; nightly finds it after
  the merge. A job of its own fails alone and names the example. The budget is checked on the first
  CI run and recorded; above it, the PLAN revisits caching before cutting the check.
  The CI requirement of `rp-developer-checks` lists the jobs, so it is MODIFIED in the PLAN.
  `docs.yaml` also gains `examples/**` in its paths (an included file changed is a docs change).

**Q-4. Generated code: committed or generated at test time.**
- (a) Generated at test time, git-ignored (as the getting-started example is); the target runs
  `rp-generate` then `rp-generate --check`.
- (b) Committed, and checked by `make check-freshness` and `check-generated` like the test toy.
- *Recommended: (a).* The reader generates it in step 4; committing it doubles the toy's churn on
  every generator change and is never read. The `.gitignore` must cover `generated/` and
  `migrations/`, or `make check-generated` fails on untracked `**/generated/**` files.

**Q-5. How the tutorial includes code, and how the includes are checked.**
- (a) `include::example$toy-library/<file>[tag=<name>]` with `tag::`/`end::` comments in the
  example's files, one region per block the page shows.
- (b) Whole files, one include per file.
- *Recommended: (a)*, as `getting-started.adoc` already does; `app.py` is shown in parts. **Check:**
  `check_docs.py` gains an include check: every `include::example$`/`partial$` target exists in the
  component and every named tag has its `tag::`/`end::` pair; a test feeds it a missing file and a
  missing tag. Antora alone does not fail the build on a missing include.

**Q-6. Where the example lives** (found while shaping). Antora's `example$` reads only
`docs/modules/ROOT/examples/`; the issue asks for `examples/toy-library/` at the root.
- (a) `docs/modules/ROOT/examples/toy-library/`, beside `getting-started/`; no Antora trick.
  But `ci.yaml` ignores `docs/**`, so the CI job must be told to run on it (a `paths` exception or
  a separate workflow trigger).
- (b) `examples/toy-library/` at the root, and a symlink `docs/modules/ROOT/examples/toy-library`
  to it. Antora 3 is expected to follow symlinks in a worktree and a git tree; not yet verified.
- (c) `examples/toy-library/` and a copy step before the docs build: a second copy to drift.
- *Recommended: (a)*, the existing convention and the smallest moving part; the first task of the
  PLAN sets `ci.yaml` to run the job when that folder changes. If the developer prefers the issue's
  root `examples/`, (b) after a one-task spike that builds the site with the symlink.

**Q-7. Whether the example's checks are part of `make check-all`.**
- (a) Yes: `check-all` runs `check-example`. (b) No: CI and the target only.
- *Recommended: (a).* The repository's rule is "green locally means green in CI"; the target takes
  seconds once the uv cache is warm, and it runs outside the pytest queue. Builders still never
  run `check-all`.

**Q-8. What is automated and what stays manual.**
- (a) Automate `try_it.py` and the cross-process token; the live server (uvicorn, `curl`, a
  restart) is one `@manual` acceptance run at delivery.
- (b) Automate the live server too: start uvicorn on a free port, wait, call, restart.
- *Recommended: (a).* The live server adds a process, a port and a wait to every PR for what
  `uvicorn.run(app)` already does; the key-sharing it would prove is proved across processes
  without it.

**Q-9. Whether the scenario map covers the example's tests.** `make check-map` judges what the root
`pytest` collects (`testpaths = tests`).
- (a) The example's own run is a make target (a script, not root pytest), out of the map; the
  generator test of Q-1 and the include-check tests live in `tests/` and get rows like any test.
- (b) The example's checks as pytest tests under `tests/` (as `test_getting_started_example.py`),
  mapped, run in the root environment.
- *Recommended: (a).* The example must run in its own environment to prove its `pyproject.toml`;
  a test in the root environment would not. Every test in `tests/` stays mapped (the map is
  strict), and the PLAN states the example's checks in the spec delta, not in the map.

**Q-10. What becomes of the getting-started example** (found while shaping). It pins the toolkit at
`v0.7.0`, is not linted, and is tested in the root environment.
- (a) Leave it as it is; this epic does not touch it. (b) Move it under the same make target.
- *Recommended: (a)* for this epic, and an issue to align it later (it is a cut of the test toy,
  checked by its own test). The stale `v0.7.0` pin is raised as a separate issue.

## Key decisions

Each answers a question above or in `inputs/qa.md` round 2. Every one: **decided by the owner on
2026-12-01, as recommended**; the options of its question not chosen are rejected (for Q-6, the
shaping's (a) is rejected for (b)). Evidence ids P1 to P8 are the probes of
`inputs/code-facts.md`. The PLAN is `design.md` + `tasks.md`.

- **DEC-1** (Q-1 c) Commit `models/` as the converter's output; a generator test draws step 2 with
  `QeaBuilder` and compares byte for byte. Evidence: P1 (the report equals the page's).
- **DEC-2** (Q-2 a, Q-12 a) Editable path dependency `../..`; the example's `uv.lock` committed and
  synced `--locked`; `make lock` and release-please refresh it. Evidence: P5.
- **DEC-3** (Q-3 a) `make check-example` and a ci.yaml job `example` with Python and uv only,
  `timeout-minutes: 10`, a 3-minute budget. Evidence: P2 (about 15 s warm).
- **DEC-4** (Q-4 a) Generated code and migrations generated at check time, git-ignored.
- **DEC-5** (Q-5 a) Tagged includes; the converter's files and the expected output whole; an
  include check in `check_docs.py`. Evidence: P1, P7.
- **DEC-6** (Q-6 **b**, changed from the shaping's a) `examples/toy-library/` at the root and a
  symlink from `docs/modules/ROOT/examples/toy-library`. Evidence: P6; `ci.yaml` ignores `docs/**`.
- **DEC-7** (Q-7 a) `make check-all` runs `check-example`.
- **DEC-8** (Q-8 a) The live server stays one `@manual` run at delivery. Evidence: P3.
- **DEC-9** (Q-9 a) The example's run is a make target; the runner's unit tests and the drawing
  test are mapped.
- **DEC-10** (Q-10 a) The getting-started example is untouched; its `v0.7.0` pin becomes an issue.
- **DEC-11** (Q-11 b) The token script is `sign_token.py`, not `token.py`. Evidence: P4 (stdlib
  `token` shadowed).
- **DEC-12** (Q-13 a, Q-14 a) Escape the include shown as syntax in `user-manual/generate.adoc`;
  `make build-docs` fails on an Asciidoctor warning. Evidence: P7.
- **DEC-13** (Q-15 a) `try_it.py` lists the moves (`GET …/transitions`) before its final read.
  Evidence: P2; the archived change's D-4 worked example.

## Rabbit-holes

- **Merging the example with the test toy.** They differ on purpose: the test toy
  (`tests/fixtures/library/`, `tests/toy_service.py`) is the toolkit's fixture with many modules,
  TypeScript, goldens and a `reader` role, generated in the root project and served by a test
  harness; the example is the tutorial's smallest service (`Library`, `Book`, `LibraryAccess`,
  roles `librarian` and `reviewer`, the `review` workflow), a project of its own that a reader
  copies. Sharing a model between them couples every toy change to the page.
- **Drawing in EA for real.** The EA user interface is prose; only what the converter reads is
  proved (Q-1).
- **Byte-exact output.** Tenant ids, ETags and times differ on every run; the comparison masks
  UUIDs only, and `try_it.py` prints no ETag or time.
- **Antora symlinks** (DEC-6): no spike left; probe P6 built a symlinked examples folder from the
  worktree and from the git tree with the repository's Antora 3.1.14.
- **A cold CI runner.** The first sync downloads LinkML and its tree; if the budget breaks, cache
  uv's folder before cutting any check.

## No-gos

- No change to `rdf_persistence/`, `rdf_persistence_generation/`, the test toy or its goldens. A
  toolkit gap the example finds is a new issue, not a fix here.
- No committed `.qea` or other binary model.
- No example in the wheel or sdist (already true: the build ships two packages).
- No second example and no rework of the getting-started example (Q-10).
- No Fuseki, Zitadel or Docker in the example: the fakes only, as the tutorial says.
- No live-server automation in CI (Q-8).
- No consumer terms in the example, its tests or the page.

## Risks (from this work's own context)

The risks are RISK-1 to RISK-6 of `design.md` (*Risks / Trade-offs*), the one numbering; the
shaping's five are superseded there: its route-or-signature risk ended when
`toy-service-without-workarounds` merged (re-read in `inputs/code-facts.md`); its lock risk is
design RISK-1 with DEC-2; its key-file risk is design RISK-5; its docs-only risk is closed by the
include check and DEC-6 (the example is not under `docs/**`); its gate-time risk is design RISK-4.

## Open issues (todos)

- [x] **Owner decides DEC-1 to DEC-13** and the design's risks: decided on 2026-12-01, as
  recommended (`evidence/signoff.md`).
- [x] **`toy-service-without-workarounds` merged** into `develop` (archived 2026-12-01). Why: the
  example needs its routes and `file_key` (Order).
- [ ] **Getting-started pins `v0.7.0`**: open an issue to bring its `[tool.uv.sources]` to a
  current tag. Why: a reader who copies it gets `v0.7.0` while `develop` is at 0.22.0 (Q-10).
- [ ] **#597**: when the PR of this epic merges, let it close the issue and say which of Q-1, Q-3
  and Q-6 were decided how. Why: the issue asked for `examples/toy-library/` and named Q-1 and Q-3.
- [ ] **#344**: comment that the tutorial's workarounds are gone and its code is tested. Why: the
  workarounds were found while writing it.

---

## What Changes

- `examples/toy-library/` (DEC-6): `pyproject.toml`, `uv.lock`, `.gitignore`, `uml/prefixes.yaml`,
  `models/`, `app.py`, `try_it.py`, `try_it.expected`, `sign_token.py`; the symlink
  `docs/modules/ROOT/examples/toy-library` to it.
- `docs/tools/check_example.py`: the runner (DEC-3), with its unit tests.
- `Makefile`: `check-example`, in `check-all` (DEC-7); `lock` also locks the example (DEC-2);
  `examples` in `PYTHON_PATHS`; `build-docs` with `--log-failure-level=warn` (DEC-12).
- `.github/workflows/ci.yaml`: the `example` job; `docs.yaml`: `examples/**` in `paths`;
  `release-please-config.json`: the example's lock as an extra file (DEC-2).
- `docs/tools/check_docs.py`: the include check (DEC-5) and `examples` in the consumer-term scan,
  with their tests; `tests/changed.py`: a hint for `examples/`; `tests/unit/tooling/test_lanes.py`:
  six CI jobs, the build flag.
- `tests/generator/`: the test that draws the tutorial's model and compares the conversion (DEC-1).
- `docs/modules/ROOT/pages/tutorials/toy-service.adoc`: steps 1 to 7 include the example's files;
  no own route, no token printing, `sign_token.py` in step 7; `develop/testing.adoc` names the new
  target; `user-manual/generate.adoc` l.260 escaped (DEC-12).
- `tests/audit/scenario-map.csv`: rows for the new tests in `tests/`; `CHANGELOG.md`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-developer-checks`: ADDED "The toy-library example runs as its tutorial shows it" and "Every
  docs include resolves"; MODIFIED "CI runs the static checks and the tests in parallel jobs,
  without containers" (the `example` job).

## Impact

The `Makefile`, two workflows, `release-please-config.json`, `docs/tools/check_docs.py`, a new
`docs/tools/check_example.py`, `tests/changed.py`, tests in `tests/unit/tooling/` and one generator
test, three docs pages (`tutorials/toy-service.adoc`, `develop/testing.adoc`,
`develop/index.adoc`) and a one-line escape in a fourth, a new example folder with its lock and a
symlink. No library, generator, adapter, port, migration or public-API change.

## Reconciliation (as delivered, 2026-12-03)

| Shaped | Delivered | PR |
|---|---|---|
| The example project (DEC-1, DEC-2, DEC-4, DEC-6, DEC-11, DEC-13) | `examples/toy-library/` as D-1; `try_it.py` prints ten lines; key file and generated code git-ignored | #743 |
| The drawing proved (DEC-1, Q-1 c) | `tests/generator/integration/test_toy_library_example.py`; the report equals the page's five lines byte for byte | #743 |
| `make check-example`, in `check-all`, CI job `example` (DEC-3, DEC-7) | as D-2 and D-3; job 38 s cold, 35 s warm (budget 3 min); a scratch PR renaming the routes turned it red naming line 3 (`evidence/ci-time.md`) | #743 |
| `make lock` and release-please refresh the example's lock (DEC-2) | as D-3 | #743 |
| Includes checked (DEC-5) | `check_includes` in `make check-docs`; a scratch PR dropping `tag::service[]` turned the docs job red naming the tag | stage-2 PR |
| The build fails on a warning (DEC-12) | `build-docs --log-failure-level=warn`; `generate.adoc`'s syntax include escaped; `docs.yaml` runs on `examples/**` | stage-2 PR |
| The tutorial includes, never copies (DEC-5, DEC-6, DEC-13) | every code, model, report and output block included, except shell commands, `curl` and the git sources line; no `/moves`, no printed tokens; the site built from a clone with every include rendered | stage-2 PR |
| The live server stays manual (DEC-8) | M1 run once, three scenarios pass (`evidence/acceptance.md`); the developer's verdict pending | stage-2 PR |
| The test toy untouched | `git diff --stat` of `tests/fixtures` and `tests/toy_service.py` empty for each stage against its merge base with `develop` (other PRs changed fixture manifests meanwhile) | both |

**Differences from the shape, with the reason.**
- `develop/index.adoc` also changed (it named the old `check-all` and five PR jobs; stage-1 review
  W1).
- `tests/changed.py` gained a helper, `_own_check`, to keep `classify` under the complexity limit.
- The review set: stage 1 one L2+L3 pass (P-0005), stage 2 two grouped runs as the epic's full
  review (`design.md` *Delivery decisions*).
- Not delivered here, as planned: the issues of *Open issues* (the `v0.7.0` pin, `make build-docs`
  in a linked worktree) and the #344 comment, drafted by the lead for the developer to file; a
  testkit gap found in review (no exported issuer, `app.py` copies `https://idp.test`) is drafted as
  an issue too (No-gos: no toolkit change here).

The spec delta (`specs/rp-developer-checks/spec.md`) is true of the code as merged.
