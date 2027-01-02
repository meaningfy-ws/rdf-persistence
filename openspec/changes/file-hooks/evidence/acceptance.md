# Acceptance: file-hooks

**Verdict: `accept file-hooks`, taken by the lead on the owner's standing words**, 2027-01-02.

**Whose words.** The owner did not type this verdict and has not answered the
[acceptance report](acceptance-report.md). It is taken on these words of the owner of 2026-12-20, as the
lead's standing instructions record them:

> Merge whatever possible, accept all, and execute next via bot

The words name no EPIC. The lead's instructions apply them to a change whose every criterion reads pass.
The report and this acceptance are in one pull request, by decision D-21 of the
[decisions log](decisions-log.md).

**What was shown.** The acceptance report. All twelve criteria of its section 5 read pass, and the four
measures of its section 6 are as the target.

**The demo.** Run by an agent on `3749eab73` over an in-memory store ([transcript](demo-transcript.md)). No
real database was used, and the owner did not watch it.

**Decisions.** Those of the report's section 4 are accepted under the same words, as recommended. One has a
consequence worth knowing: the earlier file that a callback receives holds also the fields the caller may
not read, and the how-to page does not say so yet (D-19).

**Still open.** The acceptance changes nothing for the items of the report's section 7. Nothing is released.

To overrule this verdict, the owner answers `reject file-hooks: <what is wrong>`.
