## ADDED Requirements

### Requirement: A drawn workflow carries its assignee settings

`rp-uml2linkml` SHALL read the tagged value `assignable` of the EA `StateMachine` element that
owns a converted Statechart diagram, and the tagged value `clears_assignees` of each of its
transitions, beside `roles` and `comment_required`. Each value SHALL be `true` or `false`, written
exactly so, and `false` when absent. The workflow file SHALL hold `assignable: true` and
`clears_assignees: true` where the value is `true`, and neither key where it is `false`. A diagram
owned by no `StateMachine` SHALL convert as before, not assignable. A state whose EA parent is the
`StateMachine` SHALL NOT count as a substate. The run SHALL fail, and `--check` SHALL report the
problem and exit 1, naming the element, when a `StateMachine` tag or a transition tag has a value
other than `true` or `false`, a name the rule does not list, or is given twice; when a transition
clears assignees on a workflow that is not assignable; or when a `StateMachine` of the converted
packages owns no converted Statechart diagram, owns two, or sits inside another element.

#### Scenario: an assignable workflow with a clearing transition
- **GIVEN** the Statechart diagram `lib:loan` owned by a `StateMachine` tagged `assignable = true`, and its transition `requested -> refused` tagged `clears_assignees = true`
- **WHEN** the model is converted
- **THEN** `load_workflow` reads the written file as assignable, with that transition clearing assignees and no other

#### Scenario: defaults are left out
- **GIVEN** the same machine tagged `assignable = false` and no transition tagged `clears_assignees`
- **WHEN** the model is converted
- **THEN** the written file has neither `assignable` nor `clears_assignees`

#### Scenario: a value that is not true or false
- **GIVEN** the machine tagged `assignable = yes`
- **WHEN** the model is checked with `--check`
- **THEN** the output names the diagram, the machine and the value, and the exit code is 1

#### Scenario: a clearing transition on a workflow that is not assignable
- **GIVEN** the diagram `lib:loan` owned by no `StateMachine`, and a transition tagged `clears_assignees = true`
- **WHEN** the model is checked with `--check`
- **THEN** the output names the diagram and the transition, and the exit code is 1

#### Scenario: a machine that owns no diagram
- **GIVEN** a `StateMachine` in the converted packages that owns no Statechart diagram
- **WHEN** the model is converted
- **THEN** the run fails naming the machine, and nothing is written

#### Scenario: states moved under the machine
- **GIVEN** the states of `lib:loan` drawn as children of its owning `StateMachine`
- **WHEN** the model is converted
- **THEN** the workflow converts as when the states sit in the package
