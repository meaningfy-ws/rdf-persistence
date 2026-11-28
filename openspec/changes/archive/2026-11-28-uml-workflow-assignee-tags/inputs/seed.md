# Seeds: uml-workflow-assignee-tags (#471)

Secondary input, kept as found on 2026-11-28. The EPIC (`proposal.md`) is the shaped truth. Never
groomed or deleted.

## Issue rdf-persistence#471 (verbatim)

> **rp-uml2linkml: read assignable and clears_assignees for a drawn workflow**
>
> ## What falls short
>
> 0.17.0 adds assignees under a workflow (#426): a workflow file with `assignable: true` gives its
> aggregates `assigned_to`, and an edge with `clears_assignees: true` clears them. A consumer that
> draws its workflow in UML cannot use it: `rp-uml2linkml` writes the workflow file from the
> statechart (`rdf_persistence_generation/uml/workflows.py`) with only `roles` and
> `comment_required` per transition, and rewrites the file on every conversion. `assignable`
> (workflow level) and `clears_assignees` (transition level) are neither read from the model nor
> kept.
>
> So the only way to set them is to hand-edit a generated file, which the next `make generate`
> overwrites.
>
> ## Where it hits
>
> MWB2 (`mwb2-toolkit-v0-17`, stage 4, decision S8-1): the `conceptual-mapping` workflow is drawn
> in EA (package `MWB2/workflows`) and converted to
> `models/workflows/conceptual-mapping.workflow.yaml`; it must become assignable, and some
> transitions (e.g. approve) should clear assignees.
>
> ## Ask
>
> `rp-uml2linkml` reads, as tagged values on the statechart (or its state machine element) and on
> a transition:
> - `assignable` (true/false, default false) on the workflow;
> - `clears_assignees` (true/false, default false) on a transition;
>
> writes them into the workflow file (defaults left out, as `comment_required`), and the UML
> conventions page / PD-5 list them. `--check` reports an unknown tag value.
>
> ## Found by
>
> MWB2's review of its model against 0.17.0's conventions, 2026-11-28. MWB2 does not work around
> it: stage 4 waits for this.

## What was read

- `rdf_persistence_generation/uml/workflows.py` (PD-5: `_tags_of`, `_transition`,
  `_transition_problem`, `_validated`, `workflow_file_text`).
- `rdf_persistence_generation/uml/dump.py`: `yaml_text` dumps with `exclude_defaults=True`, so a
  `false` `assignable` or `clears_assignees` is left out with no new code.
- `rdf_persistence_generation/uml/qea.py`: `TABLE_COLUMNS` (`t_diagram` read without
  `ParentID`), `_unexpected` (a `StateMachine` object in the converted packages is `no_rule`
  today), `_StateMachines` (`_nodes`: any non-zero `ParentID` on a state is a substate; `_flows`
  reads `t_connectortag`; `_charts` reads no tags), `_Reading._tags` (only classes and package
  objects).
- `rdf_persistence_generation/model/rp_generation.yaml`: `UmlStatechart` (diagram_id, uml_name,
  package_path, node_ids; no tags).
- `rdf_persistence/collaboration/domain/generated/rp_workflow.py`: `Workflow.assignable` (last
  field), `WorkflowTransition.clears_assignees` (last field), both default `False`.
- `rdf_persistence/collaboration/services/workflows.py`: `load_workflow`, `_file_problem`,
  `_transition_problem` (refuses `clears_assignees` on a workflow that is not assignable).
- `rdf_persistence_generation/uml/cli.py`: `--check` returns before `write`, so the staged
  `load_workflow` check does not run under `--check`.
- `rdf_persistence_generation/uml/write.py`: `_check_staged` loads each staged workflow file.
- `openspec/specs/rp-uml-import/spec.md`, requirement "Workflows drawn as state machines convert
  to workflow files".
- `docs/modules/ROOT/pages/reference/uml-conventions.adoc` `#workflows` and `#fails`;
  `howto/workflow.adoc` (the file keys table).
- Archived `2026-11-21-uml-roles-and-workflows` (PD-5, DEC-6: refuse what the probe did not see)
  and `2026-11-28-workflow-assignees` (DEC-3, DEC-5, D-5).
- `tests/generator/uml_qea.py` (the fixture builder: `t_diagram` already has `ParentID`;
  `state(..., parent=)` exists), `tests/generator/unit/uml_workflow_rows.py`,
  `tests/generator/feature/uml_import.feature`.
- MWB2: `openspec/changes/v2-06-cm-assignees/proposal.md` (blocked by #471);
  `models/workflows/conceptual-mapping.workflow.yaml`; `docs/mwb2_ea_model_v1.qea` read-only.

## Facts found in the EA files

- MWB2's `.qea` has the package `MWB2/workflows` (id 43) holding one Initial `StateNode` and five
  `State` objects, all `ParentID = 0`, and one Statechart diagram `mwb:conceptual-mapping`
  (id 57) with `ParentID = 0`. No `StateMachine` object anywhere in the file.
- The `.qea` schema has tag tables for objects (`t_objectproperties`), connectors
  (`t_connectortag`), attributes and operations, and none for a diagram. `t_diagram` has a
  `ParentID` column and a free-text `Notes`.
- No other `.qea` in the workspace (hulubul, ePO, DCAT-AP-LU) holds a `StateMachine` element, so
  how EA records a Statechart owned by one is not yet seen in a file (RISK-1).

## Open questions (sent as one round, see `qa.md`)

Q-1 to Q-4 in `qa.md`.
