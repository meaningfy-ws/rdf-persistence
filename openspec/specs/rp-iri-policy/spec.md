# rp-iri-policy Specification

## Purpose
How the toolkit mints, matches and parses every IRI it makes (tenants, aggregates, parts, loaded
graphs, access records, meta and registry graphs, principals) from a configured policy, and why a
policy cannot change once a deployment has data. From change `iri-policy` (#26).

## Requirements

### Requirement: Without a policy, IRIs are today's

When `ServiceSettings` sets no `iri_policy`, the toolkit SHALL mint and accept exactly the IRIs and
resource names it minted before this capability: `{base}{tenant_segment}/{uuid4}` for a tenant,
`{tenant}/{rp_path}/{uuid4}` for an aggregate root, `{root}/parts/{uuid4}` for an owned part,
`{root}/content/{uuid4}` for a loaded graph, `{tenant}/access`, `{tenant}/meta`,
`{tenant}/registry`, `{tenant}/provenance`, `{issuer}/users/{sub}` for a principal, `urn:uuid:{uuid4}`
for an activity, and `{prefix}-t-{uuid hex}` for the tenant's database and bucket.

#### Scenario: an application that sets nothing
- **GIVEN** settings without `iri_policy`
- **WHEN** a tenant, an aggregate, an owned part and a loaded graph are minted
- **THEN** each IRI has today's shape, and the existing IRI tests pass unchanged, with one change:
  the access record's graph is no longer an aggregate graph (it stays a valid grant target)

#### Scenario: an activity under the default policy
- **GIVEN** settings without `iri_policy`
- **WHEN** a book is committed serving a command whose id is `urn:uuid:` and a UUID
- **THEN** the recorded activity's IRI is that id

### Requirement: Each kind of IRI follows its configured template

With an `iri_policy`, the toolkit SHALL mint each tenant, access record, meta, registry and provenance graph,
aggregate root, owned part, loaded graph and principal from its template, filling `{base}`,
`{deployment}`, `{tenant_id}`, `{type}` and `{id}`. `{type}` SHALL be the class's `rp_iri_type`
(default: the class name in kebab case), or `content` for a loaded graph. The aggregate graph SHALL
stay `{root}/graph`. An `Iris` SHALL mint with the policy and the types it was built with: a later
change to the settings it was built from SHALL change nothing it mints, and setting one of its
attributes SHALL be refused.

#### Scenario: the consumer's tenant
- **GIVEN** base `http://mwb.meaningfy.ws/`, deployment `k3f9a2x`, tenant template
  `{base}project/{tenant_id}`, access template `{base}{deployment}/project/{tenant_id}`, and tenant
  ids of 7 characters over `[a-z0-9]`
- **WHEN** a tenant is created
- **THEN** its IRI is `http://mwb.meaningfy.ws/project/` followed by 7 such characters, its access
  record is `http://mwb.meaningfy.ws/k3f9a2x/project/` followed by the same id, and its database
  and bucket are named `{prefix}-t-{tenant_id}`

#### Scenario: a flat object
- **GIVEN** that policy with aggregate, part and loaded-graph templates all
  `{base}{tenant_id}/{type}/{id}`, object ids of 13 characters, and a class `OntologyFile` with no `rp_iri_type`
- **WHEN** an `OntologyFile` aggregate, one of its owned parts of class `Term`, and a loaded graph
  are minted in tenant `p4x8k2m`
- **THEN** their IRIs are `http://mwb.meaningfy.ws/p4x8k2m/ontology-file/{13}`,
  `http://mwb.meaningfy.ws/p4x8k2m/term/{13}` and `http://mwb.meaningfy.ws/p4x8k2m/content/{13}`,
  none nested under another

#### Scenario: the API path changes, the IRIs do not
- **GIVEN** a class whose `rp_path` changes from `files` to `ontology-files`
- **WHEN** new objects of it are minted
- **THEN** their IRIs keep the segment `ontology-file`, and the API serves them at the new path

#### Scenario: an Iris once built
- **GIVEN** an `Iris` once built
- **WHEN** the caller sets its root types
- **THEN** it is refused as a change to a frozen object

### Requirement: Only IRIs the policy would mint are accepted

The session SHALL refuse with `InvalidIri`, before anything is sent to the store, an aggregate root
that matches no aggregate template of its tenant with `{type}` one of the schema's aggregate-root
types (the tenant root and its access record excepted), a loaded graph that matches no loaded-graph
template of its tenant with `{type}` `content`, or a loaded graph the registry already assigns to
another aggregate; in the last case it SHALL refuse before anything is written. Under a flat part template, a request body SHALL be refused with `InvalidBody`
when it names a subject other than the root that is not a part this aggregate already stores (new
parts arrive as blank nodes and are minted); where the part template nests parts under `{root}`, as
the default does, any subject under the root's IRI SHALL be accepted, as today. An API path id that
cannot be an id of the policy SHALL answer 404. `InvalidIri` SHALL be a `ValueError`, so that a
caller that catches `ValueError` still catches a breach of an IRI rule.

#### Scenario: a hand-made IRI
- **WHEN** an aggregate `http://mwb.meaningfy.ws/p4x8k2m/files/1` is committed under the policy above
- **THEN** the session raises `InvalidIri` and nothing is written

#### Scenario: a loaded graph of another aggregate
- **GIVEN** a loaded graph registered to aggregate A
- **WHEN** aggregate B is committed naming that graph in its loaded graphs
- **THEN** the session raises `InvalidIri` and nothing is written

#### Scenario: an aggregate IRI with a part's type
- **GIVEN** `Term` is an owned class, not an aggregate root
- **WHEN** an aggregate `http://mwb.meaningfy.ws/p4x8k2m/term/a8f3k29dm4x1q` is committed
- **THEN** the session raises `InvalidIri` and nothing is written

#### Scenario: a body that names another aggregate's part
- **GIVEN** aggregate A stores part `http://mwb.meaningfy.ws/p4x8k2m/term/a8f3k29dm4x1q`
- **WHEN** aggregate B is replaced with a body that states triples about that part
- **THEN** the replace is refused with `InvalidBody` and B is unchanged

#### Scenario: a path id of the wrong form
- **WHEN** `GET /projects/P4X8K2M` is requested under a policy of lowercase 7-character tenant ids
- **THEN** the answer is 404 and the store is not queried

#### Scenario: a caller that catches ValueError
- **GIVEN** a caller that catches `ValueError` around a call that breaks an IRI rule
- **WHEN** the call raises `InvalidIri`
- **THEN** the caller catches it

### Requirement: Ownership does not depend on IRI nesting

The toolkit SHALL decide which aggregate a subject or a loaded graph belongs to from the
aggregate's graph and the tenant registry, never from one IRI being a prefix of another.

#### Scenario: a listing of aggregates with flat parts
- **GIVEN** two `OntologyFile` aggregates with flat owned parts
- **WHEN** they are listed
- **THEN** each item carries exactly its own parts

### Requirement: Ids are random, short when configured, and never reserved

Ids SHALL be drawn with `secrets` from the configured alphabet (a subset of `[a-z0-9]`) and length,
or be a UUIDv4 when so configured. A minted id SHALL never equal a literal word of a template, an
`rp_iri_type` value, `content`, or the deployment slug. A minted tenant id that an access record
already uses, or whose database name already exists, SHALL be re-drawn.

#### Scenario: a tenant id clash
- **GIVEN** an id source that returns an id already in use, then a free one
- **WHEN** a tenant is created
- **THEN** the create succeeds with the free id

#### Scenario: a reserved id
- **GIVEN** an id source that first returns `project`
- **WHEN** a tenant id of 7 characters is minted under a policy whose tenant template contains `project`
- **THEN** that id is discarded and another is drawn

### Requirement: The policy is fixed once a deployment has data

The service SHALL record its IRI policy in the system database at first start, and SHALL refuse to
start, naming the differing fields, when the configured policy differs from the recorded one. A
system database that has access records but no recorded policy SHALL be taken to hold the default
policy.

#### Scenario: a changed template
- **GIVEN** a deployment started once with object ids of 13 characters
- **WHEN** it is started with object ids of 12 characters
- **THEN** start-up fails naming `object_id.length`, and nothing is minted

#### Scenario: an upgrade of a deployment with data
- **GIVEN** a system database with access records and no recorded policy
- **WHEN** the service starts with a non-default policy
- **THEN** start-up fails, saying the stored data follows the default policy

The record SHALL be the effective policy: unset fields, empty templates and the settings' `{base}`,
`{deployment}` and `{tenant_segment}` filled in, so a policy written out in full and one left at its
defaults compare equal, and a changed base or deployment slug counts as a change. The check SHALL
run before the start-up sweep. Of two services that start together on an empty system database,
only one record SHALL be written and both SHALL be compared with it. A record that cannot be read,
or more than one record, SHALL refuse start-up.

#### Scenario: a changed deployment slug
- **GIVEN** a deployment started once with deployment `dev` and an access template using `{deployment}`
- **WHEN** it is started with deployment `prod`
- **THEN** start-up fails naming the access template

### Requirement: Principals are minted by the service's policy

The token verifier SHALL mint each principal IRI from the policy's principal template, keeping
`sub` in one segment, and SHALL refuse a token whose `sub` is empty, `.` or `..`.
`install_service` SHALL refuse to start when the verifier's principal template differs from the
settings' policy.

#### Scenario: a verifier left on the default policy
- **GIVEN** settings whose principal template is `{base}{deployment}/user/{sub}`
- **WHEN** the service is installed with a verifier built without that policy
- **THEN** installation fails with `InvalidIri`

### Requirement: Policies are checked when settings are made

`ServiceSettings` SHALL refuse a policy whose template uses a variable not allowed for its kind,
whose tenant, aggregate, part, loaded-graph or principal template does not end in its id variable,
whose access, meta, registry or provenance template contains neither `{tenant}` nor `{tenant_id}`, whose
aggregate template contains neither `{tenant}` nor `{tenant_id}`, whose part or loaded-graph template
contains none of `{tenant}`, `{tenant_id}` and `{root}`, or that contains a character outside
`[a-z0-9/:.-]` around its variables. Two rules span fields, which the generated models cannot state:
a template that uses `{deployment}` when no deployment slug is set, and a `random` id spec with no
length. They SHALL be refused with `InvalidIri` by `check_iri_policy`, which the service's `Iris` runs when it
is built and which a caller may run on the settings alone. A schema SHALL fail generation when two classes share an `rp_iri_type`
or one equals a reserved word. Building the service's `Iris` SHALL refuse a policy whose access,
meta, registry or provenance IRI, for the same tenant, equals another of them or the tenant IRI, or reads as an
aggregate or loaded graph of that tenant. The provenance template defaults to `{tenant}/provenance`.

#### Scenario: a template without its id
- **WHEN** settings are made with aggregate template `{base}{tenant_id}/{type}`
- **THEN** validation fails naming the aggregate template

#### Scenario: colliding graphs
- **WHEN** an `Iris` is built with the same meta and registry template
- **THEN** it fails with `InvalidIri` naming both

#### Scenario: a provenance graph that collides
- **WHEN** an `Iris` is built with a provenance template equal to the registry template
- **THEN** it fails with `InvalidIri` naming both

### Requirement: The application space has its own IRI

The IRI policy SHALL mint the application space's IRI from its `application` template (default
`{base}app`), and SHALL mint the application's aggregates, parts, loaded graphs, `meta` and
`registry` from the existing templates with `{tenant}` the application IRI and `{tenant_id}` the
word `app`. `app` SHALL never be drawn as a tenant id. The application IRI SHALL never answer as a tenant:
asking for its tenant id, its database name or the tenant of its access record SHALL be refused
with `InvalidIri`. Building `Iris` SHALL refuse, with `InvalidIri`, a policy whose application IRI
reads as a tenant IRI, is not under the base, or is the toolkit's own IRI; whose application
access, meta or registry IRIs coincide; or under which an aggregate, part or loaded graph of the
application reads as a tenant IRI, or a tenant IRI as an aggregate of the application. A recorded
policy, or the manifest of a tenant dump, without the `application` template SHALL compare equal
to one with the default.

