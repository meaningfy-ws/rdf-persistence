## MODIFIED Requirements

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
- **GIVEN** an `Iris` built from settings with an aggregate template
- **WHEN** the caller changes that template in its settings, or sets the root types of the `Iris`
- **THEN** the `Iris` still mints from the template it was built with, and setting its root types
  is refused as a change to a frozen object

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
