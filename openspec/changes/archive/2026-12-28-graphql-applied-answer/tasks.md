EPIC: graphql-applied-answer (proposal.md). Decisions: DEC-1 and DEC-2, design.md PD-1 and PD-2.

## 1. One stage, one PR

- [x] 1.1 Answer a stored mutation whose answer fails as applied (PD-1, PD-2), red first.
- [x] 1.2 Find the cause of the slow query and measure it on both stores (evidence/slow-query.md).
- [x] 1.3 Prove that a refused document costs little without a clock (`test_graphql_calls.py`).
- [x] 1.4 The page on GraphQL and the changelog.
- [x] 1.5 Review and archive; `make check-all` before the merge, with its result in the pull request.
