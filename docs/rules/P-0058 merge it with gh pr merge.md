---
kind: rule
id: P-0058
type: escalation
strength: default
status: dropped
scope:
  - activity:delivery
when: a PR changes only docs or openspec/ (a docs page, a spec, an archive, a hand-over)
do: merge it with 'gh pr merge <n> --merge --admin --delete-branch' as soon as it is opened, without waiting for CI; a PR that changes code still passes 'make check-all' (and 'make test-containers' when adapters changed) before it is opened
exception_of: P-0013
because: the owner does not want docs and archive PRs to wait on CI; the local gate guards code
source: "2026-12-05 'Skip cis, just merge admin' and 'Skip ci'; card approved: 'Yes, do that, and i aprobe'"
added: 2026-12-05
approved: 2026-12-05
last_confirmed: 2026-12-05
retired: 2026-12-14
retired_reason: merged into P-0013
private: false
---
