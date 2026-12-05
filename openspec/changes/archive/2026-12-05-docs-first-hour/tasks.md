> Derives from: EPIC `docs-first-hour` (proposal.md), backlog B15 of `2026-12-04-toolkit-critical-review`. Decisions: DEC-1 to DEC-12 (proposal.md), D-1 to D-15 (design.md), page tables in page-map.md. Q-09 and B15-Q1 to B15-Q5 answered by the owner on 2026-12-04, as recommended (inputs/qa.md). Clarity gate: evidence/clarity-gate.md.

Every task: the failing test first where the task changes tooling, in the tier named, seen red for
the reason the test names; narrow checks `uv run pytest <file>` (the edited test file only) and
`make lint`; task gate `make lint check-quality`, once, in the background (P-0049), which holds
`make check-docs`. A docs-only task runs `make check-docs` as its narrow check. Commit body
`Refs: docs-first-hour <task> <D-n>`. Builders never commit, never run by hand `make test-fast`,
`make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait for
a long command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a
`timeout` around a wait; only the lead runs `make generate` or `uv sync` in a shared worktree. The
builder of an example task may run `make check-example`: it syncs only the examples' own
environments. Every brief pastes the checklist of `develop/agents.adoc#brief`. Docs tasks load
`technical-writing`; pages are written in British English, no em dash. `make build-docs` is run by
the lead in the main checkout or a `git clone` under `temp/` (linked worktrees cannot build).

**`rp-manifest.json` inputs.** No task edits one; `make generate` is not run by this change.

**Scenario map.** Every new or moved test gets its row in `tests/audit/scenario-map.csv`; each
ADDED or MODIFIED scenario is named by at least one row. Builders list their test ids; the lead adds
the rows (1.7, 4.7).

**Review set (MEDIUM, `develop/agents.adoc#challenge`).** Per stage: one checker pass against the
briefs and `evidence/docs-owed.md`, and one L2+L3 review pass. Once at the end: the full review.
Cold reader: stage 1 (first-api) and stage 4 (G6), the `@manual` scenarios of
[features/docs_first_hour_manual.feature](features/docs_first_hour_manual.feature).

## 0. Before stage 1

- [x] 0.1 Planner: the owner's answers to Q-09 and B15-Q1 to B15-Q5 (2026-12-04) folded into
  proposal.md, design.md and this file.
- [x] 0.2 Planner: the clarity gate on design.md + tasks.md, logged in `evidence/clarity-gate.md`.
- [x] 0.3 Lead: the owner signs off the spec scenarios (`specs/rp-developer-checks/spec.md`) and
  the `@manual` feature: signed off on 2026-12-04.
