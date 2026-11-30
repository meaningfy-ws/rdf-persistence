> Derives from: EPIC `delivery-tooling-fixes` (proposal.md), issues #560, #558, #557. Decisions: DEC-1 to DEC-7 and D-1 to D-4 (design.md).

Every task: the failing test first, in the tier named; narrow checks `uv run pytest <file>` and
`make lint`; task gate `make test-changed check-quality`; commit body
`Refs: delivery-tooling-fixes <task> <DEC-n|D-n>`. Builders never commit, never run `make generate`,
`uv sync` or the full lanes; the lead does. No model change, no file under an `rp-manifest.json`
`inputs`. One stage. DEC-1 to DEC-7 are proposed: the owner confirms them before the first brief.

## 1. Stage 1: the map checked, the spec links checked, the value tests tightened

Wave A: 1.1 ∥ 1.2 ∥ 1.3 (disjoint files). Wave B: 1.4 (after 1.1 and 1.3: both feed the map).
Wave C: 1.5.

- [ ] 1.1 `check-map` and the scoped `refresh-map` (tooling; [D-1](design.md#d-1),
  [D-2](design.md#d-2), DEC-1, DEC-3). Files: `tests/audit/refresh_map.py`, `Makefile`
  (`check-map`, `check-all`), `tests/unit/tooling/test_refresh_map.py`. Test first: T1, T2, T3.
  Accept: they pass; every existing test of the file passes unchanged under the autouse fixture of
  D-2 (no test depends on the checkout's git state); `--check` opens the map read-only.
- [ ] 1.2 The spec-link check (docs tooling; [D-4](design.md#d-4), DEC-4). Files:
  `docs/tools/check_docs.py`, `tests/unit/tooling/test_check_docs.py`. Test first: T4. Accept: T4
  passes; `make check-docs` green on the branch (no spec link today); standard library only.
- [ ] 1.3 The value-mapping tests (unit; [design.md#tests](design.md#tests), DEC-5, DEC-6, D-3).
  Files: `tests/unit/persistence/test_mapper_values.py`,
  `rdf_persistence/persistence/services/mapper.py` (the two `noqa` comments only). Test first: T5 to
  T8 (they pass at once: the code already behaves; a red one is a finding for the lead, never a
  production change). Accept: `git diff rdf_persistence` shows two comment lines; the builder
  lists the test ids T8 removed and added, for 1.4.
- [ ] 1.4 Groom the map (lead or builder; [DEC-2](design.md#dec-2), T9), after 1.1 and 1.3. File:
  `tests/audit/scenario-map.csv`. Re-key the 4 renamed rows (`inputs/qa.md`), drop the 13 removed;
  for each dropped row, say whether its (capability, requirement, scenario) keeps another row, and
  bring a bare one to the lead with the candidate successor; re-key T8's split ids, one row per
  rule. Accept: `make check-map` exits 0; `make refresh-map` changes no row and lists no
  unmapped id of the branch's changed files.
- [ ] 1.5 Docs and CHANGELOG (lead or docs builder; [DEC-7](design.md#dec-7)), after 1.1. Files:
  `docs/modules/ROOT/pages/user-manual/files.adoc` (S5: the snippet at l.167 per DEC-7; C1: rewrap
  l.179 under 100 columns), `docs/modules/ROOT/pages/develop/index.adoc` (the `refresh-map` row
  per D-2; a `check-map` row; `check-all` = `check-quality`, `check-map` and `test`),
  `CHANGELOG.md` (*Unreleased*). Accept: `make check-docs` (checker); no line over 100 columns
  in the edited paragraphs.

## Roadmap

- [ ] owner confirms DEC-1 to DEC-7 · [ ] 1.1 ∥ 1.2 ∥ 1.3 · [ ] 1.4 · [ ] 1.5 · [ ] review (SMALL:
  one pass) ∥ checker · [ ] fix to the floor · [ ] `make check-all` (now with `check-map`) · [ ] PR
  · [ ] the open-issue todos below

## Open issues

Each is a todo: what is to be done, and why (R-0012).

- [ ] **Owner confirms DEC-1 to DEC-7**, before the first brief. Why: the planner chose them
  without the owner; DEC-1 sets which gate carries the map, DEC-3 how the backlog is treated.
- [ ] **#560**: when the PR merges, comment with the root cause (rows of tests renamed in place or
  removed by earlier changes; no gate compared the map with the suite), the 4 re-keyed and 13
  dropped rows, `make check-map` and DEC-3; let the PR close it. Why: the issue asks for the cause
  and a decision on the backlog.
- [ ] **#558**: file an issue on skillery (`skillery-feedback`) asking that `spec-stewardship` run
  `make fix-spec-links` only where the specs hold relative links, and that a repository may guard
  them with a docs check instead; link it from #558, then let the PR close #558. Why: DEC-4; the
  step as written fails in every repository without the target.
- [ ] **#557**: when the PR merges, comment mapping each finding (W1, W2, W3, S4, S5, S6, C1) to its
  test or edit and to DEC-5 to DEC-7; let the PR close it. Why: the issue lists seven checkboxes.

## Verification

Builders: `make test-changed check-quality`. The lead: `make check-all` on the rebased head (it
runs `make check-map`; no adapter change, so no `make test-containers`); the checker:
`make check-docs`; `openspec validate delivery-tooling-fixes --strict`. The PLAN is gated
(`evidence/clarity-gate.md`).
