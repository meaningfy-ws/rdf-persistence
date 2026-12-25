run 1, 2026-12-25, 8.5/10, fail
run 1, 2026-12-25, gap check of 8.5/10: 6 of 6 gaps closed, pass
run 2, 2026-12-25, 8.8/10, pass

Run 2: a fresh independent reader (`gate-runner`), full gate, asked for by the lead, on commit
`875025a91`; it read neither this file nor the decisions log before scoring. It passes against the line of 8.7
that the lead gives as the owner's, and is below the skill's usual 9; the reader's own verdict at 9
is "fail". The PLAN is unchanged since the run. Open gaps:
1. Blocking, by the reader's word: D-3 has the builder take the four consequence rows from the
   proposal, whose wording ("An update over GraphQL changes ...") reads as true today, against D-2.
   Fix: give the four rows word for word in D-3.
2. Error matrix, first row: `make check-records` reads only planned rows, so a closed
   `graphql-read-write` shows after the owner's reading, not before.
3. INV-1 is checked by reading, with no `@manual` scenario.
4. Error matrix, last row: "by D-5" gives no text for a line found elsewhere.
5. No task says who runs the two site scenarios, when, and with which build command.
6. Task 1.2: search P matches "backup" and "read-only", not GraphQL; the sentence reads otherwise.

Run 1: independent reader (`gate-runner`), full gate, on the files and the check scripts; it ran no
command. The gap check is the planner's own, inline, and gives no new score.

1. The proposal asked for "planned" in ADR-020's status line, D-2 forbids it: the answer to RISK-2 in
   the proposal now says what D-2 does.
2. INV-1 did not tell a decision sentence from a claim about today: D-2 and INV-1 name the subject a
   sentence may have, and D-3 and D-5 are reworded to it.
3. `questions.adoc` still called the endpoint read-only: D-5 corrects that answer too.
4. The log cited a D-6 that did not exist: added.
5. ADR-020 had no description text: D-3 gives it.
6. The day in the reading patch and the worktree were open: task 1.4 states both.
