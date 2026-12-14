---
kind: rule
id: P-0053
type: principle
strength: default
status: active
scope:
  - activity:modelling
when: a model is authored
do: "allow either path: EA-first (.qea, LinkML derived by the converter) or LinkML-first (vibe-modelled LinkML, reviewed from UML diagrams generated from it); LinkML stays the source of truth for code; in EA, add and modify the model elements in the .qea yourself, for the owner to revise"
because: the owner and others will model either way
source: 2026-12-03 'otehr people, myself included could vibe-model a linkml model directly skipping .qea model entirely, and then revise it with automated uml representations from that linkml model'
added: 2026-12-03
approved: 2026-12-03
last_confirmed: 2026-12-03
private: false
---
