# Hand-over: model-reference-docs, after stage 1

## Done
Stage 1, the only stage: PR #491, admin-merged by the developer's grant for this epic, then
archived in the same PR. No acceptance demo: the developer waived it (2026-11-28).

## Decided since the PLAN
D-10, D-11, D-12, D-13, D-14 (design.md, Delivery decisions).

## Open
- Gate: the full `make check-all` was not run to completion on the final head. The developer
  asked (2026-11-28) to skip runs expected to pass. What did run on the rebased head: `make
  check-generated` (green) and the reference, inputs and extension-register tests (179 passed);
  `make check-quality` was green on the pre-rebase head; the library change is one rename (its
  247 tests green).
- Follow-ups from the review, under the floor in design.md: lift the D-3 role classification
  and the part walk into `schema_structure` and share them with the diagram; a `path` field on
  `InvalidWorkflow` and `InvalidRoleDefinition`; make the library's `_by_name` public and reuse
  it; small refactors of `extensions/asciidoc.py`; the extra test cases L2 listed.
- `collection-members-route` (#490) had not merged; it rebases onto this change (generated
  manifests, `rp_generation.yaml`).

## Next
The consumer (MWB2): add `docs` to its four targets; replace the hand-written class and roles
tables in `architecture/model.adoc` with includes, one page per target; regenerate once after
upgrading. The key, include line, anchor form and roles-file rule are in the #481 comment.

## Prompt
None for this repository: the epic is closed.
