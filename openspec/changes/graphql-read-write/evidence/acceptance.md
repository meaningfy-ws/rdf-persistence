# Acceptance: graphql-read-write

**Verdict: `accept graphql-read-write`, taken by the lead on the owner's standing words**, 2026-12-27.

**Whose words.** The owner did not type this verdict and has not answered the
[acceptance report](acceptance-report.md). The lead takes it on these standing words of the owner,
as the coordinating session relays them:

2026-12-20:

> Merge whatever possible, accept all, and execute next via bot

2026-12-25:

> i need the graph ql and architecture both graphql epics shaped and planned and implemented. I trust you please coordinate and folow that htisis done, ask me nowthing just assume i acceot your recommendations and proceeed towards completion a-Z epic iplementatuion delivery

2026-12-26:

> go ahead, plan and deliver graphql-read-write all four stages

**What was shown.** The acceptance report, in pull request
[#1289](https://github.com/meaningfy-ws/rdf-persistence/pull/1289). Every criterion of its section 5
passes, and both measures of its section 6 are within their limits. One row was conditional, the
parity table against a real database: it is met, since #1289 records `PASS make test-containers` on
`57fdc19d5`, 840 passed, the parity table among them.

**The demo.** Run by agents on 2026-12-27: the [demo transcript](demo-transcript.md) and the
[client page's transcript](client-page-transcript.md). The owner did not watch it.

**Decisions.** Those of the report's section 4 are accepted under the same words, as recommended.

**For the owner.** The acceptance changes nothing for these items of the report's section 7:

- the architecture page lags: its list of modules lacks twelve `api` modules, and the page
  `generate-and-configure` lacks the printed schema;
- no limit on the number of "contains" texts in a listing, nor on the size of a GraphQL answer;
- MCP takes `held_by` and `not_held_by` and ignores them.

To overrule this verdict, the owner answers `reject graphql-read-write: <what is wrong>`.
