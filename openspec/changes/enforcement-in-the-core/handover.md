# Hand-over: enforcement-in-the-core, after stage 1

## Done

Stage 1 is complete in two PRs.

- **Part one** (`feat/enforcement-in-the-core-1`, merged without review or CI by the owner's
  direction, DD-8): tasks 1.1 (the policy file), 1.2 (the caller's agent) and 1.5 (SHACL in the
  library).
- **Part two** (`feat/enforcement-in-the-core-1b`, the PR this note closes): task 1.3
  (`AccessPolicy`, relation roles), task 1.4 (every caller on the policy), and 1.6's close: the
  L2+L3 pass with one Critical fixed (DD-18), a gate fix (DD-19), the checker (its one unmet item
  added on the owner's word), `make check-all` and `make check-spec`.
  The 1.4 go came from the owner in that session (DD-14).

## Decided since the PLAN

DD-1 to DD-19 (design.md, Delivery decisions). Those that bind the next stages:

- DD-6: a relation role never enters a read decision. DD-18: a verb that decides on the user's
  roles (a move, a change of assignees) checks `policy.within_ceiling` itself. Stage 2's trusted
  blocks rely on this, since the guard does not check inside them.
- DD-11, DD-16: `AccessRules.readable_slots` is gone; `AccessPolicy.readable_slots` is the seam.
- DD-17: the kit holds `policy`; `kit.rules` is a property over it.
- DD-19: a value that only holds data is a LinkML model, even beside a port (the model guard
  refuses a dataclass). D-4's `CommitChange` is such a value: model it in LinkML, or argue its
  entry on the guard's allow list in a delivery decision before 2.1 is briefed.

## Open

- **Stage 2 waits for B4** (split-the-session) stage 4. Stage 3 is merged (#844: the session's
  parts reach the store only through `SessionScope`; `Stored`, `READ_GRAPH`, `READ_HEADS` moved to
  `aggregate_reads`). Then finish 0.2: re-read D-4's table against B4's delivered code
  (`session_scope.py`, `aggregate_reads.py`, `commit_request.py`, `commit_state.py`) and fold any
  drift into D-4 (RISK-5).
- **Owed to the epic-end full review** (DD-2, DD-8): stage 1 part one's diff, and the findings
  left below the floor in DD-18's "under the floor" entry (L2-W2, L2-W3, L3-S1 to L3-S4).
- **Todos in tasks.md:** split `access.py`'s access-record loading (DD-15); decide whether
  `Assignments` and `Discussion` count a relation role (DD-17), before stage 2's guard relies on
  either.
- **Coordination:** rdf-persistence-6c holds the reindex slot, the merges and worktree removal;
  ask it before `make reindex` (rdf-persistence-6c is closing; its successor announces itself and
  starts from `temp/coordinator-handover.md` in the main checkout). develop moves often: rebase before the PR. On a generated-file
  conflict, delete the conflicted files inside the rebase step and run `make generate` (and
  `make docs-reference` for `partials/reference/`); the `no-shell-edits` hook refuses
  `git checkout` of a file, so resolve a conflict with Edit. The scenario map is generated from
  spec markers (scenario-map-from-markers D-8): mark new tests with `@pytest.mark.spec(...)`, run
  `make scenario-map` and `make check-map`; never merge the map's hunks by hand.
- **Gates the task gate misses:** `make lint check-quality` runs no test lane, so the layout table
  (`tests/unit/layout_table.py`), `.test_durations`, the size ceilings
  (`tests/unit/tooling/test_module_size.py`; `kit.py`, `router.py`, `assignments.py`,
  `collaboration.py` and `service.py` sit at theirs) and the model-shape snapshot
  (`make refresh-snapshot`) fail only in `make check-all`. A renamed public method also stales
  `partials/reference/python-api.adoc` (`make docs-reference`). Briefs name these.

## Next

Stage 2 (2.1 to 2.6) once B4's stage 4 is merged. Read first: tasks.md §2; design.md D-4
to D-6, D-8 and Delivery decisions; `specs/rp-access/spec.md` requirement "Access is checked below
every surface".

## Prompt

Act as the team lead. Deliver stage 2 (tasks 2.1 to 2.6) of openspec/changes/enforcement-in-the-core
from handover.md, once split-the-session stage 4 is merged: start with 0.2's open part
(D-4's table against B4's delivered code). Worktree under .worktrees/, branch from develop; ask
rdf-persistence-6c (or whoever coordinates) for the reindex slot.