#### Scenario: the default application IRI
- **GIVEN** settings with base `https://ex.org/` and no `iri_policy`
- **WHEN** an application aggregate of a class with `rp_path` `templates` is minted
- **THEN** its IRI is `https://ex.org/app/templates/` followed by a UUID

#### Scenario: an existing deployment upgrades
- **GIVEN** a system database whose recorded policy predates the `application` template
- **WHEN** the service starts with the default `application` template
- **THEN** the start-up check passes

#### Scenario: a colliding application IRI
- **GIVEN** a tenant template `{base}{tenant_id}` and an application template `{base}app`
- **WHEN** `Iris` is built
- **THEN** it is accepted, because `app` is reserved and never a tenant id
- **AND** an application template `{base}x7k2m9p` under 7-character tenant ids is refused with `InvalidIri`

#### Scenario: the application's aggregates would read as tenants
- **GIVEN** an application template `{base}{tenant_segment}` and an aggregate template `{tenant}/{id}`
- **WHEN** `Iris` is built
- **THEN** it is refused with `InvalidIri`, because an aggregate of the application would be a valid tenant IRI

#### Scenario: the application IRI is not a tenant
- **GIVEN** any policy `Iris` accepts
- **WHEN** the tenant id or the database name of the application IRI is asked for
- **THEN** the answer is `InvalidIri`

