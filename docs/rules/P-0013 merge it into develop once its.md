---
kind: rule
id: P-0013
type: escalation
strength: default
status: active
scope:
  - activity:delivery
when: delivering an EPIC's stage PR
do: "merge it into develop once its local gates are green (make check-all, plus make test-containers when adapters changed), without waiting for the developer or for GitHub CI: 'gh pr merge <n> --merge --admin --delete-branch'; never merge on a red or missing local gate (P-0068)"
because: the developer does not want to be waited on; the local gates are the merge gate and GitHub CI is ignored (P-0068)
source: "2026-11-22 (#282, accepted); updated 2026-12-09 per P-0068, the owner: 'ignore the CI, use only local tests'"
added: 2026-11-20
approved: 2026-11-20
last_confirmed: 2026-11-20
private: false
---
