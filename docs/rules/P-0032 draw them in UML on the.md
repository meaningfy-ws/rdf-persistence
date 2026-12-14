---
kind: rule
id: P-0032
type: trigger
strength: default
status: dropped
scope:
  - activity:modelling
when: modelling access and workflows
do: draw them in UML on the toolkit's concepts (subclass, instances, state machine), in EA or as UML generated from the LinkML, never only as hand-written LinkML with no UML view
because: one source for the whole model
source: "2026-11-28 adopted from the first consumer's P-0016 (#437, aggregate-composition DEC-12): 'draw them in UML on the toolkit's concepts (subclass, instances, state machine), never only in hand-written LinkML'"
added: 2026-11-28
approved: 2026-11-28
last_confirmed: 2026-11-28
retired: 2026-12-14
retired_reason: covered by reference/uml-conventions.adoc (role and workflow sections)
private: false
---
