# Hand-over: model-extension, after the acceptance report

## Done
The close started (2026-12-21, branch `feat/model-extension-4`): `evidence/acceptance-report.md` with the demo of the toy's `ReviewComment` through `POST .../comments` (`fields`), run by `evidence/demo.py`, output in `evidence/demo-output.txt`; the questions of `inputs/qa.md` closed; task 4.1 ticked. Every build stage is merged: #972, #1132, #1155.
Checks: the demo passes (201 with `severity`, 201 without, 422 for a toolkit key and for a non-object `fields`, the thread and the OpenAPI as expected); `make check-map CHANGE=model-extension` is in step; `make check-all` on the head of this branch passed.

## Decided since the PLAN
Nothing new in this close. The decisions to vet are listed in section 4 of the report.

## Open
none

## Next
The owner answers the close PR: `accept model-extension` or `reject model-extension: <what is wrong>` (standing acceptance, 2026-12-20: the report merged with every criterion passing counts as accept). On accept: add `evidence/acceptance.md`, merge the close PR after the local gates, then the docs stage (`evidence/docs-owed.md`), the archive per `spec-stewardship`, and the close-out (`scripts/closeout.py model-extension`). On reject: log it in `evidence/decisions-log.md` and plan a fix stage.

## Prompt
On branch feat/model-extension-4 (the close PR, never merged by the lead). Act as the team lead. After `accept model-extension`: run the rest of the close of openspec/changes/model-extension from this note (roadmap-lead.md, item kind `close`): acceptance.md, docs stage, archive, close-out.
