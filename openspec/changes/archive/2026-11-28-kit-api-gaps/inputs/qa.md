# Q&A record of `kit-api-gaps` (secondary, never groomed)

Shaped in subagent mode on 2026-11-28: no question could be asked directly. Round 1 went to the
lead as one round; each answer below is the planner's recommendation.

**Answers (2026-11-28, the developer, relayed by the coordinator):** Q-1 to Q-5 all accepted as
recommended: optional identity defaulting to `NoIdentity`; a synchronous `authorise` reusing the
loaded access; `ServiceKit` takes a pre-built `Workflows` and re-checks it; `service_view`
exported; one stage, one PR. DEC-1, DEC-2, DEC-4, DEC-5 and DEC-6 are no longer provisional.

| Q | Question | Options | Recommended and accepted | Becomes |
|---|---|---|---|---|
| Q-1 | How does a kit go without an identity? | (a) optional `identity`, default `NoIdentity()`, also exported; (b) only export `NoIdentity`, `identity` stays required; (c) `kit.identity: Identity \| None` | (a): no `None` checks, and the issue's reproduction call works | DEC-1 |
| Q-2 | Does `authorise` reuse the request's access or reload it? | (a) reuse, synchronous; (b) reload, async | (a): one read per request, as `rules.may` today | DEC-2 |
| Q-3 | How does a rule reach the kit's workflows? | (a) pre-built `Workflows` the kit re-checks; (b) reader `workflow_for`; (c) rule factory `(kit) -> rule` | (a): smallest, drift caught at start-up | DEC-4 |
| Q-4 | Export `service_view`? | (a) yes; (b) no, the consumer uses `load_schema` (a second parse) | (a): one parse in all | DEC-5 |
| Q-5 | Stages? | (a) one stage, one PR; (b) one stage per issue | (a): SMALL, one surface | DEC-6 |

Test-scenario interview (answered from the issues' acceptance criteria): the scenarios in
`../specs/` and `../features/kit_api_gaps.feature`; the edge cases are the error matrix of
`../design.md`.

Risk questions (R-0002), answered by the planner: what outside could change (the parallel changes
touching workflows and the testkit: RISK-1); who is hurt and how badly (a batch acting on a grant
revoked mid-request: RISK-2; an API wired without identity: RISK-3); what we do (rebase, document);
what we accept (RISK-2, RISK-3, RISK-4).
