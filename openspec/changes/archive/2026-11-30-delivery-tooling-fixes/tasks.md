> Derives from: EPIC `delivery-tooling-fixes` (proposal.md), issues #560, #558, #557. Decisions: DEC-1 to DEC-9 and D-1 to D-6 (design.md).

Every code task: the failing test first, in the tier named; narrow checks `uv run pytest <file>` and
`make lint`; task gate `make test-changed check-quality`; commit body
`Refs: delivery-tooling-fixes <task> <DEC-n|D-n>`. Builders never commit, never run `make generate`,
`uv sync` or the full lanes; the lead does. No model change, no file under an `rp-manifest.json`
`inputs`. Two stages, one PR each. DEC-1 to DEC-9 accepted by the owner on 2026-11-30.

## 1. Stage 1: the checks, the fixer, the refactor and the value tests

Wave A: 1.1 ∥ 1.2 ∥ 1.3 ∥ 1.5 (disjoint files). Wave B: 1.4 (after 1.1, 1.3, 1.5: the map).
Wave C: 1.6.

- [x] 1.1 `check-map` (tooling; [D-1](design.md#d-1), DEC-1). Files: `tests/audit/refresh_map.py`,
  `Makefile` (`check-map` with `--allow-unmapped`, `check-all`),
  `tests/unit/tooling/test_refresh_map.py`. Test first: T1, T2. Accept: they pass; the existing
  tests of the file pass unchanged; `--check` opens the map read-only.
- [x] 1.2 The spec-link check and `make fix-spec-links` (docs tooling; [D-4](design.md#d-4),
  [D-5](design.md#d-5), DEC-4). Files: `docs/tools/check_docs.py`,
  `tests/unit/tooling/test_check_docs.py`. Test first: T3, T4. Accept: they pass; standard library
  only; `python3 -I docs/tools/check_docs.py --fix-spec-links` on the branch changes nothing (no
  spec link today). The Makefile target is 1.6's (1.1 holds the Makefile in wave A).
- [x] 1.3 The value-mapping tests (unit; [design.md#tests](design.md#tests), DEC-5). File:
  `tests/unit/persistence/test_mapper_values.py`. Test first: T5 to T8 (they pass at once: the
  code already behaves; a red one goes to the lead, never a production change). Accept: the
  builder lists the ids T8 removed and added, for 1.4.
- [x] 1.4 Groom the map (lead or builder; [DEC-2](design.md#dec-2)), after 1.1, 1.3, 1.5. File:
  `tests/audit/scenario-map.csv`. Re-key the 4 renamed rows and drop the 13 removed
  (`inputs/qa.md`); a scenario left with no row gets the replacing test, or goes to the lead; fix
  the 2 rows naming an unknown scenario; rows for T8's, T10's and 1.1's and 1.2's new tests by the
  rule of [D-2](design.md#d-2). Accept: `make check-map` (allowing unmapped) exits 0.
- [x] 1.5 The read state (services; [D-6](design.md#d-6), DEC-6). Files:
  `rdf_persistence/persistence/services/mapper.py`,
  `tests/unit/persistence/test_mapper_read_walk.py` (new). Test first: T10, green on the
  unchanged code; then remove the two `noqa` comments: `make lint` fails (PLR0913); then D-6.
  Accept: T10 and every test of `tests/unit/persistence/test_mapper*.py` pass with those files
  unchanged (`git diff` empty on them); `make lint` green with no `noqa` on `_read` or `_value`;
  public signatures of `Mapper` unchanged (`make check-quality`'s public-surface test).
- [x] 1.6 Docs and CHANGELOG (lead or docs builder; [DEC-7](design.md#dec-7)), after 1.1, 1.2.
  Files: `Makefile` (`fix-spec-links: ##` running `python3 -I docs/tools/check_docs.py
  --fix-spec-links`), `user-manual/files.adoc` (S5: l.167 per DEC-7; C1: rewrap l.179 under 100 columns),
  `develop/index.adoc` (rows for `check-map`, `fix-spec-links`; `check-all` = `check-quality`,
  `check-map`, `test`), `CHANGELOG.md` (*Unreleased*). Accept: `make check-docs` (checker).

Stage 1 close: review (one pass, `mapper.py` read for RISK-3) ∥ checker; fix to the floor;
`make check-all`; PR.

## 2. Stage 2: map every test, then make the check strict

Wave A: 2.1 ∥ 2.2 ∥ 2.3 (one chunk each, read-only mappers). Wave B: 2.4. Wave C: 2.5.

- [x] 2.1 Map chunk A, `tests/generator/**` and `tests/feature/**` ([D-2](design.md#d-2), DEC-9).
  The lead collects once at stage start and hands each mapper its unmapped ids and the rule.
  Output: rows only, returned to the lead. Accept: one row per given id; every `none` row has
  one of the four reasons.
- [x] 2.2 Map chunk B, `tests/unit/api` and `tests/unit/testkit` (as 2.1).
- [x] 2.3 Map chunk C, the rest (as 2.1).
- [x] 2.4 Check the mapping ([D-3](design.md#d-3), DEC-8), after 2.1 to 2.3. The lead merges the
  rows into `tests/audit/scenario-map.csv`; a second mapper per chunk maps 30 drawn ids blind;
  the lead compares and settles, logging `evidence/map-agreement.md` (per chunk: agreed, settled,
  re-mapped); no owner's sample (DEC-8). Accept: each chunk at least 27 of 30, or re-mapped once
  and passed; `make check-map` (allowing unmapped) exits 0 with no
  unmapped id.
- [x] 2.5 Strict (tooling; [D-1](design.md#d-1)), after 2.4. Files: `Makefile` (drop
  `--allow-unmapped`), `develop/index.adoc` (the `check-map` row), `develop/agents.adoc` (brief
  checklist: every new test gets its row in its stage), `CHANGELOG.md`. Accept: T9; `make
  check-all` green.

Stage 2 close: checker (the merge count, the agreement log) ∥ review of a sample of rows; PR.

## Roadmap

- [x] owner decides DEC-1 to DEC-7 · [ ] 1.1 ∥ 1.2 ∥ 1.3 ∥ 1.5 · [ ] 1.4 · [ ] 1.6 · [ ] stage 1
  close · [x] owner decides DEC-8, DEC-9 · [ ] 2.1 ∥ 2.2 ∥ 2.3 · [ ] 2.4 · [ ] 2.5 · [ ] stage 2
  close · [ ] the open-issue todos

## Open issues

Each is a todo: what is to be done, and why (R-0012).

- [x] **Owner decides DEC-1 to DEC-7**: done 2026-11-30; DEC-3, DEC-4, DEC-6 differ from the
  planner's recommendation (design.md). Why: the planner chose without the owner.
- [x] **Owner confirms DEC-8 and DEC-9**: done 2026-11-30; DEC-8 differs from the planner's
  recommendation (no owner's sample). Why: they set how the mapping is judged right and how a
  test with no scenario is marked.
- [x] **The `no requirement yet` rows** (RISK-6): done in `evidence/map-agreement.md`, "For the
  owner" (none left: the 2 first so marked have a requirement, D-14). After 2.4, list them for the owner, grouped by
  capability. Why: each is a behaviour the specs do not state.
- [ ] **#560**: when stage 2 merges, comment with the root cause, the 17 rows' fate, `check-map`
  and the mapped backlog; let that PR close it. Why: the issue asks for the cause and the backlog.
- [ ] **#558**: when stage 1 merges, comment naming `make fix-spec-links` and the check; let the PR
  close it. Why: the issue offered both, the owner took both (DEC-4).
- [ ] **#557**: when stage 1 merges, comment mapping W1, W2, W3, S4, S5, S6, C1 to their test or
  edit and DEC-5 to DEC-7; let the PR close it. Why: the issue lists seven checkboxes.

## Verification

Builders: `make test-changed check-quality`. The lead: `make check-all` per stage on the rebased
head (it runs `make check-map`; no adapter change, so no `make test-containers`); the checker:
`make check-docs`; `openspec validate delivery-tooling-fixes --strict`. The PLAN is gated
(`evidence/clarity-gate.md`).
