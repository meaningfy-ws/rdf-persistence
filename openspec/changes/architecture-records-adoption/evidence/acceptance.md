# Acceptance report: architecture-records-adoption

Date: 2026-12-25. Verdict: **accepted by the owner with two exceptions** (section 8).

**Two of the eight criteria do not pass as written** (4 and 7 in section 5). The other six pass.

## 1. In short

Facts about the architecture (what the library must do, who needs it, what was decided, which parts
it has, what could go wrong) were prose that nothing compared with the code. They are now rows in
small tables, shown on the published architecture page. A command fails when a row names a file that
does not exist, or when a row changes after a person last read the page. The checks that the
project's "critical" assurance level asks for now also run in the full local gate, `make check-all`,
and partly on every pull request. The library behaves as before.

## 2. What was done

- **Plan** ([1229](https://github.com/meaningfy-ws/rdf-persistence/pull/1229)).
- **Stage 1** ([1234](https://github.com/meaningfy-ws/rdf-persistence/pull/1234)): moved the overview
  and the decision pages into an `architecture/` folder of the same site, and wrote the tables.
- **Stage 2** ([1237](https://github.com/meaningfy-ws/rdf-persistence/pull/1237)): made both packages
  pass strict type checking, and gave every silenced warning a reason.
- **Stage 3** ([1263](https://github.com/meaningfy-ws/rdf-persistence/pull/1263)): switched the shared
  checks on, locally and in the CI job `artefacts`.
- **Stage 4** ([1265](https://github.com/meaningfy-ws/rdf-persistence/pull/1265)): marked all 58 rows
  "present" after the reading of the page.

## 3. How it was done

Rows started as drafts, the code was cleaned before the checks were switched on, and the rows became
"present" last. The shared checks come from skillery, the company's catalogue of working methods, at a
fixed release.

## 4. Decisions to vet

Full text in [`decisions-log.md`](decisions-log.md).

- **Who recorded your reading (D-50).** The plan says only you record it (DEC-3). An agent session, the
  roadmap lead, ran the command, on your words as it reports them: "Yes, I read it; record it in my
  name". Recommendation: confirm, or read the page and run `make page-read` yourself.
- **Four needs were narrowed to what exists today (D-48)**: sign-in covers every request for tenant
  data, not the public files; the HTTP API serves stored data and tenants, not accounts; the real
  database is tested in containers, not in CI; checking access to a tenant never opens its database.
  The roadmap lead reported no correction from you. Recommendation: confirm.
- **The shared code-pattern rules only report on the tests (DEC-6)**; they block on the packages. The
  1,519 findings counted in the tests at planning are not fixed. Recommendation: keep.
- **Newer pins than planned (D-33, D-34)**: skillery 5.3.0 instead of 5.1.0, and the development style
  recorded as "engineered". Recommendation: keep.
- **Review findings below critical were not fixed (D-28, D-40)**; they are in
  [issue 1235](https://github.com/meaningfy-ws/rdf-persistence/issues/1235). Recommendation: keep.

## 5. Demo and assessment

Run on 2026-12-25 on the merged code (`d4562b8ce`), unless the row says otherwise.

| # | Criterion of the proposal | Evidence | Reading |
|---|---|---|---|
| 1 | `make check-all` is green with the critical level's checks | Passed on `f7a47657e`, the last commit of stage 4 before its hand-over note; `make check-profile` confirms the list. The run for this report is in the close pull request | **pass** |
| 2 | `make build-docs` is green | Site built, no warning or error | **pass** |
| 3 | The CI job `artefacts` is green | Succeeded on pull request 1265 | **pass** |
| 4 | `make check-setup` prints nothing | Prints 9 lines and exits with an error: skillery 5.4.0 is out, the project is on 5.3.0, and eight copied scripts differ | **does not pass** |
| 5 | A deliberately wrong row fails | A decision row pointing at a missing page: `ADR-0013: file: decisions/adr-013-gone.adoc does not exist` | **pass** |
| 6 | At most three overrides of the assurance level | One, `port-contract-tests` | **pass** |
| 7 | No check passes by seeing nothing | `check-specs` and `check-models` pass with nothing to compare | **does not pass** |
| 8 | Demo: editing a present decision row asks for a new reading | The title of `ADR-0001` edited: "the records changed since the reading; a person on architecture/readers.txt reads the page" | **pass** |

The edits for 5 and 8 were undone, and `make check-records` passes again.

**Criterion 4.** `check-setup` compares with the newest skillery release, not with the pinned one. Run
against the 5.3.0 list it prints nothing. Release 5.4.0 came out on 2026-12-25 at 18:00 UTC, after
stage 3 merged and before stage 4 did. The plan accepted that this could happen (RISK-8).

**Criterion 7.** `check-specs` compares the specifications with a table of use cases. The project
deliberately has none (DEC-2), so it lists all 30 specifications as not its own and passes.
`check-models` looks for a model in `architecture/model/`, which the project does not have. Planning
knew both facts, but the criterion was not reworded. The specifications are still checked by
`make check-spec` and `make check-map`, and the library's own models by `make check-generated`.

**Recommendation:** accept with these two exceptions. Neither hides a known defect in the library.

## 6. Measurements

| Measure | Before | Now |
|---|---|---|
| Rows a check reads | 0 | 58: 11 needs, 4 stakeholders, 19 decisions, 20 components, 4 risks |
| Strict type errors in the packages | 142 | 0 |
| Blocking code-pattern findings in the packages | 123 | 0, each fixed or silenced with a reason |
| New specification scenarios with a test | none | 7 of 7 (`make check-map` for this change) |

## 7. Left open

- Moving to skillery 5.4.0, which would settle criterion 4 until the next release. Not planned.
- Issue 1235. The most useful items: the instructions for changing a "present" row leave out a step
  that `make check-integrity` demands, and `check-fit` checks nothing on a branch named like
  `feature/<change>-2`.
- The tables for contracts, deployment nodes and cross-cutting rules are empty; the plan kept the set
  small (DEC-3).

## 8. Your answer

Reply `accept architecture-records-adoption` (this accepts the two exceptions) or
`reject architecture-records-adoption: <what is wrong>`.

Verdict: **accepted with two exceptions**, by the owner, 2026-12-25. The answer in full, on item 262,
"Accept architecture-records-adoption with two exceptions" (event e2962):

> Yes, accept with both exceptions (recommended)

The exceptions:

1. Criterion 4: `make check-setup` prints 9 lines, because skillery 5.4.0 is out and the project is
   on 5.3.0.
2. Criterion 7: `check-specs` and `check-models` pass with nothing to compare.
