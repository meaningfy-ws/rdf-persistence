# Acceptance

The change touches no use case of the toolkit: developer tooling, tests, docs and specs only
(`git diff origin/develop...HEAD -- rdf_persistence` is empty). The one spec wording change
(`rp-service-api`, the 404 of a part posted for a missing whole names no detail) pins behaviour
the toolkit already had (T8, a pin). No demo is owed.

Verification: T1 to T6 and T8 green, their red runs and mutations in the builders' reports and the
lead's T8 run; `make check-all` green on the branch rebased onto `origin/develop` (unit 10442
passed, 1 xfailed; feature 241; generator 2515 passed, 1 xfailed; `check-map` 6623 rows, 6565
tests); `openspec validate tooling-and-changelog-hygiene --strict` valid.

Validation by the owner, open at the merge: the 20-row sample (`owner-sample.md`, DEC-4) and the
approval of the spec-grooming issue (`spec-grooming-issue.md`, DEC-5, DEC-6).
