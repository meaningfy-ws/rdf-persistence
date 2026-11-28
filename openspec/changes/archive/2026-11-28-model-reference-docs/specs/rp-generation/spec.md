## MODIFIED Requirements

### Requirement: Each artefact goes to its declared place

`rp-generate` SHALL write Python classes, shapes and the JSON-LD context to the backend path,
TypeScript types to the frontend path, one Mermaid class diagram per schema module to the diagrams
path, and one AsciiDoc reference fragment per schema module to the docs path, as declared in the
application's `[tool.rp-generate]` table; command-line flags SHALL override the table. A failed run
SHALL leave every previous output unchanged.

#### Scenario: placement from the table
- **WHEN** the toy application's table declares `typescript = "web/src/domain/generated"`
- **THEN** the TypeScript types are written there and nowhere else

#### Scenario: the reference fragments from the table
- **GIVEN** the toy application's table declares `docs = "domain/generated/docs"`
- **WHEN** the toy is generated
- **THEN** one `<module>.adoc` per module that defines a class or an enum is written there and nowhere else

#### Scenario: the docs flag
- **GIVEN** a project with one `[tool.rp-generate]` entry
- **WHEN** `rp-generate --docs-out reference` runs
- **THEN** the fragments are written to `reference`

### Requirement: LinkML is the single source of every model artefact

Every model artefact SHALL be generated from the LinkML schema: domain classes, shapes, the JSON-LD
context and frames, TypeScript types, OpenAPI component schemas, diagrams and reference fragments.
No such artefact SHALL be written or edited by hand. A gap in a stock generator SHALL be closed by
a toolkit extension with its own test, and a rule the schema declares SHALL be enforced by the
generated classes as well as by the shapes.

#### Scenario: a hand-written domain class
- **WHEN** a module of `rdf_persistence.<theme>.domain` outside `generated/` defines a pydantic class
- **THEN** the model guard fails and names the class

#### Scenario: a consumer's class derived from the public base
- **GIVEN** a consumer module with `from rdf_persistence import RpModel` and `class Book(RpModel)` outside `generated/`
- **WHEN** the model guard runs on the consumer
- **THEN** it fails and names `Book`

#### Scenario: classes and shapes agree on a declared rule
- **WHEN** a `Grant` instance has both a role and an action, which `exactly_one_of` forbids
- **THEN** both the generated class and the generated shape refuse it

## ADDED Requirements

### Requirement: A module's class reference is generated as an includable AsciiDoc fragment

When a target sets `docs`, `rp-generate` SHALL write, for each module of the target that defines a
class or an enum, one file `<module>.adoc` with no document title, in which each class and each
enum is a level-1 section with the anchor `<default_prefix>_<Name>`. A class section SHALL state the
class's description, IRI, parent, mixins, aggregate role (one of mixin, abstract root, abstract,
not stored, tenant root, dependent root, root, part, none, read from the same schema structure the
other outputs use), its unique keys with their scope, its workflow, and a table of the slots it
declares or narrows, except internal ones, with each slot's name, IRI, range, cardinality and
description, the range marked owned or loaded graph where it is. A range defined in the target's
modules SHALL link to its section; any other range SHALL be shown as text. An enum section SHALL
state each value with its meaning and description. A `|` in a table cell and an attribute
reference `{name}` SHALL be escaped. Two runs on the same inputs SHALL write byte-identical files,
which name no date, version or absolute path.

#### Scenario: the toy library's reference is the golden file
- **GIVEN** the toy library with `docs` set
- **WHEN** it is generated
- **THEN** the fragments equal the committed ones, byte for byte

#### Scenario: an aggregate root and its part
- **WHEN** the toy library's books fragment is generated
- **THEN** `Book` is a root with the path `books` and the key `isbn_key` across the tenant
- **AND** `Chapter` is a part of `Book` through `chapters`, and `Book`'s `chapters` row links to `Chapter` and says owned

#### Scenario: a dependent aggregate
- **WHEN** the toy library's audits fragment is generated
- **THEN** each class that names a pointer with `rp_dependent_on` is a dependent root naming its whole and its pointer

#### Scenario: a description that would break the table
- **GIVEN** a slot whose description is "one | two, see {type}"
- **WHEN** the fragment is generated
- **THEN** its cell holds `one \| two, see \{type}` and the table keeps five columns

