> Derives from: EPIC `uml-workflow-assignee-tags` (`proposal.md`, #471). Decisions DEC-1 to DEC-7
> are the EPIC's; this file adds D-1 to D-5.

## Context

PD-5 (`rdf_persistence_generation/uml/workflows.py`, from `2026-11-21-uml-roles-and-workflows`)
turns each Statechart diagram into a `Workflow`. Transitions take the tags `roles` and
`comment_required` (`_tags_of` refuses any other). The diagram itself carries no tag, and EA has
none to give: the `.qea` has tag tables for objects and connectors, not diagrams. The reader
(`uml/qea.py`) does not read `t_diagram.ParentID`, refuses a `StateMachine` object in the
converted packages as `no_rule` (`_unexpected`), and treats any state with a non-zero `ParentID`
as a substate. The file is dumped by `dump.yaml_text` with `exclude_defaults=True`, so a `false`
key is left out with no new code. The library refuses a clearing edge on a workflow that is not
assignable only in `load_workflow` (`_file_problem`), which `--check` never runs.

## Goals / Non-Goals

**Goals:** the two keys reach the file from EA; every bad drawing is a `--check` line naming the
element; a model with no machine converts byte for byte as before (DEC-7).

**Non-Goals:** the EPIC's no-gos.

## Decisions

<a id="d-1"></a>**D-1 The machine in the reader.** Assumed EA shape, confirmed by the probe
(DEC-6) before code: a `t_object` row with `Object_Type = 'StateMachine'`; the Statechart's
`t_diagram.ParentID` is its `Object_ID`; states drawn on that diagram have `ParentID` 0 or the
machine's `Object_ID`; its tags are `t_objectproperties` rows. The reader:
1. adds `ParentID` to `TABLE_COLUMNS["t_diagram"]` and `STATE_MACHINE_TYPE = "StateMachine"`
   to the known types of `_unexpected`;
2. in `_StateMachines._nodes`, reports `substate` only when the parent is not a `StateMachine`;
3. in `_charts`, for a diagram whose parent is a `StateMachine` (wherever the machine sits, as for
   the diagram), sets `machine_name` and `uml_tagged_values` (the machine's `t_objectproperties`
   rows read through `_tag_text`, as class tags are, sorted by name);
4. adds `_machines`: for each `StateMachine` in the converted packages, `no_rule` "StateMachine
   owning no Statechart diagram of the converted states", "StateMachine owning the diagrams A, B",
   or "StateMachine inside another element" (its `ParentID` non-zero), per DEC-5. Only diagrams
   `_charts` reads count (Statechart type, showing a converted state); a diagram of another type
   owned by the machine is neither counted nor refused.

`EA_COLUMNS["t_diagram"]` in `tests/generator/uml_qea.py` already lists `ParentID` (EA has the
column); the builder's `DDL["t_diagram"]` does not, so task 1.3 adds `ParentID INTEGER` to it,
default 0, or every existing fixture fails the column check.

If the probe shows another shape, D-1 is revised (a PLAN-level change) before task 1.2; no task
after 1.1 starts until `evidence/probe.md` exists.

<a id="d-2"></a>**D-2 The generator model.** `UmlStatechart` in `rp_generation.yaml` gains
`machine_name` (string, optional: the owning machine's name) and the existing slot
`uml_tagged_values` (the machine's tags; empty when no machine). No other model change.

<a id="d-3"></a>**D-3 The tags in PD-5.** `workflows.py`:
- `_tags_of(given, allowed)` takes the allowed names; `TRANSITION_TAGS = {roles,
  comment_required, clears_assignees}`, `WORKFLOW_TAGS = {assignable}`. Messages keep today's
  form: "a tagged value is given twice", "tagged value x is not roles, comment_required or
  clears_assignees".
- `BOOLEAN_VALUES = {"true": True, "false": False}` replaces `COMMENT_VALUES`; one helper
  `_flag(tags, name)` returns the bool or the message "`<name>: 'yes' is not true or false`".
- `_transition` sets `clears_assignees`; `_workflow` reads the chart's tags first (a problem is
  `workflow_definition` naming the diagram, the message naming the machine: "state machine M:
  assignable: 'yes' is not true or false") and passes `assignable` to `_validated`. As with
  states and transitions today, a machine-tag problem does not stop the diagram's other checks:
  the states and transitions are still judged and reported, then no workflow is built.

<a id="d-4"></a>**D-4 The library rule, once.** In `collaboration/services/workflows.py`,
`_file_problem` is renamed `workflow_file_problem` (public, docstring kept), `load_workflow` calls
it as today. `uml/workflows.py._validated` calls it on the built `Workflow`; a message is a
`workflow_definition` problem naming the diagram (DEC-4). The generator importing a library
service is allowed (only the reverse is forbidden).

<a id="d-5"></a>**D-5 Docs.** `reference/uml-conventions.adoc#workflows`: a *The machine* bullet,
a second tag table (`assignable` on the StateMachine), a `clears_assignees` row in the StateFlow
table, the example with the machine tagged and `requested -> refused` clearing, and three rows in
`#fails` (bad tag on the machine, misdrawn machine, clearing flow on a workflow that is not
assignable). `howto/workflow.adoc`: one sentence under the keys table pointing to it. The PD-5
module docstring names both tags.

## Algorithm / approach

Worked example (the conventions page's `lib:loan`, owned by the machine `Loan`):

| Element | Tags | File |
|---|---|---|
| StateMachine `Loan` | `assignable = true` | `assignable: true` (last key) |
| `requested -> refused` | `roles = librarian`, `comment_required = true`, `clears_assignees = true` | `comment_required: true`, `clears_assignees: true` |
| `requested -> approved` | `roles = librarian`, `clears_assignees = false` | neither key |

Without the machine, the same flows give `[workflow_definition] lib:loan: transition requested ->
refused sets clears_assignees, but the workflow is not assignable (set assignable: true)`.

The conversion is a pure function of the `.qea`: rerunning it gives the same files.

<a id="tests"></a>Tests, written first (`unit` tier unless named):

| Id | Where | Proves |
|---|---|---|
| T1 | `test_uml_qea.py` | a machine owning a Statechart gives `machine_name` and its tags; none gives neither |
| T2 | `test_uml_qea.py` | a state under the machine is not a substate; under a State it still is |
| T3 | `test_uml_qea.py` | DEC-5's three `no_rule` lines |
| T4 | `uml_workflow_rows.py` | `assignable` true / false / absent → key present / absent / absent |
| T5 | `uml_workflow_rows.py` | `clears_assignees` true / false / absent on an assignable workflow |
| T6 | `uml_workflow_rows.py` | outline: bad value, unknown name, twice, on machine and on flow (D-3 messages) |
| T7 | `uml_workflow_rows.py` | clearing flow, no machine or machine untagged → D-4 problem |
| T8 | `test_uml_workflows.py` | the D-3 worked example's file text, key order as the library's fields |
| T9 | `uml_import.feature` (`feature`) | scenarios of `features/uml-workflow-assignee-tags.feature` |
| T10 | existing | the byte-for-byte fixtures and the `workflow-assignees` load tests stay green unchanged |

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| Copy the clearing-edge rule into the converter | Call `workflow_file_problem` (D-4) | One source (DEC-4) |
| Write `assignable: false` | Leave the default to `exclude_defaults` | DEC-2, byte-for-byte (DEC-7) |
| Ignore an unknown tag on the machine | Report it (DEC-3) | Refuse, never ignore |
| Read the machine's name as the workflow name | Keep the diagram name (PD-5 step 1) | Stored IRIs depend on it |
| Hand-write a `.qea` shape in the builder from memory | Copy the probe's rows (DEC-6) | RISK-1 |

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| Machine tag `assignable = yes` | D-3 `_flag` | `[workflow_definition] <diagram>: state machine M: assignable: 'yes' is not true or false`, exit 1 |
| Machine tag `asignable` (typo) or any other name | `_tags_of(…, WORKFLOW_TAGS)` | `workflow_definition`, "tagged value asignable is not assignable" |
| A tag twice on the machine or a flow | `_tags_of` | "a tagged value is given twice" under its rule |
| Flow `clears_assignees = 1` | `_flag` | `[workflow_transition] a -> b: clears_assignees: '1' is not true or false` |
| Clearing flow, workflow not assignable | `workflow_file_problem` in `_validated` | `workflow_definition` with the library's message; `--check` lists it |
| Machine owning no read Statechart / two / inside another element | reader `_machines` | `[no_rule] M: …`, nothing converted |
| Statechart owned by a class, not a machine | not detected (no-go) | converts as today, no workflow tags |
| `assignable` tagged on a class | class tag rules, as today | unchanged behaviour |
| Tag on the Initial flow | PD-5 step 3, as today | `workflow_initial` |
| Probe shows another EA shape | task 1.1 | revise D-1 before 1.2; tasks after 1.1 wait |
| Staged file still refused at write (a rule `--check` missed) | `_check_staged` | exit 1, nothing moved, as today |
| A `.qea` whose `t_diagram` lacks `ParentID` (not seen from EA) | the reader's column check (`TABLE_COLUMNS`) | usage error, exit 2, as for any missing column |
| A workflow IRI the library refuses (D-4 now runs it at conversion) | `workflow_file_problem` | reported under `--check` as `workflow_definition`; before, only the write refused it; exit 1 either way |

## Risks / Trade-offs

<a id="risks"></a>
- **RISK-1** EA stores the machine otherwise than D-1 assumes. Likelihood low, impact medium (the
  reader misses the tags). Mitigation: the probe first (DEC-6, task 1.1); T3's `no_rule` for an
  unowned machine makes a miss loud, not silent.
- **RISK-2** MWB2 waits on a release: the consumer cannot use this until a toolkit version ships.
  Likelihood certain, impact: MWB2's stage 4 slips. Mitigation: one stage, SMALL; the lead asks
  for a release once merged. Accepted.
- **RISK-3** `workflow_file_problem` adds a public name; a later change to the rule changes the
  converter too. Accepted: that is the point of one source; `make refresh-surface` records it.
- **RISK-4** Parallel changes touch the same files: `kit-api-gaps` edits
  `collaboration/services/workflows.py` (its proposal's Impact: workflows already loaded), and
  `model-reference-docs` edits `rp_generation.yaml` and its generated module. Likelihood high,
  impact low. Mitigation: the lead checks the open branches at stage start; whichever merges
  second rebases, keeps the rename to `workflow_file_problem` by hand, and reruns `make generate`
  rather than merging the generated module by hand.

## Open Questions

None. Q-1 to Q-4 in `inputs/qa.md` were answered by the developer on 2026-11-28 as recommended
(DEC-1, DEC-4, DEC-5, DEC-6).

## Delivery decisions

Taken by the lead during delivery (R-0007), shown to the developer at the end.

- <a id="d-6"></a>**D-6 Probe result** (2026-11-28): `evidence/probe.md`; EA stores the machine as
  D-1 assumes, D-1 stands and the EPIC is unchanged. The builder's `state_machine` row copies the
  probe: `Object_Type 'StateMachine'`, `ParentID 0`, the machine not placed on its diagram; the
  diagram keeps its `Package_ID` and gains `ParentID`.
- <a id="d-7"></a>**D-7 Tools in this stage**: Serena's active project is the main checkout and no
  tool in reach activates the worktree, so nobody uses Serena here (P-0017). Builders read and
  edit with Read, Edit and `ast-grep`, every path absolute under the worktree.
- <a id="d-8"></a>**D-8 Task 1.4 by the lead**: a two-line rename with no new test (light chore);
  `make refresh-surface` showed no change (the surface file tracks package exports only).
- <a id="d-9"></a>**D-9 Order**: 1.3 (tests) and 1.7 (docs) in parallel, then 1.5 (reader) and
  1.6 (PD-5) in parallel (separate files; T9 needs both); each builder its own task, the lead
  commits after each.
- <a id="d-10"></a>**D-10 Freshness during a task**: `uml/qea.py` and `uml/workflows.py` are
  inputs of `make generate`, so any edit to them makes `make test-changed` stop on "generated code
  is not fresh" until the lead regenerates. A builder editing them runs its narrow checks as
  `uv run pytest <one file> -p no:rdf_persistence_generation.testkit.freshness`, then stops and
  asks the lead to regenerate before its task gate; it never runs a wider pytest by hand.
- <a id="d-11"></a>**D-11 One task gate for 1.3, 1.5 and 1.6**: `make test-changed` selects by the
  diff against `develop`, so the three tasks' gates would be the same run. The 1.6 builder runs it
  once after the lead regenerates, and it stands for all three; 1.3's earlier run, overtaken by the
  code edits, was stopped.
- <a id="d-12"></a>**D-12 Review findings** (one L2+L3 pass, 0 Critical, 8 found, 0 accepted). Under
  the floor, not fixed in this change:
  - W1 (L2) the no-machine row asserts only the missing key; DEC-7's byte-for-byte file text rests
    on the existing design-example test in `test_uml_workflows.py`, which compares the whole text.
  - W2 (L2) a machine both unowning and nested gives two `no_rule` lines, one per fault; untested.
  - W3 (L2) the matrix rows "`assignable` on a class" and "Statechart owned by a class" have no
    new test; both are today's behaviour, unchanged by the diff.
  - W4 (L2) the feature step checks the diagram name only; the full machine message is asserted
    at unit level (T6).
  - W5 (L3) `_machine_tags` and `_tags` in `qea.py` build `UmlTaggedValue` rows the same way.
  - S6 (L3) `_placed` and `_chart_rows` run twice per read (once for charts, once for machines).
  - S7 (L3) naming: `_or` in `workflows.py`; the tag names are tuples, not D-3's sets, to keep the
    message order; a comment inside the parentheses of `STATE_MACHINE_TYPE`.
  - S8 (L2) one row in `uml_workflow_rows.py` keeps its old name "a tag other than roles and
    comment_required".