#### Scenario: an older dump is restored
- **GIVEN** a tenant dump whose manifest predates the `application` template
- **WHEN** it is restored on a service with the default `application` template
- **THEN** the policy check of the restore passes

### Requirement: Activities follow the activity template

The IRI policy SHALL have an `activity_template` (default `urn:uuid:{id}`) using only `{base}`,
`{deployment}`, `{tenant}`, `{tenant_id}` and `{id}` and ending in `{id}`; a template other than
the default SHALL hold `{tenant}` or `{tenant_id}`, and settings with any other SHALL be refused
naming `activity_template`. `{id}` SHALL be the
activity's UUIDv4 in canonical form. A command's id SHALL still be `urn:uuid:` and a UUID; the
session that commits SHALL record the activity under the template, for its tenant or the
application, with the same UUID, and every IRI the toolkit hands on for that activity (to
`on_commit`, the message bus's observers, the relay, transition and comment reads, and
`Session.activity_iri`) SHALL be the recorded one. A follower's `Last-Event-ID` SHALL be resumed
only when it is an activity IRI the policy mints for the followed tenant. The template SHALL be part
of the recorded policy and of a dump's manifest; a record or manifest without it SHALL read as the
default.

#### Scenario: a commit under an activity template
- **GIVEN** an activity template `{tenant}/activity/{id}` and tenant `https://ex.org/projects/p4x8k2m`
- **WHEN** a book is committed serving a command with id `urn:uuid:7a1e1d6e-2f0b-4c57-9a52-2f2f5d1f6a10`
- **THEN** the activity is recorded as
  `https://ex.org/projects/p4x8k2m/activity/7a1e1d6e-2f0b-4c57-9a52-2f2f5d1f6a10`, and no
  `urn:uuid:` IRI is stored in the tenant database

