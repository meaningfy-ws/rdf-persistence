# Probe: how EA stores a StateMachine owning a Statechart (task 1.1, DEC-6)

Drawn by the developer in Enterprise Architect on 2026-11-28 (saved 20:15:48) on a copy of MWB2's
model at EA round 32:
`mapping-workbench-v2/.worktrees/model-signoff/temp/probe-statemachine.qea`. Read by the lead
read-only (`sqlite3 -readonly`, `mode=ro`); nothing in MWB2 was edited.

What was drawn: a `StateMachine` `ConceptualMapping` in package `MWB2/workflows`, owning the
diagram `mwb:conceptual-mapping`; tag `assignable = true` on it; tag `clears_assignees = true`
on the approve flow (640, `for_review_business -> approved`). The states were left in the package.

## Rows

`t_object` (the machine and the diagram's states):

| Object_ID | Object_Type | Name | Package_ID | ParentID |
|---|---|---|---|---|
| 599 | StateMachine | ConceptualMapping | 43 | 0 |
| 577 | StateNode | initial | 43 | 0 |
| 578 | State | in_development | 43 | 0 |
| 579 | State | for_review_technical | 43 | 0 |
| 580 | State | for_review_business | 43 | 0 |
| 581 | State | approved | 43 | 0 |
| 582 | State | unmappable | 43 | 0 |

`t_diagram`:

| Diagram_ID | Name | Diagram_Type | Package_ID | ParentID |
|---|---|---|---|---|
| 57 | mwb:conceptual-mapping | Statechart | 43 | 599 |

`t_objectproperties` (the machine's tags):

| PropertyID | Object_ID | Property | Value |
|---|---|---|---|
| 110 | 599 | assignable | true |

`t_connectortag` for the approve flow (the other flows 637 to 644 keep only `roles` and
`comment_required`; 640 is the only `clears_assignees`):

| PropertyID | ElementID | Property | VALUE |
|---|---|---|---|
| 7 | 640 | roles | owner,business_reviewer |
| 8 | 640 | comment_required | false |
| 17 | 640 | clears_assignees | true |

`t_diagramobjects` of diagram 57: objects 577 to 582. The machine itself is not placed on its
diagram.

## Against D-1

| D-1 assumes | Probe | Holds |
|---|---|---|
| a `t_object` row with `Object_Type = 'StateMachine'` | 599 | yes |
| the Statechart's `t_diagram.ParentID` is the machine's `Object_ID` | 57 → 599 | yes |
| states on the diagram have `ParentID` 0 or the machine's id | 0 (not moved) | yes |
| the machine's tags are `t_objectproperties` rows | 110 | yes |
| the machine sits in a converted package, `ParentID` 0 | package 43, 0 | yes |

D-1 stands unrevised; the EPIC is unchanged. Additional facts the fixtures copy: the machine is
not on its own diagram (so `_charts`, which reads the states a diagram shows, never sees it as a
node); the diagram keeps its own `Package_ID` (43) besides `ParentID`. The shape with states moved
under the machine was not drawn; DEC-5 covers it from the `ParentID` rule and T2 tests it.

Seen by MWB2 meanwhile: `rp-uml2linkml` 0.17.0 refuses this model with
`[no_rule] ... StateMachine object: no rule converts it`, the behaviour this change replaces.
