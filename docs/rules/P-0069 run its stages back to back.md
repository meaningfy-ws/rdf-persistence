---
kind: rule
id: P-0069
type: procedure
strength: default
status: active
scope:
  - activity:delivery
when: an EPIC's delivery has started (its first stage merged or in flight)
do: run its stages back to back to its close, never leaving it half done to start a new EPIC; started EPICs may run in parallel, one session per EPIC at a time; a new EPIC starts only on the owner's word; ask the owner only at a decision gate
instead_of: zigzagging one stage of one EPIC, then a stage of another
because: the owner wants a started EPIC finished head to tail, without being asked between stages
source: 2026-12-20 'how can i instruct you and the bot to go independently across all the epic stages to the completion of an epic once it got started'; then 'proceed with 1 and 2 in parallel till the end ... do the 3 and 4 also in parall head to tail to a complete epic'
added: 2026-12-20
approved: 2026-12-20
last_confirmed: 2026-12-20
private: false
---
