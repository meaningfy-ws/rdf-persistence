# Re-check of the findings against develop (RISK-1 of the review)

Secondary input, never groomed. The findings were made at `1431881bb`; re-checked on 2026-12-04 at
`a6768f990` (branch `docs/docs-first-hour`, off `develop`). Since the pin, five commits touched
`docs/modules/ROOT/` (`git log 1431881bb..HEAD -- docs/modules/ROOT`): the toy-service tutorial now
includes the tested `examples/toy-library` (6d757f7c0, 40cd6c23d), `check-docs` fails an include
that does not resolve (712a9dfe9), and small edits to `develop/index.adoc`, `develop/testing.adoc`,
`architecture/generation.adoc` and `user-manual/generate.adoc`. No page was added or removed: the
site still has 89 pages, 34 of them under `background/soa/`, the same set as the review's page map.

Summary: 10 still true, 2 changed (still open, new evidence), 1 already fixed (dropped), 2 info
(kept as constraints, not re-run).

| Finding | Status | Evidence now |
|---|---|---|
| F-DOC-003 tutorial pins `v0.7.0` | still true | `docs/modules/ROOT/examples/getting-started/pyproject.toml:12` `tag = "v0.7.0"`; `VERSION` `0.27.0`, latest tag `v0.27.0`; `tests/generator/integration/test_getting_started_example.py:24-34` runs the example in process against the working tree, never against the tag |
| F-DOC-004 first hour ends in memory | still true | `index.adoc:16-17` ("see it work" → getting-started, "build an application" → the 14-step manual); `tutorials/getting-started.adoc:108-187` ends at "store a book and read it back"; serving is `user-manual/serve.adoc` (step 12); `tutorials/toy-service.adoc:2` needs Enterprise Architect |
| F-P4-018 benchmark first hour runs over HTTP | still true | same work as F-DOC-004 |
| F-DOC-006 genres mixed, release notes in how-tos | still true | `user-manual/store-and-read.adoc:788` "Changed in 0.3.0"; `user-manual/change-model.adoc:46-60` `[#upgrade-notes]`; `howto/settings.adoc:219` "4. Moving from the old keywords" |
| F-DOC-008 `:page-revised:` lost its meaning | still true | 14 pages carry it (13 under `user-manual/`, plus `architecture/data-flows.adoc`), all line 3; rule at `develop/agents.adoc:232-236`; `AGENTS.md:121-122` names it |
| F-DOC-009 background study in the product nav | still true | 34 files under `background/soa/`; `nav.adoc:60-107` "Background: state of the art (not commitments)"; `index.adoc:25` links it as "know why these choices" |
| F-DOC-011 measurement log in `develop/index.adoc` | changed | moved to `develop/index.adoc:111-188` ("How long the checks take", dated rows such as l.151, l.176); still a running log |
| F-DOC-012 decision history in explanation pages | still true | `architecture/generation.adoc:119-120` `[#revision] == Revision of 2026-11-05 (accepted)`; `architecture/open-decisions.adoc` D-1 to D-13 in one table (l.31 onwards); in-flight `fine-grained-access` and `graphql-read-api` cite `open-decisions.adoc` |
| F-DOC-013 every cited toolkit name exists (info) | not re-run | kept as the baseline of the page check in stage 4 (its method: backticked names against the packages) |
| F-DOC-014 `questions.adoc` indexes every page (info) | not re-run | kept as a constraint: every moved, split or new page keeps or adds its question (AGENTS.md "A new docs page adds the question it answers") |
| F-P2-012 toy-service tutorial carries two workarounds | **already fixed** | #597 closed ("A tested examples/toy-library that the toy-service tutorial includes"); change `2026-12-03-toy-library-example` archived; `tutorials/toy-service.adoc` now includes `example$toy-library/...` and teaches the generic `.../transitions` and `sign_token.py`. Dropped from scope |
| F-P0-010 testing page says "a few minutes" | still true | `develop/testing.adoc:101-103` "… the job "example" (`make check-example`), a few minutes in all"; B3 will change the times again, so the fix names the durations table, not a number |
| F-P3-011 six built behaviours on no page | changed | escaping is now named in passing (`architecture/index.adoc:257` "escaped terms", `architecture/api.adoc:251` "escaped literal"); `id_source` (`rdf_persistence/api/entrypoints/kit.py:183`) and the catalogue's time targets (`300 ms` / `95th`) are still on no page outside `background/`. Scope: the three public ones F-P3-011 names (`id_source`, the time targets, one sentence on the escaping rule in the reference) |

## Stage re-reads (task 0.4)

