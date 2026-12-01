<!-- Parents: issue #584 (review follow-ups of delivery-tooling-fixes: archived design.md D-11,
     D-14, tasks.md Follow-ups, evidence/map-agreement.md); issue #602 (the stale Unreleased
     section of CHANGELOG.md); requirements rp-developer-checks "The scenario map is in step with
     the suite and the specs", "Relative links in the living specs resolve", "CI runs the static
     checks and the tests in parallel jobs, without containers"; rp-service-api "A whole's delete
     removes its dependent parts". -->

# EPIC: the scenario map, the spec links and the CHANGELOG say what is true, and a check says so

## Appetite

**SMALL.** Two developer tools (`tests/audit/refresh_map.py`, `docs/tools/check_docs.py`), the
Makefile, one CI step, a few map rows, three spec requirements reworded and one added, and a
one-off rewrite of `CHANGELOG.md`'s *Unreleased*. One stage, one PR. No library code.

## Why

delivery-tooling-fixes made the scenario map strict and added the spec-link check; its reviews left
twenty-two small items (#584): vocabulary as inline strings, a check that matches a scenario
against the wrong requirement, flags silently ignored,
a silent pass, links with a title not parsed, a few test duplicates and rows judged loosely, and
four spec-grooming questions for the owner. Separately, the CHANGELOG's *Unreleased* holds the work
of four releases (0.19.0 to 0.22.0) under two `### Added` headings (#602): the release procedure
says to cut it, and nothing notices when nobody does. Seven of its twelve breaking entries are in
no GitHub release note, so the file is the only place a consumer reads them.

## Solution outline

- **`check-map` tightened** (D-1 to D-4): `LEVELS`, `CONFIDENCES`, `REASONS` constants; a `none`
  row's evidence starts with one of DEC-9's four reasons (19 earlier rows re-judged, DEC-9); spec
  names per requirement (`SpecNames`); a flag
  combination that would be ignored refused before the collection; a one-line pass;
  `check-map` beside `check-quality` in the Makefile; it stays local, no CI step (DEC-2).
- **Spec links** (D-5): one walker and one broken-link test shared by the check and the fixer;
  titled links and targets with parentheses parsed; the mermaid flag a constant.
- **Narrow check covers formatting** (DEC-3): `make lint` runs `ruff format --check`.
- **Tests and rows** (D-7): the minimal-set trims, the missing exit-code rows, the three rows to
  re-judge; `develop/index.adoc` names `low`.
- **CHANGELOG** (DEC-1, DEC-8, D-6): *Unreleased* cut into sections 0.19.0 to 0.22.0 from
  `evidence/changelog-attribution.md`, each ending with a link to its GitHub release;
  `make check-docs` fails when `VERSION` has no section or a section repeats a heading; the
  release procedure says so.
- **For the owner** (DEC-4 to DEC-7): a 20-row sample to judge; one spec-grooming issue; the 404
  scenario follows the code.

Outcome: `make check-map` and `make check-docs` pass on the PR's head with every new rule on; every
#584 item is done, dropped with a reason, or a DEC answered; *Unreleased* is empty.

## Key decisions

Recommended by the planner (`inputs/qa.md`, round 1); decided by the owner on 2026-12-01, all as
recommended except DEC-2 (`inputs/qa.md`, *The owner's answers*).

- **DEC-1**: The hand-written CHANGELOG stays; the cut is enforced by a check — the step exists and
  worked to 0.18.0; 7 of 12 breaking notes are in no release note; rejected: release-please writes
  it (loses them, duplicates subjects), no file (loses them).
- **DEC-2**: `make check-map` stays local only (`make check-all`), no CI step — **the owner's
  choice, differs from the recommendation** (a step in the `spec-docs-generation` job, for parallel
  epics); rejected: that CI step, nightly. RISK-1 of delivery-tooling-fixes stays accepted.
- **DEC-3**: `make lint` runs the format check — one target briefs already name; rejected: a brief
  line, nothing.
- **DEC-4**: The owner judges 10 seeded rows each of chunks B and C — B passed on a boundary the
  owner never saw; rejected: no sample.
- **DEC-5**: The 23 capability-level rows go to one spec-grooming issue — 23 requirements exceed
  SMALL; rejected: groom now, leave.
- **DEC-6**: The testkit / developer-checks overlap joins that issue with D-13's boundary rule as
  its proposal; rejected: move requirements now, leave.
- **DEC-7**: The dependent-part 404 scenario says `not-found` with no `detail` — the problem policy;
  rejected: a `detail` on the 404 (library), renaming the test only.
- **DEC-8**: Each version section ends with a link to its GitHub release (0.19.0: that link alone)
  — the file holds what a consumer acts on, the release every commit; rejected: transcribing the
  uncovered note lines (a coverage judgement per line), writing new entries (invented).
- **DEC-9**: The 19 `none` rows without a fixed reason are re-judged — no exempt list; rejected:
  new rows only, no check.

## Rabbit-holes

- Re-grading the 28 `low` rows: they stay (D-11 of delivery-tooling-fixes).
- Re-mapping more than the rows named here: the owner's sample (DEC-4) decides whether more is due.
- Rewriting the GitHub release notes of 0.20.0 and 0.21.0 to add the missing breaking notes: the
  CHANGELOG carries them; reported, not done.
- Grooming the specs for DEC-5 and DEC-6 here.

## No-gos

- No library code: `_Walk.path: frozenset[Node]` (#584) is dropped here, carried to the next change
  that edits `mapper.py` (rated CRITICAL, delivery-tooling-fixes D-8).
- No REMOVED requirement treated as unknown (#584): dropped, reason in `design.md#d-2`.
- No invented CHANGELOG entry: every line comes from *Unreleased* or a GitHub release note.
- No change to release-please's configuration or the release workflow.
- No test dropped beyond the three trims of D-7.

---

## What Changes

- `tests/audit/refresh_map.py`, `tests/unit/tooling/test_refresh_map.py`: D-1 to D-4.
- `docs/tools/check_docs.py`, `tests/unit/tooling/test_check_docs.py`: D-5, D-6's check.
- `Makefile`: `check-map` moved, `lint` with the format check.
- `tests/unit/persistence/test_mapper_values.py`: one trim. `tests/unit/api/test_dependent_routes.py`:
  one assertion (DEC-7). `tests/audit/scenario-map.csv`: rows.
- `CHANGELOG.md`; `docs/modules/ROOT/pages/develop/index.adoc` (*Cutting a release*, `check-map`).

## Capabilities

### New Capabilities

(none)

### Modified Capabilities

- `rp-developer-checks`: the map check's names and option rules; titled spec links; a new
  requirement, the CHANGELOG has a section for the released version.
- `rp-service-api`: the dependent-part 404 names nothing (wording; no behaviour change).

## Impact

Developer tooling and docs only. Consumers: none; the toolkit's API is unchanged.

## As delivered

One stage, one PR, as shaped; What Changes, Capabilities and Impact hold as written. Differences,
each recorded in `design.md` (*Delivery decisions*): `refresh` keeps its own map reader (DD-2);
`check-map` sits beside `check-quality` among the Makefile's aggregates (DD-3); 17 `none` rows,
not 19, were re-judged, and two rows were re-keyed by the new scenario rule (DD-5, DD-6);
*Unreleased* keeps three entries merged after v0.22.0 (DD-10). Not delivered here, with the
reason: the owner's verdict on the 20-row sample and the spec-grooming issue wait for the owner
(DEC-4 to DEC-6, RISK-4); four review findings under the floor go to a follow-up issue (DD-12);
#584 item 13 (`_Walk.path`) is carried to the next change that edits `mapper.py`.
