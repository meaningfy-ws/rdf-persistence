---
kind: rule
id: P-0039
type: constraint
strength: default
status: dropped
scope:
  - activity:modelling
when: converting a .qea model
do: close or reload Enterprise Architect first
because: EA holds unsaved state
source: "2026-11-28 adopted from the first consumer's developer guide (#437, aggregate-composition DEC-12): 'close or reload Enterprise Architect first'"
added: 2026-11-28
approved: 2026-11-28
last_confirmed: 2026-11-28
retired: 2026-12-14
retired_reason: merged into P-0035
private: false
---
