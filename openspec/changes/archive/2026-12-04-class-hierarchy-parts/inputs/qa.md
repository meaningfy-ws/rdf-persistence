# Q&A record: class-hierarchy-parts

Secondary, never groomed. Shaping session of 2026-12-02 with the developer; the EPIC
([proposal.md](../proposal.md)) supersedes this record where they differ.

## Intake (2026-12-02)

Read: the six issues (seeds/, verbatim); `schema/services/specificity.py` and its callers
(`api/services/documents.py`, `api/entrypoints/router.py`,
`collaboration/services/reference_collections.py`, `collaboration/services/referrer_naming.py`);
`collaboration/services/aggregate_validators.py` (`_most_specific`, `_select`);
`persistence/services/mapper.py` (`_write`, `_read`, `_value`); `Documents._typed`,
`_named_class`, `_typed_parts`, `body_class`; `rdf_persistence_generation/uml/services/shared_slots.py`
(`share`, `_check_one_iri`); `rdf_persistence_generation/extensions/pydantic_split.py`
(`after_generate_slot`) and `typescript.py` (`range`); linkml's `shaclgen._add_class`; the toy
`tests/fixtures/library/books.yaml`; `rp-service-api` "A route serves its class's subclasses as
themselves", `rp-reverse-references` "A session lists the referrers of a resource";
review-floor-sweep design D-17, D-21; catalogue-port's file footprint.

Probe (scratchpad, `RpModel` from `core/domain/base.py`, pydantic 2.14.2), a field typed
`ObjectMapping` holding a `RefObjectMap`:
1. the instance is kept as `RefObjectMap`;
2. `model_dump()` and `model_dump_json()` give `{"object_map": {}}`: the subclass's fields drop;
3. `model_validate(model_dump())` gives `ObjectMapping()`;
4. a field typed `ObjectMap | RefObjectMap` dumps fully, and a dict with `"type": "RefObjectMap"`
   validates to `RefObjectMap` (`RpModel._read_type` refuses a `type` naming another class, so it
   discriminates the union).

## Round 1

## Q-1: How do the generated models type a slot whose range class has subclasses?
- Asked because: the key decision named in the seed; the probe shows the base type drops subclass fields.
- Options: union of the concrete family (recommended); base + `SerializeAsAny`; discriminated union with a `Literal` `type`.
- Answer: union of the range's concrete classes.
- → DEC-1

## Q-2: #693, which fix for a subclass with its own path created through its parent's route?
- Options: refuse on the parent route (recommended); mint with the subclass's path; address by the minted path.
- Answer: refuse on the parent route.
- → DEC-4

## Q-3: #694, one rule for the validators?
- Options: one rule with a strict mode (recommended); keep two and state why; validators take the first by name.
- Answer: one rule, strict mode; the validators' own `_most_specific` goes.
- → DEC-5

## Q-4: #670, how does the converter join the EPIC (it has no SchemaView, so no `specificity.py`)?
- Options: its own refusal in this EPIC (recommended); merge ancestor/descendant targets; split out.
- Answer: its own refusal, in this EPIC, refused even when one target descends from the other.
- → DEC-7

## Round 2

## Q-5: Parts already stored typed only as an abstract class (written through the #673 bug)?
- Options: refuse on read, documented (recommended); read leniently; ship a migration.
- Answer: refuse on read with `StoredDataInvalid`; the docs give the SPARQL fix.
- → DEC-3 (confirmed in Q-10)

## Q-6: A stored part typed outside the range family, or untyped?
- Options: `StoredDataInvalid` (recommended); fall back to the range class.
- Answer: `StoredDataInvalid`; an untyped part keeps today's reading only when the range is concrete with no subclass.
- → DEC-3

## Q-7: TypeScript follows the same union?
- Answer: yes.
- → DEC-2

## Q-8: Risks (general questions, R-0002): what outside could change, who is hurt, what we do.
- Answer: all four recorded: consumer type checks break (accept), catalogue-port moves code
  (mitigate), SHACL closed shapes refuse subclasses (mitigate, test first), unions grow (accept).
- → RISK-1 to RISK-4 (design.md)

## Round 3

## Q-9: Fixture for the feature tests?
- Options: two toy additions (recommended); abstract case only; a unit fixture schema.
- Answer: two toy additions: `Book.formats` over abstract `Format` (`PrintFormat`, `DigitalFormat`);
  `MarginNote` is_a `Note`.
- → DEC-8

## Q-9b: Scenarios to prove
- Answer: S1 to S11 signed off as proposed (design.md, Scenarios).

## Q-9c: No-gos
- Answer: confirmed: no polymorphic references, no `designates_type`, no new minting rules.
  "No data migration" left unticked: conflict with Q-5, settled in Q-10.

## Round 4 (cap)

## Q-10: Q-5 against Q-9c: migration or not?
- Answer: refuse + documented SPARQL; "no automatic migration" is a no-go.
- → DEC-3, No-gos

## Assumptions at the cap (for the developer)

- A-1: DEC-4 applies under every IRI policy, flat included (where the parent route's IRI would
  read): one served class, one route to create it. Read from Q-2's answer, which named no policy.
- A-2: a part stored with two types of the range family (data written past the API) is read as
  the most specific (`specificity.most_specific`, first by name of unrelated leaves), the same
  rule as the routes.
- A-3 (raised by the attack, finding F): a dump of a union member carries its class name under
  `type` (design D-13), so a dump validates back as the same member and is a valid plain-JSON
  body. Without it, a `PrintFormat` with `pages` unset dumps to `{}` and validates back as a
  `DigitalFormat`, and the testkit's `graph_of` is refused by D-5. Recommended: yes. To confirm
  at the gate (tasks 0.3).

## Confirmations after the gate (2026-12-02)

- A-1 and A-2: confirmed by the developer.
- A-3: confirmed; a union member's dump carries `type` (design D-13). Task 0.3 is done.

## Amendment 1, after the attack (2026-12-02)

A fresh agent attacked the PLAN (design step 7) and found twelve points; the lead checked the
load-bearing ones in the code (`checks/hard.py` `_described_problems`, `_chain` is `is_a` only,
`pydantic_split._generator` per module, `openapi.py`'s one `_write`, `conformance.graph_of`,
`build_frame`). Folded in:
- DEC-8 amended (a logged re-shape of the toy only): the owned `Format` family needs `Described`
  (`rp_unlabelled`), so parts get IRIs; `PrintFormat.printed_by` and `DigitalFormat.checksums`
  added so a member's own reference and owned part are proved (the first consumer's
  `RefObjectMap` owns its join conditions).
- D-2 members from the target root's view; D-3 OpenAPI components; D-5 refusal before minting;
  D-6 any root type; D-7 a create body of its own; D-8 the validators' `is_a` relation through
  `family_iris`; D-9 slot named on the subject class; D-12 frames; D-13 (A-3); D-14 testkit;
  tasks re-ordered (the toy with the mapper); RISK-3 restated, RISK-5 added; the JSON-LD no-go
  reworded; follow-up 4.3.
