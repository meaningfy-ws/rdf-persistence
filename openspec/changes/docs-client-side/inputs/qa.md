<!-- SECONDARY INPUT: preserved, never groomed. -->

# Questions of docs-client-side (round 1, 2026-12-05)

Asked through the lead; the planner cannot ask the owner directly. The developer answered on
2026-12-05, through the coordinator: option (a), the recommended one, for every question.

| Id | Question | Options | Recommended | Answer |
|---|---|---|---|---|
| B17-Q1 | Who writes the two pages no code EPIC plans, the React tutorial (G2) and the generate-or-configure explanation (G8)? | (a) B17, in a stage after B7 and B10 stage 3; (b) move G2 into B7 and G8 into B10, B17 keeps only the frame | (a): the gated plans of B7 and B10 stay closed; B15 DEC-3 already gives G2 to B17 | (a), developer, 2026-12-05 → DEC-1 |
| B17-Q2 | How is "a code EPIC ships its page" enforced? | (a) a `check-docs` rule on a register, failing when an archived change lacks its page; (b) a written rule and a checker item only; (c) a per-PR check mapping code to changes | (a): it fails deterministically with existing tooling; (c) has no reliable mapping | (a), developer, 2026-12-05 → DEC-2 |
| B17-Q3 | How is the React tutorial's example tested? | (a) typecheck in `make check-example`, plus one cold read; (b) (a) plus a Node run against the served example; (c) a browser test | (a): B7 already proves the client at run time; the typecheck catches drift of the API's shape | (a), developer, 2026-12-05 → DEC-3 |
| B17-Q4 | Do the policy file, workflow files and frames get reference pages (G10's remainder)? | (a) no: B10 makes them generated, so G8's table names each and links the how-to; (b) one reference page per format | (a): a reader writes schema annotations, not these files | (a), developer, 2026-12-05 → DEC-4 |
| B17-Q5 | Does the React tutorial wait for B11's generic layer? | (a) no: plain React on B7's client, B11 updates it; (b) wait for B11 | (a): B15 DEC-3; B11 is LARGE and later | (a), developer, 2026-12-05 → DEC-5 |
