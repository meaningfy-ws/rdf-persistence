# Hand-over: second-store, stage 2 held

## Done
Stage 1, PR #1208. Stage 2 is not done: tasks 2.1 and 2.2 are complete; the edits of 2.3 to 2.8 are on `feat/second-store-2` in a draft PR, with 106 Oxigraph cases red and Fuseki green.
Merged PRs of this EPIC: #1208.

## Decided since the PLAN
D-9 to D-22, evidence/decisions-log.md, Delivery decisions.

## Open
second-store held (owner B, 2026-12-23) until pyoxigraph fixes the empty NOT IN filter and the CONCAT/COALESCE space rejection; also the ADD GRAPH difference noted.

## Next
Stage 2, tasks 2.3 to 2.9, once a `pyoxigraph` release with both fixes is out: raise the pin, then run the files of 2.3 to 2.8 with `-k oxigraph`. Read first: tasks.md §2, D-22, evidence/upstream-pyoxigraph-issue.md (3 and 4 are drafts; filing needs the owner's yes). Still to do: cite oxigraph/oxigraph#2145 in the `query_within` docstring of the port.
For stage 3 (carry into its hand-over): filed upstream as oxigraph/oxigraph#2145 (`COUNT(*)`, D-19) and #2146 (stack overflow, D-14); do not claim the public name (task 3.1) until the docs state the `COUNT(*)` difference. Follow-ups: #1203.

## Prompt
On feat/second-store-2: Start on sonnet. Act as the team lead. Resume stage 2 of openspec/changes/second-store from handover.md.
