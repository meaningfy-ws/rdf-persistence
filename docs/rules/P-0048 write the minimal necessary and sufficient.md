---
kind: rule
id: P-0048
type: procedure
strength: hard
status: dropped
scope:
  - activity:coding
when: writing the tests of a task
do: "write the minimal necessary and sufficient set: one test per spec scenario, error-matrix row or rule branch (a positive and a negative case per rule), and no case that repeats an equivalence class or a behaviour already proven at a lower tier"
instead_of: adding cases for confidence
because: every extra test costs queue time on a shared machine and hides which case covers which requirement
source: "2026-11-28: 'do we have any rule anywjere stating thatw e cerate the minimal necessary and sufficient number of tests?' then 'yes make that as a rule.'"
added: 2026-11-28
approved: 2026-11-28
last_confirmed: 2026-11-28
retired: 2026-12-14
retired_reason: covered by develop/testing.adoc (moved)
private: false
---
