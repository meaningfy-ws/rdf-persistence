<!-- SECONDARY INPUT: the shaping session of 2026-12-27. Never groomed. The EPIC (../proposal.md)
     is the shaped truth. -->

# Q&A record for graphql-rest-coverage, session 2026-12-27

fit: 1 · architecture first: the EPIC serves comments, history, assignments and search over GraphQL, and ADR-020 (present) decides "a full API for aggregates"; the lead decided that the wider scope and the list of what stays on REST are recorded in ADR-020, which only an architecture change may edit · consulted: ADR-006, ADR-020, DR-9, `graphql-read-write` DEC-1, DEC-2, DEC-12 and its No-gos, `graphql-second-contract` DEC-1 to DEC-3

need: no · needed by the toolkit's owner at `seeds/owner-request-2026-12-27.md`; the first client is intended to be MWBv2 or Rodix, not decided, and neither has a consumer change that names this one · extends `rdf_persistence/api/entrypoints/graphql_schema.py`, `graphql_mutations.py`, `graphql_calls.py`, `surface_reads.py`, `surface_writes.py` · smallest: GraphQL fields over the service calls REST already makes, for what a user does with documents; left out: everything in the proposal's No-gos

## Inputs read

- Seeds: `assessment.md` (the assessment of 2026-12-27) and `seeds/owner-request-2026-12-27.md`.
- The coordinator's message of 2026-12-27 with the owner's three answers (below).
- Architecture: ADR-020, the rows DR-9, ADR-0006 and ADR-0020 of the record tables.
- The archived changes `2026-12-26-graphql-second-contract` and `2026-12-27-graphql-read-write`
  (proposal and `inputs/qa.md`), and the living spec `rp-graphql-surface`.
- Issue 1285, whole.
- Code, through one reader that checked the assessment's claims (next section), and the generated
  React layer (`rdf_persistence_generation/templates/typescript/rp_react/`) for what a client calls.
- Rules: `AGENTS.md`, `scripts/quality/check_fit.py`, the fit test and the need test of
  `living-specification`.

Not read: the consumers' repositories; pull requests 1041, 1200, 1210, 1211 and 1262; the branch
`feature/graphql-request-limits`, which was not on the remote when this was written.

## The assessment's claims, checked against the code

A reader checked 13 claims on `develop` at `88cc73ea6`, by reading. Nothing was run. Ten hold as
written; line numbers are right to within a few lines. Three need a correction:

| Claim of the assessment | Correction |
|---|---|
| "The allowed actions are worked out and then dropped" (X8) | True for GraphQL. But REST's headers come from `kit.guard(caller, access).held(iri)`, and the dropped value from `kit.policy.allowed_actions`. Whether the two always agree was not traced. So "expose the value already computed" may not equal the REST header |
| The four bounds of a GraphQL request (X9) | Depth, root fields and aggregates are settings of `GraphqlSettings`; the 200 selected fields are a constant. `max_aggregates` has a ceiling of 1,000. A mutation costs 1 in the budget |
| The need for a comment is `annotate`, "decided by the same gate" | The need is stated in the REST route (`thread_routes.py:219,248`, `gate.need(ANNOTATE_IT, …)`), not in a shared call. The audience filter is in the service (`discussion.py:176-180`) |

Confirmed and used by the EPIC: the move is missing for a class the service writes; delete has no
cascade; file classes are readable and have no mutation; every `Collaboration` call the assessment
names exists (`history`, `transitions`, `assignments`, `referrer_page`, `collections_of`, `members`,
`thread`, `comment`, `assign`, `take`, `drop`), with `kit.assignable`, `kit.lookup` and
`kit.search`; a lookup or search hit is a summary (`iri`, `type`, `rp_path`, `id`, `label`); the
switches are `allow_writes` and `allow_deletes`; the React layer has no GraphQL code;
`tests/parity_world.py` has 997 lines.

For the JSON-LD context (DEC-12): a GraphQL field name is the slot's JSON name, which is also the
term of the context served at `/context.jsonld`, except where `-` became `_` or the model states a
GraphQL name (`graphql_names.py:77-79`). `id` is the plain JSON's `id`. The class is only
`__typename`. `version`, the page envelope and the `Rp…` types are not terms of the context. A
language string is the JSON-LD value object, unchanged.

## What the generated React layer calls over REST

Read in `rdf_persistence_generation/templates/typescript/rp_react/`, as the only client this
repository shows. It carries the order of the stages (DEC-2).

