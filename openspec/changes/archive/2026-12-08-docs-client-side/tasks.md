> Derives from: EPIC `docs-client-side` (proposal.md), backlog B17 of `2026-12-04-toolkit-critical-review`. Decisions: DEC-1 to DEC-6 (proposal.md; DEC-1 to DEC-5 are the developer's answers to B17-Q1 to B17-Q5, 2026-12-05, inputs/qa.md), D-1 to D-6 (design.md), tables in page-list.md. Clarity gate: evidence/clarity-gate.md.

Every task: the failing test first where it changes tooling, seen red for the reason the test names;
narrow checks `uv run pytest <file>` (the edited test file only) and `make lint`; task gate
`make lint check-quality`, once, in the background (P-0049), which holds `make check-docs`. A
docs-only task runs `make check-docs` as its narrow check. Builders never commit, never run by hand
`make test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or `uv sync`
in a shared worktree. The builder of an example task may run `make check-example`. Every brief
pastes the checklist of `develop/agents.adoc#brief`. Docs tasks load `technical-writing`; British
English, no em dash, generic terms only. Commit body `Refs: docs-client-side <task> <D-n>`.

**`rp-manifest.json` inputs.** No task edits one; this change runs no `make generate`. The example's
own `rp-generate` run belongs to `make check-example`.

**Scenario map.** T1 and T2 get rows in `tests/audit/scenario-map.csv`; each ADDED scenario is named
by one row (the lead, 1.5 and 2.6).

**Review set (SMALL).** Per stage: one checker pass against the briefs and this file, one L2+L3
review pass. Cold reader: stage 2, `@manual` M1 and M2.

## 0. Before stage 1

- [x] 0.1 Lead: the owner answers B17-Q1 to B17-Q5 ([design.md#open-questions](design.md#open-questions));
  answers go to `inputs/qa.md`. Done 2026-12-05: (a) for each, as recommended; no re-plan.
- [x] 0.2 Lead: the owner signs off `specs/rp-developer-checks/spec.md` and
  `features/docs_client_side_manual.feature` ([design.md#tests](design.md#tests)). Signed off
  2026-12-05.
- [x] 0.3 Lead: `docs-first-hour` is merged (all four stages); branch `docs/docs-client-side` from
  `develop`; `make reindex`. Accept: `nav.adoc` holds B15's sections ([RISK-1](design.md#risks--trade-offs)).
  Done 2026-12-05: archived as `2026-12-05-docs-first-hour`; branch from `457fc5e37`.

## 1. Stage 1: the frame (PR 1)

Wave A: 1.1. Wave B: 1.2 ∥ 1.3. Wave C: 1.4, 1.5 (lead).

- [x] 1.1 Register rule (tooling; [D-1](design.md#d-1), [D-2](design.md#d-2)). Files:
  `docs/tools/check_docs.py` (`PAGES_OWED`, `check_pages_owed`, added to `main`),
  `tests/unit/tooling/test_check_docs.py`. Test first: T1, red with `AttributeError` (no
  `check_pages_owed`). Accept: TC table green.

  | ID | Input (planted under `tmp_path`) | Expected |
  |---|---|---|
  | TC-1.1-1 | no register file | `docs/pages-owed.toml: missing` |
  | TC-1.1-2 | row without `nav` | `page 1: missing nav` |
  | TC-1.1-3 | same `path` in two rows | `page 2: path howto/a.adoc twice` |
  | TC-1.1-4 | change `b`, only `archive/2026-01-01-ab/` exists | `names no change b` |
  | TC-1.1-5 | change `b` active, page absent | no failure |
  | TC-1.1-6 | `archive/2026-01-01-b/`, page absent | `b is archived but owes howto/a.adoc` |
  | TC-1.1-7 | page present, `xref:howto/a.adoc[` under `.Reference`, row `nav` `How-to: x` | `howto/a.adoc: in nav under Reference, register says How-to: x` |
  | TC-1.1-8 | page present under its section, change archived | no failure |
  | TC-1.1-9 | change `b` both active and in `archive/2026-01-01-b/`, page absent | no failure (active wins) |
  | TC-1.1-10 | page present, not in `nav.adoc` | no rule-3 failure (`check_nav` reports it) |
  | TC-1.1-11 | page listed as `xref:howto/a.adoc#x[` under its section | no failure |
  | TC-1.1-12 | `path = "howto/a.md"` | `page 1: path howto/a.md is not .adoc` |
  | TC-1.1-13 | `change = 3` | `page 1: change is not a string` |
  | TC-1.1-14 | `gap = "X1"`; then `gap = "-"` | `page 1: gap X1 is not G<n> or -`; then no failure |
  | TC-1.1-15 | page `index.adoc` listed before any title, row `nav` `(top)` | no failure |

- [x] 1.2 The register (data; [D-1](design.md#d-1)), after 1.1. Files: `docs/pages-owed.toml`, rows
  1 to 7 of [page-list.md](page-list.md#the-registers-first-rows-task-12). Accept: `make check-docs`
  green. A row failing because its change shipped without the page: the lead decides at once, per
  [design.md#error-matrix](design.md#error-matrix) row 1 (write the page in this PR, or reassign the
  row to a named change with the reason in the PR body); no row is left red.
- [x] 1.3 The written rule (docs; [D-3](design.md#d-3)). Files: `develop/agents.adoc` (`[#pages-owed]`
  and the link in "Where the work lands"), `questions.adoc` ("Which pages must a change ship?").
  Accept: `make check-docs` green.
- [x] 1.4 Lead: checker and L2+L3 pass against [D-1](design.md#d-1) to [D-3](design.md#d-3);
  `make check-all`; `CHANGELOG.md` *Unreleased*; PR 1. Done: #836 (handover.md, stage 1).
- [x] 1.5 Lead: scenario-map row for T1 ([design.md#tests](design.md#tests)). One row, DD-3.

## 2. Stage 2: the two unclaimed pages (PR 2)

Starts when `typed-ts-client` is archived and in a tagged release (the nightly `example-release`
runs the example against the pinned tag, which must hold `typescript-client`), and
`generator-boundary` stage 3 is merged; if one is not,
the lead ships the ready page alone and the other in a stage 3 ([design.md#error-matrix](design.md#error-matrix),
"a stage-2 prerequisite late").
Wave A: 2.0. Wave B: 2.1, then 2.2. Wave C: 2.3 ∥ 2.4. Wave D: 2.5, 2.6 (lead).

- [x] 2.0 Lead: re-read B7's merged D-3 (`createRpClient`, `pages`, `orThrow`), its pins and
  `rp-openapi` usage, and B10's merged artefact table; fold any drift into D-4 and D-6 as a
  *Delivery decision* ([RISK-3](design.md#risks--trade-offs)).
- [x] 2.1 Runner step `web` and the `node_modules` skip (tooling; [D-4](design.md#d-4)). Files:
  `docs/tools/check_example.py`, `tests/unit/tooling/test_check_example.py`,
  `docs/tools/check_docs.py` (`code_files`), `tests/unit/tooling/test_check_docs.py`. Test first: T2.
  Accept: TC table green.

  | ID | Input | Expected |
  |---|---|---|
  | TC-2.1-1 | example with `web/package.json` | `npm ci`, `npm run gen`, `npm run typecheck` run in `web/`, in that order, after `generate and check` |
  | TC-2.1-2 | example without `web/` (`toy-library`) | no `npm` call |
  | TC-2.1-3 | `npm` not on `PATH` | exit 1, `check-example: web: npm not found`, before any `uv` call |
  | TC-2.1-4 | `npm run typecheck` exits 2 with an error on stdout | exit 1, `check-example: web: ...` showing that stdout line |
  | TC-2.1-5 | git-tag example copied with a `web/node_modules/` | the copy has no `node_modules` |
  | TC-2.1-6 | `examples/x/web/node_modules/p/a.ts` and `examples/x/web/src/b.ts` | `code_files()` holds `b.ts`, not `a.ts` |

- [x] 2.2 The example (example, CI; [D-4](design.md#d-4)), after 2.1. Files:
  `examples/first-api/pyproject.toml`, `examples/first-api/web/*`, `examples/first-api/.gitignore`,
  `.github/workflows/ci.yaml` (job `example`), `.github/workflows/nightly.yaml` (job
  `example-release`). Test first: `make check-example` red at step `web` (no `web/`). Accept: it
  passes; an edit of `Books.tsx` that sends a field the model lacks fails at `typecheck` (edit
  undone); `git status` shows no generated file; `tutorials/first-api.adoc` part 1 unchanged on the
  built page (its includes name tags that exclude `typescript`).
- [x] 2.3 G2 page (docs; [D-5](design.md#d-5)), after 2.2. Files: `tutorials/first-react-app.adoc`,
  `nav.adoc` (`Start here`), `questions.adoc`, `tutorials/first-api.adoc` ("Where next").
  Header: `:page-quadrant: tutorial`, `:page-checked:` the delivery date (B15 task 4.6's rule),
  `:description:` one sentence (B16's `llms.txt` reads it on every nav page). Accept: every file
  block is an `include::`; `make check-docs` green (rule 3 holds row 6).
- [x] 2.4 G8 page (docs; [D-6](design.md#d-6)). Files: `architecture/generate-and-configure.adoc`,
  `nav.adoc` (`Explanation`), `questions.adoc`. Header: `:page-quadrant: explanation`,
  `:page-checked:`, `:description:`, as in 2.3. Accept: one row per artefact written by a step of
  `rdf_persistence_generation/steps.py` and by `rp-openapi`; each row's last column an xref;
  `make check-docs` green.
- [x] 2.5 Lead: M1 and M2 of the `@manual` feature ([D-5](design.md#d-5), [D-6](design.md#d-6))
  → `evidence/cold-read.md`; fix and read again until nothing is stuck; `make build-docs` (main
  checkout or a clone under `temp/`).
- [x] 2.6 Lead: scenario-map row for T2; checker and L2+L3 pass against [D-4](design.md#d-4) to
  [D-6](design.md#d-6); `make check-all`; CHANGELOG; PR 2; then archive (rows 6 and 7 hold at once).
  Done: PR 2 is #1036 (DD-11; `make check-all` green, in its body); the archive is its own PR.
- [x] Acceptance: accepted by the owner on 2026-12-09; the `AGENTS.md` principle 2 wording
  (below) corrected the same day.

## Open issues (R-0012)

- [x] B17-Q1 to B17-Q5: the owner's answers (0.1). Answered 2026-12-05, (a) each.
- [x] ~~B9 (`gated-sparql-graphql`) registers its SPARQL and GraphQL how-tos, because DEC-6 lets only
  a change on `develop` own a row.~~ Moved at archive to `gated-sparql-graphql/tasks.md` § Open
  issues.
- [x] ~~B11 (`react-layer`) registers its pages and plans the update of `tutorials/first-react-app.adoc`,
  because DEC-5 hands that update to it.~~ `react-layer` is archived; the tutorial's update is W10-6
  (#1020) in `openspec/changes/README.md`.
- [x] ~~AGENTS.md principle 2 still says roles and workflows are "not yet derived from the model";
  B10 generates them from the schema's annotations (DD-11). The owner decides the wording; AGENTS.md
  is outside this change's plan.~~ Moved at archive to B17's row in `openspec/changes/README.md`,
  for the owner's decision; corrected on 2026-12-09 with the owner's acceptance.
- [x] ~~Rows 1 to 5 move with their pages if their changes rename them in delivery ([D-3](design.md#d-3)).~~
  Held by rules 2 and 3 of `check_pages_owed` on every PR; nothing is left to this change.
- [x] ~~The leads of `typed-ts-client` (2.4), `mcp-surface` (2.4, 3.4), `generator-boundary` (3.4)
  and `split-the-api-kit` (4.5, 5.5) are told the nav section of their row (page-list.md rows 1 to
  5), because their plans say only "the nav" and rule 3 holds them to the row.~~ Moot: all five
  pages are on `develop` under their rows' sections, and `make check-docs` passes.

## Roadmap

Stage 1 after B15; stage 2 after B7 and B10 stage 3; archive after stage 2. Later EPICs are held by
the rule, not by this change.

## Verification

`make check-docs` (rule and register), `make check-example` (the `web` step), `make check-all` per
stage, M1 and M2 in `evidence/cold-read.md`.
