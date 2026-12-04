# Acceptance: class-hierarchy-parts

Appetite LARGE: the demo is mandatory (`epic-delivery`, verification-validation). The scenarios
are those of `tests/manual/class_hierarchy_parts_demo.feature` (`@manual`, DD-2), S1 to S11 of
design.md.

## First run, 2026-12-04, with the developer

Run by the lead on develop `77001d3f2` (Linux 7.0.0-44-generic x86_64), through the toy library
service's HTTP API on the in-memory fakes (the service the feature tests build,
`tests/feature/holder_steps.World`), the generated files, the unit tests and the converter.

| Scenario | Shown | Result |
|---|---|---|
| S1 | `POST books` with a PrintFormat (300 pages, an author) and a DigitalFormat (4, one checksum): 201. `GET`: `PrintFormat{pages 300, printed_by: <author IRI>}`, `DigitalFormat{file_size 4, checksums: [Checksum sha256]}` | pass |
| S2 | Format retyped by SPARQL to `lib:Format` only. The Mapper read: `StoredDataInvalid: Book.formats holds <…> typed <…#Format>, which is none of DigitalFormat, PrintFormat`. After the how-to's update the book reads `[DigitalFormat, PrintFormat]`. **Over HTTP the plain JSON read answered 200 with `"type": "Format"`**, which a `PUT` of that body then refused | **rejected** (Q1) |
| S3 | A PrintFormat with no pages and a DigitalFormat of 4, dumped with `exclude_none`, validate back as the same classes, each dump carrying `type` | pass |
| S4 | A format with no `type`: 422 `a Format is abstract: name one of DigitalFormat, PrintFormat`; no book stored | pass |
| S5 | `{type: PrintFormat, pages: 300}`: 201, read back as a PrintFormat of 300 pages | pass |
| S6 | `GET` then `PUT` of that body: 200; the book read back unchanged (lists in any order), notes `[MarginNote(left), Note]` | pass |
| S7 | A StudyShelf at `shelves`: 422 `a StudyShelf is created at study-shelves` (single, batch, JSON-LD typed two ways); a SpecialShelf: 201 | pass |
| S8 | A shelf stored as Shelf and StudyShelf: one referrer, `StudyShelf`, `study-shelves`, `total: 1` | pass |
| S9 | `test_specificity.py` and `test_aggregate_validators.py`: 143 passed | pass |
| S10 | Through the converter's Python API only: the problem `Derived.part draws part to DigitalFormat and PrintFormat: draw one association to an abstract parent of both`; the abstract-parent model converts, `part: range: Format`. No `.qea` drew the case, so `--check` was not run | **rejected** (Q2) |
| S11 | Python `list[DigitalFormat \| PrintFormat]`, TypeScript `(DigitalFormat \| PrintFormat)[]`, OpenAPI `anyOf` of both (read and write forms) | pass |

Developer's verdict (Eugeniu Costetchi, 2026-12-04):
- Q1 (b): rejected the plain JSON read of S2; a decision and a fix stage first (DD-21).
- Q2 (b): S10 through the CLI on a `.qea` (DD-22).
- Q3: DD-1 to DD-20 validated as taken (DD-23).

## Fix stage and re-run

Fix stage tasks 3.3 and 3.4, PR #791 (DD-21, DD-22, DD-24, DD-25): `make check-all` green, one
checker passed. The developer said to proceed to the end after the fix (2026-12-04). The lead
re-ran the two rejected scenarios on the fix branch (rebased on develop `e9d227672`):

| Scenario | Shown | Result |
|---|---|---|
| S2 | Same data. Plain JSON `GET`: 500 `internal-error`, the service log carrying `StoredDataInvalid: Book.formats holds <…> typed <…#Format>, which is none of DigitalFormat, PrintFormat`. JSON-LD `GET`: 200, format types `[DigitalFormat, Format]`. The Mapper read refuses as before; after the how-to's update the book reads `[PrintFormat, DigitalFormat]` | pass |
| S10 | `uml_import.feature`: one role drawn to two classes, built as a `.qea` with `QeaBuilder`, fails `rp-uml2linkml --check` with the problem above; the abstract-parent model passes the check, converts, and `part` ranges over `Format`, unnarrowed (2 passed) | pass |

Verdict: accepted, every scenario S1 to S11 passing as signed off with the developer's two
rejections fixed. Recorded by the lead on the developer's instruction to proceed to the end
(2026-12-04).

## Docs stage

Owed and written in this PR (`docs-owed.md`): `howto/migrate.adoc#abstract-part` and
`architecture/index.adoc` ("Which class a node is"). Cold reader on the how-to section, 2026-12-04:
the section is found from the 500 and the JSON-LD read finds the parts (the added paragraph). One
ambiguity was fixed ("another type" now "any other type besides `lib:Format`"). Under the floor,
from the stage-1 text: the `lib:` prefix and the migration-step wording are not explained in the
section, and the update retypes to one member only, with no example of a second run for the other
member.