- [x] 0.4 Lead: branch `docs/docs-first-hour` from `develop`, re-read inputs/recheck.md rows for
  stage 1 ([RISK-1](design.md#risks--trade-offs)), `make reindex`. Accept: the facts still hold, or
  the drift is folded in first.

## 1. Stage 1: the first hour (PR 1)

Wave A: 1.1. Wave B: 1.3. Wave C: 1.2 ∥ 1.4 ∥ 1.5. Wave D: 1.6, 1.7 (lead).

- [x] 1.1 Runner modes, key file and token request (tooling; [D-2](design.md#d-2)). Files:
  `docs/tools/check_example.py`, `tests/unit/tooling/test_check_example.py` (l.88-99 rewritten, T3
  added). Test first: T3. Accept: T3 green; `make check-example` on `toy-library` passes in place,
  same steps.
- [x] 1.2 Pin rule and release move (tooling; [D-3](design.md#d-3)), after 1.3. Files:
  `docs/tools/check_docs.py`, `tests/unit/tooling/test_check_docs.py`, `release-please-config.json`.
  Test first: T1. Accept: T1 green; `make check-docs` green on the example of 1.3.
- [x] 1.3 The example (example; [D-1](design.md#d-1), [D-5](design.md#d-5)), after 1.1. Files:
  `examples/first-api/*` (with a `.gitignore`: `.venv/`, `generated/`, `migrations/`, `*.pem`,
  `__pycache__/`), the symlink `docs/modules/ROOT/examples/first-api`,
  `tests/generator/integration/test_first_api_example.py` (moved from
  `test_getting_started_example.py`). The old `docs/modules/ROOT/examples/getting-started/` stays until 1.5 (the old page includes it).
  Test first: `python3 -I docs/tools/check_example.py examples/first-api` red (no `app.py`). Accept:
  it passes; with `try_it.expected` line 1 edited it fails naming line 1 (edit undone); `git status`
  shows no generated files.
- [x] 1.4 Wiring (tooling, CI; [D-2](design.md#d-2), [D-4](design.md#d-4)), after 1.3. Files:
  `Makefile` (`check-example` runs both, `check-example-release`), `.github/workflows/nightly.yaml`
  (job `example-release`), `tests/unit/tooling/test_lanes.py`. Test first: T4. Accept: T4 green;
  `make help` lists both targets.
- [x] 1.5 The tutorial (docs; [D-1](design.md#d-1), [D-5](design.md#d-5), DEC-3), after 1.3. Files:
  `pages/tutorials/first-api.adoc` (new, alias `tutorials/getting-started.adoc`; part 1 install,
  model, generate; part 2 serve, token, create and read over HTTP, OpenAPI page; "where next"); removal
  of `tutorials/getting-started.adoc` and `docs/modules/ROOT/examples/getting-started/`; `nav.adoc`
  and `index.adoc` rows re-pointed; `tutorials/toy-service.adoc` labelled "the EA-first path";
  `questions.adoc`; `README.md:54`. Accept: every block that shows a file is an include (shell
  commands stay literal, D-20); `make check-docs` green.
- [x] 1.6 Lead: M1 of the `@manual` feature (cold read of `first-api.adoc`; [D-1](design.md#d-1))
  → `evidence/cold-read.md`; fix and read again until nothing is stuck; `make build-docs`.
  Done as the stage's cold read (two reads, none stuck); the owner runs M1 itself at acceptance.
- [x] 1.7 Lead: scenario-map rows (T1, T3, T4, T5), `CHANGELOG.md` *Unreleased*,
  `evidence/docs-owed.md` stage-1 rows ([D-1](design.md#d-1) to [D-5](design.md#d-5)); checker and
  L2+L3 pass; `make check-all`; PR 1. After the next release: M4 (`make check-example-release`),
  recorded in `evidence/acceptance.md`. Done as PR #779 (review set per D-16); M4 is the owner's at
  acceptance (`v0.28.0` exists: the lead's run passed on 2026-12-04, PR body).

## 2. Stage 2: the structure (PR 2)

Wave A: 2.1. Wave B: 2.2 ∥ 2.3. Wave C: 2.4, 2.5 (lead).

- [x] 2.1 Moves with aliases (docs, test constant; [D-8](design.md#d-8),
  [page-map.md#moves](page-map.md#moves) rows 1 to 14, DEC-9). Files: the moved pages, every page
  with an xref to them, `README.md:24,55,57`, docstrings of
  `rdf_persistence/testkit/{selection_data,run_queue,changed_tests}.py`,
  `tests/unit/tooling/test_adopt_validators.py:1`, `tests/unit/testkit/test_adopt_step6.py:1`,
  `tests/unit/tooling/test_old_paths_gone.py:32` (`MIGRATION_NOTE` → `howto/change-model.adoc`,
  [D-10](design.md#d-10)). Test first: `uv run pytest tests/unit/tooling/test_old_paths_gone.py` red
  after the move, green with the constant. `INSTALL.md:5` (stage re-read, D-23). Accept:
  `git grep 'user-manual/'` finds only aliases, archived changes, spec examples, the PLANs of other
  changes and `CHANGELOG.md` history (D-23); `make check-docs` green.
- [x] 2.2 The how-to index absorbs the manual (docs; [D-8](design.md#d-8), page-map row 15, DEC-2),
  after 2.1. Files: `howto/index.adoc` (the "Build an application" ordered list, then by task),
  removal of `user-manual/index.adoc`, its aliases carried. Accept: every former manual step is one
  list item linking its page.
- [x] 2.3 Navigation and start page (docs; [D-6](design.md#d-6), [D-7](design.md#d-7), DEC-1), after
  2.1. Files: `nav.adoc`, `index.adoc`. Accept: the nav matches
  [page-map.md#navigation](page-map.md#navigation); the 34 background pages sit under "Archive";
  the start page has three doors and names the four kinds; `check_nav` green.
- [x] 2.4 Lead: `questions.adoc` links checked (F-DOC-014 kept: every product page linked); M3 of
  the `@manual` feature on the built site ([D-8](design.md#d-8)); `docs-owed.md` rows. Done: every
  product page linked; the built site (clone under `temp/`, no warnings) redirects all 19 old paths to pages that exist,
  M3's three rows included; the owner runs M3 at acceptance.
- [x] 2.5 Lead: checker and L2+L3 pass ([D-6](design.md#d-6) to [D-8](design.md#d-8)); `make
  check-all`; PR 2. Done as PR #790 (review set per D-16: two grouped runs, F-3 to F-6 fixed;
  checker fail on one item, fixed per D-26; D-25 the OpenTelemetry break).

## 3. Stage 3: the splits (PR 3)

Wave A: 3.1 ∥ 3.2 ∥ 3.4 (disjoint pages). Wave B: 3.3 (after 3.1: both edit `howto/settings.adoc`)
∥ 3.5 (pages in-flight changes edit). Wave C: 3.6 (lead). Rows are those of [page-map.md#splits](page-map.md#splits).

- [x] 3.1 The upgrade page (docs, test constant; [D-10](design.md#d-10), rows 3, 7 (§ 4), 9). Files:
  `reference/upgrade-notes.adoc` (new), `howto/change-model.adoc`, `howto/store-and-read.adoc`,
  `howto/settings.adoc` § 4, `CHANGELOG.md` intro, `tests/unit/tooling/test_old_paths_gone.py:32`
  (→ `reference/upgrade-notes.adoc`). Test first: that test red after the move, green with the
  constant. Accept: no "Changed in" or upgrade section left in a how-to.
- [x] 3.2 Model and generate (docs; [D-9](design.md#d-9), rows 1, 2, 4, 5). Files: `howto/model.adoc`,
  `howto/generate.adoc`, `howto/uml-to-linkml.adoc`, `howto/migrate.adoc`, new
  `reference/{schema-rules,rp-generate,rp-uml2linkml,migration-files}.adoc`.
- [x] 3.3 Serve and settings (docs; [D-9](design.md#d-9) rows 6, 7 (§ 1), 8; [D-15](design.md#d-15)
  `id_source`, escaping). Files: `howto/serve.adoc`, `howto/settings.adoc`, `howto/iri-policy.adoc`,
  `reference/http-api.adoc`, `reference/settings.adoc` (new).
- [x] 3.4 Data, collaborate, operate (docs; [D-9](design.md#d-9) rows 10 to 12;
  [D-15](design.md#d-15) time targets). Files: `howto/access.adoc`, `howto/dump-restore.adoc`,
  `howto/observability.adoc`, new `reference/{access-rules,tenant-archive,telemetry}.adoc`,
  `howto/summaries-lookup-and-streams.adoc`.
- [x] 3.5 Explanation and contributor pages (docs; [D-9](design.md#d-9) rows 13 to 16;
  [D-15](design.md#d-15) testing), after a rebase on `develop` ([RISK-2](design.md#risks--trade-offs)).
  Files: `architecture/index.adoc`, `architecture/data-flows.adoc`, `reference/rules-and-checks.adoc`
  (new), `architecture/generation.adoc` (how-to part out; `[#revision]` stays until 4.4),
  `develop/index.adoc`, `develop/testing.adoc:101-103`, `reference/index.adoc`.
- [x] 3.6 Lead: every new page's question in `questions.adoc`; checker reads each split page against
  its row ([D-9](design.md#d-9), `docs-owed.md`); L2+L3 pass; `make build-docs`; `make check-all`;
  PR 3. Then the cut decision of DEC-11 against the days spent ([Size](design.md#size)), recorded in
  design.md.

Every task of 3.1 to 3.5 accepts on: the "Out" text of its rows is gone from the page and present
in its target, moved not rewritten; every xref to a moved anchor re-pointed; `make check-docs` green.

## 4. Stage 4: freshness and decision history (PR 4)

Wave A: 4.1. Wave B: 4.2 ∥ 4.3 ∥ 4.4 ∥ 4.5. Wave C: 4.6. Wave D: 4.7 (lead).

- [x] 4.1 The tag rule (tooling; [D-11](design.md#d-11)), with `ENFORCE_PAGE_TAGS = False` (archive
  pages only) and the 34 background pages tagged `archive`. Files: `docs/tools/check_docs.py`,
  `tests/unit/tooling/test_check_docs.py`, `background/soa/**`. Test first: T2 (with the constant
  set to `True` in the test).
- [x] 4.2 Page check: start, tutorials, how-to (docs; [D-12](design.md#d-12)). Files: those pages'
  headers; fixes of facts; `evidence/page-check.md` rows; `:page-revised:` removed where present.
- [x] 4.3 Page check: reference, explanation, contributor (docs; [D-12](design.md#d-12)). As 4.2.
- [x] 4.4 ADRs from the decision log (docs; [D-13](design.md#d-13); cut line DEC-11). Files:
  `adr/adr-006-*.adoc` onwards, `adr/index.adoc`, `architecture/open-decisions.adoc` ("Now" column,
  `:page-quadrant: archive`, nav to Archive: 35), `architecture/generation.adoc` (`[#revision]` out),
  `nav.adoc`. Accept: every row of the log names an ADR or what superseded it.
- [x] 4.5 The LinkML-first how-to (docs; [D-14](design.md#d-14); cut line DEC-11). Files:
  `howto/linkml-from-diagrams.adoc`, `howto/index.adoc`, `nav.adoc`, `questions.adoc`.
- [x] 4.6 The rule in force (tooling, docs; [D-11](design.md#d-11), [D-12](design.md#d-12)), after
  4.2 to 4.5. Files: `ENFORCE_PAGE_TAGS` removed, `develop/agents.adoc#revised`, `AGENTS.md:122`.
  Accept: `make check-docs` green with the rule on every page; `make check-bindings` green.
- [x] 4.7 Lead: M2 of the `@manual` feature ([D-14](design.md#d-14)); scenario-map rows (T2);
  `CHANGELOG.md`; ~~full review once (the epic's end)~~ (dropped by D-16: every stage had all five
  lenses); `make build-docs`; `make check-all`; PR 4 (#811); acceptance M1 to M4
  (`evidence/acceptance.md`); archive the change.

## Open issues (R-0012)

- [x] Hand to B16 at archive: replace the hand-written `reference/{http-api,settings,rp-uml2linkml,rp-generate}.adoc`
  text with generated output (DEC-6), the `rp_prefixes` include, the reference rewrites (DEC-5).
  Why: this EPIC moves the text only. Handed: `docs-generated-reference` plans each (its tasks
  1.x and 2.x; proposal "Hand-off from `docs-first-hour`"), and its Open issues name this page
  check's B16 todos.
- [x] Hand to B17: `tutorials/first-react-app` continues from first-api's "where next". Why: D-Q3.
  Handed: `docs-client-side` task 2.3 writes `tutorials/first-react-app.adoc` after this change.
- [x] Toolkit, not this EPIC: `install_service` takes `rules` with no default, so the first-api
  example carries a one-role roles file. Filed as #782 (D-22). When it lands, the tutorial's step 4
  and the roles file may go.
- [x] Toolkit, not this EPIC: a model without `rp_provenance` generates with "no problems", then the
  relay logs `a pending activity cannot be decoded` on every write. Filed as #781 (D-19, D-22).
  When it lands, revisit the sentence on `rp_provenance` in `tutorials/first-api.adoc` step 2.

## Roadmap

0.3 → 0.4 → 1.1 → 1.3 → 1.2 ∥ 1.4 ∥ 1.5 → 1.6 → 1.7 → 2.1 → 2.2 ∥ 2.3 → 2.4 → 2.5 → 3.1 ∥ 3.2 ∥ 3.4
→ 3.3 ∥ 3.5 → 3.6 → 4.1 → 4.2 ∥ 4.3 ∥ 4.4 ∥ 4.5 → 4.6 → 4.7

## Verification

T1 to T5 and the existing tooling tests green; `make check-example` with both examples;
`make check-docs` per task, `make build-docs` and `make check-all` per stage; M1 to M4 recorded;
`openspec validate docs-first-hour --strict`.
