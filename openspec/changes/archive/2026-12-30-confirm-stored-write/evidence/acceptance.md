# Acceptance: confirm-stored-write

**Verdict: `accept confirm-stored-write`, taken by the lead on the owner's standing words**, 2026-12-30.

**Whose words.** The owner did not type this verdict and has not answered the
[acceptance report](acceptance-report.md). It is taken on these words of the owner of 2026-12-20, as the
lead's standing instructions record them:

> Merge whatever possible, accept all, and execute next via bot

The words name no EPIC. The lead's instructions apply them to a change whose report is merged and whose
every criterion reads pass. Section 8 of the report announced this step.

**What was shown.** The acceptance report, merged in pull request
[#1385](https://github.com/meaningfy-ws/rdf-persistence/pull/1385). All eight criteria of its section 5
read pass, and both cases of its section 6 are as the target.

**The demo.** The two scenarios of the [feature file](../features/confirm-stored-write.feature), run by an
agent as automated tests on `e4e78dbf5`, over an in-memory store. No real database was used, and the owner
did not watch it.

**Decisions.** Those of the report's section 4 are accepted under the same words, as recommended. Two of
them have a consequence worth knowing: a rare false conflict can happen for a little longer (RISK-6), and
the sending of the event by the relay's own interval has no test (D-7).

**Still open.** The acceptance changes nothing for the items of the report's section 7. Issues
[#1384](https://github.com/meaningfy-ws/rdf-persistence/issues/1384) and
[#1324](https://github.com/meaningfy-ws/rdf-persistence/issues/1324) stay open. Nothing is released.

To overrule this verdict, the owner answers `reject confirm-stored-write: <what is wrong>`.
