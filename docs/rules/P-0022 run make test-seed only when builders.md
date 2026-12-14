---
kind: rule
id: P-0022
type: procedure
strength: default
status: dropped
scope:
  - activity:coding
when: the lead starts a stage or session in a worktree
do: run make test-seed only when builders will run make test-changed in that worktree, even when another worktree seeded the same commit (a matching cached green seed is copied in seconds); a session without builders (a rebase, the gates, a fix pass the lead does alone) skips it
because: the seed only feeds make test-changed, and make check-all runs every unit and feature test again before the PR
source: "2026-11-25: 'is there anythign iu caould adjust in the whoel repo instructions about this? or this inefficiency is a local fluke?' then 'go ahead' and 'yes record the rule'; 2026-11-28: test-time-cuts DEC-2, DEC-6, signed off by the developer"
added: 2026-11-25
approved: 2026-11-25
last_confirmed: 2026-11-25
retired: 2026-12-14
retired_reason: merged into P-0049
private: false
---
