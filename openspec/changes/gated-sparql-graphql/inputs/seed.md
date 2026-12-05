<!-- SECONDARY INPUT: preserved, never groomed. The EPIC (../proposal.md) is the shaped truth. -->

# Seed of gated-sparql-graphql (B9)

## The backlog row

`openspec/changes/archive/2026-12-04-toolkit-critical-review/analysis/p8-synthesis.md`, § Backlog,
row 9 (approved by the owner 2026-12-04):

> **B9 Gated SPARQL, GraphQL on the same policy** | MEDIUM | third and fourth surfaces of DEC-13 |
> F-P5-002 (SPARQL part), F-P4-013 | none | B5; in-flight `graphql-read-api` moves onto B5's point |
> none

Order (same file, line 110): `… → B8 → B11 → B9 → B12, B13, B14 as capacity allows`.

## The findings

- **F-P5-002** (critical, `analysis/p5-target.md:189`): "Only REST exists: no MCP, gated SPARQL or
  GraphQL surface, so S6's cross-document audit and S7's assistant cannot be built." Recommendation:
  "Add the surfaces in DEC-13's order, each through one shared enforcement point (F-P5-005)." The MCP
  part is B8 (`mcp-surface`); B9 owns the SPARQL and GraphQL parts.
- **F-P4-013** (high, `analysis/p4-landscape.md:373`): "The SPARQL Protocol leaves authentication
  and authorization to the implementation, so gated SPARQL needs an enforcement point of our own."
  Recommendation: "Gate SPARQL with a query-rewriting or dataset-restricting proxy driven by the
  same policy as F-P4-004."

## The stories it serves (`analysis/p5-target.md`)

- S6 "Admin: sees who did what and when, and exports it", step "Query the audit across documents":
  SparqlSurface, missing (`:156`).
- Surfaces in DEC-13's order (`:175-182`): gated SPARQL serves S6's audit queries and has "no W3C
  standard [that] gates it, own enforcement needed"; GraphQL serves "none of the eight strictly;
  read convenience", with an in-flight change.

## The lead's brief for B9 (2026-12-05, summarised)

- Decide with the developer whether B9 absorbs `graphql-read-api` (archive it as superseded,
  keeping its intent) or reshapes it; recommend one.
- Gated SPARQL: read-only; the caller sees only what B5's policy lets it read (graphs per
  aggregate, hidden graphs, tenant scope). Compare rewriting to a dataset of permitted graphs, a
  per-caller view and a safe subset, against the stores the toolkit supports, with cost limits
  (timeouts, result size, no SERVICE, no updates). Reuse first (P-0008).
- GraphQL: read-only, on B5's checked session and DEC-12 contract, schema derived from the model
  (option B); compare Strawberry, Ariadne, graphql-core and recommend.
- Security first: an error matrix; no surface less guarded than REST. Generic only.

## The in-flight change B9 meets

`openspec/changes/graphql-read-api/` (proposal, seed, one `rp-service-api` delta; no PLAN),
priority low, deferred by the developer 2026-11-06 with the preference: "a schema generated from
LinkML, read-only, with resolvers over SPARQL and the per-aggregate access check on every node; or
a generic SPARQL-to-GraphQL layer with access filtered after it runs". Its test scenarios (its
`inputs/seed.md` § Test scenarios) are carried into this change's `rp-graphql-surface` delta.
