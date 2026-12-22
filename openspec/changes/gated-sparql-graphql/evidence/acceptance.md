# Acceptance: gated-sparql-graphql

Date: 2026-12-22. Verdict: **accepted**, every criterion passes on `develop`.

The owner's standing accept (2026-12-20): "Merge whatever possible, accept all, and execute next
via bot"; "yes align both". Taken as `accept gated-sparql-graphql` for a report that is merged and
in which every criterion reads pass. The report is [acceptance-report.md](acceptance-report.md),
merged with PR 1191 (`6399032c3` on `develop`); its table of criteria is the evidence and is not
repeated here.

The owner answer on item 171 (2026-12-22), as relayed to the lead by the coordinating session:
"Merge 1191 (starts acceptance) and plan a patch release".

Every stage PR is merged: #1182, #1183, #1186, #1188. The report's section 8 states what stays
unproven (the database reading the rewritten query as the toolkit does; a differently configured
Fuseki) and that the released 0.42.0 does not pass the no-hidden-value criterion.

## Not done

Nothing was released. The stage 4 fix is in no release; until it is, SPARQL stays switched off on
0.42.0. Releasing is the owner's call. The follow-ups listed in the report's section 7 and in the
tasks' open issues are not filed.
