<!-- verbatim from meaningfy-ws/rdf-persistence #669, read 2026-12-02 -->
# #669 Mapper: read a subclass held in an owned slot as its own class

## Problem

The mapper reads an owned part as its slot's range class. When the range is an abstract class with concrete subclasses, a part written as a subclass is read back as the abstract parent, and the subclass's slots are lost. The architecture docs name this as a known limit, "lifted when a schema owns a class hierarchy" (`architecture/index.adoc` §Mapper, `architecture/generation.adoc` *Kinds*).

A schema now owns such a hierarchy. Example, in RML terms (R2RML `rr:objectMap` ranges over two classes):

```yaml
classes:
  ObjectMapping:            # abstract
    abstract: true
  ObjectMap:                # rr:ObjectMap: reference, template, constant, datatype …
    is_a: ObjectMapping
  RefObjectMap:             # rr:RefObjectMap: parent_triples_map, join_condition (owned)
    is_a: ObjectMapping
  PredicateObjectMap:       # a part of an aggregate root
    slots: [object_map]
slots:
  object_map:
    slot_uri: rr:objectMap
    range: ObjectMapping
    required: true
    inlined: true
    annotations: {owned: 'true'}
```

Writing a `PredicateObjectMap` whose `object_map` is a `RefObjectMap` and reading the aggregate back gives an `ObjectMapping` without `parent_triples_map` or `join_condition`.

## Wanted

An owned part is read as the class its stored `rdf:type` names, when that class is the slot's range or a subclass of it; the generated models accept the subclasses in the slot (a discriminated union, or the base with the subclass types). The behaviour is documented and the "known limit" note is removed.

## Acceptance

- A round trip of the example above returns a `RefObjectMap` with its parent triples map and joins, and an `ObjectMap` with its reference.
- A stored type outside the range's hierarchy is refused on read with a clear error.

