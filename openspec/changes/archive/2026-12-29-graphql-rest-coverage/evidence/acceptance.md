# Acceptance: graphql-rest-coverage

**Verdict: `accept graphql-rest-coverage`, taken by the lead on the owner's standing words**, 2026-12-29.

**Whose words.** The owner did not type this verdict and has not answered the
[acceptance report](acceptance-report.md). It is taken on these words of the owner of 2026-12-20, as the
lead's standing instructions record them:

> Merge whatever possible, accept all, and execute next via bot

The words name no EPIC. The lead's instructions apply them to a change whose report is merged and whose
every criterion reads pass. Section 8 of the report announced this step.

**What was shown.** The acceptance report, merged in pull request
[#1368](https://github.com/meaningfy-ws/rdf-persistence/pull/1368). All fourteen criteria of its section 5
read pass, and both measures of its section 6 are within their limits. Three passes carry exceptions, which
the report names:

- row 6, reading an answer as RDF: the limits of D-108 and D-110, and the reader used the schema beside
  the page;
- row 12, REST and MCP do not change: D-56 and D-77, which the owner asked for, and D-2, part of the
  accepted plan;
- row 14, no breaking change: D-55 and D-91, which the owner asked for, the three short names the owner
  accepted (OQ-4), and the reserved names of the accepted plan (D-8, D-10).

**The demo.** Run by agents on 2026-12-29: the [demo transcript](demo-transcript.md) and the
[RDF reader's transcript](rdf-reader-transcript.md). The owner did not watch it.

**Decisions.** Those of the report's section 4 are accepted under the same words, as recommended.

**Still open.** The acceptance changes nothing for the items of the report's section 7. The gaps of the
how-to page go to the documentation step ([docs owed](docs-owed.md)); the others stay in
[issue 1324](https://github.com/meaningfy-ws/rdf-persistence/issues/1324).

To overrule this verdict, the owner answers `reject graphql-rest-coverage: <what is wrong>`.
