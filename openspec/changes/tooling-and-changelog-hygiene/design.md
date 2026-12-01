# Design: tooling-and-changelog-hygiene

> Derives from: EPIC `tooling-and-changelog-hygiene` (`proposal.md`; issues #584, #602). DEC-1 to
> DEC-9 are cited, not restated (`inputs/qa.md` holds their evidence). **Decided by the owner on
> 2026-12-01**: all as recommended except DEC-2, local only (no CI step), which differs from the
> recommendation. Planning decisions are D-n,
> each a heading (`design.md#d-1`, …).

## Context

Read on `origin/develop` at `f3f2819b3`. `RM` is `tests/audit/refresh_map.py`; `CD` is
`docs/tools/check_docs.py` (run as `python3 -I`, standard library only).

- RM: levels and confidences inline (l.180, l.183); `spec_names` returns
  `dict[str, tuple[set, set]]` (l.157-174), scenarios pooled per capability, every
  `### Requirement:` of a delta counted, REMOVED ones too; `_unknown_names` (l.199-212); `main`
  reads the map and collects (l.345-348) before any option check; `--check` prints nothing when
  sound (l.300-304).
- The map: 6576 rows; 34 `none`, of which 19 have evidence with no DEC-9 reason (5 hold `none` or
  nothing); 28 `low`; every `scenario` row names its requirement. No open change has a REMOVED
  requirement.
- CD: `MD_LINK = r"(\]\()([^)\s]+)(\))"` (l.240) skips `[a](x.md "t")` and `[a](a(b).md)`;
  `check_spec_links` (l.281) and `fix_spec_links` (l.311) each test `local_target` and `is_present`;
  `main` matches `"--mermaid-markdown"` inline (l.337).
- `Makefile`: `check-map` in *Install / build (mutating)* (l.106-152); `lint` runs `ruff check`
  only (l.200); `check-quality` l.374.
- CI (`ci.yaml`): job `spec-docs-generation` runs `make check-spec-docs`, `make check-generation`;
  `test_lanes.py` l.503-509 pins the job list. The setup action runs `make install` (every extra).
- Releases: `release-please-config.json` `skip-changelog: true`; the cut is step 3 of
  `develop/index.adoc#release` (l.245-249); done for 0.16.0 to 0.18.0, skipped for 0.19.0 to
  0.22.0. Attribution of *Unreleased*: `evidence/changelog-attribution.md`.
- `problem_for` (`problems.py` l.168-176) drops `detail` on a 404.

## The #584 ledger

Every item is still open on `origin/develop` (each checked in the file named).

| # | Item | Fate |
|---|---|---|
| 1 | `LEVELS`, `CONFIDENCES`; DEC-9's reasons on `none` rows | [D-1](#d-1), DEC-9 |
| 2 | `SpecNames` tuple; one row form | [D-2](#d-2) |
| 3 | REMOVED requirement known (**dropped**, reason in D-2); scenario per capability | [D-2](#d-2) |
| 4 | ignored flag combinations; map read before collecting | [D-3](#d-3) |
| 5 | one-line pass | [D-3](#d-3) |
| 6 | `check-map` out of the mutating section | [D-4](#d-4) |
| 7 | `EXIT_MAP_UNSOUND`, exit 4 under `--check`, missing `CHECKED_COLUMNS` tests | T4 |
| 8 | `develop/index.adoc` names `low` | task 1.6 |
| 9 | one link walker, one `is_broken` | [D-5](#d-5) |
| 10 | titled links, targets with parentheses | [D-5](#d-5) |
| 11 | the mermaid flag a constant | [D-5](#d-5) |
| 12 | minimal-set trims (P-0048) | [D-7](#d-7) |
| 13 | `_Walk.path: frozenset[Node]` | **dropped**: library code (No-gos) |
| 14 | `test_lanes` row on a requirement whose scenarios do not state it | [D-7](#d-7) |
| 15 | split T3's row; map "a map in step with the suite" | [D-7](#d-7) |
| 16 | the equal-literals row | [D-7](#d-7) |
| 17 | owner's sample of B and C | DEC-4, task 1.7 |
| 18 | 23 capability-level rows | DEC-5, task 1.8 |
| 19 | rp-testkit / rp-developer-checks overlap | DEC-6, task 1.8 |
| 20 | the 404 test against its scenario | DEC-7, spec delta |
| 21 | CI runs `check-map` (comment) | DEC-2: **no** (the owner), stays local |
| 22 | `make lint` misses formatting (comment) | DEC-3, [D-4](#d-4) |

## Decisions

### D-1

**Vocabulary.** RM gains `LEVELS = ("scenario", "requirement", "capability", "none")`,
`CONFIDENCES = ("high", "medium", "low", "none")` and
`NONE_REASON = re.compile(r"^(tooling|test helper|no requirement yet|design decision \S+)(;.*)?$")`;
`_inconsistency` uses them, and a `none` row whose evidence does not match is inconsistent:
"level none without one of the four reasons". The 19 rows are re-judged in task 1.6 (DEC-9); until then the new rule fails them (expected).

### D-2

**Spec names.** `class SpecNames(NamedTuple): requirements: set[str]; scenarios: dict[str,
set[str]]` (requirement → its scenarios), one per capability. A `#### Scenario:` belongs to the
`### Requirement:` above it; a requirement's scenarios are the union over the living spec and every
open delta. A row naming a requirement and a scenario is known only when the scenario is one of
that requirement's. A requirement under `## REMOVED Requirements` stays known (#584 item 3a
**dropped**): a PLAN's delta merges into `develop` with its planning PR, before delivery; were it
subtracted, `check-map` would fail on `develop` for that requirement's rows from the planning
merge to the delivery merge. The delivery re-maps them, as for any change. `check` and `refresh` read
rows through one `_records(map_text) -> tuple[header, list[dict]]`.

### D-3

**Options and output.** After `parse_args`: `--allow-unmapped` without `--check`, or `--base` or
`--moved` with `--check`, is `parser.error` naming the flag (argparse's exit 2 and usage line).
The map is read and validated (`read_map`, and the checked columns under `--check`) before
`_collect`: a malformed map exits 4 without collecting. A sound `--check` prints
`scenario map in step: <rows> rows, <ids> collected tests` and exits 0.

### D-4

**Makefile.** `check-map` moves to *Validation — non-mutating*, after `check-quality`;
`refresh-map` stays. `lint` runs `ruff format --check $(PYTHON_PATHS)` then `ruff check` (DEC-3).
`ci.yaml` is not touched: `check-map` runs only in `make check-all` (DEC-2).

### D-5

**Spec links.** One walker `spec_links(text)` yields each link's target outside fences and code
spans; a target is read after `](` up to the `)` that balances it, a title (`"…"` or `'…'`) after
whitespace kept apart. `map_spec_links` rewrites only the target, title kept. `broken_path(spec,
target) -> str | None` (the file part when broken) is the one test `check_spec_links` and
`fix_spec_links` call. `MERMAID_FLAG = "--mermaid-markdown"` beside `FIX_FLAG`.

### D-6

**CHANGELOG.** *Check* (`check_changelog`, in CD's `main` sum): with `V` the content of `VERSION`,
`CHANGELOG.md` holds a heading `## [V] - YYYY-MM-DD` whose section links `releases/tag/vV`; no
`## ` section, *Unreleased* included, repeats a `### ` heading; the foot holds a `[V]: ` link and
an `[Unreleased]: …/compare/vT...HEAD` link, `T` the version of the topmost `## [T]` section
(not `V`: between the cut PR and the release merge, `T` is above `V`, and both pass). Each failure
names the line to write. *Clean-up* (task 1.5): each entry of
*Unreleased* moves verbatim, unreworded, to the section of the release that shipped its code (the
notes' commit wins over `git blame`: two entries go to 0.20.0, not 0.21.0); sections in the order
BREAKING, Added, Changed, Fixed, dated from the release notes; each ends with
`Every commit: [the GitHub release](https://github.com/meaningfy-ws/rdf-persistence/releases/tag/vX.Y.Z).`
(DEC-8); *Unreleased* left empty; foot links added for 0.19.0 to 0.22.0. *Procedure*: step 3 of
`develop/index.adoc#release` adds the release link and says `make check-docs` fails until the cut
is done.

### D-7

**Tests and rows.** Trims: `test_a_root_naming_a_node_of_another_class_fails_validation`
(`test_mapper_values.py` l.138) goes, l.131's test covers the class. T3 of delivery-tooling-fixes
(`test_a_spec_link_is_checked_against_the_spec_folder`, `test_check_docs.py` l.254-270) is split
in two functions, since the map has one row per function: `test_a_too_deep_spec_link_is_reported`
(l.257, l.259, l.260, l.261, l.262; l.258, the broken twin of l.257 with an anchor, goes) → scenario "a link the archive left
one level too deep"; `test_links_that_are_not_checked_pass` (l.263, l.264, l.266, l.267; `mailto`,
the same class as `https`, goes) → scenario "links that are not checked". Rows re-judged by the
`test-suite-care` rule (D-2 of delivery-tooling-fixes): the `test_lanes` row (l.6558 of the map)
and the equal-literals row (l.5477). The sound cases sit in the parametrized
`test_check_judges_each_row_and_writes_nothing` (mapped to "a row names a requirement the specs do
not hold"): T3's new pass-line test is the one mapped to "a map in step with the suite". DEC-7:
`test_a_result_posted_for_a_missing_audit_is_404_naming_nothing_but_the_kind`
(`tests/unit/api/test_dependent_routes.py` l.62) also asserts no `detail` in the body (T8), and
its row moves from the requirement to the scenario "a part posted for a deleted whole".

## Algorithm / approach

Worked example (D-6). Release 0.23.0 merges without the cut: `VERSION` is `0.23.0`, `CHANGELOG.md`
has no `## [0.23.0]`. The next code PR's `spec-docs-generation` job fails: "CHANGELOG.md has no
section for 0.23.0: rename [Unreleased] to [0.23.0] - <date> (develop/index.adoc#release)".

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Reword an entry while moving it | Move it verbatim (D-6) | The text is the shipped record |
| Attribute by `git blame` alone | The release notes' commit wins | Two entries landed one release late |
| Exempt old rows from a new rule | Re-judge them (DEC-9) | An exempt list is a second map |
| Force a `none` row onto a reason | A level, where one holds | DEC-9's anti-pattern |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A `none` row without a reason | `_inconsistency` (T1) | exit 5, named |
| A scenario of another requirement | `_unknown_names` (T2) | exit 5, named |
| A requirement a merged PLAN's delta REMOVES | stays known (D-2) | `develop` stays green; the delivery re-maps |
| The cut PR merged, the release PR not yet (`T` > `V`) | `check_changelog` (T6) | passes: `[V]` and `[T]` both present |
| A stage merges with a stale map (its lead skipped `make check-all`) | the next lead's `make check-all` | that lead re-maps the rows; accepted risk (DEC-2) |
| `--allow-unmapped` alone, `--moved` with `--check` | `parser.error` (T3) | exit 2, usage; nothing collected |
| A malformed map | `read_map` before `_collect` (T3) | exit 4; nothing collected |
| A titled link, a target with `(…)` | `spec_links` (T5) | checked; fixer keeps the title |
| `VERSION` without its section, a repeated heading, a missing foot link | `check_changelog` (T6) | `check-docs` fails, naming it |
| An existing row fails a new rule on first run | task 1.6's `make check-map` | re-judged in this change |
| Another PR adds an *Unreleased* line during the clean-up | rebase (RISK-1) | the line stays in *Unreleased* |

## Risks / Trade-offs

- **RISK-1** `toy-service-without-workarounds`, `batch-class-reads` and `cascade-refusals-docs` edit
  `CHANGELOG.md` *Unreleased* and add rows to `tests/audit/scenario-map.csv`. Likelihood high;
  impact a rebase conflict. *Rebase rule:* the second to merge rebases; in *Unreleased* it keeps
  every line of both sides under one heading of each kind (a second `### Added` fails D-6's
  check; a line of the other side never moves to a version section); for the
  #533 entry, cascade-refusals-docs' DEC-5 is applied inside `[0.21.0]` (`### Changed`); in the map
  it keeps both sides' rows, then `make check-map` exits 0.
- **RISK-2** After a release, `check-docs` fails every PR until someone cuts the section. Likely,
  small; *accept*: that is the forcing the cut lacked (DEC-1).
- **RISK-3** The per-requirement scenario rule or D-1 fails existing rows. Medium; task 1.6 runs the
  check and re-judges each row it names.
- **RISK-5** A stage merges with a stale map because its lead skipped `make check-all` (CI does
  not run `check-map`, DEC-2). Low; *accepted by the owner*; the next `make check-all` names it.
- **RISK-4** The owner does not answer DEC-4 before the PR. *Mitigate:* the sample is prepared in
  `evidence/owner-sample.md`; the PR merges without it, #584 stays open on that item only.

## Tests

Tier unit; test-first; no test moves.

| Id | Proves | File |
|---|---|---|
| T1 | D-1: a `none` row with evidence `tooling`, `design decision PD-9; x` passes; `none`, empty, `a guard` fail; an unknown level or confidence fails (existing) | `tests/unit/tooling/test_refresh_map.py` |
| T2 | D-2: a scenario of requirement B on a row naming A is unknown; a scenario a MODIFIED delta adds to A is known; a REMOVED requirement stays known | same |
| T3 | D-3: the three flag combinations exit 2 before collecting (a `--collect` file never read); a malformed map exits 4 before collecting; a sound `--check` prints the pass line | same |
| T4 | #584 item 7: `EXIT_MAP_UNSOUND` among the distinct codes; `--check` on a malformed map exits 4; a map without `evidence` exits 4 | same |
| T5 | D-5: `[a](gone.md "t")` and `[a](a(b).md)` broken are reported; resolving ones pass; the fixer rewrites the target and keeps the title | `tests/unit/tooling/test_check_docs.py` |
| T6 | D-6: a sound CHANGELOG passes, also with a cut section above `V`; no `[V]` section, no release link, a repeated `### Added` (in *Unreleased* too), no `[V]` link, an `[Unreleased]` link not from the topmost section each fail, naming it | same |
| T8 | DEC-7: the 404 body has no `detail`; green on arrival (a pin), its failure shown by a mutation (404 added to `_EXPLAINED`: red), reverted | `tests/unit/api/test_dependent_routes.py` |

Every new test gets its row in `tests/audit/scenario-map.csv`.

## Delivery decisions

Taken by the lead during delivery (R-0007), shown to the owner at the end; each may be overruled.

- **DD-1 Branch name** `feat/tooling-and-changelog-hygiene`, as the session's brief named it, not
  tasks.md's `chore/…`.
- **DD-2 `refresh` keeps `read_map`** (D-2 asked for one reader, `_records`): `_records` zips a row
  with its header and would drop the cells of an over-long row, changing what `refresh` rewrites.
  `check` and `main` use `_records`. Under the floor.
- **DD-3 `check-map` sits beside `check-quality`** in the Makefile's *Aggregates* section (run
  locally before a PR), not under *Validation — non-mutating* as D-4 said: that is where
  `check-quality` itself lives, and the section's heading fits DEC-2 (local only). Under the floor.
- **DD-4 `check-style` drops `format-check`** (lead-fixed): with D-4 `lint` runs the format check,
  so `check-style` ran it twice.
- **DD-5 17 `none` rows, not 19**: `check-map` named 17 rows on the head of `develop` the stage
  started from; the plan's count was read at `f3f2819b3`. Of the 17: 13 lead with their reason,
  2 are `no requirement yet` (the toolkit's error hierarchy), 2 move to capability `rp-iri-policy`.
- **DD-6 Two rows re-keyed by the new scenario rule** (RISK-3 as foreseen): the two `test_jwks.py`
  rows named scenarios of "The token verifier follows the provider's signing algorithm" under
  "Every request carries a valid token".
- **DD-7 Three more capability rows** (the two `rp-iri-policy` rows and the equal-literals row)
  join the spec-grooming issue draft (`evidence/spec-grooming-issue.md`), 26 rows in all.
- **DD-8 Chunk C holds 298 ids**, not the 297 the archived design counted; the difference is not
  traced (`evidence/owner-sample.md`).
- **DD-9 The release step's PR title** in `develop/index.adoc` becomes `docs: cut the changelog
  for X.Y.Z`: the owner's rule forbids brackets in PR titles, and the step was edited anyway.
- **DD-10 *Unreleased* is not empty after the cut**: the two entries of
  `toy-service-without-workarounds` (PR #606) and the how-to entry of `cascade-refusals-docs`
  (PR #616), all merged after v0.22.0, stay in it; #616 moved the #533 entry from *Fixed* to
  *Changed*, applied inside `[0.21.0]` (RISK-1).
- **DD-12 Review findings** (one pass, L2+L3; 0 Critical, 4 Warnings, 3 Suggestions). Lead-fixed
  as light chores: **W1** `develop/index.adoc` said one row per test function, the map holds one
  per scenario served; **W2** the CHANGELOG test maps to its three scenarios, not the requirement;
  **W3** the titled-link test maps to the requirement (three of its cases are not the titled
  scenario). **Under the floor**, to a follow-up issue: **W4** no fixer case with a link after an
  inline code span on the same line; **S5** `check_changelog` re-parses sections and does four
  checks in one function; **S6** `_check_main` parses the map twice to count rows; **S7** the
  directory-link case of `test_a_too_deep_spec_link_is_reported` is another class.
- **DD-13 21 rows of `uml-converter-followups` (PR #618) re-worded** after the second rebase
  (RISK-1): each cited its design decision as `design S3|S4|S5 (…)`, so the reason rule failed
  them; their evidence now reads `design decision S…; <change id>`. Their level, `none`, is that change's
  judgement and is kept.
- **DD-11 T1 keeps one negative `none` case** (evidence `none`), not also empty and `a guard`:
  one equivalence class (P-0048). Under the floor.
