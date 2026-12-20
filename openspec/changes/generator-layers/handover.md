# Hand-over: generator-layers, after stage 1

## Done
Stage 1 (tasks 1.1 to 1.12), PR #1095 (merged; gates green on e305a5b72 after merging develop).
Merged PRs of this EPIC: none before it.

## Decided since the PLAN
The five delivery decisions of stage 1 (evidence/decisions-log.md, Delivery decisions): the Xenon
module rank is kept and failing parts get private helpers; two red steps not seen; one docs builder;
manifests regenerated once; the model-guard allow-list for `RunOptions`, `_Batch` and `Entry`.
One more, not in the log because the merge guard refuses any file but this note after the gate
commit: the boxes of tasks 1.1 to 1.12 in `tasks.md` are ticked by the first commit of the stage 2
session.
Under the floor, not fixed (four Info findings of the one review run, none Critical): a private
`_first_reason` defined twice (`checks/hard/classes.py:186`, `checks/hard/keys.py:33`);
`steps/writes.py:69` `diagrams_folder` is public though no other part uses it; two tests
(`test_typescript_imports.py`, `test_typescript_toolkit_owner.py`) import `_typescript_owners` and
`_toolkit_folder` from `steps.writes`; `steps/checks.py:11-23` aliases three imports as `checked_*`.
Gates: `make check-all` green on 3fba56034; `make check-architecture` 48 kept, 0 broken.

## Open
none

## Next
Stage 2, task 2.1 (the renderers). Read first: tasks.md §2, design.md decisions on the split, the
part order, the private-name rule, the render rule, the template paths and the patched names, and
its RISK-2 and RISK-7; and the first delivery decision of the log (a new part that averages Xenon
rank B gets private helpers inside the same part, the gate stays). Stage start: tick 1.1 to 1.12;
merge `origin/develop` into `feature/generator-layers` (fast-forward, else rebase); check RISK-3
(`client-for-servers` stage 1 not running); re-read the design map rows of
`extensions/pydantic_split.py`, `extensions/typescript.py`, `extensions/asciidoc.py` and
`components.py`; `make check-architecture`. Every builder in stage 2 edits manifest inputs and works
in its own worktree with `make generate` there; builders do not commit manifests, the lead
regenerates them once at the close (task 2.7). Also: `make scenario-map` before the gates,
`QUIET_GATE_TIMEOUT=7000` for `make check-all`, and the model guard
(`tests/unit/testkit/test_model_guard.py`, `HAND_WRITTEN`) for any new dataclass or NamedTuple.

## Prompt
On `feature/generator-layers`: start on sonnet (guardrails §5). Act as the team lead. Deliver stage 2
of openspec/changes/generator-layers from handover.md.
