# Follow-up drafts: class-hierarchy-parts

Kept here so they outlive the session scratchpad (developer, 2026-12-04). 4.3 is filed as #785
and 4.6 as #786; 4.1, 4.4, 4.5 and the consumer message 4.2 are drafts awaiting the developer's
decision: nothing below is filed or sent. Copied unchanged from the stage-2 session's scratchpad,
except the note after 4.2.

## Follow-up issue drafts: class-hierarchy-parts 4.1, 4.3, 4.4

Drafts only: not filed. Read on branch `feat/class-hierarchy-parts-1`, worktree
`.worktrees/class-hierarchy-parts-1`, head `183b68cde`.

---

### 4.1

**Title:** `feat: refuse a consumer subclass of a toolkit part's range at generate`

#### Problem

The toolkit generates its own models once, from its own schemas. A slot it holds inline (an owned
part or a nested value) is typed as the union of its range's concrete family, computed on the
toolkit's run (`schema_structure.concrete_members`, D-1, D-2). A consumer that imports the toolkit
schema and declares a subclass of one of those ranges is not in that union, because the toolkit's
generated code never sees the consumer's schema.

The toolkit slots this applies to today (every inlined class-ranged slot of
`rdf_persistence/model/rp.yaml`, each with one member, its range):

| Range | Held by |
|---|---|
| `Generation`, `Invalidation` | `generations`, `invalidations` of `Activity` and its kinds |
| `SlotEquality` | `MembershipRule.rule_equalities` |
| `Grant`, `Prohibition` | `TenantAccess.grants`, `TenantAccess.prohibitions` |
| `WorkflowTransition` | `Workflow.workflow_transitions` |

Minimal example: a consumer schema declares `AuditedGeneration` with `is_a: Generation` and a slot
`checked_by`, and stores one in `Activity.generations`. The generated field stays
`list[Generation]`. Per the probe recorded in the EPIC's Q&A (`inputs/qa.md`, Intake), a field typed
as the base class keeps a subclass instance, but `model_dump()` drops the subclass's own fields and
`model_validate(model_dump())` gives the base class. So `checked_by` is lost on any dump and
validate round trip, and the toolkit's TypeScript and OpenAPI components do not name
`AuditedGeneration` either.

What the read and the write path do with such a part depends on the view the service runs with
(`PartClasses` and `Documents` read the runtime view, not the generated code): unverified for a
consumer's service. A consumer instance of a concrete toolkit member still validates, as the
EPIC's Rabbit-holes say.

#### When it matters

When a consumer schema declares a subclass (by `is_a` or by mixin) of a class that a toolkit slot
holds inline, the six ranges above, and puts instances of it in that toolkit slot. A consumer
subclass used only in the consumer's own slots is not affected: the consumer's run computes its own
unions. Whether any consumer does this today: unverified.

#### Proposed direction

Add a generator check (beside the existing ones in `rdf_persistence_generation/checks/`) that
refuses, with a problem naming the class, its toolkit ancestor and the toolkit slot, a class in the
consumer's run that descends from the range of a slot held inline by a module outside the run. The
problem tells the consumer to hold its subclass in a slot of its own. Lift the limit (generating
the toolkit's union per consumer) only when a consumer needs it.

#### Context

Refs: class-hierarchy-parts 4.1; DEC-1, DEC-2, D-1, D-2, D-13; EPIC Rabbit-holes "Descendants
outside the run"; design Non-Goals.

---

### 4.3

**Title:** `fix: refuse a JSON-LD node that carries a slot its class lacks`

#### Problem

A JSON-LD node typed as a class but carrying a slot of one of that class's `is_a` descendants is
accepted, stored, and then lost on read.

1. The JSON-LD write walk keeps any key that is no slot of the node's class: `_double_values`
   in `rdf_persistence/api/services/documents.py` ("`@context` and any key that is no slot stay as
   written"). The plain JSON walk refuses the same key (`_unknown`: `a <class> has no field '<key>'`).
2. SHACL lets it through. linkml's `ShaclGenerator._build_ignored_properties` adds to a closed
   shape's `sh:ignoredProperties` every property of its `is_a` children
   (`class_children(..., mixins=False, is_a=True)`); the toolkit's override in
   `rdf_persistence_generation/extensions/shacl.py` only adds the bookkeeping predicates. In the
   toy's generated shapes (`tests/fixtures/library/domain/generated/shapes.ttl`), `lib:Magazine`
   is closed and ignores `lib:theme`; `lib:Note` is closed and ignores `lib:marginSide`.
3. The mapper reads a node through its class's induced slots only (`Mapper._read` over
   `_slots_of(name)`), so a predicate outside them is dropped without a word.

Minimal example, from the toy (`tests/fixtures/library/books.yaml`): `SpecialIssue` is_a `Magazine`
and adds `theme`. A JSON-LD create to `…/magazines` with `"@type": "Magazine"` and
`"theme": "space"` (the context maps `theme` to `lib:theme`) passes the shapes, is stored with its
`lib:theme` triple, and reads back as a `Magazine` without `theme`. The same holds for an owned
part: a note in `Chapter.notes` typed `Note` and carrying `margin_side` (a `MarginNote` slot) passes
`lib:Note`'s shape, and the mapper reads it as a `Note` (D-4: its stored type is `Note`), dropping
`margin_side`.

Checked: steps 1 to 3 by reading the code; step 2 also by validating in-memory nodes against the
toy's generated shapes with pyshacl (a `lib:Magazine` node with `skos:prefLabel` and `lib:theme`
conforms; the same node with `lib:marginSide` or an unknown `lib:bogus` is refused as closed; a
`lib:Note` node with `lib:marginSide` gets no result on that path). Not checked end to end through
the HTTP API: unverified.

