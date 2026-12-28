# Design: graphql-applied-answer

> Derives from: EPIC `graphql-applied-answer` (proposal.md, DEC-1 and DEC-2).

## Decisions

- **PD-1 The short answer.** The checked document runs once more with a resolver that reads and writes
  nothing and knows only the identifier, version and class the mutation left. graphql-core itself then
  resolves the aliases, fragments and directives. It serves both cases, a failed answer and one that is
  too large, in `graphql_answers.py`: `graphql_bounds.py` was at the size ceiling of a module.
- **PD-2 When a mutation counts as applied.** When its write has returned, so after the commit. One
  whose field is then `null` had its answer fail. An error of a kind that refuses a request is raised
  again as an internal one, so that it is logged.

## Error matrix

| Case | Answer |
|---|---|
| Stored, and its answer fails | 200; the object with `id`, `version` and `__typename`, `extensions.applied`; the cause is logged |
| Refused or not stored, alone or beside an applied one | 200; `null` with its problem |
| Stored, one answer failed and another too large | 200; each keeps its object, with its own error |

## Test plan

`tests/unit/api/test_graphql_applied.py`, one test per row, and one for an aggregate of a subclass.
