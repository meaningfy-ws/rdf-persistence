## ADDED Requirements

### Requirement: Every docs partial is included

`make check-docs` SHALL fail when a file under the docs module's `partials/` folder, of any suffix,
is named by no `include::partial$` line of a page or of a partial that is itself included, naming
the file.

#### Scenario: a partial nobody shows
- **GIVEN** `partials/model/rp_prefixes.mmd` exists and no page or used partial includes it
- **WHEN** `make check-docs` runs
- **THEN** it fails naming `model/rp_prefixes.mmd`

#### Scenario: a partial included through another partial
- **GIVEN** a page includes partial `a.adoc` and `a.adoc` includes partial `b.adoc`
- **WHEN** `make check-docs` runs
- **THEN** the partial check passes for both

### Requirement: The docs carry an index for agents

The repository root SHALL hold `llms.txt`, written by `docs/tools/reference.py` from `nav.adoc` and
each page's `:description:`: a title, a one-line summary, a line saying the links are relative to
the repository at the release read and where `partial$` and `example$` files live, a "Read first"
section opening with `for-agents.adoc`, then one section per nav section with each page's label,
relative path and description. The sections "Contribute" and "Archive" SHALL be left out. A nav page
without a `:description:` SHALL make the tool fail, naming the page.

#### Scenario: an archived page is not offered to agents
- **GIVEN** a page listed only under the nav section "Archive"
- **WHEN** `make docs-reference` writes `llms.txt`
- **THEN** the page does not appear in it

#### Scenario: a page without a description
- **GIVEN** a page in the "Reference" nav section without a `:description:` line
- **WHEN** `make docs-reference` runs
- **THEN** it fails naming the page

## MODIFIED Requirements

### Requirement: Every docs link resolves to a page and an anchor

`make check-docs` SHALL fail when an `xref:` in a docs page or in the nav names a page that does
not exist in the component (an alias declared with `:page-aliases:` counts as a page) or an anchor
the target page does not define, and when a `<<anchor>>` names an anchor its own page does not
define. An anchor is defined by `[#id]`, `[[id]]`, `anchor:id[]` or by a section title, whose
implicit id SHALL be computed as Asciidoctor computes it with the `idprefix` and `idseparator` the
site playbook sets (today `''` and `-`). A page SHALL be read with its `include::partial$` lines
replaced by the partials' text, recursively, so an anchor a partial defines belongs to the page that
includes it and a link written in a partial is checked on that page.

#### Scenario: a link to a moved section
- **GIVEN** a page links to `xref:user-manual/tenants.adoc#tenancy[...]` and no page defines that id there
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the page, the link and the missing anchor

#### Scenario: a link through an alias
- **GIVEN** a page links to `xref:howto/adopt.adoc[...]` and `user-manual/index.adoc` declares `:page-aliases: howto/adopt.adoc`
- **WHEN** `make check-docs` runs
- **THEN** the link passes

#### Scenario: an anchor defined in an included partial
- **GIVEN** `reference/models.adoc` includes a model fragment that defines `[#rp_AggregateRoot]`, and another page links to `xref:reference/models.adoc#rp_AggregateRoot[...]`
- **WHEN** `make check-docs` runs
- **THEN** the link passes

#### Scenario: a broken link inside a partial
- **GIVEN** a partial holds `xref:nowhere.adoc[...]` and a page includes it
- **WHEN** `make check-docs` runs
- **THEN** it fails naming the including page and `nowhere.adoc`

### Requirement: The generated reference is fresh

`make check-docs` SHALL fail when a file written by `docs/tools/reference.py` differs from what the
tool would write now: the reference partials (the public Python API with each name's signature and
docstring, the `rp-generate` and `rp-uml2linkml` options, the `[tool.rp-generate]` keys, the
settings groups and the IRI policy fields with their defaults and bounds, the problem types, and the
service's routes from the toy service's OpenAPI document) and `llms.txt`. The text SHALL be the same
on every run for the same code: no memory address and no module path of a default or an annotation.

#### Scenario: a name added to the public API
- **GIVEN** a name is added to `rdf_persistence.__all__` and the partials are not rewritten
- **WHEN** `make check-docs` runs
- **THEN** it fails saying the reference is stale and naming the command that rewrites it

#### Scenario: a setting's default changed
- **GIVEN** the default of `EventSettings.retention_seconds` is changed in its schema and the code regenerated
- **WHEN** `make check-docs` runs without `make docs-reference`
- **THEN** it fails naming the settings partial

#### Scenario: a route added
- **GIVEN** the served OpenAPI golden gains an operation
- **WHEN** `make check-docs` runs without `make docs-reference`
- **THEN** it fails naming the routes partial

#### Scenario: a page added to the nav
- **GIVEN** a page is added to the "How-to: data" nav section
- **WHEN** `make check-docs` runs without `make docs-reference`
- **THEN** it fails naming `llms.txt`

#### Scenario: two runs give one text
- **GIVEN** a public function whose default is a function and another whose default is an object
- **WHEN** `make docs-reference` runs twice
- **THEN** the partials are byte for byte the same and hold no `0x` address
