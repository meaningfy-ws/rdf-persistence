# Walkthrough of ADR-0020

By the planner, 2026-12-25, on the records and specs as they are. The owner validates it in the
reading of task 1.4. "Built" cites `openspec/specs/rp-graphql-surface/spec.md`; "planned" cites
`openspec/changes/graphql-read-write/proposal.md`.

| Step | Component | Access check | State |
|---|---|---|---|
| Read one aggregate and what it refers to | C-2 `api` | the HTTP API's, "GraphQL reads pass the same access check" | built |
| Read a page with conditions | C-2 `api` | the same | built; typed conditions planned, stage 1 |
| Create, update, delete, move | C-2 `api`, through the write services REST calls (DEC-3 there) | the write services' | planned, stage 2 |
| Follow the changes of a tenant | C-2 `api`, on the event stream of C-5 `events` | what the reader may read, as on `rp-events` | planned, stage 3 |
| Obtain the contract | C-2 `api`, a command | none: it prints the schema, no data | planned, stage 4 |

| What DR-9 asks | Met by |
|---|---|
| A published contract | the schema (stage 4) |
| Explicit error responses | REST's problem document in `errors` (built for reads; DEC-4 there for writes) |
| Version-checked writes | update, delete and move need the version read (DEC-2 there) |

Every step has a home in an existing component; no new component, node or contract row is needed. No
step passes around an access check, so there is no `threat` row.
