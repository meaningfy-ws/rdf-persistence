## ADDED Requirements

### Requirement: Role definitions drawn in UML convert to the schema's policy

`rp-uml2linkml` SHALL read each EA Object in the converted packages whose classifier is the drawn
toolkit class `rp:RoleDefinition` as one role definition, its run-state values `role`, `level` and
`actions` (comma-separated) as its fields, and SHALL write them, sorted by role and level, as the
`roles` of the root schema's `rp_policy` annotation, each named by a report line. A level outside
`RoleLevel`, an action outside `Action`, a missing or unknown run-state variable, or two definitions
with one level and role SHALL fail the run, naming the object, and nothing SHALL be written. An
Object of any other classifier SHALL fail the run as before. A Realisation from an Object to a class
SHALL be read as the visible form of the Object's classifier and convert to nothing of its own; an
Object with a Realisation and no classifier SHALL take the Realisation's target as its classifier; a
Realisation to another class than the classifier, or Realisations to two classes, SHALL fail the run
naming the Object and both classes. A Realisation from anything but an Object SHALL fail the run as
before. No roles file SHALL be written; every `*.roles.yaml` and `workflows/*.workflow.yaml` under
`--out`, which an earlier conversion wrote, SHALL be reported as `stale-file` to delete, and SHALL
NOT be deleted; a file an `rp-manifest.json` in `--out` records as an output SHALL NOT be reported.

#### Scenario: three roles
- **GIVEN** three `rp:RoleDefinition` objects with valid run-state values
- **WHEN** the model is converted
- **THEN** the root schema's `rp_policy` holds the three roles, no `.roles.yaml` is written, and
  `rp-generate` on the output writes a policy file the policy loader reads with the three

#### Scenario: files an earlier conversion wrote
- **GIVEN** `--out models/` holding `library.roles.yaml` and `workflows/review.workflow.yaml` from a
  conversion before this change
- **WHEN** the model is converted into `models/`
- **THEN** the report has a `stale-file` line for each, asking to delete it, and both files are
  still there

#### Scenario: an unknown level
- **GIVEN** a role object with `level=planet`
- **WHEN** the model is converted
- **THEN** the run fails naming the object, and nothing is written

#### Scenario: an object of another class
- **GIVEN** an Object classified by a domain class
- **WHEN** the model is converted
- **THEN** the run fails naming the object

#### Scenario: a role object that realises its class
- **GIVEN** a role object `librarian` classified by `rp:RoleDefinition` with a Realisation to
  `rp:RoleDefinition`
- **WHEN** the model is converted
- **THEN** the policy is the one written without the Realisation, and the run has no problem

#### Scenario: a Realisation in place of the classifier
- **GIVEN** a role object with no classifier and a Realisation to `rp:RoleDefinition`
- **WHEN** the model is converted
- **THEN** it is read as a role definition, as with the classifier set

#### Scenario: a Realisation that disagrees with the classifier
- **GIVEN** a role object classified by `rp:RoleDefinition` with a Realisation to `lib:Book`
- **WHEN** the model is converted
- **THEN** the run fails naming the object, `RoleDefinition` and `Book`, and nothing is written

### Requirement: Workflows drawn as state machines convert to the schema's workflows

`rp-uml2linkml` SHALL read each Statechart diagram whose nodes are in the converted packages as one
workflow: its `State` elements as the states, the target of the one transition leaving its Initial
node as the initial state, and every other `StateFlow` as a transition with the tagged values
`roles` (comma-separated) and `comment_required`. It SHALL write each as one item of the root
schema's `rp_workflows` annotation, in the form the workflow loader reads, and no workflow file.
The workflow's IRI SHALL be the expansion of a diagram named `pfx:local`, whose local part is the
name; a plain diagram name SHALL get `schema_base` + `workflows/<name>` and a `derived-iri` report
line. The run SHALL fail, naming the element, when a diagram has no Initial node or more than one
transition leaving it, a state is on two Statechart diagrams, a transition names a role no drawn
role definition defines or has no roles, a name breaks the toolkit's name pattern, two diagrams give
one workflow name or IRI, the converted packages hold a Statechart diagram and a class's `workflow`
tag names no converted workflow, or the diagram holds a node, connector or value no rule converts (a
substate, a final or other pseudostate, a guard, a trigger, a state behaviour). With no Statechart
diagram converted, a class's `workflow` tag SHALL be converted as before, unchecked. When the run
draws a workflow, the workflows and the roles it writes SHALL also pass, against the schema it
writes, the check the service runs on them at start; a refusal SHALL fail the run with exit 1,
naming the classes and workflows it concerns, no message naming a staging path, and nothing SHALL
be written.

