# Hand-over: model-extension, after the acceptance report

## Done
The close started (2026-12-21, branch `feat/model-extension-4`): `evidence/acceptance-report.md` with the demo of the toy's `ReviewComment` through `POST .../comments` (`fields`), run by `evidence/demo.py`, output in `evidence/demo-output.txt`; the questions of `inputs/qa.md` closed; task 4.1 ticked. Every build stage is merged: #972, #1132, #1155.
Checks: the demo passes (201 with `severity`, 201 without, 422 for a toolkit key and for a non-object `fields`, the thread and the OpenAPI as expected); `make check-map CHANGE=model-extension` is in step; `make check-all` on the head of this branch passed.

## Decided since the PLAN
Nothing new in this close. The decisions to vet are listed in section 4 of the report.

## Open
none

## Next
Accepted 2026-12-21 under the standing acceptance (`evidence/acceptance.md`, every criterion pass). Next step: the docs stage (`evidence/docs-owed.md`, if the change owes docs; none owed means skip it), then the archive per `spec-stewardship`, then the close-out (`scripts/closeout.py model-extension`), one step per session.

## Prompt
Act as the team lead. The close of openspec/changes/model-extension is accepted: run the next step of the close from this note (roadmap-lead.md, item kind `close`): docs stage, archive, close-out.
