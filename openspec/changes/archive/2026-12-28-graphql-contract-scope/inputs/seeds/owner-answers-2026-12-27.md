<!-- SEED: what the owner and the lead said on 2026-12-27, as the roadmap lead relayed it to the
     shaping session. Never groomed. -->

# The answers of 2026-12-27 that this change rests on

The owner's words, on the questions of `graphql-rest-coverage` (`inputs/qa.md` of that change):

- On the scope of GraphQL: *balanced*, the second of the three scopes of the assessment.
- OQ-1, a JSON-LD context for the GraphQL names: "Yes, as its small last stage".
- OQ-2, the architecture change `graphql-contract-scope` goes first: "Yes, merge and go ahead".

The lead's words, not the owner's:

- The list of what stays on REST is the assessment's list, taken as `graphql-rest-coverage` DEC-4.
- This change is `SMALL`. It holds a new record that widens ADR-020 from aggregates to aggregates
  and what hangs on them, the list of what stays on REST, and the JSON-LD context beside "no
  GraphQL-LD". The exact text of the record is drafted inside the plan, so that the owner can read
  it before it is delivered. The owner accepts a gate score of 8.7 or more.

Not said by anyone yet: that the owner has read the text of the record. That reading is asked for
in `../qa.md`.
