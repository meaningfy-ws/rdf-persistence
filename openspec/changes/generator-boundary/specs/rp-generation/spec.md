## ADDED Requirements

### Requirement: The manifest records the library's reading interface

A target's manifest SHALL record as inputs, besides its schemas and the generator's files, exactly
the library modules of the generator's reading interface (`library_interface.READING`), so that a
change to any of them reports the target as stale, and a change to a library module outside it does
not.

#### Scenario: a module of the interface changes
- **GIVEN** a generated copy of the toy library
- **WHEN** `rdf_persistence/schema/services/vocabulary.py` changes and `rp-generate --check` runs
- **THEN** the check fails naming `rdf_persistence/schema/services/vocabulary.py` as a stale input

#### Scenario: a library-only schema helper changes
- **GIVEN** a generated copy of the toy library
- **WHEN** `rdf_persistence/schema/services/served_structure.py` changes and `rp-generate --check`
  runs
- **THEN** the check passes

### Requirement: Roles and workflows are generated from the model

The root schema of a target MAY carry the annotation `rp_policy`, whose value is one policy
document (roles, agents), and the annotation `rp_workflows`, whose value is a list of workflow
documents, each in the explicit `tag`/`value` form. `rp-generate` SHALL validate them with the
toolkit's generated models, SHALL write `<root name>.roles.yaml` (the policy file's mapping form)
and `workflows/<workflow name>.workflow.yaml` into the target's Python folder, and SHALL load the
written files with the toolkit's policy and workflow loaders and check the workflows against the
schema and the roles, as the service does at start; a refusal SHALL fail the run naming the
annotation and the element, and nothing SHALL be written. The written files SHALL be outputs of the
manifest. The annotations SHALL be read from the root schema only; on another module, with a value
of the wrong form, with two workflows of one name, or with a hand-written file of the same kind
beside the root schema (a file the target's own manifest records as an output is not
hand-written), the run SHALL fail naming them. A target whose root schema carries neither
annotation SHALL write neither file.

#### Scenario: a schema with roles and a workflow
- **GIVEN** the toy library's root schema with `rp_policy` defining `librarian` and `reviewer`, and
  `rp_workflows` defining `review`
- **WHEN** it is generated
- **THEN** the Python folder holds `library.roles.yaml`, which the policy loader reads with the two
  roles, and `workflows/review.workflow.yaml`, which the workflow loader reads with its three
  transitions

#### Scenario: a transition with an undefined role
- **GIVEN** a workflow in `rp_workflows` whose transition names `archivist`, a role `rp_policy`
  does not define
- **WHEN** it is generated
- **THEN** the run fails naming `rp_workflows` and `archivist`, no message names a staging path,
  and no output file changes

#### Scenario: an annotation and a hand-written file
- **GIVEN** a root schema with `rp_policy` and a `library.roles.yaml` beside it
- **WHEN** it is generated
- **THEN** the run fails naming the annotation and the file

#### Scenario: a generated policy file edited by hand
- **GIVEN** a generated copy of the toy library
- **WHEN** a role is added to the generated `library.roles.yaml` and `rp-generate --check` runs
- **THEN** the check fails naming the file as edited by hand

### Requirement: The reference shows a class's workflow and the roles from the model

For a target that sets `docs`, `rp-generate` SHALL show, for each class that follows a workflow,
the workflow's IRI, its states with the initial one marked, whether it is assignable, and its
transitions with their roles, whether a comment is required and whether they clear the assignees;
and SHALL add a `Roles` section with the anchor `<default_prefix>_roles` to the fragment of the
target's first module, by name, annotated `module_kind: access`, or to the root schema's module
when no module of the target is (that module getting a fragment even if it defines no class),
listing each role in order with its level, its actions in order, and each transition that names
the role, or none. Both SHALL be read from the root schema's `rp_workflows` and `rp_policy`. A
class whose workflow none defines SHALL show the workflow's name only; with no policy there SHALL
be no roles section. For one minor release, a root schema without `rp_workflows` (or `rp_policy`)
SHALL have its hand-written `*.workflow.yaml` files beside it and in its `workflows/` folder (or
its `*.roles.yaml` file beside it) read instead, as inputs of the manifest, with one warning per
kind naming the file and the annotation to write. For each workflow the diagrams step SHALL write
`workflows/<workflow name>.mmd`, a state diagram with the initial state and every transition
labelled by its roles.

