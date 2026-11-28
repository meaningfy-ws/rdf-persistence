# Scenario sign-off: langstring-support

2026-11-28: the owner signed off the scenarios ("yes i sign off the scenarios"), after the attack's
findings were folded in (commit "fold the attack's findings into the langstring PLAN"):

- `features/langstring.feature` (stage 2: the book's titles, their languages, the refusals, the
  generation refusals);
- `features/decimal_numbers.feature` (stage 1, DEC-8);
- `features/uml_langstring.feature` (stage 2, the converter, DEC-9);
- the spec deltas' scenarios they project: `specs/rp-generation`, `specs/rp-service-api`,
  `specs/rp-uml-import`.

A change to any of them after this line goes back to the owner.

2026-11-28, delivery of stage 2: the owner chose "Case-insensitive" (D-16). `langstring.feature`'s
"Every format shows each title with its language" now reads `"en" and "FR" in any case` (was "as
written"), and the rp-service-api delta compares tags without regard to case: Fuseki and pyld
lower-case a tag.
