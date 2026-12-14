---
kind: rule
id: P-0027
type: constraint
strength: default
status: dropped
scope:
  - activity:modelling
when: deciding where an application stores content
do: store what is or can be RDF in the triple store as data; keep only non-RDF content as files
because: results and models stay queryable
source: "2026-11-28 adopted from the first consumer's P-0009 (#437, aggregate-composition DEC-12): 'store what is or can be RDF in the triple store as data; keep only non-RDF content as files'"
added: 2026-11-28
approved: 2026-11-28
last_confirmed: 2026-11-28
retired: 2026-12-14
retired_reason: moved into adr/adr-019-rdf-is-data.adoc
private: false
---
