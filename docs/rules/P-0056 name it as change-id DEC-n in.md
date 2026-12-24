---
kind: rule
id: P-0056
type: trigger
strength: default
status: dropped
scope:
  - activity:planning
  - activity:delivery
when: a change reverses or narrows an earlier decision or no-go
do: name it as <change-id> DEC-n in the change's Key decisions, and add its row to the Superseded decisions table of architecture/modules/architecture/pages/index.adoc
because: at least eleven decisions were reversed without the reversing change naming them (toolkit-critical-review F-P2-007)
source: "2026-12-04 record-rules-and-decisions Q-B2-2, the owner, as written: cite decisions as <change-id> DEC-n; a change names what it reverses; tick or strike every box before archive"
added: 2026-12-04
approved: 2026-12-04
last_confirmed: 2026-12-04
retired: 2026-12-14
retired_reason: "covered by develop/agents.adoc#record"
private: false
---
