# Acceptance: file-hooks

**Verdict: accepted by the owner, 2027-01-02.**

**The owner's answer.** The lead asked "Do you accept file hooks?" on the board, with a summary and a link to
the [acceptance report](acceptance-report.md). The owner answered:

> Accept

The standing acceptance of 2026-12-20 was not used: it holds once the report is merged, and here the report
and the archive are in one pull request (D-31 of the [decisions log](decisions-log.md)).

**What the verdict rests on.** All twelve criteria of the report's section 5 read pass, and the four
measures of its section 6 are as the target. The demo was run by an agent on `3749eab73` over an in-memory
store ([transcript](demo-transcript.md)). The question said that no real database was used. The owner did
not watch the demo.

**Said with the question.** The earlier file that a callback receives holds also the fields the caller may
not read, and the how-to page does not say so yet (D-19). Recommended: one sentence on that page with its
next change.

**Still open.** The acceptance changes nothing for the items of the report's section 7. Nothing is released.
