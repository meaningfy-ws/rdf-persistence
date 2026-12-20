## ADDED Requirements

### Requirement: The metamodel declares the file-class tags

The metamodel's `RpAnnotation` SHALL declare the class annotations `rp_max_file_bytes` (a positive
integer), `rp_media_type_from_extension` and `rp_load_as_graph` (each `true` or `false`), each with a
description that starts `Class annotation` (DEC-1). The generator SHALL refuse a value outside these
and a tag on a class that neither is nor derives from `StoredFile`, naming the class.

#### Scenario: the tags are declared
- **WHEN** the metamodel's `RpAnnotation` is read
- **THEN** it holds the three tags, each with a description starting `Class annotation`

#### Scenario: a limit that is not a positive integer
- **WHEN** a schema gives a file class `rp_max_file_bytes: 64k`
- **THEN** the generator reports a problem naming the class and the value

#### Scenario: a file tag on a class that keeps no file
- **WHEN** a schema gives a class without `StoredFile` `rp_load_as_graph: true`
- **THEN** the generator reports a problem naming the class
