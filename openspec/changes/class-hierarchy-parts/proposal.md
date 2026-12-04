<!-- Parents: rdf-persistence #669 (mapper read of a subclass part), #673 (plain-JSON write of a
     subclass part), #670 (converter: one role, two ranges), #693 (a subclass created through its
     parent's route), #694 (one most-specific rule), #691 (a referrer listed once per type);
     triage row 43 of openspec/changes/README.md. Requirements: `rp-aggregate-store` "An aggregate's
     slots map to and from its graph"; `rp-service-api` "A route serves its class's subclasses as
     themselves", "A create or replace body asks only what the client sends"; `rp-reverse-references`
     "A session lists the referrers of a resource"; `rp-generation` "TypeScript targets get the
     service's types"; `rp-uml-import` "A UML class model converts to toolkit-conformant LinkML".
     Architecture: `architecture/index.adoc` §Mapper and `architecture/generation.adoc` *Kinds* (the
     "known limit, lifted when a schema owns a class hierarchy"). Builds on `review-floor-sweep`
     (archive 2026-12-02, D-13, D-17, D-21: `schema/services/specificity.py`). Consumer need (D-12):
     the first consumer's schemas now own such a hierarchy (#669). Seeds: inputs/seeds/ (the six
     issues verbatim). Questions: inputs/qa.md (Q-1 to Q-10, A-1, A-2). -->

# EPIC: class-hierarchy-parts

## Appetite

