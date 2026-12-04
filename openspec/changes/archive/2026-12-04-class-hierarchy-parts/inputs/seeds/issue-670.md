<!-- verbatim from meaningfy-ws/rdf-persistence #670, read 2026-12-02 -->
# #670 rp-uml2linkml: refuse two associations of one role with different ranges from one class

## Problem

A class with two associations that share a role (here `rr:objectMap`, one to class A, one to class B) is converted without a warning into **one** slot: the slot's global range is A, and the class gets a `slot_usage` narrowing it to B. So the class can no longer hold an A, and `rp-uml2linkml --check` passes.

Seen with R2RML: `rr:PredicateObjectMap → rr:ObjectMap` (role `rr:objectMap`, 0..1) and `rr:PredicateObjectMap → rr:RefObjectMap` (role `rr:objectMap`, 0..1). The converted `PredicateObjectMap` accepts only `RefObjectMap`.

## Wanted

`--check` and the conversion refuse it, naming the class, the role and both target classes, and suggest the fix the conventions give (an abstract parent of both targets, one association). The same rule as the existing `class_iri` check for one slot name with two IRIs.

## Acceptance

- A test model with the two associations fails `--check` with that message.
- A model with an abstract parent and one association converts as today.

