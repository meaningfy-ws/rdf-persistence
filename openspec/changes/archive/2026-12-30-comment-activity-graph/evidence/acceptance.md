# Acceptance: comment-activity-graph

**Verdict: accepted by the owner**, 2026-12-30.

**Whose words.** The lead asked the owner on the tracking item, with a link to the pull request of the
[acceptance report](acceptance-report.md):

> Do you accept the work on comment activity, with the Oxigraph step to be repeated later?

The owner answered:

> Accept

**What was shown.** Ten of the eleven criteria of the report pass. Criterion 2, gated SPARQL on both
stores, is shown on Fuseki and only partly on Oxigraph. The question to the owner said so, with the cause:
a known fault of the Oxigraph library, older than this change, for which second-store is on hold.

**The demo.** The [demo](acceptance-demo.md) was run by an agent over HTTP on `c41fccb2e`. The owner did
not watch it.

**Still open.** The Oxigraph step of the demo is repeated when second-store goes on (D-62). The follow-ups
stay in issue [#1389](https://github.com/meaningfy-ws/rdf-persistence/issues/1389). Nothing is released.