LARGE, two stages after `catalogue-port` merges. Several capabilities move (the generator's types,
the mapper read, the plain-JSON write, a route's create, the referrers listing, the converter), on
one rule; the toy schema migrates.

## Why

A schema can now own a class hierarchy below a part slot (an abstract range with concrete
subclasses), and the toolkit loses the subclass on almost every path: the generated model types
the slot as the base, so a dump drops the subclass's fields; the mapper reads the part back as the
range class; a plain-JSON body cannot name the subclass's keys; and an abstract class can be
stored as a part's type. Around it, "the most specific class" is decided by two rules, a subclass
can be created where it cannot then be read, and a referrer with two types is listed twice. The
first consumer needs the hierarchy now (#669).

## Solution outline

One rule, `schema/services/specificity.py` `most_specific`, decides which class a node is, from its
stored or named types, everywhere the toolkit has to choose:

- **Generated types.** A slot whose range has concrete descendants is typed as the union of the
  range's concrete family, in Python and TypeScript. An abstract class is never a part's type.
- **Mapper read.** An owned part is read as the most specific of its stored types within the
  slot's range family; anything else is stored data the mapper refuses.
- **Plain-JSON write.** A part's `type` names the class its keys are checked against; an abstract
  range without a `type` naming a concrete class is refused as ambiguous.
- **Routes.** A subclass with a path of its own is created only through its own route.
- **Referrers.** One row per referrer and slot, named by its most specific class.
- **Validators.** Their stricter answer (none for unrelated types) becomes a mode of the same rule.
- **Converter.** A UML class drawing one role to two classes is refused, so a hierarchy is drawn
  as one association to an abstract parent: the shape the rest of the toolkit reads.

Done: the eleven scenarios of design.md pass, the "known limit" note is gone from the two
architecture pages, and the six issues close.

## Key decisions

- **DEC-1**: A slot whose range class has concrete descendants in the generated schema is typed as
  the union of that concrete family (the range itself when concrete, then its concrete
  descendants); a range with no concrete descendant keeps today's type. `RpModel._read_type`
  discriminates the union by the body's `type`. Reason: the base type keeps a subclass instance but
  dumps it as the base (probe, inputs/qa.md) and lets an abstract class be instantiated; rejected:
  the base with `SerializeAsAny` (a dict still validates to the base) and a discriminated union on
  a `Literal` `type` field (changes every model's shape and clashes with `_read_type`). (Q-1)
- **DEC-2**: The generated TypeScript follows DEC-1: the same slot is the union of the concrete
  family's interfaces. Reason: the consumer's UI reads the subclass's fields; rejected: Python
  only. (Q-7)
- **DEC-3**: The mapper reads an owned part as `most_specific` of its stored types within the
  slot's range family; a part with no type of that family, or typed only as an abstract class, is
  refused with `StoredDataInvalid` naming the part, the slot, its stored types and the concrete
  classes allowed. A part with no `rdf:type` at all keeps today's reading only when the range is
  concrete with no descendant. Data stored typed as an abstract class is fixed by the SPARQL update
  the docs give, not by a migration. Reason: a wrong type is never guessed; rejected: a lenient
  read, a migration. (Q-5, Q-6, Q-10)
- **DEC-4**: A create (`POST`, single or in a batch; a `PUT` never creates) whose body names a
  descendant of the route's class that has a path of its own is refused with 422 `invalid-body`
  naming that path, whatever the body's media type; a descendant with no path of its own is
  accepted as today. Under every IRI policy (A-1). Reason: one served class, one route that
  creates it, so the IRI and the address always agree; rejected: minting under the subclass's path
  and addressing by the minted path (two addresses per class). (Q-2)
- **DEC-5**: `most_specific` gains a strict mode that answers None when two leaves are unrelated;
  `aggregate_validators` calls it and its own `_most_specific` is deleted. The validators'
  answers do not change. Reason: one rule, with the stricter answer stated where validation needs
  it; rejected: two rules with a docstring note. (Q-3)
- **DEC-6**: A referrer is listed once per slot, under its most specific known class
  (`most_specific`, first by name of unrelated leaves), and `total` counts it once. Reason: #691,
  the rule the referrer address already uses. (seed #691)
- **DEC-7**: `rp-uml2linkml` (conversion and `--check`) refuses a class with two associations of one
  role to two different classes, whatever their relation, naming the class, the role and both
  targets and suggesting one association to an abstract parent. It is a converter rule beside
  `class_iri`, not a caller of `specificity.py` (the converter has no schema view at that point).
  Reason: today it narrows silently and loses one target; rejected: merging ancestor and
  descendant targets, splitting #670 out. (Q-4)
- **DEC-8**: The toy library gains `Book.formats` (owned, multivalued) over an abstract `Format`
  with `PrintFormat` (`pages`, and `printed_by`, a reference to an `Author`) and `DigitalFormat`
  (`file_size`, and `checksums`, owned parts of a new `Checksum`), and `MarginNote`
  (`margin_side`) is_a `Note`: the abstract-range and the concrete-range cases, and a member's own
  reference and owned part. Owned classes include `Described` with `rp_unlabelled`, as `Chapter`
  does. Reason: feature tests through the generic router; rejected: unit fixtures only. (Q-9;
  amended after the attack, inputs/qa.md "Amendment 1")

## Rabbit-holes

- **Import cycles.** A concrete descendant can live in a module that imports the range's module.
  The union reuses the generator's existing deferral (`pydantic_split._defer`, PD-5: names under
  `if _TYPE_CHECKING:` and `model_rebuild()`); no new import mechanism.
- **Descendants outside the run.** A consumer's subclass of a toolkit class is not in the
  toolkit's generated union; a consumer instance of a concrete toolkit member still validates (it
  is an instance of the member). Not lifted here.
- **SHACL.** The shapes reach a part by `sh:node` on the range's shape; a concrete range's shape is
  closed and may refuse a subclass's own slots. Tested first in stage 1 (RISK-3); fixed in the
  SHACL extension only if that test fails.
- **Order.** Delivery starts after `catalogue-port` merges: it edits `documents.py` and
  `router.py` first. Then this EPIC goes before any further change to `specificity.py`.

## No-gos

- No polymorphic references: a non-owned class slot stays an IRI.
- No `designates_type`: the mapper keeps reading `rdf:type` against the schema.
- No new minting rule: #693 is solved by refusal, never by minting under another path.
- No automatic migration of parts already stored typed as an abstract class.
- No change to how a JSON-LD body types its nodes (each by its own `@type`); the only new JSON-LD
  answer is the refusal of a part typed only as an abstract class.

---

## What Changes

- Generator: a slot over a range with concrete descendants is a union in Python and TypeScript
  (DEC-1, DEC-2), and in the OpenAPI components; a part's frame holds its members' own slots.
  **BREAKING** for a consumer's type checks on such a slot (RISK-1).
- Testkit: the model strategies draw every concrete member of a part slot.
- Mapper: an owned part is read as its stored class; a stray or abstract type is refused (DEC-3).
  **BREAKING** for data stored typed as an abstract class.
- Documents: a plain-JSON part is typed by its `type`; an abstract range without one is refused
  (#673).
- Router: a subclass with its own path cannot be created through its parent's route (DEC-4).
  **BREAKING** for a client that does so today.
- Referrers: one row per referrer and slot (DEC-6).
- Specificity: one rule with a strict mode; the validators' copy goes (DEC-5).
- Converter: one role drawn to two classes is refused (DEC-7).
- Toy schema: `Format` family and `MarginNote` (DEC-8). Docs: the "known limit" note removed; the
  SPARQL retyping fix in the how-to.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `rp-generation`: "A slot over a class family is typed as its concrete classes" (ADDED).
- `rp-aggregate-store`: "An owned part is read as the class it is stored as" (ADDED).
- `rp-service-api`: "A route serves its class's subclasses as themselves" (MODIFIED: the create
  clause); "A plain JSON part is typed by the class it names" (ADDED).
- `rp-reverse-references`: "A session lists the referrers of a resource" (MODIFIED: once per slot).
- `rp-uml-import`: "One role of a class ranges over one class" (ADDED).

## Impact

`rdf_persistence_generation/extensions/pydantic_split.py`, `typescript.py`, `jsonld_context.py`
(`build_frame`), `components.py` (and the SHACL extension if RISK-3 fires);
`rdf_persistence_generation/testkit/strategies.py`; `api/entrypoints/openapi.py` (the create
body); `rdf_persistence_generation/uml/services/shared_slots.py` and its rule enum;
`rdf_persistence/schema/services/specificity.py`; `persistence/services/mapper.py`;
`api/services/documents.py`; `api/entrypoints/router.py` (or the create path it calls);
`collaboration/services/referrer_naming.py`, `aggregate_validators.py`; the toy schema
`tests/fixtures/library/books.yaml` and its generated code; `architecture/index.adoc`,
`architecture/generation.adoc`, a how-to. Generated code of every consumer with such a slot
changes on its next `make generate`.

## Delivered (reconciled 2026-12-04, P-0004)

| What Changes row | Delivered | PR |
|---|---|---|
| Generator: unions in Python, TypeScript, OpenAPI components; frames hold members' slots | As shaped (D-1, D-2, D-3, D-12); members computed once in `schema_structure.concrete_members` and `pydantic_members.py` | #764 |
| Testkit strategies | As shaped (D-14), plus `testkit/roundtrip.py` | #764 |
| Mapper: an owned part read as its stored class | As shaped (D-4), in a new `persistence/services/part_class.py` | #764 |
| Documents: a plain-JSON part typed by its `type` | As shaped (D-5), in a new `api/services/part_types.py`; the JSON-LD walk also stores only the chosen class (DD-8) | #764 |
| Router: no subclass created through its parent's route | Not in the router: in the one create path every route goes through, `Documents._settle` calling `api/services/create_guard.py` (D-6); the OpenAPI create body in a new `api/entrypoints/create_body.py` (D-7) | #783 |
| Referrers: one row per referrer and slot | As shaped (D-9), `referrer_naming.named` | #783 |
| Specificity: one rule with a strict mode | As shaped (D-8); the validators' `_most_specific` and `_lines` maps are gone | #783 |
| Converter: one role to two classes refused | As shaped (D-10), `UmlRule.ROLE_RANGES`, stated on the UML conventions page | #783 |
| Toy schema and docs | As shaped (D-11, 1.7); stage 2 adds the architecture section "Which class a node is" | #764, #783 |

Not in the shape, delivered: a dump of a union member carries `type` (D-13, A-3, confirmed
2026-12-02), and `RpModel`'s wrap serializer keeps every other model's serialization schema
(DD-7). Five module ceilings raised in #764 (DD-13) and two in #783 (DD-17).

Promised and not delivered: none of the What Changes. The SHACL extension was not changed: RISK-3
did not fire (no mixin-only member in the toolkit or the toy), follow-up 4.4. Left as follow-ups,
drafted for the developer (tasks.md §4): a consumer subclass of a toolkit range (4.1), a JSON-LD
node carrying a descendant's slot (4.3), the read order of a multivalued slot (4.5), the
serializer warning over a base-class member (4.6).
