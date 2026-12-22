# Hand-over: gated-sparql-graphql, close (acceptance report)

## Done
The acceptance report, evidence/acceptance-report.md, on its close PR #1184 (draft, not merged).
Merged PRs of this EPIC: #1182, #1183.

## Decided since the PLAN
The delivery decisions in evidence/decisions-log.md, the last one raising the question below.

## Open
The report fails one criterion: over SPARQL, a relative address under a `BASE` of the `urn:` kind
reads an internal value. The owner answers `reject gated-sparql-graphql: refuse BASE in gated SPARQL,
with a test` (recommended: a fix stage) or `accept gated-sparql-graphql` (known limit). Do not merge
release PR #1041 before the fix or the acceptance.

## Next
On the owner's answer. Reject: log it in evidence/decisions-log.md and plan the fix stage (refuse
`BASE` in core/domain/client_query.py, test first), then redo the report's section 5. Accept: add
evidence/acceptance.md to the close PR and merge it, then docs, archive and close-out.

## Prompt
On develop: start on opus (guardrails §5). Act as the team lead. Read
openspec/changes/gated-sparql-graphql/handover.md on branch feat/gated-sparql-graphql-close and act
on the owner's answer to its Open question.