#### When it matters

Whenever a client writes JSON-LD (or anyone writes past the API) and puts a descendant's slot on a
node typed as the ancestor, for example by leaving out the subclass in `@type`. The data is stored
and silently lost on the next read, and a following replace from that read erases it. Any schema
with an `is_a` subclass that adds slots has the gap, the toy included.

#### Proposed direction

Refuse such a node in the write path, not in SHACL: after `Documents._settle`, beside
`_refuse_strays`, check every node of the settled graph against its own class (the class its
`rdf:type` names, by `most_specific`) and refuse a predicate that is none of that class's induced
slots, `rdf:type` or the bookkeeping predicates, with the plain JSON wording
(`a <class> has no field '<key>'`, 422 `invalid-body`). It works for any key form (term, compact or
full IRI). SHACL keeps ignoring the children's properties, which its `sh:node` checks on part
slots still need for `is_a` members (S6).

#### Context

Refs: class-hierarchy-parts 4.3; D-4, D-5, D-12, RISK-3; EPIC No-gos (how a JSON-LD body types its
nodes is unchanged; this refuses a key, it does not retype a node); design Non-Goals.

---

### 4.4

**Title:** `fix: let a mixin-only member's slots pass its range's closed shape`

#### Problem

A part slot's property shape points at its range's node shape (`sh:node`; in the toy,
`Chapter.notes` → `lib:Note`, `Book.formats` → `lib:Format`). A concrete range's shape is closed
(linkml closes every class that is neither abstract nor a mixin), and its ignored properties hold
the slots of its `is_a` children only (`class_children(..., mixins=False, is_a=True)` in linkml's
`_build_ignored_properties`). The toolkit's family rule counts a class that takes the range (or a
descendant of it) as a mixin as a member (`schema_structure.family`, `class_descendants(name,
mixins=True)`; `concrete_members`). So such a member is in the generated union and is accepted by
the mapper and the write walks, but its own slots are refused by the range's closed shape, and the
write answers 422 from `Documents.validate`.

Minimal example (hypothetical, not in the toy): a concrete class `Sticker` with `mixins: [Note]`
and its own slot `colour`, held in `Chapter.notes`. `Sticker` is a member of `notes`' union;
a sticker node with `lib:colour` is checked against `lib:Note`'s closed shape through `sh:node`,
whose ignored properties do not list `lib:colour`. Inferred from the shapes and the linkml code;
not run: unverified. Whether linkml accepts a concrete, non-mixin class as a mixin without a lint
problem: unverified.

#### When it matters

When a schema has a part slot whose range is concrete (neither abstract nor a mixin) and a concrete
class joins that range's family only through a mixin (directly, or through a descendant it takes as
a mixin), and that class has slots of its own. An abstract or mixin range is not affected: its
shape is not closed. No such member exists in the toolkit or the toy (design Error matrix).

#### Proposed direction

In the toolkit's SHACL extension, `_build_ignored_properties` in
`rdf_persistence_generation/extensions/shacl.py` (already overridden), add to a closed shape's
ignored properties the slots of every class in its family as the toolkit defines it
(`schema_structure.family`, mixins included), so the shape and the union agree on the members.
Test it in `tests/generator/unit/test_ext_shacl.py` on a fixture schema with a mixin-only member.
This widens the ignored list, so it should land with or after 4.3's write-path check, which is what
then refuses a slot the node's own class lacks.

#### Context

Refs: class-hierarchy-parts 4.4; RISK-3, D-1, D-12; DEC-1; EPIC Rabbit-holes "SHACL"; design
Error matrix row "A member by mixin only refused by a closed SHACL shape".

---

## Drafts: class-hierarchy-parts 4.5, 4.6 (issues) and 4.2 (message)

Drafts only: nothing filed or sent. The developer decides each.

---

### 4.5

**Title:** `fix: read a multivalued slot's values in a set order`

#### Problem

A JSON read frames the stored graph (`Documents.frame`), and an RDF graph has no order, so a
multivalued slot's values come back in no set order. Two reads of the same aggregate can list
`Book.formats` (or any multivalued slot) in a different order. Found in stage 1 (DD-12): the
feature step "a read then a replace keeps both kinds" compared two reads list against list and
failed about once in twenty runs; the step now compares in any order.

