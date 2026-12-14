---
kind: rule
id: P-0014
type: trigger
strength: default
status: dropped
scope:
  - activity:coding
when: rdf-persistence adds or relies on a UML modelling convention of its own
do: state it on the UML conventions reference page, with a UML snippet that shows the rule and the LinkML it becomes
because: modellers must know the conventions the toolkit expects
source: 2026-11-20 'if there are any conventions that emanate from the rdf-persistence ... stipulate them somewhere in UML conventions here in the docs so that we know. also feel free to add uml snapshots for uml snippets that reflect well the rule'
added: 2026-11-20
approved: 2026-11-20
last_confirmed: 2026-11-20
retired: 2026-12-14
retired_reason: merged into P-0031
private: false
---
