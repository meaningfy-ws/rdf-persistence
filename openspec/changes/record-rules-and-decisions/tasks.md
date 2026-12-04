> Derives from: EPIC `record-rules-and-decisions` (proposal.md), backlog row B2 of `toolkit-critical-review`. Decisions DEC-1 to DEC-16 (proposal.md), D-1 to D-7 (design.md). Owner's answers to Q-04 to Q-07, Q-16, Q-B2-1 to Q-B2-3: 2026-12-04, all as recommended (inputs/qa.md).

Every task: narrow checks `make lint` (no test file is edited, so no `uv run pytest`); task gate
`make lint check-quality`, once, in the background (P-0049). Commit body
`Refs: record-rules-and-decisions <task> <DEC-n>`. Builders never commit, never run by hand `make
test-fast`, `make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest
--testmon`; wait for a long command through its completion notice, never `tail --pid`, `tail -f …
| grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or `uv sync` in a
shared worktree. Nobody edits a file under `openspec/changes/archive/` (DEC-10); only the lead
writes `docs/rules/`, through `rules.py` (DEC-9, task 1.5).

**`rp-manifest.json` inputs.** No task edits one; `make generate` is not run.

**Scenario map.** Only task 1.3 edits `tests/audit/scenario-map.csv`; the lead re-keys the rows of
the removed requirement in 2.3.

## 0. Before the stage

- [x] 0.0 Shaping: the owner's answers folded in (2026-12-04); clarity gate run
  ([evidence/clarity-gate.md](evidence/clarity-gate.md)). The owner signed off the scenarios of
  the spec deltas on 2026-12-04.
- [x] 0.1 Lead: rebase `docs/record-rules-and-decisions` on `develop`; repeat
  [inputs/recheck.md](inputs/recheck.md) for the files this PLAN edits; `make reindex`. Accept: a
  drifted fact is folded into this PLAN first.

## 1. Stage 1: the record (one PR)

Wave A: 1.1 ∥ 1.2 ∥ 1.3 ∥ 1.4 (one builder each, or one builder in that order). Wave B (lead):
1.5, 1.6.

- [x] 1.1 Option B as principle and decision O-3 (DEC-1,
  [D-1](design.md#d-1-the-text-of-principle-2)). Files: `AGENTS.md` principle 2;
  `docs/modules/ROOT/pages/architecture/index.adoc` § Decisions taken (row O-3);
  `docs/modules/ROOT/pages/architecture/generation.adoc` § The decision (one sentence). Accept:
  the D-1 substance is present (contracts generated, behaviour configured, W3C forms named, today's
  state, the Working Draft risk); `make check-bindings` and `make check-docs` green.
- [x] 1.2 Superseded decisions (DEC-2, DEC-3, DEC-4,
  [D-2](design.md#d-2-the-superseded-table)). Re-read each seed row's archived
  change, then write `== Superseded decisions` on `architecture/index.adoc`; mark DEC-21 (summary
  row `:49-51` and `=== Commit policy strict`) superseded by `atomic-commit` and DEC-37's typed
  half (`:507`) dropped, in place on `background/soa/decisions.adoc`; `openspec/config.yaml`
  `context:` "Decisions so far" names the decisions table and the superseded table. Accept: each
  row cites `<change-id> DEC-n` both ways or is listed as unconfirmed for the PR body; a later
  change that keeps part of a decision reads "narrowed by …", not "superseded"; `make check-docs`
  green.
- [x] 1.3 Specs and map (DEC-6, DEC-11, DEC-12, DEC-13, DEC-14,
  [D-5](design.md#d-5-scenario-map-rows-dec-16), [D-7](design.md#d-7-the-altitude-paragraph-and-the-theme-column)).
  Confirm the two ADDED
  `rp-service-api` requirements against `api/entrypoints/router.py` (tenant listing),
  `tenancy/services/tenancy.py:878` and `api/entrypoints/kit.py:261` (`settings.base`, not the
  event envelope's `public_url` at `kit.py:336`), adjusting the delta text to the code in either
  direction (error matrix); add the D-7 altitude paragraph to `openspec/specs/README.md`; on
  `docs/modules/ROOT/pages/requirements/capabilities.adoc` remove the `soa-review` row and add the
  D-7 theme column; add scenario-map rows for each remaining unmapped requirement a test proves,
  and for each ADDED scenario to the tests of D-5's table. Accept: `openspec validate
  record-rules-and-decisions --strict` green; each new row names a test that exercises the
  requirement; the requirements with no test are listed in the report for 2.1.
- [x] 1.4 The archive ledger (DEC-10, [D-4](design.md#d-4-the-archive-ledger-dec-10)). Write `inputs/archive-ledger.md` in this change from
  `git log`, the PRs and later changes, for F-P2-009's lines, the other non-todo unticked boxes of
  the archive, and F-DOC-002's four targets. Accept: every row has an answer or "unknown" with what
  was searched; no archived file changed (`git diff --stat -- openspec/changes/archive` empty).
- [x] 1.5 Lead only, never a builder: the three record rules (DEC-9,
  [D-3](design.md#d-3-the-three-rules-dec-9)) written through `rules.py` with the owner's words of
  2026-12-04 as `source`. The owner's "as written" approved the wording (inputs/qa.md, Q-B2-2), so
  no `rule-learner` draft or rule card precedes it. `develop/agents.adoc` § Habits cites the new
  rule ids. Accept: three `docs/rules/P-00nn` files written by `rules.py`, each with that source;
  the PR still shows them to the owner.
- [x] 1.6 Lead: `pyproject.toml` `description` names library, generator and service kit (DEC-15);
  `persistence/services/session.py:1794` reads `(atomic-commit PD-2, PD-3)` (DEC-8, after GitNexus
  impact, docstring only, [D-6](design.md#d-6-one-stage-lead-heavy)). Accept: `make lint
  check-quality` green.

## 2. Close

Everything that edits this change's own files (2.1, 2.2) comes before the archive (2.3): once
archived, the change is history too (DEC-10).

- [x] 2.1 Lead: todos (R-0012) in this file, under a new `## Open issues`, for each requirement
  left without a test, each naming B3 and why. In `openspec/changes/README.md`, under
  `## The backlog, in order (reshaped 2026-11-12)`: if no subsection
  `### The review's backlog (shaped 2026-12-04)` exists yet (B1 or B15 may add it first), add it
  after `### The seventh wave (shaped 2026-12-01)`, with one line pointing to
  `archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md` § Backlog and the table
  columns of the seventh wave (`| # | Id | Appetite | Issues | Overlaps (merge order) | Needed by
  (MWB2) | State |`); then add this change's row (`record-rules-and-decisions`, SMALL, state
  "delivered") and the row `scenario-map-from-markers` (MEDIUM, overlaps "after B3", state "not
  shaped", DEC-7). Accept: each todo says what and why; both rows present.
- [x] 2.2 Lead: one review pass (SMALL), no checker (D-9 overrides
  [D-6](design.md#d-6-one-stage-lead-heavy)); fixes; reconcile the proposal (P-0004). Accept: no
  open finding.
- [ ] 2.3 Lead, in a second PR after the stage PR merges (D-8): `openspec archive
  record-rules-and-decisions --yes`, then `make fix-spec-links`; delete the empty
  `openspec/specs/soa-review/`; add the map rows of the two ADDED requirements and re-key those of
  the removed tenant-root requirement; `make check-all` once, in the background
  ([error matrix](design.md#error-matrix)); PR into `develop`, merged by the lead on green CI.
  Accept: green; the stage PR body lists any unconfirmed superseded row.

## Open issues

Requirements still without a test after task 1.3 (R-0012); each goes to B3 (test-suite work of
the review's backlog), since B2 adds no test (No-gos).

- [ ] B3: `rp-developer-checks` "Mutation testing runs on demand": no test runs or reads
  `make mutation`; add one that proves the target exists and runs on a named module.
- [ ] B3: `rp-developer-checks` "The coverage floor covers the adapters": no test reads the
  `.coveragerc` omit list; add one that refuses an omitted adapter.
- [ ] B3: `rp-developer-checks` "The lint selection is the Meaningfy template's": no test checks
  the ruff selection (`PT018` among it); add one over `ruff.toml`.
- [ ] B3: `rp-developer-checks` scenario "a test that serves no requirement": no test proves
  `make check-map` refuses a test with no row; add it beside the map tests.
- [ ] B3: `rp-release` "Releases are proposed from Conventional Commits and merged by a human"
  and "`main` holds the last release": met by the release-please workflow and a documented step,
  not by a test; they keep `declared, unbuilt` with this note (`record-rules-and-decisions`
  DEC-5) unless B3 finds a check worth writing.
- [ ] B3: four map rows are `medium` (a test proves part of the requirement), the first being
  `rp-catalogue` "Many aggregates are read by IRI" (page order, another class's IRI and an IRI
  given twice untested); the rows' `evidence` names what is missing.

## Roadmap

- [x] 0.0 · [x] 0.1 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 (1.1 to 1.4 in parallel) · [x] 1.5 ·
  [x] 1.6 · [x] 2.1 · [ ] 2.2 · [ ] 2.3

## Verification

`openspec validate record-rules-and-decisions --strict`, `make check-all` once before the PR, one
review pass and the checker; the PLAN clarity-gated in shaping
([evidence/clarity-gate.md](evidence/clarity-gate.md)).
