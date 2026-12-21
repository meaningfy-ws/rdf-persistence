# Acceptance: model-extension

Date: 2026-12-21. Verdict: **accepted**, every criterion passes.

The owner's standing accept (2026-12-20): "Merge whatever possible, accept all, and execute next
via bot"; "yes align both". Taken as `accept model-extension` for a report in which every
criterion reads pass. The report (`evidence/acceptance-report.md`, merged in #1163) states:

> Verdict against the EPIC's criteria (a consumer adds a field to a toolkit class and it
> round-trips; the four W3C forms exist): pass. `make check-map CHANGE=model-extension`: every
> scenario of the change has a test.

Every build stage is merged: #972, #1132, #1155. The demo (`evidence/demo.py`, output in
`evidence/demo-output.txt`) shows the extension through `POST .../comments` (`fields`).

| Criterion | Evidence | Verdict |
|---|---|---|
| A consumer adds a field to a toolkit class and it round-trips | the demo: 201 with `severity`, 201 without, 422 for a toolkit key and for a non-object `fields`, thread and OpenAPI as expected | pass |
| The four W3C forms exist (anchor, file mappings, history, compact-IRI expansion) | the scenario tests of stages 1 and 2 | pass |
| Every scenario of the change has a test | `make check-map CHANGE=model-extension` in step | pass |

## Not done

The decisions of section 4 of the report (D-15 to D-17, D-21, the stage 3 `most_specific` rule)
were accepted by this accept; the follow-ups of section 7 stay open (issue #1156 and the "Open
issues" of `tasks.md`). Nothing was sent. No release.