#### Scenario: transitions and comments still find their activity
- **GIVEN** that template
- **WHEN** a book is moved with a comment and another comment is posted on it
- **THEN** the book's transitions and the comment's activity are read back with IRIs under the
  tenant

#### Scenario: resuming a stream under the template
- **GIVEN** that template and a follower whose stream ended after activity A
- **WHEN** it reconnects with `Last-Event-ID` A's recorded IRI
- **THEN** it receives the later events once; with `urn:uuid:` and A's UUID it is reset

#### Scenario: a changed activity template
- **GIVEN** a deployment started once with the default activity template
- **WHEN** it is started with `{tenant}/activity/{id}`
- **THEN** start-up fails naming `activity_template`, and nothing is minted

#### Scenario: a policy recorded before the activity template
- **GIVEN** a system database whose recorded policy has no `activity_template`
- **WHEN** the service starts with the default activity template
- **THEN** the start-up check passes

#### Scenario: a restored tenant keeps its activities
- **GIVEN** a dump of a tenant made under `{tenant}/activity/{id}`
- **WHEN** it is restored to a new tenant id
- **THEN** each restored activity's IRI is under the new tenant, with the same UUID

### Requirement: The activity template is checked

Building `Iris` SHALL refuse with `InvalidIri`, naming `activity_template`, a non-default
activity template whose IRI is not absolute, does not start with the base, glues the tenant id to
a letter, digit or variable, or equals what an aggregate template without `{type}` or `{rp_path}`
mints under UUID object ids; the default template SHALL always be accepted. An IRI the
activity template mints for a tenant or the application SHALL never be accepted as an aggregate,
an aggregate's id or a loaded graph of it. Installing the service SHALL refuse a schema with an
aggregate root whose IRIs, minted for the application, the activity template would also mint for any
tenant. Building a `Tenancy` without the service SHALL refuse a root only when its IRIs are
activities both of the application, minted for it, and of a tenant, minted for that one. A collision
that exists only for tenants, or only for the application, SHALL be refused at use. The default
template's words SHALL NOT be reserved ids.