| Call | Where | GraphQL today |
|---|---|---|
| List a page with filters and cursor; the reference search box is a listing with `label~` | `hooks.ts:76`, `fields.tsx:217` | covered |
| Read one, with the headers `Allowed-Actions` and `Held-Roles` | `hooks.ts:110-117` | the read is covered, the two values are missing |
| Referrers of an aggregate | `hooks.ts:193-203` | missing |
| Comments of an aggregate, the moves made | `hooks.ts:175`, `panels.tsx:53,74` | missing |
| Make a move, write a comment | `hooks.ts:305,323` | the move is covered, the comment is missing |
| Follow the tenant's changes | `provider.tsx` | covered |
| The public context, shapes and workflows | `behaviour.ts` | stay on REST (DEC-4) |

Not called by the layer: the history route (its "history" panel is the list of moves), any
assignment route, `rp-lookup`, `rp-search`, the members and collections routes.

## Settled by the inputs

| Id | Fact | Source |
|---|---|---|
| S-1 | The owner wants GraphQL to cover most of the REST API. | owner request, 1 and 2 |
| S-2 | Scope: balanced. | owner answer 1 |
| S-3 | First client: MWBv2 or Rodix, not decided; an intention, no list of needs. | owner answer 2 |
| S-4 | The maximum on "contains" texts also applies to REST, with an upgrade note. Built on `feature/graphql-request-limits`, outside this EPIC. | owner answer 3 |
| S-5 | What stays on REST is recorded in ADR-020, widened to aggregates and what hangs on them. | the lead |
| S-6 | Comments and assignments come with `allow_writes`; no switch of their own. | the lead |
| S-7 | No atomic batch over GraphQL. | the lead; the owner did not pick *full* |
| S-8 | Both missing limits (number of "contains" texts, size of an answer) are on `develop` before this EPIC starts. | the coordinator |
| S-9 | Every capability in scope has its service call already. | the assessment, section 3; checked |
| S-10 | The fit check refuses a development change that edits `architecture/`. | `check_fit.py`; `graphql-read-write/inputs/qa.md`, tried with the real command on 2026-12-25 |

## Answered by the owner, 2026-12-27

Relayed by the coordinating session; the quoted words are the owner's.

## Q: Which scope: lean, balanced or full?

- Asked because: the assessment gives three options and recommends balanced.
- Answer: "Balanced: also history, comments, assignments, search" (owner, 2026-12-27)
- → DEC-1

## Q: Who will use GraphQL first?

- Asked because: no consumer need is recorded for any gap.
- Answer: "We will try to rewire mwb2 to graph ql or another project, rodix soon." (owner,
  2026-12-27). Either MWBv2 or Rodix; not decided which. An intention, not a list of needs.
- → the `need:` line; the order of the stages (DEC-2)

## Q: May the maximum on "contains" texts also apply to REST?

- Asked because: it refuses REST requests that pass today.
- Answer: "Yes, with an upgrade note" (owner, 2026-12-27)
- → outside this EPIC (S-4, S-8)

## Round 1, answered on 2026-12-27

The shaping session cannot reach the owner, so the four questions went to the coordinating session
with the report. The owner answered OQ-1 and OQ-2; the quoted words are the owner's, relayed by
the coordinating session. The lead decided OQ-3 and OQ-4 by taking the recommendation; those two
answers are the lead's, not the owner's.

## Q: OQ-1 Should a JSON-LD context for the GraphQL field names be published, in this EPIC?

- Asked because: the owner asked to have the idea weighed; it is not a REST capability, and no
  client is recorded for it.
- Options: (a) yes, as the last stage of this EPIC, for aggregate types only (recommended: the names
  already equal the terms of the context REST serves, so it is small; it closes part of the one
  cross-cutting gap that is left, X1; and the architecture change that goes first can record it in
  the same reading); (b) yes, as a change of its own after this EPIC: the same work, with a second
  architecture change for one sentence; (c) no, until a client asks.
- Answer: (a). "Yes, as its small last stage" (owner, 2026-12-27)
- → DEC-12, stage 5

## Q: OQ-2 May a small architecture change go first, to widen ADR-020 and record what stays on REST?

- Asked because: the lead decided what is recorded; the repository's rule decides that it is a
  change of its own, and only the owner can record the reading of the changed record.
- Options: (a) yes: a SMALL architecture change, `graphql-contract-scope`, before this EPIC is
  planned (recommended: the only order the fit check accepts; the decision is already taken, so it
  is one record and one reading); (b) no record: then this EPIC shrinks to its stage 1, which stays
  inside ADR-020 as written.
- Answer: (a). "Yes, merge and go ahead" (owner, 2026-12-27). The reading of the new record is
  still the owner's to give, when `graphql-contract-scope` is delivered.
