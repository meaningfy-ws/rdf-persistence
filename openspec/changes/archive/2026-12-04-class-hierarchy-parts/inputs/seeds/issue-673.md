<!-- verbatim from meaningfy-ws/rdf-persistence #673, read 2026-12-02 -->
# #673 Documents: a plain-JSON part typed as a subclass is checked against the slot's range class

## Problem

A plain-JSON body is typed part by part from the slot's range class (`api/services/documents.py`, `_typed` / `_typed_parts`). A `"type"` key on a part sets the stored type, but the keys are still looked up on the range class. When the range is an abstract class with concrete subclasses, a part of a subclass cannot be written as plain JSON:

```yaml
classes:
  ObjectMapping: {abstract: true}
  ObjectMap:    {is_a: ObjectMapping, slots: [reference]}
  RefObjectMap: {is_a: ObjectMapping, slots: [parent_triples_map, join_condition]}
  PredicateObjectMap:
    slots: [object_map]   # range ObjectMapping, required, inlined, owned
```

- `{"object_map": {"reference": "cbc:CityName"}}` → `InvalidBody: a ObjectMapping has no field 'reference'`
- `{"object_map": {"type": "ObjectMap", "reference": "cbc:CityName"}}` → the same refusal
- `{"object_map": {}}` → accepted, stored typed as the abstract `ObjectMapping`
- A read then `PUT` of an aggregate holding such parts is refused the same way.

A JSON-LD body passes (each node is typed by its own `@type`), and reading over HTTP returns the subclass (framing lists the subclasses), so only the plain-JSON write is affected. Related: #669 (the mapper side of the same hierarchy).

## Wanted

- A part's `type` names the class its keys are checked against, when that class is the range or a subclass of it.
- A part of an abstract range class without a `type` naming a concrete subclass is refused ("ObjectMapping is abstract: name one of ObjectMap, RefObjectMap").
- An abstract class is never stored as a part's type.

## Acceptance

The three bodies above: the first refused as ambiguous, the second stored as `ObjectMap` with its reference, the third refused; a read-then-`PUT` round trip of an aggregate with both kinds succeeds.

