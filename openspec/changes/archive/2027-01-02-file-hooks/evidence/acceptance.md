# Acceptance: file-hooks

**Verdict: open, 2027-01-02. It waits for the owner's answer.**

**Why the lead does not accept.** The owner's standing words of 2026-12-20, "Merge whatever possible, accept
all, and execute next via bot", are applied by the lead's instructions to a change whose acceptance report
is merged and whose every criterion reads pass. Every criterion passes, but the report is not merged: it is
in the same pull request as this file (D-21 of the [decisions log](decisions-log.md)). The first version of
this file left that condition out; the review of the close found it (D-31).

**What the verdict will rest on.** The [acceptance report](acceptance-report.md): all twelve criteria of its
section 5 read pass, and the four measures of its section 6 are as the target. The demo was run by an agent
on `3749eab73` over an in-memory store ([transcript](demo-transcript.md)). No real database was used, and
the owner did not watch it.

**Worth knowing before the answer.** The earlier file that a callback receives holds also the fields the
caller may not read, and the how-to page does not say so yet (D-19).
