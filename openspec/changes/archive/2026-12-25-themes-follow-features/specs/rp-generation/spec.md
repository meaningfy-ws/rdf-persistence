## MODIFIED Requirements

### Requirement: Each domain module is generated in its theme

Each domain module SHALL be generated into its theme's `domain/generated/` package: `rp_core`,
`rp_annotations` in `core`; `rp_access`, `rp_tenancy` in `access`; `rp_provenance`, `rp_files`,
`rp_discussion`, `rp_workflow`, `rp_prefixes` in the theme of their name; `rp_collections` in
`reference_collections`. The combined shapes, context, frames and migrations lock SHALL be generated
in `core`, and no root module SHALL import every theme.

#### Scenario: the access concepts
- **WHEN** the toolkit is generated
- **THEN** `Grant`, `Policy`, `RoleDefinition` and `TenantAccess` are defined in `rdf_persistence.access.domain.generated`, and no module of `rdf_persistence.core` defines or imports them

#### Scenario: the combined shapes
- **WHEN** the toolkit is generated
- **THEN** `rdf_persistence/core/domain/generated/` holds one `shapes.ttl`, one `context.jsonld` and the frames, built from every domain module, with the same set of frames as before the split, the migrations lock sits beside the metamodel, and the committed files equal a regeneration

#### Scenario: a feature's domain module
- **WHEN** the toolkit is generated
- **THEN** `rdf_persistence.workflow.domain.generated` holds the classes of `rp_workflow`, and
  `rdf_persistence/collaboration/` has no `domain/` folder
