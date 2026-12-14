---
kind: rule
id: P-0054
type: trigger
strength: default
status: dropped
scope:
  - activity:planning
  - activity:coding
when: a member of an EPIC's team has wide reading to do
do: let it use read-only helper agents beyond the plan's agent cap; helpers write only notes in the member's temp folder, and the member owns the output and its evidence
because: the owner raised the cap rather than hold wide reading to a fixed number of agents
source: "2026-12-03 toolkit-critical-review: the owner chose 'Raise the agent cap'"
added: 2026-12-04
approved: 2026-12-04
last_confirmed: 2026-12-04
retired: 2026-12-14
retired_reason: covered by develop/agents.adoc (moved)
private: false
---
