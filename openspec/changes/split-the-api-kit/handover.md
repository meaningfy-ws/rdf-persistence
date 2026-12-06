# Hand-over: split-the-api-kit, after stage 1

## Done

Stage 1 (`Documents` a face over seven parts), the PR of branch `refactor/split-the-api-kit-1`
(merged after this note). Full gates green on its head before the note; review L2+L3 and the
checker passed (results in the PR body).

## Decided since the PLAN

DD-1 to DD-8 and "Stage 1 review, under the floor" (design.md, Delivery decisions). DD-1 and
DD-2 bind stage 2: `ServiceKit.search` and `searches` go to `kit_lookup.py`; a part that logs takes
the face's `log` injected (no `KIT_LOGGER`). DD-5: the contract snapshot is the existing
`tests/unit/api/test_openapi_served.py` (`make refresh-served-golden`), not a new file.

## Open

- A new module needs a row in `tests/unit/layout_table.py` (`test_theme_layout.py`): stage 1's
  builders missed it; brief it in every task that creates a module (stages 2 and 3).
- `test_api_faces.py` reads the class, so a property added to a face shows as a new member, and
  `ServiceKit`'s instance attributes are not pinned (task 1.1's report); TC-2.1b's check of the 32
  attributes needs its own assertion in task 2.1.
- xenon's module rank refused two extractions in stage 1 (DD-6, DD-7): expect it in stage 2.
- The coordinator planned a parallel stage-2 session (owner, "Prioritise b7 ASAP", 2026-12-06):
  it starts from `develop` once this PR merges.

## Next

Stage 2 (`ServiceKit`), task 2.1. Read first: tasks.md §2, design.md D-2, D-4, D-5, D-6, DD-1,
DD-2; `tests/unit/api/test_api_faces.py`.

## Prompt

Act as the team lead. Deliver stage 2 of openspec/changes/split-the-api-kit from handover.md.
