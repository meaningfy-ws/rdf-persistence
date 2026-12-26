# Decisions log

## Shaping and planning

2026-12-25 · shape review · the owner asked for it after the PLAN of `graphql-second-contract` merged (pull request 1271) · no decision changed; DEC-1 now says "narrows", as that PLAN does, where it said "replaces"
2026-12-26 · plan attack · 15 counterexamples by `plan-attacker`: 14 fixed in D-2, D-7 to D-10, D-12 to D-14, the matrix and tasks 1.5, 1.8, 1.8b, 1.10, 2.1, 2.2, 2.4, 2.5, 2.7, 2.8, 3.3, 3.5; one, a caller whose only grant is on one aggregate, kept as D-20 · each names an input or an order of events that broke the first draft
2026-12-26 · closing round · answered · by the owner's standing word, on the planner's recommendations: RISK-2, RISK-3 and RISK-5 to RISK-8 accepted as written; no gap left open; merge policy, the repository's own; no new library in the toolkit
2026-12-26 · D-18 · the parity table is a new file, `tests/feature/graphql_parity.feature`, beside the one the EPIC says it extends · that file holds one `Feature` with a gated-SPARQL background
2026-12-26 · D-20 · one exception to the EPIC's "Whatever GraphQL refuses, REST refuses": a caller whose only right is on one aggregate · the living spec's hidden-tenant answer stands for every GraphQL request
2026-12-26 · gate line · 8.7 for this PLAN, where AGENTS.md has 9 · the owner's words of 2026-12-26: "8.7 plan is okay"
2026-12-26 · PLAN · design.md D-1 to D-20, four stages, 42 tasks, on `develop` at `f287e7781` · the EPIC it starts after is archived (`2026-12-26-graphql-second-contract`)
2026-12-26 · D-20 · every open decision taken by the planner's recommendation; the owner is asked nothing · the owner's words of 2026-12-25 and 2026-12-26: assume the recommendations are accepted, plan and deliver all four stages
2026-12-26 · D-18 · new scenarios, nothing weakened: `openspec/changes/graphql-read-write/features/graphql_parity.feature`, `openspec/changes/graphql-read-write/features/graphql_contract_manual.feature` · the PLAN's scenarios, written before the gate
2026-12-26 · D-9 · the spec delta `openspec/changes/graphql-read-write/specs/rp-graphql-surface/spec.md`: the read-only requirement renamed, its scenario "a mutation is refused" kept for a service whose writes are off · written by the planner, not by a subagent: the task allowed helpers for the plan attack and the gate only
2026-12-26 · D-20 · the PLAN exceeds the byte budget (45,056 with the EPIC) by about half · four stages that each release alone, a parity table and seven invariants; cutting would leave a builder to guess
2026-12-25 · rabbit-holes · three added from that PLAN: what ADR-020 fixes, the how-to page its pages point to, and the flip of the rows at the archive · the PLAN of this EPIC would otherwise meet them in delivery
