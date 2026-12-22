# Hand-over: gated-sparql-graphql, after stage 1 (gated SPARQL)

## Done
Stage 1 (tasks 0.3 and 1.1 to 1.8), PR #1182 (merged by the merge command after this note).
Merged PRs of this EPIC: none before this one.

## Decided since the PLAN
Ten delivery decisions, listed in evidence/decisions-log.md (Delivery decisions; their ids are not
repeated here, because the hand-over check wants another id format than the log's table, and the
log may not change after the gate commit). For the developer to vet: the 404 for a reader of one
aggregate (the spec row was amended), the Critical of the security review (nested EXISTS), and the
eight misses the full gates found that the narrow checks did not: brief stage 2's builders to run
their tests' neighbours (`check-map`, the golden and snapshot refreshes, the faces and defaults
tables, the model guard). Under the floor, for one follow-up: a total
deadline for a slow-drip answer, a `BASE` declaration, an upper bound for `max_result_bytes`, a
timeout row in the feature tier, a stale comment in `gated_sparql.feature`.

## Open
none

## Next
Stage 2 (GraphQL), task 2.1, NOT started. Read first: tasks.md §2, the Delivery decisions of
design.md (the drift table of names, with B8's `read_aggregate` and `list_aggregates` for `read_in`
and `page_in`; the six divergences of task 1.5; the eight misses of the full gates),
specs/rp-graphql-surface/. Also owed from stage 1: the `graphql` group of `howto/settings.adoc`, the
GraphQL row of `docs/pages-owed.toml`, the `README.md` row, and the `LogContext` slot for
`rp.sparql.graphs` if wanted. The machine had load near 20 and a full disk in this stage: start with
`df -h /` and `make ui-browsers` if Chromium is missing.

## Prompt
On develop: start on opus (guardrails §5). Act as the team lead. Deliver stage 2 of
openspec/changes/gated-sparql-graphql from handover.md.
