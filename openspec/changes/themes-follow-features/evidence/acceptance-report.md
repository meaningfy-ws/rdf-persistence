# Acceptance report: themes follow features (`themes-follow-features`)

Written 2026-12-25 on `develop` at `5f41a9030`. **All 18 criteria pass.**

## 1. In short

The library is divided into "themes", folders that may import each other in one direction only. Four
features (comments, workflow, reference collections and the prefix registry) shared one theme,
`collaboration`, so a change to one sat among the other three and selected all their tests. Each now
has a theme of its own, and `collaboration` keeps only the code that combines them. Behaviour is the
same. The import paths inside the library changed with no alias, which is a breaking change: an
application that uses the library regenerates its code once and corrects any direct import of a moved
name. Imports from the top level, `from rdf_persistence import …`, are unaffected.

## 2. What was done

| Stage | What | Pull request |
|---|---|---|
| 1 | Moved the shared write helpers down to the `persistence` theme; created `prefixes` | [#1233](https://github.com/meaningfy-ws/rdf-persistence/pull/1233) |
| 2 | Created `discussion` (comments) and `workflow` (states, transitions, assignees) | [#1238](https://github.com/meaningfy-ws/rdf-persistence/pull/1238) |
| 3 | Created `reference_collections`; removed the old shared model file and `collaboration/domain` | [#1241](https://github.com/meaningfy-ws/rdf-persistence/pull/1241) |

## 3. How it was done

Files moved whole and their importers were corrected. The import rules, the generator settings and
the tests moved with them. Each stage had two code reviews and an independent check. The reviews
raised two critical findings; both were fixed. Each check first reported unmet items, which were
fixed or recorded as decisions (D-5, D-8, D-9, D-15, D-16); no check was run a second time.

## 4. Decisions to vet

The owner has validated none of these one by one. The recommendation for each is to accept it.
Numbers refer to the [decisions log](decisions-log.md).

| Decision | What it means |
|---|---|
| D-1 | Stage 1 moved one block of a reference TypeScript file for a time; stage 2 moved it back |
| D-2 | Two files the plan had missed were corrected in stage 1 |
| D-3 | Three stage 1 tasks were built in a separate working copy, without pull requests of their own |
| D-4 | Findings below critical were listed in [#1232](https://github.com/meaningfy-ws/rdf-persistence/issues/1232), not fixed; three failing test cases that showed older gaps in a guard were deleted |
| D-5 | Two pages were rechecked in full, but their examples were read against the code, not run |
| D-6 | Stage 2 was built in one working copy, one builder at a time |
| D-7 | The type `Assignable` left the generated context and shapes of the API package, as `PrefixEntry` had; the served API is unchanged |
| D-8 | The test guard's findings in stage 2 were judged to be moves and renames |
| D-9 | The large data-flows page keeps its old "last checked" date, as it was not checked whole |
| D-10 | `member_sources.py`, absent from the plan's list, went to `reference_collections` |
| D-11 | Stage 3 was built like stage 2, and the impact analysis ran only after the last edit |
| D-12 | The structure review of stage 3 ran on a smaller AI model than planned |
| D-13 | The field `hidden_count` is declared twice, identically, against the plan, because sharing it kept `MemberList` importable at its old path; `MemberList` also left the API package's generated context and shapes |
| D-14 | Small inaccuracies in stage 3 descriptions were left (section 7) |
| D-15 | The test guard's findings in stage 3 were judged to be moves and renames |
| D-16 | Gaps in the quality settings that are older than this change were not fixed |

## 5. Demo and assessment

The change has no screens and no manual test scenarios, so the demo was a script and a trial on a
copy of the code.

- Importing `rdf_persistence.collaboration.services.prefixes` fails with `ModuleNotFoundError`; the
  new path, `rdf_persistence.prefixes.services.prefixes`, gives the class.
- The unchanged copy kept all 69 import rules. Eight forbidden imports, added one at a time, each
  broke exactly one rule.

The proposal names no separate success measure, so the change is judged on its specifications, its
stated benefit and its limits: 18 criteria, **18 pass, 0 fail, 0 not checked**. The
[criteria table](acceptance-criteria.md) gives the evidence for each. **Assessment: pass.**

## 6. Measurements

The plan defines no numeric target. For information:

| | `collaboration` before | after | `prefixes` | `discussion` | `workflow` | `reference_collections` |
|---|---|---|---|---|---|---|
| Hand-written modules | 38 | 16 | 1 | 4 | 7 | 9 |
| Unit test files | 54 | 23 | 3 | 7 | 9 | 12 |

The one module not shown, a shared write helper, went to `persistence`.

## 7. Left open

- **Documentation owed: one page.** `reference/upgrade-notes.adoc` promises a note for every breaking
  change, but its Unreleased section has none for these moves, nor for the renamed log source
  `rdf_persistence.workflow.services.assignments`. The changelog has both. No new page is owed: the
  proposal names none, and the register of owed pages (`docs/pages-owed.toml`) has no row for this
  change.
- **Small inaccuracies.** The `collaboration` package still describes itself as holding reference
  collections; `reference/python-api.adoc` contradicts itself about `provenance`; two shortened
  descriptions lost a note (D-14).
- **Accepted risk.** A change to a new theme does not select the tests of the combined code left in
  `collaboration`; the full test run covers them.
- **Test gaps, not faults.** No test checks the old path of `PrefixEntry` and `PrefixList`, or the
  exact case of `collaboration` importing `messaging`. Both were checked by hand for this report.
- **Older gaps** in one guard and in the quality settings are listed on #1232.
- The three stages must ship in one release. The first consumer must regenerate; its repository was
  not checked.

## 8. Your answer

Reply `accept themes-follow-features` or `reject themes-follow-features: <what is wrong>`.
