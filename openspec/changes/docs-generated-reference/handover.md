# Hand-over: docs-generated-reference, after stage 2

## Done
Stage 2 (tasks 0.2 and 2.1 to 2.5), merged by the merge command after this note. Merged PRs of this
EPIC: #825 (stage 1). Task 2.5's M1 re-run passed 3 of 3 (`evidence/agent-read.md`, from `llms.txt`
at the stage head). The branch was rebased onto develop at its merge turn: every operation merged
since carries a `Needs:` sentence, the served golden differs from develop in descriptions only
(checked with descriptions blanked), the docs reference and scenario map are refreshed.

## Decided since the PLAN
DD-11 (rebase: scenario-map markers, `Scope` and `Need` on the model guard's allow list) and DD-12
(review: no Critical; the stale assignees paragraph and the cascade-delete need sentence fixed;
under the floor: `need.py` names two settings in a sentence, `llms_index.py` drops a read-first page
missing from the nav), both in `design.md`; the two nits are in the `tasks.md` todos. Gates:
`make check-all` green on d04193fdc (13320 passed, coverage 96.83%); `make check-map
CHANGE=docs-generated-reference` green; reviews correctness and design. `openspec validate
--strict` reports four long-requirement warnings only. `make test-containers` not run (no adapter
changed). GitNexus `detect_changes` not run. CI is advisory (merge-on: local-gates).

## Open
none

## Next
Accept the EPIC (no build stage is left): the close, starting with the acceptance report. The owner
accepted it in advance on 2026-12-20 ("accept all"). Then sync the specs and archive the change
(spec-stewardship). B17 (`docs-client-side`) waits for this PR: whoever merges second rebases and
runs `make check-docs`.

## Prompt
On `develop`, in a new worktree: start on sonnet (guardrails §5). Act as the team lead. Run the close
of openspec/changes/docs-generated-reference from handover.md: the acceptance report, then the specs
sync and the archive in the close PR.
