<!-- SECONDARY INPUT: the owner's request of 2026-12-27, as the coordinating session relayed it to
     the shaping session. Never groomed. The EPIC (../../proposal.md) is the shaped truth. -->

# The owner's request, 2026-12-27

The shaping session did not talk to the owner. What follows reached it through the coordinating
session's task; only the text in quotation marks is the owner's own wording.

1. After reading the assessment (`../assessment.md`): "Go ahead and shape that epic will, and then
   plan it in its own worktree".
2. The title the owner used for the EPIC: "covering most of the rest api".
3. The aim, in the coordinator's words: the owner wants GraphQL to be a serious second API next to
   REST. The owner's own phrase "a serious second" API is recorded in
   `openspec/changes/archive/2026-12-26-graphql-second-contract/inputs/seeds/owner-note-2026-12-25.md`.
4. One more idea the owner asked to have weighed, in the coordinator's words: publish a JSON-LD
   context for the GraphQL field names, so that an answer can be read as RDF. GraphQL-LD itself
   stays out, as ADR-020 records.

## Decided by the lead, on the assessment's recommendations

Relayed with the task, to be recorded as the lead's decisions:

- The list of what stays REST only becomes a recorded decision that widens ADR-020 from aggregates
  to aggregates and what hangs on them.
- Comments and assignments come with `allow_writes` and get no switch of their own.
- No atomic batch over GraphQL, unless the owner picks the full scope.

## Asked of the owner, and answered on 2026-12-27

The answers reached the shaping session as a message of the coordinating session, while the EPIC was
being shaped. The quoted words are the owner's.

- Lean, balanced or full scope? "Balanced: also history, comments, assignments, search"
- Who will use GraphQL first? "We will try to rewire mwb2 to graph ql or another project, rodix
  soon." The coordinator's reading: either the Mapping Workbench (MWBv2) or Rodix, not decided
  which; an intention, not a stated list of needs.
- May the maximum on "contains" texts also apply to REST? "Yes, with an upgrade note". Built by the
  worker on `feature/graphql-request-limits`, so outside this EPIC.

## Work by others, taken as done before this EPIC starts

A worker on the branch `feature/graphql-request-limits` adds the two missing limits: the number of
"contains" texts per GraphQL request, and the size of an answer.
