<!-- SECONDARY INPUT: preserved, never groomed. The EPIC (proposal.md) is the primary truth. -->

# Seed of comment-activity-graph

**Origin:** the owner's decision of 2026-12-29, as handed to the planner.

The rule wanted, for a user: comment activities are kept in a graph of their own, which gated
SPARQL does not offer.

The reason given for the form: a SPARQL dataset is chosen by whole graphs, so a rule about one kind
of record rests on the dataset when that kind has its own graph, and never on rewriting the
client's query. A caller of gated SPARQL finds no comment activity; this fits comments not being
in the dataset.

Scope given: the minimum that makes the rule true, for new records and for stored ones, on every
supported store. No other change to provenance, SPARQL or comments. Few stages. The plan names the
breaking points (stored data, the dump, a reader of comment activities through SPARQL) and how an
operator upgrades and rolls back.

need: a user of gated SPARQL and a user of comments are told one rule about comment activities,
which holds for every stored record.
fit: `rp-sparql-surface` (the dataset of a query), `rp-messages` (the activity record),
`rp-schema-migrations` (stored records follow the layout), `rp-iri-policy` and `rp-tenancy` (the
tenant's graphs).
