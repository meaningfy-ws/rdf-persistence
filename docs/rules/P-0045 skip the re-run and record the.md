---
kind: rule
id: P-0045
type: constraint
strength: default
status: active
scope:
  - activity:delivery
when: a gate would re-run tests or checks already shown green on the same code, or almost certainly green
do: skip the re-run and record the earlier evidence in the PR body; run only the checks the new commits could break
because: "the owner's stated preference: waiting for redundant runs costs more than it finds"
source: "2026-11-28: 'skip the unnecessary tests and checks, espceically where you know thye are most likley green or you have seen evidence for green previously'"
added: 2026-11-28
approved: 2026-11-28
last_confirmed: 2026-11-28
private: false
---
