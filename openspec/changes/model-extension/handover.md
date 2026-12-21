# Hand-over: model-extension, after stage 3

## Done
Stage 3 (a declared extension of a toolkit class, tasks 3.1 to 3.7), PR #1155 (merged by the merge command after this note). Every build box of `tasks.md` is ticked.
Merged PRs of this EPIC: #972, #1132, #1155.
What shipped: the `rp_extensible` / `rp_extends` tags; the extension check E1 to E8 (`checks/extension.py`) and the project IRI exemption; the extension's SHACL shape standing in for `Comment`'s; `most_specific` preferring a declared extension on a shared IRI; `Discussion` building and reading the extension (`comment_fields.py`), `fields` on `Collaboration.comment` and the comment route (`CommentRequest.fields`, `model_response(as_any=)`, OpenAPI `$ref`); the toy's `ReviewComment`; the converter's `toolkit-link-not-generated` report; the how-to `extend-a-toolkit-class.adoc`, the CHANGELOG entry.
Review (epic-end set: correctness and design, one pass each, no Critical; the adversarial tester on the `fields` security surface) and the stage check ran. Fixed in the one pass: a non-object `fields` (a 500 or silently accepted) and an `attributes` entry redefining an inherited slot escaping E5 and E6. Under the floor, in issue #1156: nine lines (an untested `sh:node` redirect, `fields.<x>` blaming, two readers of `rp_extends`, duplicated rebuild in `thread_routes.py`, `extension_of`'s "none" as the name itself, `discussion.py` at its limit, a docstring, E6 on `rdf:type`, TC-3.4-6 only at `with_fields`).
Gates: `make check-all` passed on the head before this note (`333831157`, after the fix pass and the merge of develop); `make test-containers` not run: no non-generated adapter file changed. The stage ran with no reindex slot, so no GitNexus run at its start or end.

## Decided since the PLAN
Delivery decisions of the stage are in this note only; no decisions log is kept for this EPIC.
- The `most_specific` CRITICAL impact (52 dependents) was taken as built, not asked: the change is a tie rule that cannot alter a schema without a declared extension (the design review traced it), and is neither a scope change nor a breaking interface.
- Tasks ran one after the other, each in its own worktree off the stage branch and fast-forwarded in (no task PRs): sequential builders on generator inputs.
- A toy comment now reads back as `ReviewComment` (TC-3.4-7): the expectations of `test_collaboration_discussion.py`, `test_referenced_removals.py` and `test_referrer_labels.py` changed with it, plus the public-face, shape snapshot, `extension_of` face, expected-module-list tests the additions require; `Discussion.__init__` takes a required keyword `models` (built only by `Collaboration`).
- Deviations from the PLAN, as built: the check's problem line is `[extension] <Class>: E<n> ...` (a new `HardRule.EXTENSION`); `declared_extensions` feeds the check and the shapes, `extension_of` the library; the converter's report call sits in `_end_name`, not `_end_usage` (xenon rank); the rebuilt answer in `thread_routes.py` builds the class through `kit.models.named(extension_of(...))` (import contract `toolkit-route-modules`); `rp_extends` has a class-name pattern and `rp_extensible` is boolean in the annotation checks; the TypeScript conformance test narrows `CommentRequest.fields` (`NARROWED`); `schema_families.py` ceiling 309 and `collaboration.py` 329, `discussion.py` stays at 300.
- The `sh:node` redirect in `extensions/shacl.py` (references to a replaced class's shape) was added by the builder beyond the PLAN and has no test (issue #1156).

## Open
none

## Next
Accept the build: the close of `model-extension` (stage-loop *The close*) starts with the acceptance report, `evidence/acceptance-report.md`, with the demo of the toy's `ReviewComment` through `POST .../comments` (`fields`), then the close PR, never merged by the lead, which ends the session. Read first: `proposal.md`, `tasks.md` (§4.1: close the questions in `inputs/qa.md`, hand to `spec-stewardship` for the archive), the "At 0.2" notes and the decisions of `design.md`, this note. Open items for the owner's reading: the unchecked boxes of `tasks.md` "Open issues" are follow-ups, not blockers.

## Prompt
On branch feat/model-extension-3 (off develop; the branch for the close is the one the roadmap precheck names). Start on sonnet. Act as the team lead. Run the close of openspec/changes/model-extension from handover.md (the roadmap lead's loop, roadmap-lead.md, item kind `close`): the acceptance report first.