- → DEC-3. Not asked again: what is recorded (S-5), the switch (S-6) and the batch (S-7), which the
  assessment listed as owner questions and the lead decided on its recommendations.

## Q: OQ-3 Which client moves first, and which REST calls does it make today?

- Asked because: the order of the stages follows what the toolkit's own React layer calls, which is
  the only client this repository shows. A client that does not use that layer may need another
  order.
- Options: (a) keep the order 1 to 4 of the proposal until a client says otherwise (recommended);
  (b) name the client and supply the list of REST calls it makes (from its client code or a request
  log), and the order is checked against it before stage 2 is planned.
- Answer: (a), decided by the lead on the shaper's recommendation (2026-12-27): the order stays
  until a client is named. Not the owner's words.
- → DEC-2

## Q: OQ-4 What else must stay true, be proved, or could go wrong, that the lists below do not hold?

- Asked because: the lists come from the code and the assessment, not from how a client will use it.
- Options: (a) take the lists as they are (recommended); (b) add to them.
- Answer: (a), decided by the lead on the shaper's recommendation (2026-12-27): the lists below
  stand as they are. Not the owner's words.

## Taken as known, with no question

**Facts that must stay true** (I-1 to I-6 of `graphql-read-write/inputs/qa.md` stand), with those
this EPIC adds:

| Id | Fact | Holds | Breaks |
|---|---|---|---|
| I-7 | GraphQL shows a caller no comment that REST hides from that caller | a comment for reviewers is absent for an author on both | a referrer's nested field leads to a hidden comment |
| I-8 | A hit, referrer or member shows only what a direct read of that aggregate shows the caller | a hidden aggregate is counted as hidden and not typed | a search hit shows a protected slot |
| I-9 | A comment, an assignment or a cascade delete leaves the same graph and activity as over REST | take over each, same assignment record | a comment stored with no activity |
| I-10 | With `allow_writes` off the schema has no comment, assign, take or drop; with `allow_deletes` off, no delete | the schema of a read-only deployment is unchanged by an upgrade | `comment` is offered because it "changes no document" |
| I-11 | `allowed_actions` and `held_roles` answer what REST's two headers answer for the same caller and aggregate | same lists on both | GraphQL offers a move that REST's header leaves out |
| I-12 | `content_url` gives no access by itself | the address answers 401 without a token | the address carries a secret |
| I-13 | No request costs more than its budget allows, whatever families it mixes | ten root reads stay within `max_aggregates` and the answer bound | 200 histories in one request |
| I-14 | (stage 5) An aggregate in an answer, read with the context, gives triples that the REST JSON-LD read of that aggregate also holds | the title triple is the same | a mapped name gives another predicate |

**What the EPIC must prove:** a service-written class moved over GraphQL, read back over REST; a
collection deleted with its members, and refused without the right on one member; the two fields of
I-11 beside the headers; a file's document changed and deleted, its bytes gone; history, moves and
assignments of one aggregate equal to REST's lists; referrers, members and collections with typed
items and the same hidden count; comments read by two callers of different roles; a comment and a
reply written, read back over REST; assign, take and drop with an outdated version refused where REST
refuses; search and lookup giving REST's hits in REST's order; every one of these refused with REST's
problem document for a caller without the right; the schema of a deployment with writes off.

**Risks the evidence shows:**

| Id | Risk | Likelihood, harm | Answer |
|---|---|---|---|
| RISK-1 | A new family opens a second way to something REST guards (a comment, a principal's roles, a hidden aggregate) | medium, high | Mitigate: DEC-6 and DEC-7; I-7 and I-8 as attack tests per family |
| RISK-2 | The first client turns out to need what is out of scope (batch, administration) | medium, medium | Accept: it uses REST for those, as the docs say; each is a later change |
| RISK-3 | The parity table and its world grow past what a stage can review | high, low | Mitigate: DEC-10 splits the world before rows are added |
| RISK-4 | The architecture change waits for the owner's reading and holds all four stages | medium, medium | Mitigate: it is SMALL and the decision is taken; stage 1 fits ADR-020 as written and can be planned first if the reading is late (a re-shape) |
| RISK-5 | The schema grows past the introspection or SDL limits of a large model | low, medium | Mitigate: the new families are fixed types, not per class; measure in stage 1 |
| RISK-6 | The JSON-LD context cannot make the answer's envelope transparent, so "an answer is RDF" is promised too widely | medium, low | Mitigate: DEC-12 promises the aggregate object only; the PLAN proves the rest with a JSON-LD processor or leaves it out |
