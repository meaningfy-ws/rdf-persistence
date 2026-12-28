EPIC: graphql-request-limits (proposal.md). Decisions: DEC-1 to DEC-5, design.md PD-1 to PD-3.

## 1. One stage, one PR

- [x] 1.1 The two settings, generated (DEC-1, DEC-2).
- [x] 1.2 Refuse a GraphQL query with too many `contains` texts (PD-1), red first.
- [x] 1.3 Refuse too large an answer; the short answer of a mutation and of a message (PD-2, PD-3), red
  first.
- [x] 1.4 Refuse an HTTP or MCP listing with too many `contains` texts (PD-1), red first.
- [x] 1.5 The pages that list the settings and the limits, the upgrade notes and the changelog.
- [x] 1.6 Review and archive; `make check-all` before the merge, with its result in the pull request.