#### Scenario: a target without docs
- **GIVEN** a target that does not set `docs`
- **WHEN** it is generated
- **THEN** no `.adoc` file is written and its manifest's inputs hold no workflow or roles file

### Requirement: The reference shows a class's workflow from the workflow files beside the schema

For a target that sets `docs`, `rp-generate` SHALL read the files `*.workflow.yaml` in the root
schema's folder and in its `workflows/` subfolder with the toolkit's workflow loader, and SHALL show
for each class that follows a workflow the workflow's IRI, its states with the initial one marked,
whether it is assignable, and its transitions with their roles, whether a comment is required and
whether they clear the assignees. A class whose workflow no file defines SHALL show the workflow's
name only. An invalid workflow file, or two files with one workflow name, SHALL fail the run naming
the files, and nothing SHALL be written. The workflow files SHALL be inputs of the target's
manifest, so `rp-generate --check` reports a changed, added or removed workflow file as stale.

#### Scenario: a class under a workflow
- **GIVEN** the toy's `Book` follows `review`, defined by `review.workflow.yaml` beside the schema
- **WHEN** the books fragment is generated
- **THEN** it shows the states `draft` (initial), `in_review` and `accepted`, and three transitions open to `librarian`, the one from `in_review` to `draft` requiring a comment

#### Scenario: a workflow file changed after generation
- **GIVEN** a generated copy of the toy library
- **WHEN** a transition is added to `review.workflow.yaml` and `rp-generate --check` runs
- **THEN** the check fails naming `review.workflow.yaml` as a stale input, and the regenerating command

#### Scenario: a reference page edited by hand
- **GIVEN** a generated copy of the toy library
- **WHEN** a line of `books.adoc` is changed and `rp-generate --check` runs
- **THEN** the check fails naming `books.adoc` as edited by hand

#### Scenario: an invalid workflow file
- **GIVEN** a workflow file beside the schema that lists the state `draft` twice
- **WHEN** the library is generated
- **THEN** generation fails naming the file, and no output file changes

#### Scenario: a workflow with no file
- **GIVEN** a class annotated `workflow: intake` and no workflow file named `intake`
- **WHEN** the fragment is generated
- **THEN** the class shows the workflow `intake` by name, and the run succeeds

### Requirement: The reference shows the roles of the roles file beside the schema

For a target that sets `docs`, `rp-generate` SHALL read the file ending in `.roles.yaml` in the
root schema's folder, the name the UML converter writes, with the toolkit's role loader, and SHALL
add a `Roles` section with the anchor `<default_prefix>_roles` to the fragment of the target's
first module, by name, annotated `module_kind: access`, or to the root schema's module when no
module of the target is; that module SHALL get a fragment even if it defines no class. The section
SHALL list each role in file order with its level, its actions in file order, and each transition
of the workflows read beside the schema that names the role, or none. With no roles file there
SHALL be no section. An invalid roles file, or two roles files beside the root schema, SHALL fail
the run naming the files, and nothing SHALL be written. The roles file SHALL be an input of the
target's manifest, so `rp-generate --check` reports it as stale when it changes.

#### Scenario: the roles of the toy library
- **GIVEN** the toy library's `library.roles.yaml` defines `admin`, `librarian`, `reader` and `app-editor`, and `review` opens its transitions to `librarian`
- **WHEN** the toy is generated with `docs` set
- **THEN** the `library_access` fragment ends with a roles section listing the four roles in that order, `librarian` with the three `review` transitions and the others with none
- **AND** no other fragment has a roles section

#### Scenario: no access module
- **GIVEN** a target whose modules include none annotated `module_kind: access`, and a roles file beside its root schema
- **WHEN** it is generated with `docs` set
- **THEN** the root schema's module gets a fragment holding the roles section

#### Scenario: an invalid roles file
- **GIVEN** a roles file beside the schema whose entry has the level `planet`
- **WHEN** the library is generated
- **THEN** generation fails naming the file, and no output file changes

#### Scenario: a roles file changed after generation
- **GIVEN** a generated copy of the toy library
- **WHEN** a role is added to `library.roles.yaml` and `rp-generate --check` runs
- **THEN** the check fails naming `library.roles.yaml` as a stale input
