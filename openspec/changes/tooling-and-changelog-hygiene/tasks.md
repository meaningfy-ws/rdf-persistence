> Derives from: EPIC `tooling-and-changelog-hygiene` (proposal.md), issues #584, #602. Decisions: DEC-1 to DEC-9 (proposal.md), D-1 to D-7 (design.md).

One stage, one PR, branch `chore/tooling-and-changelog-hygiene` off `develop`. Every code task:
the test first, red for the reason it names, in the unit tier; narrow checks
`uv run pytest <the edited test file>` and `make lint`; task gate `make test-changed check-quality`,
in the background; commit body `Refs: tooling-and-changelog-hygiene <task> <DEC-n or D-n>`.
Builders never commit. No file of this change is an input of an `rp-manifest.json` (checked:
`tests/audit/`, `docs/tools/`, `Makefile`, `.github/`), so no `make generate`.

**Guards for builders** (from `AGENTS.md`, word for word): never run by hand `make test-fast` (it
runs only as `make test-changed`'s fallback), `make test`, `make check-all`, `make test-seed` or
`pytest --testmon`; wait for a long command through its completion notice, never `tail --pid`,
`tail -f … | grep -m1` or a `timeout` around a wait; only the lead runs `make generate` or
`uv sync` in a shared worktree.

**Built in parallel** with `toy-service-without-workarounds`, `batch-class-reads` and
`cascade-refusals-docs`: they share `CHANGELOG.md` and `tests/audit/scenario-map.csv` with this
change. The rebase rule is [RISK-1](design.md#risks--trade-offs). Only the lead edits those two
files here (tasks 1.5, 1.6), so no two members of this stage edit them at once.

## 1. The stage

- [ ] 1.1 **unit: `check-map`** — [D-1](design.md#d-1), [D-2](design.md#d-2),
  [D-3](design.md#d-3), DEC-9; T1 to T4 ([Tests](design.md#tests)) in
  `tests/unit/tooling/test_refresh_map.py`, then `tests/audit/refresh_map.py`. Success: T1 to T3
  red on the current code for the reason each names (a `none` row with evidence `a guard` passes;
  a scenario of another requirement passes; `--allow-unmapped` alone collects; T2's REMOVED case
  is green on arrival and stays green), green after; T4
  green on arrival and its failure shown by a mutation (drop `EXIT_MAP_UNSOUND` from the set of
  codes: the test fails), reverted. The existing tests of the file green, unchanged except where a
  test asserted the silent pass. Accept: the red runs and the mutation quoted in the report.
- [ ] 1.2 **unit: spec links** — [D-5](design.md#d-5), [D-7](design.md#d-7) (the split of T3 and
  the two trims); T5 in `tests/unit/tooling/test_check_docs.py`, then `docs/tools/check_docs.py`.
  Success: T5 red (a titled broken link is not reported), green after; the split functions hold
  the cases D-7 lists; `test_fix_spec_links_*` green, unchanged. Accept: `make check-docs` passes
  on the worktree (no spec link breaks under the new parser).
- [ ] 1.3 **unit: the CHANGELOG check** — [D-6](design.md#d-6) (*Check*), T6, same two files,
  after 1.2. Success: T6 red (no `check_changelog`), green after on fixtures in `tmp_path`. On the
  real tree `make check-docs` now fails, naming the missing `[0.22.0]` section: expected until
  1.5, quoted in the report as the check's proof on real data.
- [ ] 1.4 **Makefile and CI** — [D-4](design.md#d-4), DEC-2, DEC-3; T7 first in
  `tests/unit/tooling/test_lanes.py` (red), then `Makefile` and `.github/workflows/ci.yaml`.
  Success: T7 green; `test_the_pr_gate_runs_the_static_checks_and_the_feature_tests_only` green
  unchanged; `make lint` on a file with a formatting fault (made in `temp/`, then removed) fails,
  on the clean tree passes. Accept: `make help` lists `check-map` under the validation targets.
- [ ] 1.5 **lead: the CHANGELOG** — [D-6](design.md#d-6) (*Clean-up*, *Procedure*), DEC-1, DEC-8,
  after 1.3. First re-check each row of `evidence/changelog-attribution.md` against
  `gh release view vX.Y.Z` (a change is recorded there). Then `CHANGELOG.md`: sections 0.22.0,
  0.21.0, 0.20.0, 0.19.0 above 0.18.0, entries moved verbatim, the release links, an empty
  *Unreleased*, the foot links; then step 3 of `develop/index.adoc#release`. Success: `make
  check-docs` passes; `git diff --word-diff CHANGELOG.md` shows no entry text added or changed,
  only headings, release lines and links (every `-`/`+` pair of an entry is a move); the count of
  `- ` entry lines before and after is equal (45 in *Unreleased* at `f3f2819b3`, plus any a
  parallel change added). Failure: any entry text that
  differs, or an entry in a version other than the evidence file's.
- [ ] 1.6 **lead: map rows and the index** — [D-7](design.md#d-7), DEC-9, after 1.1, 1.2 and 1.4.
  The 19 `none` rows re-judged (a level where one holds, else a reason first); the rows of D-7; a
  row per new or split test; `test_mapper_values.py` l.138 removed with its row; in
  `develop/index.adoc` the `check-map` entry names confidence `low` for earlier rows. Then `make
  check-map` once, in the background. Success: it exits 0 and prints the pass line. Failure: a row
  it names (RISK-3) is re-judged by the same rule, never exempted; then one more run.
- [ ] 1.7 **lead: the owner's sample** — [DEC-4](proposal.md#key-decisions),
  [ledger item 17](design.md#the-584-ledger). From the 1062 rows stage 2 of delivery-tooling-fixes
  added (`git diff bd0be963d^1 bd0be963d -- tests/audit/scenario-map.csv`, PR #581), as they stand
  on the PR's head, chunk B
  (`tests/unit/api`, `tests/unit/testkit`) and chunk C (the rest, without chunk A's folders): ids
  sorted, `random.seed("owner-B")` and `random.seed("owner-C")`, 10 each, written with their rows
  and the mapping rule's link to `evidence/owner-sample.md`, a column for the owner's verdict.
  Success: 20 rows, re-drawn identically by a second run of the same lines. The owner's
  corrections are applied in this PR if given before the gates, else tracked in Open issues.
- [ ] 1.8 **lead: the spec-grooming issue text** — DEC-5, DEC-6, DEC-7
  ([proposal](proposal.md#key-decisions), [ledger items 18-20](design.md#the-584-ledger)). Draft in
  `evidence/spec-grooming-issue.md`: the capability-level rows naming behaviour no requirement
  states, grouped by capability (from `evidence/map-agreement.md` of the archived change and the
  map), and the testkit / developer-checks overlap with D-13's boundary rule as the proposal.
  Opening it on GitHub is the owner's to approve. DEC-7: this change's delta
  (`specs/rp-service-api/spec.md`) and T8 in `tests/unit/api/test_dependent_routes.py` (the test
  keeps its name). Success: T8 green; with 404 added to `_EXPLAINED` in `problems.py` it is red;
  reverted, `git diff rdf_persistence` empty. Accept: the mutation's output in the report; the
  row moved by 1.6.
- [ ] 1.9 **lead: gates and PR** — [Risks](design.md#risks--trade-offs); rebase on `develop` by
  RISK-1's rule; `make check-all` once, in the background; one review pass (P-0005, SMALL) given
  the diff, not this PLAN; the fix pass if any, then `make check-all` again; `make check-docs`;
  `openspec validate tooling-and-changelog-hygiene --strict`; draft PR into `develop`, title
  `chore: tighten the map and link checks and cut the changelog`, body `Closes #602`,
  `Refs: #584`. Accept: gates green on the PR's head.

## Roadmap

- [ ] 1.1 · [ ] 1.2 · [ ] 1.3 · [ ] 1.4 · [ ] 1.5 · [ ] 1.6 · [ ] 1.7 · [ ] 1.8 · [ ] 1.9

1.1, 1.2 and 1.4 touch disjoint files and run in parallel; 1.3 follows 1.2; 1.5 follows 1.3;
1.6 follows 1.1, 1.2 and 1.4; 1.7 and 1.8 any time; 1.9 last.

## Open issues

Each is a todo: what is to be done, and why (R-0012).

- [ ] **Owner decides DEC-1 to DEC-9** (`inputs/qa.md`). Why: the planner recommended without the
  owner; the PLAN follows the recommendations until answered.
- [ ] **Owner confirms RISK-1 to RISK-4**. Why: RISK-2 accepts that a skipped cut blocks every PR.
- [ ] **Owner judges the 20 rows of DEC-4** (`evidence/owner-sample.md`). Why: chunks B and C
  passed on rule-tuned samples.
- [ ] **Owner approves the spec-grooming issue** (task 1.8). Why: DEC-5 and DEC-6 hand the grooming
  to `spec-stewardship`.
- [ ] **#602**: closed by the PR.
- [ ] **#584**: comment each item's fate (design.md, *The #584 ledger*); close when DEC-4's sample is
  judged. Item 13 (`_Walk.path`) is carried to the next change that edits `mapper.py`. Why: its
  items span this PR and the owner.
- [ ] **The 0.20.0 and 0.21.0 GitHub release notes lack 7 breaking notes**: tell the owner; no
  edit here (Rabbit-holes). Why: a reader of the releases misses them.

## Verification

T1 to T8 green, their red runs and the mutation of 1.1 recorded; `make check-map` exits 0 with the
pass line; `make check-docs` passes with the CHANGELOG check on; the CHANGELOG diff is moves only
(task 1.5); `make check-all` green; `openspec validate tooling-and-changelog-hygiene --strict`
passes.
