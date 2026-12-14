---
kind: rule
id: P-0013
type: escalation
strength: default
status: active
scope:
  - activity:delivery
when: delivering an EPIC's stage PR
do: merge the stage PR with 'gh pr merge <n> --merge --admin --delete-branch' once the local gates (make check-all, make test-containers when adapters changed, make check-example, make check-spec) are green; a PR that changes only docs or openspec/ merges as soon as it is opened; ignore GitHub CI and never wait for it or for the developer; never merge on a red or missing local gate
because: "the owner's decision: the local gates are the merge gate and GitHub CI is ignored"
source: "2026-11-22 (#282, accepted); updated 2026-12-09 per P-0068, the owner: 'ignore the CI, use only local tests'"
added: 2026-11-20
approved: 2026-11-20
last_confirmed: 2026-11-20
private: false
---
