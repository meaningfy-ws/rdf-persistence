## MODIFIED Requirements

### Requirement: Roles and workflows are generated from the model

The root schema of a target MAY carry the annotation `rp_policy`, whose value is one policy
document (roles, agents), and the annotation `rp_workflows`, whose value is a list of workflow
documents, each in the explicit `tag`/`value` form. `rp-generate` SHALL validate them with the
toolkit's generated models, SHALL write `<root name>.roles.yaml` (the policy file's mapping form)
and `workflows/<workflow name>.workflow.yaml` into the target's Python folder, and SHALL load the
written files with the toolkit's policy and workflow loaders and check the workflows against the
schema and the roles, as the service does at start; a refusal SHALL fail the run naming the
annotation and the element, and nothing SHALL be written. The written files SHALL be outputs of the
manifest. Each annotation SHALL be read from the root schema, or, when the root schema does not
carry it, from the one module of the target's own schemas that does; with two schemas carrying one
annotation, with a value of the wrong form, with two workflows of one name, or with an annotation
and a hand-written file of the same kind beside the root schema (a file the target's own manifest
records as an output is not hand-written), the run SHALL fail naming them. A hand-written roles or
workflow file SHALL NOT be read; without the annotation of its kind it SHALL be ignored.
A target whose schemas carry neither annotation SHALL write neither file.

#### Scenario: a schema with roles and a workflow
- **GIVEN** the toy library's root schema with `rp_policy` defining `librarian` and `reviewer`, and
  `rp_workflows` defining `review`
- **WHEN** it is generated
- **THEN** the Python folder holds `library.roles.yaml`, which the policy loader reads with the two
  roles, and `workflows/review.workflow.yaml`, which the workflow loader reads with its three
  transitions

#### Scenario: a wrapper root imports the converted root
- **GIVEN** a root schema that carries neither annotation and imports `rdf_persistence/model/rp_prefixes`
  and a converted root carrying `rp_policy` and `rp_workflows`
- **WHEN** it is generated
- **THEN** the run succeeds and writes the roles file and the workflow files from the converted
  root's annotations

#### Scenario: two schemas carry one annotation
- **GIVEN** a root schema and a module it imports, both carrying `rp_policy`
- **WHEN** it is generated
- **THEN** the run fails naming `rp_policy` and both schemas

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
the role, or none. Both SHALL be read from the `rp_workflows` and `rp_policy` the requirement
"Roles and workflows are generated from the model" reads. A class whose workflow none defines
SHALL show the workflow's name only; with no policy there SHALL be no roles section. For each
workflow the diagrams step SHALL write `workflows/<workflow name>.mmd`, a state diagram with the
initial state and every transition labelled by its roles.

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
- **THEN** the run succeeds with no warning, and no fragment shows their roles or workflow

#### Scenario: the state diagram
- **GIVEN** the toy library's `review` workflow
- **WHEN** it is generated
- **THEN** `workflows/review.mmd` is a state diagram starting at `draft` with one labelled line per
  transition, the one from `in_review` to `draft` marked as needing a comment

#### Scenario: a workflow with no definition
- **GIVEN** a class annotated `workflow: intake` and no workflow named `intake`
- **WHEN** the fragment is generated
- **THEN** the class shows the workflow `intake` by name, and the run succeeds
