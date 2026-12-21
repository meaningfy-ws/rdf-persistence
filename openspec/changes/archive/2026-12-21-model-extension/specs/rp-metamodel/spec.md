## ADDED Requirements

### Requirement: The metamodel holds the Web Annotation anchor

The discussion module SHALL define the classes `Anchor` (`oa:SpecificResource`), the abstract
`Selector` (`oa:Selector`), `TextQuoteSelector` (`oa:TextQuoteSelector`) and `TextPositionSelector`
(`oa:TextPositionSelector`), and the optional owned slot `anchor` (`rp:anchor`) on `Comment`, with
the slot IRIs `oa:hasSource`, `rp:anchoredProperty`, `oa:hasSelector`, `oa:exact`, `oa:prefix`,
`oa:suffix`, `oa:start` and `oa:end`. The metamodel's version SHALL stay unchanged and no migration
SHALL be asked for.

#### Scenario: an anchored comment round-trips
- **WHEN** a comment with an anchor and a quote selector is written to triples and read back
- **THEN** the model read equals the one written, and the triples type the anchor
  `oa:SpecificResource` and the selector `oa:TextQuoteSelector`

### Requirement: A toolkit class says whether a consumer may extend it

The metamodel's `RpAnnotation` SHALL declare `rp_extensible` and `rp_extends`, each with a
description. A toolkit class SHALL be open to a declared extension only when it carries
`rp_extensible: true`; of the metamodel's classes, only `Comment` SHALL carry it.

#### Scenario: the extensible classes
- **WHEN** the metamodel's classes are read
- **THEN** `Comment` alone carries `rp_extensible: true`

### Requirement: The file metadata states its W3C equivalents

The `StoredFile` mixin and its slots SHALL keep their IRIs and SHALL state their W3C equivalents as
LinkML mappings: `StoredFile` close to `ldp:NonRDFSource` and `dcat:Distribution`, `byte_size`
exactly `dcat:byteSize`, `media_type` close to `dcat:mediaType`, `sha256` close to
`spdx:checksumValue`, `uploaded_by` close to `prov:wasAttributedTo`.

#### Scenario: the byte size
- **WHEN** the reference page of the slot `byte_size` is generated
- **THEN** it lists `exact: dcat:byteSize`, and the slot's IRI is still `rp:byteSize`
