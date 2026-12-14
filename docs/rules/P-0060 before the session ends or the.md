---
kind: rule
id: P-0060
type: procedure
strength: default
status: active
scope:
  - activity:coding
when: an epic session closes before its stage is done, or its last stage is delivered
do: before the session ends or the last merge, reconcile proposal.md with what was built (the reconciliation table in its final state with its PRs; What Changes, Capabilities, Impact and the spec deltas true of the code; anything promised and not delivered, with the reason), record the delivery decisions and open findings in design.md, and commit a resume note in the change's evidence/ that a fresh session can start from
because: the next session starts with none of this session's context
source: "2026-12-05: 'reconcile the difference between work done and epic shape; do whatever you need now before i can close the session'"
added: 2026-12-05
approved: 2026-12-05
last_confirmed: 2026-12-05
private: false
---
