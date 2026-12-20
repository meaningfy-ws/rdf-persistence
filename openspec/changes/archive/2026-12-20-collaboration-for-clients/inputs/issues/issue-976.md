# #976 Assignees: let a caller take or drop an aggregate without replacing the whole set
`PUT {member}/assignees` replaces the whole set of assignees and needs `If-Match`
(`docs/modules/ROOT/pages/howto/serve-collaboration-routes.adoc` at v0.40.0, § "Replace the
assignees", line 98; `rdf_persistence/api/entrypoints/assignee_routes.py`, unchanged since
v0.39.0). To assign or unassign themselves, a client must read the aggregate, compute the new set
and retry on 409. Every consumer with an assignable workflow writes this loop, and also lists the
people who may be named.

**Ask**
1. A caller-relative change, for example `POST {member}/assignees/self` and
   `DELETE {member}/assignees/self` (names open): no `If-Match`, idempotent (no write when nothing
   changes), decided by `Collaboration.assign` exactly as the `PUT` is, answering like the `PUT`.
2. Optionally, a tenant route listing the principals that may be assigned, with the display name
   the identity port gives and the tenant roles each holds, without email.
3. Both in the `assignees` family, so `declined_routes={"assignees"}` still declines them.

**Done when** a client takes and drops work without reading the set first. A consumer that serves
its own take, drop and assignable-people routes can then retire them.

Requested for 0.41.0. Re-checked against v0.40.0: not addressed.

