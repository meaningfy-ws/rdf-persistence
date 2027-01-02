## MODIFIED Requirements

### Requirement: A class names the slots its writes derive

A class MAY carry the annotation `rp_derived`, whose value is one or more slot names separated by
one space: the slots a write transformer fills on the generic writes. A subclass SHALL carry its
`is_a` ancestors' derived slots; a mixin's SHALL NOT be carried. The hard check SHALL fail
generation, naming the class, when the value is not of that form, names a slot the class does not
have, names the identifier or an `internal` or bookkeeping slot, or is on a class that is neither a
client-written aggregate root, nor a file class ("A file class names the slots its fill hook
fills"), nor an `is_a` ancestor of one. For every concrete class of the family
of a client-written served root, and every class those hold through an owned or inlined slot, when it
is a class of the target's own schemas (a toolkit class keeps its own form), `rp-generate` SHALL write a component `<Class>Write` and, for a TypeScript target, an interface
`<Class>Write` in the class's module: the slots of the class's component or interface less the
`toolkit_filled` slots, with the identifier and the derived slots not required, and an owned or inlined class range given as its
write form; the `<Root>Family` type of a client-written served root SHALL get `<Root>WriteFamily`,
the union of its kinds' write forms, and no other family SHALL. The class's own component,
interface, Python model and shapes SHALL NOT change. A schema class, or a type the served schemas
reserve (as `PlannedWrite`), named like a write form or a write family SHALL fail generation,
naming both.

#### Scenario: a derived label
- **GIVEN** a schema whose `Book` carries `rp_derived: label`
- **WHEN** `rp-generate` runs with a TypeScript target
- **THEN** `BookWrite` in the components and in the TypeScript has `label` and `id` optional, a body with neither is valid against the `BookWrite` component, `Book` keeps both required, and the SHACL shape of `Book` still requires `label`

#### Scenario: a part's identifier
- **WHEN** `rp-generate` runs on the toy library
- **THEN** `BookWrite.chapters` holds `ChapterWrite` items, whose `id` is optional, and `tsc --strict` accepts the TypeScript

#### Scenario: a subclass carries its parent's derived slots
- **GIVEN** an abstract root `Item` carrying `rp_derived: label` and its served subclass `Gadget`
- **WHEN** `rp-generate` runs
- **THEN** `GadgetWrite` has `label` optional

#### Scenario: a derived slot that is no slot of the class
- **GIVEN** a schema whose `Book` carries `rp_derived: lable`, or `rp_derived: id`
- **WHEN** `rp-generate` runs
- **THEN** it fails with a problem naming `Book` and the value

#### Scenario: on a service-written root
- **GIVEN** a schema whose service-written root, no file class, carries `rp_derived: label`
- **WHEN** `rp-generate` runs
- **THEN** it fails with a problem naming the class

#### Scenario: a class named like a write form
- **GIVEN** a schema with a served root `Book` and a class `BookWrite`, or a client-written served root `Planned`
- **WHEN** `rp-generate` runs
- **THEN** it fails with a problem naming `BookWrite` as the write form of `Book`, or `PlannedWrite` as a served type

#### Scenario: from a UML class tagged value
- **GIVEN** a UML class with the tagged value `rp_derived` = `label`
- **WHEN** it is converted
- **THEN** the class carries `annotations: {rp_derived: label}`

## ADDED Requirements

### Requirement: A file class names the slots its fill hook fills

The annotation `rp_derived` MAY also sit on a file class (a served root that is or derives from
`StoredFile`, a class of its family or an `is_a` ancestor of one), the one exception to the
placement rule of "A class names the slots its writes derive"; its other rules hold. The slots are
the class's filled slots: its component SHALL declare each read-only, and it SHALL get no write
form. A service-written root that is no file class SHALL still be refused.

#### Scenario: on a file class
- **GIVEN** a schema whose file class `Scan` carries `rp_derived: label`
- **WHEN** `rp-generate` runs
- **THEN** it reports no problem for the annotation, the component `Scan` declares `label` read-only, and the property shape of `label` carries the read-only hint

#### Scenario: the file key cannot be filled
- **GIVEN** a schema whose file class carries `rp_derived: file_key`
- **WHEN** `rp-generate` runs
- **THEN** it fails with a problem naming the class and the value

#### Scenario: a client-written class keeps its component
- **GIVEN** a schema whose client-written `Book` carries `rp_derived: label`
- **WHEN** `rp-generate` runs
- **THEN** the component `Book` does not declare `label` read-only
