# Hand-over: model-extension, after stage 2

## Done
Stage 2 (the history, tasks 2.1 to 2.4), PR #1132 (merged by the merge command after this note).
Stage 1 was PR #972. `Session.history` and `Outbox.history` read the activity graphs that changed an
aggregate; `Collaboration.history` decodes them into `History` (oldest first, paged, an activity its
class refuses skipped with one `WARNING`); `GET {member}/history` answers `HistoryPage` on every
served root. Docs: a history section in `howto/serve-collaboration-routes.adoc`, the HTTP reference,
the CHANGELOG.
Merged PRs of this EPIC: #972, #1132.
Review (design and spec, one pass, no Critical) and the stage check ran. Fixed: the spec delta's
limit and status (200 and 400), the class fallback that hid a mapper `KeyError`, the drift record,
the module in the `collaboration-layers` contract. Under the floor, in issue #1133: the feature
scenarios are thinner than the spec's, a docstring, private `DocumentApi` access.
Gates on the head before this note (`feaadd337`, develop merged): `make check-all` passed (13.5k tests); `make test-containers`
passed earlier in the stage (the adapter-facing integration test of `Session.history`).
`develop` was red at the start of the session (stale workflow tests after the CI cut); it was fixed
in PR #1135, the stage branch carries the deletion of the orphan test only because that fix landed
later.

## Decided since the PLAN
The history module is a new file `collaboration/services/aggregate_activities.py` because the old
one moved on `develop` (recorded as the last decision of design.md, with the signature change);
`aggregate_history` returns the sorted list and `Collaboration.history` builds the page (a linter
limit of 7 arguments). Delivery decisions of the stage are in this note only; no decisions log is
kept for this EPIC.

## Open
none

## Next
Stage 3 (a declared extension of a toolkit class), task 3.1. Read first: tasks.md section 3,
design.md decisions 7 to 10 and the "At 0.2" notes, specs/rp-discussion, rp-generation,
rp-metamodel and rp-uml-import. Stage 3 owns the `most_specific` CRITICAL impact; its tasks edit
generator inputs, so each builder works in its own worktree and runs `make generate`.

## Prompt
On branch feat/model-extension-3 (off develop). Start on sonnet. Act as the team lead. Deliver stage 3
of openspec/changes/model-extension from handover.md (the roadmap lead's loop, roadmap-lead.md).