#### Scenario: a tenant-less activity template
- **WHEN** settings are made with activity template `{base}activity/{id}`
- **THEN** validation fails naming `activity_template`

#### Scenario: an activity template that a restore cannot move
- **WHEN** an `Iris` is built with activity template `urn:x:{tenant_id}:{id}`
- **THEN** it fails with `InvalidIri` naming `activity_template`

#### Scenario: a glued activity template
- **WHEN** an `Iris` is built with activity template `{tenant}{id}`
- **THEN** it fails with `InvalidIri` naming `activity_template`, before any data exists

#### Scenario: an aggregate path inside the activity template
- **GIVEN** activity template `{tenant}/activity/{id}`, UUID object ids and an aggregate root
  whose `rp_path` is `activity`
- **WHEN** the service is installed
- **THEN** installation fails with `InvalidIri` naming the class's type and `activity_template`

#### Scenario: a tenancy built without the service kit
- **GIVEN** activity template `{tenant}/activity/{id}`, UUID object ids and an aggregate root
  whose `rp_path` is `activity`
- **WHEN** a `Tenancy` is built directly, without `ServiceKit`
- **THEN** it fails with `InvalidIri` naming the class's type and `activity_template`

#### Scenario: a tenancy whose tenants can store the root
- **GIVEN** UUID object ids and an activity template under which no tenant's own activity has the IRI
  of one of its aggregates: `{tenant}/{id}`, or `{base}{tenant_id}/activity/{id}` with a tenant
  template `{base}library/{tenant_id}` and a root whose `rp_path` is `activity`
- **WHEN** a `Tenancy` is built directly, without `ServiceKit`, and a tenant commits that root
- **THEN** it is built, and the root reads back

#### Scenario: a hand-made aggregate at an activity IRI
- **GIVEN** activity template `{tenant}/activity/{id}`
- **WHEN** an aggregate `<tenant>/activity/<uuid>` is committed
- **THEN** the session raises `InvalidIri` and nothing is written

### Requirement: The comment activity graph is named from the provenance graph

The IRI of a tenant's comment activity graph (`rp-messages`) SHALL be the IRI of the tenant's
provenance graph followed by `/comments`, a fixed suffix with no policy field or setting. Building
`Iris` SHALL refuse with `InvalidIri`, naming the two that meet, a policy under which that IRI
meets another graph of the tenant, the tenant IRI or an IRI the policy mints for the tenant's data.
It SHALL likewise refuse, naming the template, a provenance template ending in `/comments`.

#### Scenario: the default policy
- **GIVEN** settings without `iri_policy`
- **WHEN** the comment activity graph of tenant T is named
- **THEN** its IRI is T followed by `/provenance/comments`, and it is no aggregate, aggregate graph
  or loaded graph of T

#### Scenario: a custom provenance template
- **GIVEN** a policy with its own provenance template
- **WHEN** the comment activity graph of a tenant is named
- **THEN** its IRI is that tenant's provenance graph followed by `/comments`

#### Scenario: a name that meets another graph
- **GIVEN** a meta template `{tenant}/provenance/comments`
- **WHEN** `Iris` is built
- **THEN** it fails with `InvalidIri` naming the meta graph and the comment activity graph, and a
  service with that policy refuses to start

#### Scenario: a provenance template ending in the suffix
- **GIVEN** a provenance template `{tenant}/comments`
- **WHEN** the service starts
- **THEN** it refuses to start with `InvalidIri` naming the provenance template

#### Scenario: what the name is checked against
- **GIVEN** a policy under which the comment activity graph's IRI of a tenant equals <other>
- **WHEN** `Iris` is built
- **THEN** it fails with `InvalidIri`

  Examples:
    | other                                                           |
    | the access, meta, registry, provenance or schema-stamps graph   |
    | the tenant IRI                                                  |
    | an aggregate, an aggregate graph or a loaded graph of the tenant |
