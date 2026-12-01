> Derives from: EPIC `spec-grooming-guarded-behaviour` (proposal.md), issue #635. Decisions: DEC-1 to DEC-8 (proposal.md), D-1 to D-4 (design.md).

Specs and the scenario map only: no code, no test, no generated file, so no `rp-manifest.json`
input is edited and no task waits on `make generate`. The lead does every task except the stage
checks 1.4 and 2.6, which the checker runs (a SMALL stage of one file each; no builder). Guards, as for any builder: never run by hand `make test-fast`,
`make test`, `make test-changed`, `make check-all`, `make test-seed` or `pytest --testmon`; wait
for a long command through its completion notice, never `tail --pid`, `tail -f … | grep -m1` or a
`timeout` around a wait; only the lead runs `make generate` or `uv sync`. Commit bodies
`Refs: spec-grooming-guarded-behaviour <task> <D-n>`. Two stages, one PR each. Every decision was
decided by the owner on 2026-12-01, as recommended (`inputs/qa.md`).

**Gates** (`AGENTS.md`). Task gate, after each of 1.2, 2.1 and 2.5: `make lint check-quality`, in
the background; `check-quality` includes `check-spec-docs`, which reads the living specs, so after
the archive (2.3) it judges the merged texts. Full gate, once per stage before its PR, by the lead:
`make check-all` (it also runs `make check-map`). Waived, with the reason: narrow checks
(`uv run pytest <file>`: no test file is edited), `make test-containers` (no adapter changes),
`make test-seed` (no builder runs `make test-changed`).

## 0. Open questions (R-0012)

- [x] 0.1 Q-1, Q-2 decided (2026-12-01): the outcome kinds and the five implementation details
  as recommended (DEC-1, DEC-2).
- [x] 0.2 Opened as #656 (2026-12-01). The follow-up issue for row 4: how a string slot reads an IRI, leaning
  to refuse it as undecodable stored data, naming the class and the slot, as a tagged literal is
  (Q-3, DEC-6). Here row 4 maps at requirement level and no requirement states the reading. Why:
  the owner decided "no requirement, follow-up issue" on 2026-12-01; the issue is code work.
- [x] 0.3 Q-4, Q-5 decided (2026-12-01): the split by subject, MEDIUM in both stages.
- [x] 0.4 Q-6, Q-7 decided (2026-12-01): a new requirement for `rp_loaded_graph`'s check; the
  candidates of [`proposal.md#candidates`](proposal.md#candidates) are not re-mapped.
- [x] 0.5 Q-8 decided (2026-12-01): the moved sentences are generalised, as
  `inputs/moves.md#moves` lists (DEC-8).

## 1. Stage 1: the 26 rows

- [x] 1.1 Branch `docs/spec-grooming-guarded-behaviour` from `develop`; `openspec validate
  spec-grooming-guarded-behaviour --strict`. Accept: valid.
- [x] 1.2 Re-map the 26 rows of `tests/audit/scenario-map.csv` by [`design.md#rows`](design.md#rows),
  [D-1](design.md#d-1) and [D-2](design.md#d-2) ([D-4](design.md#d-4): the table script or Edit).
  Accept: the diff touches those 26 rows only; each N or E row names its requirement (and scenario
  where the table gives one); each I row's evidence starts `implementation detail:`.
- [x] 1.3 `make check-map` (about 40 s, in the background). Accept: exit 0, one line.
- [x] 1.4 Stage check by the checker: each scenario of the stage-1 deltas against the assertions
  of its test (RISK-3). Accept: no scenario claims what its test does not assert.

## 2. Stage 2: the test-control boundary (DEC-4, DEC-5, DEC-8)

- [x] 2.1 Re-map the 99 rows by R-1 to R-9 ([`design.md`](design.md#overlap),
  [D-3](design.md#d-3), [D-4](design.md#d-4)). Accept: 82 rows of `tests/unit/testkit/` name
  `rp-testkit`; 17 other rows name the four new `rp-developer-checks` requirements; no row names a
  removed requirement; `test_the_listing_is_empty_on_the_base_branch_with_a_clean_tree` names the
  scenario "no changed path".
- [x] 2.2 `make check-map`. Accept: exit 0.
- [x] 2.3 Archive: `openspec archive spec-grooming-guarded-behaviour`, then `make fix-spec-links`.
  Accept: the change is under `openspec/changes/archive/`; the living specs hold the ADDED and
  MODIFIED texts and none of the eight REMOVED requirements of `rp-developer-checks`.
- [x] 2.4 `make check-map` again (RISK-2) and `make check-docs`. Accept: both exit 0.
- [x] 2.5 Groom the two Purpose lines at archive review (spec-stewardship): `rp-testkit` adds
  "the test queue, the seed, the changed-tests planner and the memory plugin a project runs";
  `rp-developer-checks` adds "how this repository's Makefile and classifier use the testkit's test
  control". Accept: `openspec validate --strict` over the specs passes.
- [x] 2.6 Stage check by the checker against [`inputs/moves.md#moves`](inputs/moves.md#moves) (RISK-1): each
  old sentence (H1 to T4) is in its listed home, worded as the old text with only the listed
  change; no other sentence of test control is in both capabilities. Accept: every row of the
  table holds; any difference is a finding.

## Roadmap

- [x] 0.1 · [x] 0.2 · [x] 0.3 · [x] 0.4 · [x] 0.5 · [x] 1.1 · [x] 1.2 · [x] 1.3 · [x] 1.4 (PR 1)
- [x] 2.1 · [x] 2.2 · [x] 2.3 · [x] 2.4 · [x] 2.5 · [x] 2.6 (PR 2; 2.6's findings in D-6)

## Verification

`openspec validate --strict`, `make check-map` before and after the archive, `make lint
check-quality` per task, `make check-all` per stage, `make check-docs`, and the checker's two stage
checks; the clarity gate scores this PLAN (≥ 9/10).