| Stage | Date, commit | Drift folded in |
|---|---|---|
| 1 | 2026-12-04, `9e05eca44` | release 0.28.0 is out (`VERSION` `0.28.0`, tag `v0.28.0`): the example pins `v0.28.0`. The rows for F-DOC-003, F-DOC-004, the token step and the release-please extra-files still hold; no commit since `a6768f990` touched the getting-started tutorial, `check_example.py`, the Makefile or the workflows |
| 2 | 2026-12-04, `77001d3f2` | the rows for the moves hold (13 pages under `user-manual/`, `requirements/capabilities.adoc` with its alias, `architecture/models.adoc`; every xref to them is a full `xref:<folder>/<page>`, 329 in all, none relative); since stage 1 only `architecture/index.adoc` changed (class-hierarchy-parts, #783). New: `INSTALL.md:5` links `user-manual/install.adoc` (added to 2.1). The plans of four in-flight changes (`enforcement-in-the-core`, `generator-boundary`, `module-size-and-layers`, `safe-defaults-and-green-nightly`) name `user-manual/` paths: their own text, left to them (D-23); the aliases keep their links working. `CHANGELOG.md:1236` is history, left |
| 3 | 2026-12-04, `e9d227672` | the rows for the splits hold: since stage 2 (`9cebebf97`) develop changed tests and one plan only (#793), no page of page-map.md's Splits. `develop/index.adoc` "How long the checks take" is now l.112-189 (F-DOC-011, row 16); `architecture/data-flows.adoc` `== Rules and checks` still l.1234-1371 (row 14). `id_source` and the time targets are still on no page (F-P3-011); the targets are NFR-performance-efficiency-06 |
| 4 | 2026-12-05, `9e2de5aa6` | since stage 3 (`e9d227672`) only this change's own commits and three edits to `architecture/index.adoc` (layer order, by `module-size-and-layers`) touched `docs/`; nothing under `background/`, `architecture/open-decisions.adoc` or `architecture/generation.adoc`. The rows for F-DOC-008 (14 pages carry `:page-revised:`), F-DOC-009 (34 background pages), F-DOC-012 (`[#revision]` at `generation.adoc:120`, the log's 13 rows) hold. `class-hierarchy-parts` is archived, so the hand-over's item on its `design.md` is dropped (archived changes are never edited). 64 product pages, not 55: stage 3 added ten reference pages and stage 2 merged one |

## Other facts found on develop that shape the PLAN

| Fact | Where | Consequence |
|---|---|---|
| `CHANGELOG.md` exists, Keep-a-Changelog form, enforced by `check-docs` | `CHANGELOG.md:8` `## [Unreleased]`, `:37` `## [0.27.0] - 2026-12-02`; `docs/tools/check_docs.py:406` `check_changelog`; `rp-developer-checks` "The CHANGELOG has a section for the released version" | Q-09: the history already has a home; the upgrade page holds steps only |
| `check-docs` rules are declared in a living spec | `openspec/specs/rp-developer-checks/spec.md` (requirements at l.98, 262, 348, 367, 484, 521) | the two new `check-docs` rules are ADDED requirements: `skip_specs: false`, delta in `specs/rp-developer-checks/` |
| `page-aliases` already used and understood by `check-docs` | `architecture/commits.adoc:2`, `user-manual/index.adoc:3`; `check_docs.py:138` `ALIASES` | moved pages keep old URLs and xrefs the same way |
| The site is built from `develop` | `docs/antora-playbook.yml:11` `branches: [develop]` | a page can run ahead of the last release; the release-pinned run (B15-Q2) catches it |
| A tested example pattern exists | `examples/toy-library/`, `docs/tools/check_example.py`, `make check-example`, CI job `example` (`.github/workflows/ci.yaml:89-102`), release-please bumps its lock (`release-please-config.json` extra-files) | the first-api example reuses it rather than a second mechanism |
| `check_example.py`'s token step is toy-specific | `docs/tools/check_example.py:27-40` `ACCEPTS_TOKEN` posts to `/libraries` | the runner needs the example's route as input (D-4) |
| Code and tests name manual paths | docstrings `rdf_persistence/testkit/selection_data.py:1`, `run_queue.py:10`, `changed_tests.py:3`; `tests/unit/tooling/test_adopt_validators.py:1`, `tests/unit/testkit/test_adopt_step6.py:1`; `tests/unit/tooling/test_old_paths_gone.py:32` `MIGRATION_NOTE` exempts `user-manual/change-model.adoc` | the moves and the upgrade-notes split edit these (text only; the last is a test constant) |
| `README.md` links manual and tutorial paths | `README.md:24, 54-57` | updated with the moves |
| Spec scenarios name a manual path as an example | `rp-developer-checks/spec.md:358, 363` (`user-manual/tenants.adoc`, `user-manual/index.adoc`) | examples only, still valid through aliases; left as is |
| In-flight changes plan edits to pages this EPIC splits | `module-size-and-layers`: `architecture/generation.adoc`, `architecture/index.adoc`, `develop/agents.adoc`, `develop/index.adoc`, `user-manual/generate.adoc`; `class-hierarchy-parts`: `generation.adoc`, `architecture/index.adoc`; `fine-grained-access`, `graphql-read-api` cite `open-decisions.adoc`; `ldes-view` edits `questions.adoc` | RISK-2: rebase per stage; those splits go in the last stages |
| Reference rewrites of the page map are generated work | page map rows `reference/index.adoc`, `reference/http-api.adoc` ("generated from OpenAPI"); split targets `reference/rp-uml2linkml`, `reference/settings` marked generated | left to B16; this EPIC moves the hand-written text only (DEC-6) |
| `rp_prefixes.mmd` include (F-DOC-016) | backlog row B16 | out of scope here, though § 5 of the synthesis listed it under EPIC 1: the backlog row the owner approved wins |
