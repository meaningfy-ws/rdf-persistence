## ADDED Requirements

### Requirement: The S3 store needs the extra `s3`

The S3 client SHALL be installed by the extra `rdf-persistence[s3]` and by no base install. Without
it, importing `rdf_persistence` and building and serving an application that keeps no files SHALL
work, and asking for `S3FileStore` SHALL raise an `ImportError` that names the extra.

#### Scenario: a service without files and without the extra
- **GIVEN** an install of the toolkit without the extra `s3`
- **WHEN** a service over the in-memory stores starts and answers a request
- **THEN** it works, and no S3 client is installed

#### Scenario: the S3 store without the extra
- **GIVEN** an install of the toolkit without the extra `s3`
- **WHEN** `S3FileStore` is imported from `rdf_persistence`
- **THEN** an `ImportError` names `rdf-persistence[s3]`