#### Scenario: a drawn workflow
- **GIVEN** a Statechart diagram `lib:loan` with an Initial node, four states and five tagged
  transitions, and a class tagged `workflow=loan`
- **WHEN** the model is converted
- **THEN** the root schema's `rp_workflows` holds `loan` with those states, transitions and initial
  state, its IRI the expansion of `lib:loan`, and no workflow file is written

#### Scenario: a plain diagram name
- **GIVEN** the same diagram named `loan`
- **WHEN** the model is converted
- **THEN** the workflow's IRI is `schema_base` + `workflows/loan`, and the report has a
  `derived-iri` line for it

#### Scenario: an undefined role
- **GIVEN** a transition tagged `roles=archivist` and no role definition `archivist`
- **WHEN** the model is converted
- **THEN** the run fails naming the transition

#### Scenario: a final node
- **GIVEN** a Statechart diagram with a final node
- **WHEN** the model is converted
- **THEN** the run fails naming the node

#### Scenario: a workflow the service would refuse
- **GIVEN** roles and workflows that each load alone, and a schema in which two classes with one
  class IRI name different workflows
- **WHEN** they are written
- **THEN** the run exits 1 naming the second class, the shared IRI and both workflows, no message
  names a staging path, and `--out` is unchanged

### Requirement: The drift check compares a fresh conversion with the committed files

`rp-uml2linkml` with `--compare <folder>` SHALL convert the model as for a write, write nothing,
and print, sorted by path, `changed <path>` for each LinkML schema file (the root schema and its
modules) a write would produce whose text, rendered as a write renders it, differs from the file
at that path under the folder, `missing <path>` for each such file absent there, and
`extra <path>` for each module file named `<root name>_*.yaml` under the folder that the conversion
does not produce; the report and the diagrams are not compared; it SHALL exit 0 when it printed
nothing and 1 otherwise. Any other file under the folder SHALL NOT be reported. A conversion with problems SHALL print them and exit 1 without
comparing. `--compare` with `--out` or `--check`, or a folder that does not exist, SHALL exit 2
with a usage line.

#### Scenario: no drift
- **GIVEN** a model converted with `--out models/`
- **WHEN** `--compare models/` runs on the same model
- **THEN** it prints nothing and exits 0

#### Scenario: a hand edit of the LinkML
- **GIVEN** the same, then the root schema under `models/` edited by hand
- **WHEN** `--compare models/` runs
- **THEN** it prints `changed` and the root schema's path, and exits 1

#### Scenario: a module removed from the folder
- **GIVEN** the same, then a converted module deleted from `models/`
- **WHEN** `--compare models/` runs
- **THEN** it prints `missing` and the module's path, and exits 1

#### Scenario: an orphaned module
- **GIVEN** the same, and a module `<root name>_old.yaml` in `models/` that the model no longer
  produces
- **WHEN** `--compare models/` runs
- **THEN** it prints `extra` and that module's path, and exits 1

#### Scenario: a hand-written file beside the model
- **GIVEN** the same, and a `notes.md` added to `models/`
- **WHEN** `--compare models/` runs
- **THEN** it prints nothing and exits 0

#### Scenario: compare and write together
- **WHEN** `--compare models/ --out models/` is given
- **THEN** it exits 2 with a usage line and writes nothing

## REMOVED Requirements

### Requirement: Role definitions drawn in UML convert to the roles file

**Reason**: the converter writes the roles into the root schema's `rp_policy`, and `rp-generate`
writes the roles file from it, so both model paths derive it the same way.

**Migration**: "Role definitions drawn in UML convert to the schema's policy" (this change) carries
every scenario, the written file replaced by the annotation.

### Requirement: Workflows drawn as state machines convert to workflow files

**Reason**: the converter writes the workflows into the root schema's `rp_workflows`, and
`rp-generate` writes the workflow files from it.

**Migration**: "Workflows drawn as state machines convert to the schema's workflows" (this change)
carries every scenario, the written file replaced by the annotation.
