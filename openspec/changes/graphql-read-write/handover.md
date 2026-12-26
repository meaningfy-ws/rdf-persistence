# Hand-over: graphql-read-write, after stage 3

## Done
Stage 3 (tasks 3.1 to 3.9, GraphQL follows changes over server-sent events), PR #1288 (merged by the merge command after this note).
Merged PRs of this EPIC: #1268 (shape), #1284 (plan), #1286 (stage 1), #1287 (stage 2), #1288 (stage 3).

## Decided since the PLAN
D-53 to D-63 (evidence/decisions-log.md, Delivery decisions). For stage 4: the subscription type is always in the schema, so the printed schema of task 4.1 has `Subscription` with every setting, and `Mutation` only with a write setting on. Follow-up issue #1285 holds the findings under the floor.

## Open
none

## Next
Stage 4, task 4.1. Read first: tasks.md §4, the decisions of design.md on the schema command, the generated client and the parity table, its RISK-8, the success measure and the demo of proposal.md, `features/graphql_contract_manual.feature`, specs/. Task 4.4 needs the owner's verdict. Run `make check-all` and `make test-containers` one after the other, with `QUIET_GATE_TIMEOUT=4800` and `TMPDIR` in a folder outside both `/tmp` and the repository: inside it, the generator, seed and packaging tests fail. After a call or a type is moved, run `tests/unit/testkit/test_model_guard.py` and the tests that replace the call by its path before the full gate.

## Prompt
On feature/graphql-read-write, made again from develop: start on opus (guardrails §5). Act as the roadmap lead. Deliver stage 4 of openspec/changes/graphql-read-write from handover.md.