#### Scenario: a class under a workflow
- **GIVEN** the toy's `Book` follows `review`, defined in the root schema's `rp_workflows`
- **WHEN** the books fragment is generated
- **THEN** it shows the states `draft` (initial), `in_review` and `accepted`, and the three
  transitions with their roles, the one from `in_review` to `draft` requiring a comment

#### Scenario: the roles of the toy library
- **GIVEN** the toy library's `rp_policy` and its `review` workflow
- **WHEN** the toy is generated with `docs` set
- **THEN** the access fragment ends with a roles section listing the roles in order, each with the
  `review` transitions that name it, and no other fragment has a roles section

#### Scenario: hand-written files of an older schema
- **GIVEN** a root schema with neither annotation, a `library.roles.yaml` beside it and
  `workflows/review.workflow.yaml` under it
- **WHEN** it is generated with `docs` set
- **THEN** the fragments show the same roles and workflow, and the run prints two warnings, each
  naming its file and the annotation to write

#### Scenario: the state diagram
- **GIVEN** the toy library's `review` workflow
- **WHEN** it is generated
- **THEN** `workflows/review.mmd` is a state diagram starting at `draft` with one labelled line per
  transition, the one from `in_review` to `draft` marked as needing a comment

#### Scenario: a workflow with no definition
- **GIVEN** a class annotated `workflow: intake` and no workflow named `intake`
- **WHEN** the fragment is generated
- **THEN** the class shows the workflow `intake` by name, and the run succeeds

### Requirement: The shapes carry form hints

`rp-generate` SHALL add to the shapes, for a slot in a LinkML slot group (`slot_group` naming a
slot with `is_grouping_slot: true`), `sh:group` naming one `sh:PropertyGroup` per grouping slot,
labelled with the grouping slot's title (or name) and ordered by its `rank` when it has one; for a
slot the toolkit fills (annotated `toolkit_filled: true`) or derives (`rp_derived` on the class or
an `is_a` ancestor), a read-only hint; and for a slot annotated `rp_editor` or `rp_viewer`, the
named editor or viewer. The terms SHALL be the SHACL 1.2 UI draft's where it defines one, else the
toolkit's, fixed in one table the reference page shows. An editor or viewer name outside the table
SHALL fail the run naming the slot and the allowed names, and so SHALL a slot group name that is
not a URL segment (the group's IRI ends with it). The hints SHALL NOT change what a body conforms
to.

#### Scenario: a slot group
- **GIVEN** `Book`'s `title` and `isbn` in the slot group `identity`, titled `Identity`, rank 1
- **WHEN** the shapes are generated
- **THEN** both property shapes name the same group, labelled `Identity` with order 1

#### Scenario: a derived slot
- **GIVEN** a served class whose `rp_derived` names `display_name`
- **WHEN** the shapes are generated
- **THEN** the `display_name` property carries the read-only hint

#### Scenario: an editor and a viewer
- **GIVEN** a slot annotated `rp_editor: textArea` and `rp_viewer: html`
- **WHEN** the shapes are generated
- **THEN** its property shape carries `shui:editor shui:TextAreaEditor` and
  `shui:viewer shui:HTMLViewer`

#### Scenario: a group name
- **GIVEN** a slot whose `slot_group` is named `two words`, not a URL segment
- **WHEN** it is generated
- **THEN** the run fails naming the slot and the group name

#### Scenario: an unknown editor
- **GIVEN** a slot annotated `rp_editor: slider`, a name not in the table
- **WHEN** it is generated
- **THEN** the run fails naming the slot, `slider` and the allowed names

#### Scenario: validation unchanged
- **GIVEN** a body valid and one invalid against the toy library's shapes before the hints
- **WHEN** both are validated against the shapes with the hints
- **THEN** each conforms or fails as before

## REMOVED Requirements

### Requirement: The reference shows a class's workflow from the workflow files beside the schema

**Reason**: the workflows move into the root schema (`rp_workflows`); the files beside it are
read only as a deprecated fallback for one minor release.

**Migration**: "The reference shows a class's workflow and the roles from the model" (this change)
carries the scenarios "a class under a workflow" and "a workflow with no definition"; the stale
and edited-by-hand checks are carried by "Roles and workflows are generated from the model" and
"Stale or edited generated output is detected".

### Requirement: The reference shows the roles of the roles file beside the schema

**Reason**: the roles move into the root schema (`rp_policy`); the file beside it is read only as a
deprecated fallback for one minor release.

**Migration**: "The reference shows a class's workflow and the roles from the model" (this change)
carries the roles section and the scenario "the roles of the toy library"; an invalid policy fails
the run under "Roles and workflows are generated from the model".
