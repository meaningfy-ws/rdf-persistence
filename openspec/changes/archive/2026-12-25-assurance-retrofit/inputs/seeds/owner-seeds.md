# Owner seeds, 2026-12-23

Secondary input, preserved from the shaping task. The EPIC supersedes it.

1. The analysis report `retrofit-analysis.md`, beside this file. It is a worker's analysis, not
   verified fact: re-check any figure the proposal relies on.
2. Owner, on that report: "accept all your recommendations, shape the assurance EPIC". The accepted
   recommendations are:
   - Tier: Critical, with contracts advisory (one recorded override) until the contract work lands.
   - Ports stay `typing.Protocol`; no conversion to ABCs, no breaking public interface.
   - `icontract` may become a runtime dependency, limited to the few service methods carrying named
     invariants (transaction, access decision, tenant move).
   - Mutation: widen mutmut to access, persistence and tenancy services; trial fermut on changed
     lines beside mutmut before choosing between them. Never in `check-all` or CI.
   - Contracts written into the existing conformance suites, with invariant ids on the proving
     tests; a `tester` Hypothesis profile.
   - Strict mypy with the 142 errors fixed, and triage of the shared Semgrep findings before
     gating: the report put these outside the assurance EPIC. Say in the proposal whether they are
     in or out and why.
   - Not wanted: strict type-checking of all tests, clearing the `ANN401` findings, regenerating
     import contracts from records, `deal`, CrossHair, formal reasoning, a port check that passes
     because it sees nothing.
3. Owner, new scope: "this upgrade must also address the upgrade to architecture as docs and docs as
   architecture. and the robust and reliable recommendation of how specs and architecture must be
   managed; assess and plan how this could be implemented here as well". So the EPIC also covers how
   skillery 5.1 wants architecture, records, use cases and specs kept, assessed against what this
   repository has and shaped into a retrofit for this library. This supersedes the report's lean
   towards "minimal records".
4. Context to verify: the running skillery 5.1.0 upgrade (worktree `skillery-5-1-0`) now ships only
   the roadmap part of the upgrade. The remaining steps of the upgrade guide (tier file, shared
   checks, records and the rest) are therefore candidates for this EPIC.
