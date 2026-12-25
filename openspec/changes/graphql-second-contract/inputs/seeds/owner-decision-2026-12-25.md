<!-- SECONDARY INPUT: the owner's decision of 2026-12-25. Never groomed. The EPIC (../../proposal.md)
     is the shaped truth. -->

# Owner decision, 2026-12-25

Asked by the lead, in the question round of `graphql-read-write` (its `inputs/qa.md`, Round 1):

> May a separate architecture change go first and record that GraphQL is now a full second contract?

The owner's answer, word for word, to the six decisions of that round:

> Yes, all six as recommended (recommended)

The recommended options, as `graphql-read-write` records them, that this change uses:

| Question, in short | Recommended option | There |
|---|---|---|
| Architecture change first? | Yes, a small one, then the EPIC | DEC-1 |
| Update the named fields, or replace the whole? | Only the named fields | DEC-2 |
| How is a refused write reported? | In the `errors` list, with REST's problem document | DEC-4 |
| Several tenants in one request? | No, one request stays inside one tenant | DEC-10 |
| GraphQL-LD too? | No | its no-gos |

The sixth, on removing the old text filter, belongs to that EPIC alone (its DEC-14).

The lead's scope for this change, word for word:

> the record that replaces the "read-only backup" part of ADR-006, the building-block table corrected,
> and whatever register rows (drivers, decisions, components) the architecture method requires for
> that one decision. Nothing else.
