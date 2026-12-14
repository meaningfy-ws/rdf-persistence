---
kind: rule
id: P-0055
type: trigger
strength: default
status: dropped
scope:
  - activity:planning
  - activity:delivery
  - activity:writing
when: citing a decision in code, docs or a change
do: write <change-id> DEC-n (or PD-n, D-n); a bare id only inside the change that defines it
because: decision ids restart in every change, so a bare id is ambiguous (toolkit-critical-review F-P2-006)
source: "2026-12-04 record-rules-and-decisions Q-B2-2, the owner, as written: cite decisions as <change-id> DEC-n; a change names what it reverses; tick or strike every box before archive"
added: 2026-12-04
approved: 2026-12-04
last_confirmed: 2026-12-04
retired: 2026-12-14
retired_reason: covered by epic-delivery team-and-briefs and the design template
private: false
---
