---
kind: rule
id: P-0064
type: escalation
strength: default
status: active
scope:
  - activity:delivery
when: GitNexus rates a stage PR HIGH or CRITICAL
do: the coordinator merges it under the owner's standing merge consent when every flagged change lies within the stage's plan; a flagged change outside the plan goes to the owner first
because: "the owner's stated preference: asking for each in-plan CRITICAL rating stalls the merge queue"
source: "2026-12-07, owner: 'yes, merge critical PRs within the plan'"
added: 2026-12-07
approved: 2026-12-07
last_confirmed: 2026-12-07
private: false
---
