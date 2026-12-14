---
kind: rule
id: P-0057
type: trigger
strength: default
status: dropped
scope:
  - activity:delivery
when: archiving a change
do: tick every task box, or strike it with the reason and where the work went
because: archived changes carried unticked and wrongly ticked tasks, and archives are never edited after (toolkit-critical-review F-P2-009, record-rules-and-decisions DEC-10)
source: "2026-12-04 record-rules-and-decisions Q-B2-2, the owner, as written: cite decisions as <change-id> DEC-n; a change names what it reverses; tick or strike every box before archive"
added: 2026-12-04
approved: 2026-12-04
last_confirmed: 2026-12-04
retired: 2026-12-14
retired_reason: covered by epic-delivery stage-loop
private: false
---