#### When it matters

For any client that compares two reads, caches a read by its bytes, or shows a list and expects it
stable between reloads. Nothing is lost: only the order moves.

#### Options

1. The read sorts each multivalued slot's values by a stable key (the IRI of a part, the value of
   a literal): a behaviour change every reader sees, one place to change (`Documents.frame`).
2. The spec states that a multivalued slot is unordered (a requirement line in `rp-service-api`),
   and clients sort for themselves.

Recommended: 1, because a stable read costs one sort and makes every snapshot and comparison
reliable; 2 leaves every client to rediscover the same flake.

#### Context

Refs: class-hierarchy-parts 4.5, DD-12.

---

### 4.6

**Title:** `fix: dump a base-class member of a part union without a serializer warning`

#### Problem

`RpModel`'s wrap serializer (D-13, `rdf_persistence/core/domain/base.py:62`) warns when a
`list[Note | MarginNote]` holds a plain `Note`:

```
UserWarning: Pydantic serializer warnings:
  PydanticSerializationUnexpectedValue(Expected 7 fields but got 6: Expected `Note` ...
    [field_name='notes', input_value=Note(...), input_type=Note])
  PydanticSerializationUnexpectedValue(Expected `MarginNote` ... input_type=Note])
```

Seen on develop's code in the toy referrers feature run (2026-12-04,
`tests/feature/test_aggregate_referrers.py`). The dump itself is right today (the `Note` dumps as a
`Note`, `type` added by the wrap serializer): the warning comes from pydantic's union serializer
trying the members' schemas against a value whose wrap-serialized form has one field more than the
member's own (the added `type`). The risk is that the warning, printed on every such dump, hides a
real serialization warning, and that a consumer running with `-W error` fails.

#### When it matters

Every dump of an aggregate whose part union holds a member that is itself a base of another member
(`Note` with `MarginNote`), in the toolkit's tests and in any consumer.

#### Proposed direction

Make the member's serialization schema match its dump: the marked class's serialization schema
already lists `type` (DD-7 kept a marked model's dump validating), so the remaining mismatch is the
union serializer's field count. Probe first (a two-line pydantic reproduction outside the toolkit)
whether pydantic's tagged-union serialization (`Discriminator` on `type` for the generated union
field) removes the warning; if it does, the generator emits the discriminator for a union field
whose members are all marked. Then add `filterwarnings = error::UserWarning:rdf_persistence.core.domain.base`
to `pytest.ini` so it cannot come back unseen (stage-1 review finding: `pytest.ini` has no
`filterwarnings = error`).

#### Context

Refs: class-hierarchy-parts 4.6, DD-7, DD-12, D-13.

---

### 4.2: message to the first consumer's session (draft, not sent)

> **From the toolkit, `class-hierarchy-parts` (stages 1 and 2): what changes for you on the next
> `make generate` and toolkit upgrade.** Information, nothing to approve.
>
> 1. **Slot types become unions (RISK-1).** A part or nested slot whose range has concrete
>    subclasses is generated as the union of its concrete classes, for example
>    `formats: list[DigitalFormat | PrintFormat]`. Code that reads such a field as the base class
>    keeps working at run time; a type checker asks you to narrow with `isinstance`. Slots whose
>    range has no subclass are unchanged.
> 2. **Dumps of union members carry `type` (D-13).** `model_dump()` of a class that is a member of
>    some generated union adds `"type": "<ClassName>"`, so the dump validates back as the same class
>    and is accepted as a plain-JSON body. Snapshot or golden files of such dumps change once.
> 3. **A part over an abstract range must name its class.** A plain-JSON part with no `type` (or
>    an abstract one) over an abstract range is refused with 422: "a <Range> is abstract: name one
>    of <members>".
> 4. **A subclass with its own route is created there (DEC-4).** `POST` of a subclass that has its
>    own path, through its parent's route, is now refused with 422: "a <Class> is created at
>    <path>". Post it to its own path. A subclass without a path of its own is still created
>    through its parent's route.
> 5. **Referrers are listed once.** A referrer stored with two types (a class and its subclass) is
>    listed once per slot, as its most specific class, and counted once in `total`.
> 6. **The UML converter refuses one role drawn to two classes.** `rp-uml2linkml` (and `--check`)
>    reports "<Class>.<role> draws <role> to <A> and <B>: draw one association to an abstract
>    parent of both". Redraw it as one association to an abstract parent.
>
> Stage 1 shipped in 0.28.0; stage 2 ships in the next toolkit release. Toolkit change:
> `class-hierarchy-parts` (issues #669, #673, #670, #693, #694, #691).

**Note added after the acceptance fix stage (DD-21, PR #791):** the message gains a point 7 if
sent after that PR ships: a plain JSON read of an aggregate holding a part stored typed none of its
slot's concrete classes (for example only as the abstract class) answers 500 `internal-error`,
as the `Mapper` refuses it; the JSON-LD read shows the stored data as it is, and the how-to's
SPARQL update retypes such a part.
