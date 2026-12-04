## ADDED Requirements

### Requirement: The API kit's concerns live in their own modules behind their faces

`Documents`, `ServiceKit`, `DocumentApi`, `build_router` and `install_openapi` SHALL each be a face
whose public members, signatures and docstrings a consumer or test uses, with each concern of
their bodies in a module of at most 300 lines; `ServiceKit` SHALL stay defined in
`rdf_persistence.api.entrypoints.kit`, `limited_body` in `rdf_persistence.api.entrypoints.router`.
A part of the kit SHALL read only the kit's public attributes and SHALL import the kit's module
only for type checking. A module serving a family of collaboration, file or tenant-dump routes
SHALL reach the library only through `ServiceKit` and `rdf_persistence.api.services`.
`make check-architecture` and the module size guard SHALL hold these.

#### Scenario: a kit part reads a private attribute
- **GIVEN** a part of the kit that reads `kit._tenancy`
- **WHEN** the parts test runs
- **THEN** it fails naming the module and the line

#### Scenario: a route module reaches a library service
- **GIVEN** a route module of the comments family that imports `rdf_persistence.persistence.services`
- **WHEN** `make check-architecture` runs
- **THEN** it fails naming the import

#### Scenario: the split leaves the REST contract unchanged
- **GIVEN** the toy service's OpenAPI document taken before the split
- **WHEN** the split of `Documents`, `ServiceKit`, the router and the OpenAPI builder is complete
- **THEN** the document is equal to the one taken before, but the two sentences that state the inner checks
